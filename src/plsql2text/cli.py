"""
Command-Line Interface for PLSQL2Text

Usage:
    plsql2text analyze input.sql --output output/
    plsql2text analyze examples/ --domain "Polizei-Verwaltung"
"""

import click
import os
import json
from datetime import datetime
from pathlib import Path
from rich.console import Console
from rich.progress import Progress
from dotenv import load_dotenv
from .parsers.sql_parser import SQLParser
from .analyzers.domain_analyzer import DomainAnalyzer
from .generators.test_generator import TestGenerator

# Load environment variables from .env file
load_dotenv()

console = Console()


@click.group()
@click.version_option(version="0.1.0")
def main():
    """PLSQL2Text - Generate User Stories from PL/SQL code."""
    pass


@main.command()
@click.argument("input_path", type=click.Path(exists=True))
@click.option("--output", "-o", default="output", help="Output directory")
@click.option("--domain", "-d", help="Domain context hint (e.g., 'Polizei-Verwaltung')")
@click.option("--ai-provider", default=os.getenv("DEFAULT_AI_PROVIDER", "anthropic"), type=click.Choice(["anthropic", "openai"]))
@click.option("--generate-tests/--no-tests", default=True, help="Generate pytest tests")
def analyze(input_path: str, output: str, domain: str, ai_provider: str, generate_tests: bool):
    """Analyze PL/SQL files and generate User Stories, Gherkin, and Tests."""

    console.print(f"[bold green]PLSQL2Text v0.1.0[/bold green]\n")

    # Ensure output directory exists
    output_dir = Path(output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Collect SQL files
    input_path_obj = Path(input_path)
    if input_path_obj.is_file():
        sql_files = [input_path_obj]
    else:
        sql_files = list(input_path_obj.glob("**/*.sql"))

    if not sql_files:
        console.print("[red]No SQL files found![/red]")
        return

    console.print(f"Found {len(sql_files)} SQL file(s)\n")

    # Initialize components
    parser = SQLParser()
    analyzer = DomainAnalyzer(ai_provider=ai_provider)
    test_gen = TestGenerator()

    with Progress() as progress:
        task = progress.add_task("[cyan]Processing files...", total=len(sql_files))

        all_parsed = []
        for i, sql_file in enumerate(sql_files):
            if i == 0:
                console.print()  # Newline before first file
            console.print(f"  Parsing: [cyan]{sql_file.name}[/cyan]")
            parsed = parser.parse_file(str(sql_file))
            all_parsed.append((sql_file.stem, parsed))
            progress.update(task, advance=1)

    # Combine all parsed SQL for domain analysis
    # Todo (enhancement): Add information regarding the architecture to reduce context loss: E. g. file references per tables, procedure, etc. information
    console.print(f"\n[yellow]Analyzing domain with AI ({ai_provider})...[/yellow]")
    combined_parsed = all_parsed[0][1] if all_parsed else None

    if combined_parsed:
        # Merge all parsed objects
        for _, parsed in all_parsed[1:]:
            combined_parsed.tables.extend(parsed.tables)
            combined_parsed.procedures.extend(parsed.procedures)
            combined_parsed.triggers.extend(parsed.triggers)
            combined_parsed.sequences.extend(parsed.sequences)
        # Generated requirements
        requirements = analyzer.analyze(combined_parsed, domain_context=domain)
        # Save output of requirents
        model_name = os.getenv("DEFAULT_MODEL", "unknown-model").replace("/", "-")
        provider_name = ai_provider.replace("/", "-")
        temperature = os.getenv("TEMPERATURE", "na")
        max_tokens = os.getenv("MAX_TOKENS", "na")
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        requirements_filename = (
            f"requirements_{provider_name}_{model_name}_temp-{temperature}_max-{max_tokens}_{timestamp}.json"
        )
        requirements_path = output_dir / requirements_filename
        with open(requirements_path, "w", encoding="utf-8") as f:
            json.dump(requirements, f, ensure_ascii=False, indent=2)
        console.print(f"[green][OK][/green] Requirements saved to {requirements_path}")
        # Todo: Generate test cases
        if generate_tests and requirements:
            console.print("\n[yellow]Generating Behave tests...[/yellow]")
            behave_dir = output_dir / "bdd"
            generated_assets = test_gen.generate(requirements, behave_dir)
            total_features = len(generated_assets.get("features", []))
            total_steps = len(generated_assets.get("steps", []))
            console.print(
                "[green][OK][/green] Generated "
                f"{total_features} feature file(s) and {total_steps} step file(s) in {behave_dir}"
            )
        elif generate_tests:
            console.print("[yellow]Skipping test generation: no requirements produced.[/yellow]")
        
    else:
        console.print("[red]No SQL content to analyze[/red]")


if __name__ == "__main__":
    main()
