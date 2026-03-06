"""
Domain Analyzer

Uses AI (Anthropic Claude or OpenAI GPT) to extract business logic
from parsed SQL/PLSQL code.

Transforms technical code into business-readable domain concepts:
- Business rules
- User roles
- Workflows
- Constraints and validations
- Event triggers
"""

from typing import Dict, Any, Optional, List
from dataclasses import dataclass
import os
from pathlib import Path
from anthropic import Anthropic
from openai import OpenAI
from rich.console import Console
from rich.progress import Progress


class DomainAnalyzer:
    """
    Analyzes parsed SQL to extract business domain information.

    Uses AI models to understand the business context behind
    technical database code.
    """
    PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

    def __init__(
        self,
        ai_provider: str = "anthropic",  # or "openai"
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None
    ):
        """
        Initialize Domain Analyzer.

        Args:
            ai_provider: "anthropic" or "openai"
            api_key: API key (or use ANTHROPIC_API_KEY/OPENAI_API_KEY env var)
            model: Model name (defaults: claude-3-5-sonnet / gpt-4-turbo / gemini-2.5-pro)
            base_url: Custom base URL for OpenAI-compatible endpoints (e.g., adesso-ai-hub)
            max_tokens: Maximum tokens for response (default: 4096)
            temperature: Temperature 0.0-1.0 (default: 0.7)
        """
        self.ai_provider = ai_provider.lower()
        self.max_tokens = max_tokens or int(os.getenv("MAX_TOKENS", "4096"))
        self.temperature = temperature or float(os.getenv("TEMPERATURE", "0.7"))

        if self.ai_provider == "anthropic":
            self.client = Anthropic(api_key=api_key or os.getenv("ANTHROPIC_API_KEY"))
            self.model = model or os.getenv("DEFAULT_MODEL") or "claude-3-5-sonnet-20241022"
        elif self.ai_provider == "openai":
            # Support custom base_url (e.g., adesso-ai-hub)
            openai_kwargs = {
                "api_key": api_key or os.getenv("OPENAI_API_KEY")
            }
            if base_url or os.getenv("OPENAI_BASE_URL"):
                openai_kwargs["base_url"] = base_url or os.getenv("OPENAI_BASE_URL")

            self.client = OpenAI(**openai_kwargs)
            self.model = model or os.getenv("DEFAULT_MODEL") or "gpt-4-turbo"
        else:
            raise ValueError(f"Unsupported AI provider: {ai_provider}")

    def analyze(self, parsed_sql: Any, domain_context: Optional[str] = None) -> List[str]:
        """
        Analyze parsed SQL to extract business domain information.

        Args:
            parsed_sql: ParsedSQL object from SQLParser
            domain_context: Optional context hint (e.g., "Polizei-Verwaltung")

        Returns:
            DomainAnalysis with extracted business information
        """
        # Todo: Consider german output
        console = Console()
        console.print("\n[yellow]Stage 1/3: Extracting features...[/yellow]")

        # **Stage 1: Get features**
        """
        Extract abstract features given the output of the sql-parser with the provided object domain_context. This shall be done by building one LLM request. The output shall be a list of all features and for each a description of its intended goal. The output shall be in a JSON structure that can easily be used for the following steps.
        """
        # Todo: Consider quick description of the multi-step migration to force abstraction from architecture.
        objective = self._load_prompt_lines("stage1_objective.txt")
        instructions = self._load_prompt_lines("stage1_instructions.txt")
        prompt = self._build_prompt(parsed_sql, domain_context, objective, instructions)
        response = self._call_ai(prompt)
        requirements = self._parse_ai_response(response, ["features"])[0]
        # Todo: Check list structure so stage 2 can not break through requirements-object structure

        # **Stage 2: Get user stories**
        # Todo (Review effectiveness): Avoid exessive context. Limit to identified objects per feature/ story for faster, more precise(?) responses
        # Todo: Consider quick description of the multi-step migration to force abstraction from architecture. This may be reused from stage 1 objective
        objective = self._load_prompt_lines("stage2_objective.txt")
        instructions = self._load_prompt_lines("stage2_instructions.txt")
        console.print("\n[yellow]Stage 2/3: Deriving user stories...[/yellow]")
        # Todo (refactor): Procedure is currently mutating as it writes into feature. Review and refector if necessary.
        total_features = len(requirements) if isinstance(requirements, list) else 0
        with Progress() as progress:
            feature_task = progress.add_task("[cyan]Processing features...", total=total_features)
            for feature in requirements:
                # Todo: Implement structure check for feature-object
                derived_list = feature.get('derived_from', [])
                if not isinstance(derived_list, list):
                    derived_list = [str(derived_list)]
                feature_details = [
                    "Target feature:",
                    # f"feature_id: {feature.get('feature_id', '')}",  # Todo (future improvement): Consider handing entire requirements object over. In that case the feature_id needs to be referenced.
                    f"name: {feature.get('name', '')}",
                    f"goal: {feature.get('goal', '')}",
                    f"derived_from: {', '.join(derived_list)}",
                    ""
                ]
                feature_objective = objective + feature_details
                story_prompt = self._build_prompt(parsed_sql, domain_context, feature_objective, instructions)
                response = self._call_ai(story_prompt)
                stories_payload = self._parse_ai_response(response, ["stories"])[0]
                # Todo (Enhancement): Update datastructure so stories is a dict instead of list with story_id as key. In that notion rewrite structure of encompassing requirements data object
                if not isinstance(stories_payload, list):
                    stories_payload = []
                if isinstance(feature, dict):
                    feature["stories"] = stories_payload
                progress.update(feature_task, advance=1)

        # **Stage 3: Get Gherkin szenarios**
        console.print("\n[yellow]Stage 3/3: Generating Gherkin scenarios...[/yellow]")
        total_stories = 0
        if isinstance(requirements, list):
            for feature in requirements:
                if isinstance(feature, dict):
                    stories = feature.get("stories", [])
                    if isinstance(stories, list):
                        total_stories += len(stories)
        with Progress() as progress:
            scenario_task = progress.add_task("[cyan]Processing user stories...", total=total_stories)
            feature_objective_header = self._load_prompt_lines("stage3_objective.txt")
            scenario_instructions = self._load_prompt_lines("stage3_instructions.txt")
            for feature in requirements:
                for story in feature.get("stories", []):
                    feature_derived = feature.get('derived_from', [])
                    story_derived = story.get('derived_from', []) if isinstance(story, dict) else []
                    combined_derived = []
                    # Add all features context. Todo: Review, may want to reduce.
                    for source in (feature_derived, story_derived):
                        if isinstance(source, list):
                            combined_derived.extend(source)
                        elif source:
                            combined_derived.append(str(source))
                    if not combined_derived:
                        combined_derived = []
                    story_details = [
                        "Target user story:",
                        # Todo (future improvement): Consider handing entire requirements object over. In that case at least the story_id needs to be referenced.
                        # f"feature_id: {feature.get('feature_id', '')}",
                        # f"story_id: {story.get('story_id', '')}",
                        f"name: {story.get('name', '')}",
                        f"story: {story.get('story', '')}",
                        f"derived_from: {', '.join(combined_derived)}",
                        ""
                    ]
                    objective = feature_objective_header + story_details
                    story_prompt = self._build_prompt(parsed_sql, domain_context, objective, scenario_instructions)

                    response = self._call_ai(story_prompt)
                    scenarios_payload = self._parse_ai_response(response, ["scenarios"])[0]
                    if not isinstance(scenarios_payload, list):
                        scenarios_payload = []
                    # Todo: Iterate over Gherkin szenarios and mock how to gathered behave-step-definisions would look like
                    # Todo: Consider removing after demo, no real use for pipeline just for visualisation in app for client.
                    python_tests = []
                    for gherkin_scenario in scenarios_payload:
                        py_test_mock = ""

                        if type(gherkin_scenario['given']) == str:
                            gherkin_scenario['given'] = [gherkin_scenario['given']]
                        for given in gherkin_scenario['given']:
                            py_test_mock += f"@given({given})  \n"
                            py_test_mock += f"def {given.replace(' ', '_')}(context):  \n"
                            py_test_mock += f"   \"\"\"Pending implementation for scenarios: {gherkin_scenario['scenario_id']}.\"\"\"  \n"
                            py_test_mock += f"   raise NotImplementedError(\'Implement step for scenarios: {gherkin_scenario['scenario_id']}\')  \n"
                            py_test_mock += "  \n"

                        if type(gherkin_scenario['when']) == str:
                            gherkin_scenario['when'] = [gherkin_scenario['when']]
                        for when in gherkin_scenario['when']:
                            py_test_mock += f"@when({when})  \n"
                            py_test_mock += f"def {given.replace(' ', '_')}(context):  \n"
                            py_test_mock += f"   \"\"\"Pending implementation for scenarios: {gherkin_scenario['scenario_id']}.\"\"\"  \n"
                            py_test_mock += f"   raise NotImplementedError(\'Implement step for scenarios: {gherkin_scenario['scenario_id']}\')  \n"
                            py_test_mock += "  \n"

                        if type(gherkin_scenario['then']) == str:
                            gherkin_scenario['then'] = [gherkin_scenario['then']]
                        for then in gherkin_scenario['then']:
                            py_test_mock += f"@then({then})  \n"
                            py_test_mock += f"def {given.replace(' ', '_')}(context):  \n"
                            py_test_mock += f"   \"\"\"Pending implementation for scenarios: {gherkin_scenario['scenario_id']}.\"\"\"  \n"
                            py_test_mock += f"   raise NotImplementedError(\'Implement step for scenarios: {gherkin_scenario['scenario_id']}\')  \n"
                            py_test_mock += "  \n"

                        gherkin_scenario["python_tests"] = py_test_mock
                    story["gherkin_scenarios"] = scenarios_payload
                    progress.update(scenario_task, advance=1)
        return requirements

    def _load_prompt_lines(self, filename: str) -> List[str]:
        path = self.PROMPTS_DIR / filename
        with open(path, "r", encoding="utf-8") as f:
            lines = []
            for line in f:
                stripped = line.rstrip("\n")
                if stripped.strip().startswith("#"):
                    continue
                lines.append(stripped)
            return lines

    def _build_prompt(self, parsed_sql: Any, domain_context: Optional[str], objective: List[str], instructions: List[str]) -> str:
        """
        Build prompt for AI analysis.
        """
        prompt_parts = objective

        if domain_context:
            prompt_parts.append("Domain Context:")
            prompt_parts.append(domain_context)
            prompt_parts.append("")

        # Add business comments if available (IMPORTANT!)
        if parsed_sql.business_comments:
            prompt_parts.append("Business annotations discovered in source comments:")
            for comment in parsed_sql.business_comments:
                prompt_parts.append(f"  - {comment}")
            prompt_parts.append("")
            prompt_parts.append("Use these annotations to anchor feature names, intents, and assumptions.")
            prompt_parts.append("")

        prompt_parts.append("Parsed SQL artefacts summary:")
        prompt_parts.append("")

        if parsed_sql.tables:
            prompt_parts.append("Tables and key columns:")
            for table in parsed_sql.tables:
                prompt_parts.append(f"  - {table.name}")
                for col in table.columns:
                    constraints_str = f" [{', '.join(col.constraints)}]" if col.constraints else ""
                    nullable_str = " NOT NULL" if not col.nullable else ""
                    default_str = f" DEFAULT {col.default_value}" if col.default_value else ""
                    prompt_parts.append(
                        f"      • {col.name}: {col.data_type}{nullable_str}{default_str}{constraints_str}"
                    )
                if table.check_constraints:
                    prompt_parts.append(f"      • Check constraints: {', '.join(table.check_constraints)}")
                if table.primary_key:
                    prompt_parts.append(f"      • Primary key: {', '.join(table.primary_key)}")
                if table.foreign_keys:
                    fk_descriptions = []
                    for fk in table.foreign_keys:
                        referenced = fk.get('references') or fk.get('referenced_table') or "UNKNOWN_TABLE"
                        columns = fk.get('columns') or fk.get('column') or "UNKNOWN_COLUMN"
                        fk_descriptions.append(f"{columns} -> {referenced}")
                    if fk_descriptions:
                        prompt_parts.append(f"      • Foreign keys: {', '.join(map(str, fk_descriptions))}")
                if table.unique_constraints:
                    prompt_parts.append(f"      • Unique constraints defined.")
            prompt_parts.append("")

        if parsed_sql.procedures:
            prompt_parts.append("Procedures representing business operations:")
            for proc in parsed_sql.procedures:
                prompt_parts.append(f"  - {proc.name}")
                if proc.raises_errors:
                    prompt_parts.append(f"      • Raises errors: {proc.raises_errors}")
                if proc.exceptions:
                    prompt_parts.append(f"      • Exception handlers: {', '.join(proc.exceptions)}")
                body_preview = proc.body.strip()
                if body_preview:
                    if len(body_preview) > 600:
                        body_preview = body_preview[:600] + "\n      • ... (truncated)"
                    prompt_parts.append("      • Body excerpt:")
                    for line in body_preview.splitlines():
                        prompt_parts.append(f"        {line}")
            prompt_parts.append("")

        if parsed_sql.triggers:
            prompt_parts.append("Triggers indicating event-driven rules:")
            for trigger in parsed_sql.triggers:
                prompt_parts.append(
                    f"  - {trigger.name}: {trigger.timing} {trigger.event} ON {trigger.table}"
                )
                if trigger.when_condition:
                    prompt_parts.append(f"      • Condition: {trigger.when_condition}")
                body_preview = trigger.body.strip()
                if body_preview:
                    if len(body_preview) > 400:
                        body_preview = body_preview[:400] + "\n      • ... (truncated)"
                    prompt_parts.append("      • Body excerpt:")
                    for line in body_preview.splitlines():
                        prompt_parts.append(f"        {line}")
            prompt_parts.append("")

        if parsed_sql.sequences:
            prompt_parts.append("Sequences (identifier generation):")
            for seq in parsed_sql.sequences:
                prompt_parts.append(
                    f"  - {seq.get('name')} (start {seq.get('start_with')}, increment {seq.get('increment_by')})"
                )
            prompt_parts.append("")

        if parsed_sql.views:
            prompt_parts.append("Views:")
            for view in parsed_sql.views:
                prompt_parts.append(f"  - {view}")
            prompt_parts.append("")

        if parsed_sql.raw_statements:
            prompt_parts.append("Additional statements captured (first 10):")
            for stmt in parsed_sql.raw_statements[:10]:
                cleaned = stmt.strip()
                if len(cleaned) > 300:
                    cleaned = cleaned[:300] + " ..."
                prompt_parts.append(f"  - {cleaned}")
            remaining = len(parsed_sql.raw_statements) - 10
            if remaining > 0:
                prompt_parts.append(f"  - ... ({remaining} further statements not shown)")
            prompt_parts.append("")

        prompt_parts.extend(instructions)

        return "\n".join(prompt_parts)

    def _call_ai(self, prompt: str) -> str:
        """Call AI API and return response text."""
        try:
            if self.ai_provider == "anthropic":
                message = self.client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    temperature=self.temperature,
                    messages=[
                        {"role": "user", "content": prompt}
                    ]
                )
                return message.content[0].text

            elif self.ai_provider == "openai":
                # Build messages (system message optional for compatibility with custom endpoints)
                messages = []

                # Add system message if not using custom endpoint (improves quality)
                if not os.getenv("OPENAI_BASE_URL"):
                    messages.append({"role": "system", "content": "Du bist ein Business Analyst."})

                messages.append({"role": "user", "content": prompt})

                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    max_tokens=self.max_tokens,
                    temperature=self.temperature
                )
                return response.choices[0].message.content

            raise ValueError(f"Unsupported AI provider: {self.ai_provider}")

        except Exception as e:
            print(f"\n[ERROR] AI API call failed: {e} (Provider: {self.ai_provider}, Model: {self.model})")
            raise

    def _parse_ai_response(self, response: str, keys: List[str]) -> List[Any]:
        """Parse AI response JSON."""
        import json
        import re

        # Extract JSON from response (handle markdown code blocks and preamble text)
        response_clean = response.strip()

        # Try to find JSON in markdown code block
        json_match = re.search(r'```(?:json)?\s*\n(.*?)```', response_clean, re.DOTALL)
        if json_match:
            response_clean = json_match.group(1).strip()
        else:
            # No code block found, try to find raw JSON (starts with { or [)
            json_match = re.search(r'(\{.*\}|\[.*\])', response_clean, re.DOTALL)
            if json_match:
                response_clean = json_match.group(1).strip()

        try:
            data = json.loads(response_clean)
        except json.JSONDecodeError as e:
            # Fallback: return empty analysis with error
            print(f"\n[ERROR] Failed to parse AI response as JSON: {e}")
            return []

        result = []
        for key in keys:
            result.append(data.get(f"{key}", ""))
        return result
