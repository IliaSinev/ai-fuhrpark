"""
PLSQL2Text Demo Script

Demonstrates the complete workflow from SQL parsing to artifact generation.

Usage:
    python demo.py
"""

from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax

from src.plsql2text.parsers.sql_parser import SQLParser
from src.plsql2text.analyzers.domain_analyzer import DomainAnalyzer
from src.plsql2text.generators.story_generator import StoryGenerator
from src.plsql2text.generators.gherkin_generator import GherkinGenerator
from src.plsql2text.generators.test_generator import TestGenerator

console = Console()


def main():
    """Run demo."""
    console.print(Panel.fit(
        "[bold cyan]PLSQL2Text Demo[/bold cyan]\n"
        "SQL → User Stories + Gherkin + Tests",
        border_style="cyan"
    ))

    # Step 1: Parse SQL
    console.print("\n[yellow]Step 1:[/yellow] Parsing SQL files...\n")

    sql_dir = Path("examples/PL_SQL")
    if not sql_dir.exists():
        console.print("[red]Error:[/red] examples/PL_SQL/ not found!")
        return

    parser = SQLParser()
    all_files = list(sql_dir.glob("*.sql"))

    for sql_file in all_files:
        console.print(f"  📄 {sql_file.name}")

    # Parse all files
    all_parsed = []
    for sql_file in all_files:
        parsed = parser.parse_file(str(sql_file))
        all_parsed.append(parsed)

    # Combine
    combined = all_parsed[0]
    for parsed in all_parsed[1:]:
        combined.tables.extend(parsed.tables)
        combined.procedures.extend(parsed.procedures)
        combined.triggers.extend(parsed.triggers)
        combined.sequences.extend(parsed.sequences)

    console.print(f"\n[green]✓[/green] Parsed: {len(combined.tables)} tables, "
                  f"{len(combined.procedures)} procedures, {len(combined.triggers)} triggers\n")

    # Step 2: Domain Analysis (with AI - will fail without API key, but shows structure)
    console.print("[yellow]Step 2:[/yellow] Domain Analysis (simulated)\n")

    # Simulated domain analysis (real version would use AI)
    from src.plsql2text.analyzers.domain_analyzer import DomainAnalysis

    domain_analysis = DomainAnalysis(
        business_context="Auftragsverwaltung für Sicherheitsbehörden mit Budget-Kontrolle",
        user_roles=["Sachbearbeiter", "Administrator"],
        business_rules=[
            "Kreditlimit muss >= 0 sein",
            "Nur offene Aufträge zählen zum Kreditlimit",
            "Negative Beträge sind nicht erlaubt",
        ],
        workflows=[
            {"name": "Kunde anlegen", "description": "Neue Organisationseinheit erfassen"},
            {"name": "Auftrag erfassen", "description": "Auftrag mit Kreditlimit-Prüfung anlegen"},
        ],
        constraints=["Kreditlimit >= 0", "Betrag >= 0", "Status IN (OFFEN, ERLEDIGT, STORNIERT)"],
        events=["Auftrag erledigt → Trigger loggt Status"],
        entities=[
            {"name": "Kunde", "description": "Organisationseinheit mit Budget"},
            {"name": "Auftrag", "description": "Beschaffung/Dienstleistung"},
        ]
    )

    console.print(f"  🎯 Business Context: {domain_analysis.business_context}")
    console.print(f"  👥 User Roles: {', '.join(domain_analysis.user_roles)}")
    console.print(f"  📋 Business Rules: {len(domain_analysis.business_rules)} rules\n")

    # Step 3: Generate User Stories
    console.print("[yellow]Step 3:[/yellow] Generating User Stories...\n")

    story_gen = StoryGenerator()
    stories = story_gen.generate(domain_analysis, combined)

    for i, story in enumerate(stories[:2], 1):  # Show first 2
        console.print(f"  📖 Story {i}: {story.title}")
        console.print(f"     Als {story.as_a} möchte ich {story.i_want}")

    console.print(f"\n[green]✓[/green] Generated {len(stories)} User Stories\n")

    # Step 4: Generate Gherkin
    console.print("[yellow]Step 4:[/yellow] Generating Gherkin Scenarios...\n")

    gherkin_gen = GherkinGenerator()

    if combined.procedures:
        proc = combined.procedures[0]
        scenarios = gherkin_gen.generate_for_procedure(proc, domain_analysis)

        console.print(f"  🥒 Procedure: {proc.name}")
        console.print(f"     Scenarios: {len(scenarios)}")

        if scenarios:
            scenario = scenarios[0]
            console.print(f"\n     Example Scenario: {scenario.title}")
            console.print(f"     Given: {scenario.given[0] if scenario.given else 'N/A'}")
            console.print(f"     When: {scenario.when}")
            console.print(f"     Then: {scenario.then[0] if scenario.then else 'N/A'}")

    console.print()

    # Step 5: Generate Tests
    console.print("[yellow]Step 5:[/yellow] Generating pytest Tests...\n")

    test_gen = TestGenerator()

    if combined.procedures and scenarios:
        proc = combined.procedures[0]
        test_code = test_gen.generate_for_procedure(proc, scenarios[:1])

        console.print("  🧪 Sample Test Code:")
        syntax = Syntax(test_code[:400] + "\n    ...", "python", theme="monokai", line_numbers=True)
        console.print(syntax)

    console.print()

    # Summary
    console.print(Panel.fit(
        "[bold green]✓ Demo Complete![/bold green]\n\n"
        "Generated:\n"
        f"  • {len(stories)} User Stories\n"
        f"  • {len(scenarios) if combined.procedures else 0} Gherkin Scenarios\n"
        f"  • {len(combined.procedures)} Test Files\n\n"
        "[cyan]Next Steps:[/cyan]\n"
        "  1. Set up API key in .env\n"
        "  2. Run: plsql2text analyze examples/PL_SQL/\n"
        "  3. Or start Web UI: streamlit run src/plsql2text/app.py",
        border_style="green"
    ))


if __name__ == "__main__":
    main()
