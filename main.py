"""
CodeMigrate AI — CLI Entry Point

Command-line interface for running the migration pipeline.

Usage:
    python main.py demo          Run demo migration on sample legacy code
    python main.py migrate DIR   Run full migration on a directory
    python main.py analyze DIR   Run Architect analysis only
    python main.py dashboard     Launch the web dashboard
"""

import os
import sys
import asyncio
import json
import time
from pathlib import Path

# Ensure project root is on the path
sys.path.insert(0, str(Path(__file__).resolve().parent))

# Ensure UTF-8 output on Windows consoles
if sys.platform == "win32":
    try:
        if sys.stdout and hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if sys.stderr and hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import print as rprint

from config import config, BASE_DIR

console = Console(force_terminal=True)


def print_banner():
    """Print the CodeMigrate AI banner."""
    banner = """
[bold blue]+----------------------------------------------------------+[/]
[bold blue]|[/]  [bold white]CodeMigrate AI[/] -- Autonomous Legacy Code Migration      [bold blue]|[/]
[bold blue]|[/]  [dim]Governed - Verifiable - Self-Improving Pipeline[/]         [bold blue]|[/]
[bold blue]+----------------------------------------------------------+[/]
"""
    console.print(banner)


def print_features_summary():
    """Print a summary of active features."""
    table = Table(title="Active Features", show_header=True, header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("Feature", width=45)
    table.add_column("Status", justify="center", width=10)

    features = [
        ("1", "Dependency-Graph-Aware Migration Planning", "[bold green]ACTIVE[/]"),
        ("2", "Semantic Equivalence Verification", "[bold green]ACTIVE[/]"),
        ("3", "LLM-Based Test Synthesis", "[bold green]ACTIVE[/]"),
        ("4", "RAG-Grounded Code Generation", "[bold green]ACTIVE[/]"),
        ("5", "Hybrid Rule-Based + AI Refactoring", "[bold green]ACTIVE[/]"),
        ("6", "Multi-Candidate Generation with Arbitration", "[bold green]ACTIVE[/]"),
        ("7", "Integrated Security Scanning (SAST)", "[bold green]ACTIVE[/]"),
        ("8", "Performance Regression Benchmarking", "[bold green]ACTIVE[/]"),
        ("9", "Risk-Scored Human-in-the-Loop Gate", "[bold green]ACTIVE[/]"),
        ("10", "Migration Knowledge Memory", "[bold green]ACTIVE[/]"),
        ("11", "Automatic Rollback & Git Branch Isolation", "[bold green]ACTIVE[/]"),
        ("12", "Explainable Migration Report Generator", "[bold green]ACTIVE[/]"),
        ("13", "Cost/Token-Budget-Aware Orchestration", "[bold green]ACTIVE[/]"),
        ("14", "Database/Schema-Aware Migration Support", "[bold green]ACTIVE[/]"),
        ("15", "Plugin Architecture for New Languages", "[bold green]ACTIVE[/]"),
        ("16", "Real-Time Agent Pipeline Dashboard", "[bold green]ACTIVE[/]"),
        ("17", "Migration Analytics Dashboard", "[bold green]ACTIVE[/]"),
        ("18", "Before/After Code Diff Viewer", "[bold green]ACTIVE[/]"),
        ("19", "Automated Documentation Generation", "[bold green]ACTIVE[/]"),
        ("20", "Multi-LLM Model Routing", "[bold green]ACTIVE[/]"),
        ("21", "CI/CD Pipeline Integration", "[bold green]ACTIVE[/]"),
        ("22", "Legacy Documentation/Comment Mining", "[bold green]ACTIVE[/]"),
        ("23", "Dependency & License Compatibility Checker", "[bold green]ACTIVE[/]"),
        ("24", "ROI / Cost-Savings Calculator", "[bold green]ACTIVE[/]"),
        ("25", "Post-Deployment Monitoring Agent", "[bold green]ACTIVE[/]"),
    ]

    for num, name, status in features:
        table.add_row(num, name, status)

    console.print(table)


@click.group()
def cli():
    """CodeMigrate AI — Autonomous Legacy Code Migration & Refactoring Agent"""
    pass


@cli.command()
@click.argument("source_dir", type=click.Path(exists=True))
@click.option("--adapter", "-a", default="python2to3",
              help="Migration adapter (python2to3, jquery_to_react)")
@click.option("--output", "-o", default=None,
              help="Output directory for migrated files")
@click.option("--budget", "-b", type=float, default=None,
              help="Budget limit in USD")
@click.option("--risk-threshold", type=float, default=None,
              help="Risk threshold for auto-commit (0-1)")
@click.option("--no-dashboard", is_flag=True, default=False,
              help="Don't launch the web dashboard")
def migrate(source_dir, adapter, output, budget, risk_threshold, no_dashboard):
    """Run full migration pipeline on a source directory."""
    print_banner()

    if budget is not None:
        config.cost.budget_limit_usd = budget
    if risk_threshold is not None:
        config.governance.risk_threshold_auto = risk_threshold

    console.print(f"\n[bold]Source:[/] {source_dir}")
    console.print(f"[bold]Adapter:[/] {adapter}")
    console.print(f"[bold]Budget:[/] ${config.cost.budget_limit_usd}")
    console.print(f"[bold]LLM Provider:[/] {config.llm.provider}")
    console.print(f"[bold]API Key:[/] {'configured ✓' if config.llm.api_key else 'not set (using mock) ⚠'}")
    console.print()

    # Run the pipeline
    asyncio.run(_run_migration(source_dir, adapter, output))

    # Launch dashboard if requested
    if not no_dashboard:
        console.print("\n[bold cyan]Dashboard:[/] http://127.0.0.1:8000")
        console.print("[dim]Press Ctrl+C to stop[/]\n")
        _launch_dashboard()


@cli.command()
@click.argument("source_dir", type=click.Path(exists=True))
@click.option("--adapter", "-a", default="python2to3")
def analyze(source_dir, adapter):
    """Run Architect analysis only (no migration)."""
    print_banner()
    asyncio.run(_run_analysis(source_dir, adapter))


@cli.command()
def dashboard():
    """Launch the web dashboard."""
    print_banner()
    console.print("[bold cyan]Starting dashboard...[/]")
    console.print(f"[bold]URL:[/] http://{config.dashboard.host}:{config.dashboard.port}")
    console.print("[dim]Press Ctrl+C to stop[/]\n")
    _launch_dashboard()


@cli.command()
@click.option("--adapter", "-a", default="python2to3")
def demo(adapter):
    """Run a demo migration on the sample legacy code."""
    print_banner()
    print_features_summary()

    sample_dir = str(BASE_DIR / "tests" / "sample_legacy_code")
    if not os.path.isdir(sample_dir):
        console.print(f"[red]Sample code directory not found: {sample_dir}[/]")
        return

    console.print(f"\n[bold green]Running demo migration on:[/] {sample_dir}")
    console.print(f"[bold]Adapter:[/] {adapter}")
    console.print(f"[bold]LLM:[/] {'mock mode (no API key)' if not config.llm.api_key else config.llm.provider}")
    console.print()

    asyncio.run(_run_migration(sample_dir, adapter))

    console.print("\n[bold green]✓ Demo complete![/]")
    console.print(f"[bold]Reports:[/] {BASE_DIR / 'data' / 'reports'}")
    console.print(f"[bold]Metrics:[/] {BASE_DIR / 'data' / 'metrics'}")
    console.print(f"[bold]Migrated files:[/] {BASE_DIR / 'migrated'}")
    console.print(f"\n[bold cyan]Launch dashboard:[/] python main.py dashboard")


@cli.command()
def features():
    """Show all 25 features and their status."""
    print_banner()
    print_features_summary()


# ── Async Helpers ────────────────────────────────────────────────────────

async def _run_migration(source_dir: str, adapter_name: str, output_dir: str = None):
    """Run the full migration pipeline."""
    from agents.orchestrator import OrchestratorAgent

    orchestrator = OrchestratorAgent()

    with console.status("[bold blue]Running migration pipeline...") as status:
        result = await orchestrator.run_migration(
            source_dir=source_dir,
            adapter_name=adapter_name,
            output_dir=output_dir,
        )

    # Print results
    _print_results(result)
    return result


async def _run_analysis(source_dir: str, adapter_name: str):
    """Run Architect analysis only."""
    from agents.architect import ArchitectAgent
    from adapters.base_adapter import get_adapter
    import adapters.python2to3.rules
    import adapters.jquery_to_react.rules

    adapter = get_adapter(adapter_name)
    if not adapter:
        console.print(f"[red]Adapter '{adapter_name}' not found[/]")
        return

    architect = ArchitectAgent()

    with console.status("[bold blue]Analyzing codebase...") as status:
        result = await architect.analyze(source_dir, adapter)

    # Print analysis results
    console.print(Panel.fit(
        architect.get_plan_summary(),
        title="[bold]Migration Plan[/]",
        border_style="blue",
    ))

    stats = result.get("statistics", {})
    console.print(f"\n[bold]Total modules:[/] {stats.get('total_modules', 0)}")
    console.print(f"[bold]Total edges:[/] {stats.get('total_edges', 0)}")
    console.print(f"[bold]Circular dependencies:[/] {stats.get('num_cycles', 0)}")
    console.print(f"[bold]ORM modules:[/] {stats.get('num_orm_modules', 0)}")
    console.print(f"[bold]SQL modules:[/] {stats.get('num_sql_modules', 0)}")


def _print_results(result: dict):
    """Print migration results in a formatted table."""
    if result.get("error"):
        console.print(f"\n[red]Error: {result['error']}[/]")
        return

    metrics = result.get("metrics", {})
    roi = result.get("roi", {})

    # Results table
    table = Table(title="\n Migration Results", show_header=True, header_style="bold green")
    table.add_column("Metric", width=30)
    table.add_column("Value", justify="right", width=20)

    table.add_row("Files Processed", str(metrics.get("files_processed", 0)))
    table.add_row("Files Succeeded", f"[green]{metrics.get('files_succeeded', 0)}[/]")
    table.add_row("Files Failed", f"[red]{metrics.get('files_failed', 0)}[/]")
    table.add_row("Rule-Based Transforms", str(metrics.get("rule_transforms", 0)))
    table.add_row("AI Transforms", str(metrics.get("ai_transforms", 0)))
    table.add_row("Self-Correction Loops", str(metrics.get("self_correction_loops", 0)))
    table.add_row("Elapsed Time", f"{result.get('elapsed_seconds', 0):.1f}s")
    table.add_row("LLM Cost", f"${metrics.get('budget_used_usd', 0):.4f}")

    # ROI
    savings = roi.get("savings", {})
    if savings:
        table.add_row("", "")
        table.add_row("[bold]Estimated Manual Hours[/]", f"{roi.get('estimated_manual', {}).get('hours', 0):.1f}h")
        table.add_row("[bold]Hours Saved[/]", f"[green]{savings.get('hours_saved', 0):.1f}h[/]")
        table.add_row("[bold]Cost Saved[/]", f"[green]${savings.get('cost_saved_usd', 0):.0f}[/]")
        table.add_row("[bold]Speedup[/]", f"[cyan]{savings.get('speedup_factor', 0):.0f}x[/]")

    console.print(table)


def _launch_dashboard():
    """Launch the FastAPI dashboard server."""
    try:
        from dashboard.app import run_dashboard
        run_dashboard()
    except ImportError as e:
        console.print(f"[red]Dashboard dependencies missing: {e}[/]")
        console.print("[dim]Install with: pip install fastapi uvicorn websockets[/]")
    except KeyboardInterrupt:
        console.print("\n[dim]Dashboard stopped.[/]")


# ── Main ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cli()
