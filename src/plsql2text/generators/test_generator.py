"""
Behave Test Generator

Transforms extracted requirements (features, stories, scenarios) into
Gherkin feature files and placeholder step definitions for Behave (the Python module for BDD-testing).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple
import hashlib


class TestGenerator:
    """Generate Behave-compatible assets from the analyzer requirements."""

    def __init__(self, feature_dir_name: str = "features", steps_dir_name: str = "steps") -> None:
        self._feature_dir_name = feature_dir_name
        self._steps_dir_name = steps_dir_name

    def generate(self, requirements: Any, target_root: Path) -> Dict[str, List[Path]]:
        """
        Create `.feature` files and Python step stubs for Behave.

        Args:
            requirements: Parsed requirements returned by DomainAnalyzer.analyze.
                          Expected to be a list of feature dictionaries.
            target_root: Directory under which Behave artefacts will be written.

        Returns:
            Mapping with lists of generated feature and step file paths.
        """
        target_root = Path(target_root)
        features_dir = target_root / self._feature_dir_name
        steps_dir = target_root / self._steps_dir_name
        features_dir.mkdir(parents=True, exist_ok=True)
        steps_dir.mkdir(parents=True, exist_ok=True)

        generated: Dict[str, List[Path]] = {"features": [], "steps": []}

        feature_items = requirements if isinstance(requirements, list) else []

        # 1) Write all feature files
        for feature in feature_items:
            if not isinstance(feature, dict):
                continue
            feature_slug = self._slugify(
                feature.get("feature_id") or feature.get("name") or "feature"
            )
            feature_path = features_dir / f"{feature_slug}.feature"
            feature_content = self._build_feature_file(feature, feature_slug)
            feature_path.write_text(feature_content, encoding="utf-8")
            generated["features"].append(feature_path)

        # 2) Collect ALL steps globally and write a single common steps file
        global_steps = self._collect_global_step_entries(feature_items)
        common_steps_path = steps_dir / "common_steps.py"
        common_steps_content = self._render_common_steps_module(global_steps)
        common_steps_path.write_text(common_steps_content, encoding="utf-8")
        generated["steps"].append(common_steps_path)

        return generated

    # --------------------------------------------------------------------- #
    # Feature file generation helpers
    # --------------------------------------------------------------------- #

    def _build_feature_file(self, feature: Dict[str, Any], feature_slug: str) -> str:
        lines: List[str] = []

        feature_tags = self._collect_feature_tags(feature_slug, feature.get("derived_from"))
        if feature_tags:
            lines.append(" ".join(feature_tags))

        feature_name = feature.get("name") or feature_slug.replace("-", " ").title()
        lines.append(f"Feature: {feature_name}")

        goal = feature.get("goal")
        if isinstance(goal, str) and goal.strip():
            lines.append(f"  {goal.strip()}")

        lines.append("")

        for story in feature.get("stories", []) or []:
            story_id = (
                self._slugify(story.get("story_id") or story.get("name") or "story")
                if isinstance(story, dict)
                else "story"
            )
            scenarios = (
                story.get("gherkin_scenarios", [])
                if isinstance(story, dict)
                else []
            )
            for scenario in scenarios or []:
                if not isinstance(scenario, dict):
                    continue
                scenario_lines = self._build_scenario_block(
                    scenario,
                    story_id=story_id,
                    story_derived=story.get("derived_from") if isinstance(story, dict) else None,
                )
                lines.extend(scenario_lines)
                lines.append("")

        if lines and lines[-1] == "":
            lines.pop()

        lines.append("")
        return "\n".join(lines)

    def _build_scenario_block(
        self,
        scenario: Dict[str, Any],
        story_id: str,
        story_derived: Optional[Iterable[Any]],
    ) -> List[str]:
        scenario_tags = self._collect_scenario_tags(
            scenario,
            story_id=story_id,
            story_derived=story_derived,
        )
        lines: List[str] = []

        if scenario_tags:
            lines.append("  " + " ".join(scenario_tags))

        title = scenario.get("title") or scenario.get("scenario_id") or "Scenario"
        lines.append(f"  Scenario: {title}")

        given_steps = self._ensure_list(scenario.get("given"))
        when_steps = self._ensure_list(scenario.get("when"))
        then_steps = self._ensure_list(scenario.get("then"))

        if given_steps:
            first, *rest = given_steps
            lines.append(f"    Given {first}")
            for step in rest:
                lines.append(f"    And {step}")

        if when_steps:
            first, *rest = when_steps
            lines.append(f"    When {first}")
            for step in rest:
                lines.append(f"    And {step}")

        if then_steps:
            first, *rest = then_steps
            lines.append(f"    Then {first}")
            for step in rest:
                lines.append(f"    And {step}")

        return lines

    # --------------------------------------------------------------------- #
    # Step file generation helpers (global aggregation)
    # --------------------------------------------------------------------- #

    def _collect_global_step_entries(
        self, features: List[Dict[str, Any]]
    ) -> Dict[str, Dict[str, Set[str]]]:
        """Collect unique step texts across ALL features, grouped by step type.

        Returns mapping: { 'given'|'when'|'then': { step_text: {scenario_ids...} } }
        """
        step_entries: Dict[str, Dict[str, Set[str]]] = {
            "given": {},
            "when": {},
            "then": {},
        }

        for feature in features:
            if not isinstance(feature, dict):
                continue
            stories = feature.get("stories", []) or []
            for story in stories:
                if not isinstance(story, dict):
                    continue
                scenarios = story.get("gherkin_scenarios", []) or []
                for scenario in scenarios:
                    if not isinstance(scenario, dict):
                        continue
                    scenario_id = (
                        scenario.get("scenario_id")
                        or scenario.get("title")
                        or "scenario"
                    )
                    for step_type, values in (
                        ("given", self._ensure_list(scenario.get("given"))),
                        ("when", self._ensure_list(scenario.get("when"))),
                        ("then", self._ensure_list(scenario.get("then"))),
                    ):
                        for value in values:
                            bucket = step_entries[step_type].setdefault(value, set())
                            bucket.add(str(scenario_id))

        return step_entries

    def _render_common_steps_module(
        self, step_entries: Dict[str, Dict[str, Set[str]]]
    ) -> str:
        """Render a single common steps module with unique step definitions."""
        lines: List[str] = [
            '"""',
            "Auto-generated Behave common steps.",
            "Regenerate via `plsql2text analyze` to refresh stubs.",
            '"""',
            "",
            "from behave import given, when, then",
            "",
        ]

        used_function_names: Set[str] = set()

        for step_type in ("given", "when", "then"):
            entries = step_entries.get(step_type, {})
            for step_text, scenario_ids in sorted(entries.items(), key=lambda kv: kv[0]):
                base_fn = self._step_function_name(step_type, step_text)
                fn_name = base_fn
                if fn_name in used_function_names:
                    # Disambiguate rare slug collisions with a stable short hash suffix
                    digest = hashlib.sha1(step_text.encode("utf-8")).hexdigest()[:8]
                    fn_name = f"{base_fn}_{digest}"
                used_function_names.add(fn_name)

                decorator = step_type
                lines.append(f"@{decorator}('{self._escape_quotes(step_text)}')")
                lines.append(f"def {fn_name}(context):")
                joined_ids = ", ".join(sorted(scenario_ids))
                lines.append(f"    \"\"\"Pending implementation for scenarios: {joined_ids}.\"\"\"")
                lines.append(
                    f"    raise NotImplementedError('Implement step for scenarios: {joined_ids}')"
                )
                lines.append("")

        if not lines[-1]:
            return "\n".join(lines)

        lines.append("")
        return "\n".join(lines)

    # --------------------------------------------------------------------- #
    # Utility helpers
    # --------------------------------------------------------------------- #

    @staticmethod
    def _ensure_list(value: Any) -> List[str]:
        if value is None:
            return []
        if isinstance(value, str):
            stripped = value.strip()
            return [stripped] if stripped else []
        if isinstance(value, Iterable):
            return [str(item).strip() for item in value if str(item).strip()]
        return [str(value).strip()]

    @staticmethod
    def _slugify(value: str, *, max_length: int = 80) -> str:
        value = value.lower()
        value = re.sub(r"[^a-z0-9]+", "-", value)
        value = value.strip("-") or "item"
        return value[:max_length]

    def _collect_feature_tags(
        self,
        feature_slug: str,
        derived_from: Optional[Iterable[Any]],
    ) -> List[str]:
        tags = [self._make_tag(f"feature_{feature_slug}")]
        for source in derived_from or []:
            if not source:
                continue
            tags.append(self._make_tag(f"derived_{self._slugify(str(source))}"))
        return tags

    def _collect_scenario_tags(
        self,
        scenario: Dict[str, Any],
        *,
        story_id: str,
        story_derived: Optional[Iterable[Any]],
    ) -> List[str]:
        tags = [self._make_tag(f"story_{story_id}")]

        scenario_id = scenario.get("scenario_id")
        if scenario_id:
            tags.append(self._make_tag(f"scenario_{self._slugify(str(scenario_id))}"))

        for source in story_derived or []:
            tags.append(self._make_tag(f"derived_{self._slugify(str(source))}"))

        for source in scenario.get("derived_from", []) or []:
            tags.append(self._make_tag(f"derived_{self._slugify(str(source))}"))

        return sorted(set(tags))

    @staticmethod
    def _make_tag(value: str) -> str:
        sanitized = re.sub(r"[^a-z0-9_]+", "_", value.lower())
        sanitized = sanitized.strip("_") or "tag"
        return f"@{sanitized}"

    def _step_function_name(self, step_type: str, text: str) -> str:
        # Transliterate German Umlaute for readable, stable identifiers
        base = self._transliterate_de(text.lower())
        slug = re.sub(r"[^a-z0-9_]+", "_", base).strip("_")
        slug = slug[:80] or "step"
        return f"{step_type}_{slug}"

    @staticmethod
    def _escape_quotes(value: str) -> str:
        return value.replace("'", "\\'")

    @staticmethod
    def _transliterate_de(value: str) -> str:
        """Transliterate common German characters to ASCII-friendly forms.

        ä→ae, ö→oe, ü→ue, ß→ss (lowercase expected; caller may lower-case first)
        """
        return (
            value.replace("ä", "ae")
            .replace("ö", "oe")
            .replace("ü", "ue")
            .replace("ß", "ss")
        )
