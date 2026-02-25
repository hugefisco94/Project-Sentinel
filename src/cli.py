"""CLI interface for Project Sentinel."""

import json
import logging
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from src.config import DEFAULT_DB, SCHEMA_SQL, SIGNALS_JSONL, LLM_MODEL

console = Console()


def setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(name)s] %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(sys.stderr)],
    )


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable debug logging")
def main(verbose: bool) -> None:
    """Project Sentinel — HBM Supply Chain Early Warning System"""
    setup_logging(verbose)


@main.command()
@click.option("--db", default=None, help="SQLite database path")
@click.option("--signals", default=None, help="Signals JSONL file path")
@click.option("--node", default="node_packaging_chokepoint_001", help="Adversary node ID")
@click.option("--ai/--no-ai", default=False, help="Enable AI-powered analysis")
def run(db: str | None, signals: str | None, node: str, ai: bool) -> None:
    """Run the full Sentinel risk assessment pipeline."""
    from src.sentinel import run_pipeline

    console.print(Panel("[bold cyan]Project Sentinel[/] — Risk Assessment Pipeline", border_style="blue"))

    if ai:
        # Pre-analyze signals with LLM
        console.print(f"  AI analysis enabled (model: {LLM_MODEL})")
        try:
            from src.analyzer import analyze_batch

            signals_path = Path(signals or SIGNALS_JSONL)
            raw_signals = []
            with open(signals_path, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        raw_signals.append(json.loads(line))
            enriched = analyze_batch(raw_signals)

            # Write enriched signals to temp file
            enriched_path = signals_path.parent / "signals_enriched.jsonl"
            with open(enriched_path, "w", encoding="utf-8") as f:
                for s in enriched:
                    s.pop("ai_analysis", None)  # Remove analysis before pipeline
                    f.write(json.dumps(s, ensure_ascii=False) + "\n")
            signals = str(enriched_path)
            console.print(f"  Enriched {len(enriched)} signals with AI analysis")
        except Exception as e:
            console.print(f"  [yellow]AI analysis skipped: {e}[/]")

    result = run_pipeline(db_path=db, signals_path=signals, adversary_node=node)

    # Display results
    table = Table(
        title="Risk Assessment Result",
        show_header=True,
        border_style="red"
        if result["chokepoint_status"] == "red"
        else "yellow"
        if result["chokepoint_status"] == "amber"
        else "green",
    )
    table.add_column("Metric", style="bold")
    table.add_column("Value", justify="right")

    status_color = {"red": "bold red", "amber": "bold yellow", "green": "bold green"}
    table.add_row("Assessment ID", result["assessment_id"])
    table.add_row(
        "Chokepoint Status", f"[{status_color[result['chokepoint_status']]}]{result['chokepoint_status'].upper()}[/]"
    )
    table.add_row("Composite Risk", f"{result['composite_risk']:.3f}")
    table.add_row("Kinetic Impact", f"{result['kinetic_impact']:.3f}")
    table.add_row("Economic Impact", f"{result['economic_impact']:.3f}")
    table.add_row("Policy Impact", f"{result['policy_impact']:.3f}")
    table.add_row("Signals Processed", str(result["signals_processed"]))
    table.add_row("Target Node", result["adversary_node"])

    console.print(table)

    if ai:
        try:
            from src.analyzer import summarize_assessment

            summary = summarize_assessment(result, result["signals_processed"])
            console.print(Panel(summary, title="AI Briefing", border_style="cyan"))
        except Exception:
            pass


@main.command()
@click.option("--output", "-o", default=None, help="Output JSONL file path")
@click.option("--url", "-u", multiple=True, help="Additional URLs to scrape")
@click.option("--no-append", is_flag=True, help="Overwrite instead of append")
def collect(output: str | None, url: tuple[str], no_append: bool) -> None:
    """Collect OSINT signals from RSS feeds and web pages."""
    from src.collector import run_collection

    console.print(Panel("[bold cyan]OSINT Signal Collection[/]", border_style="blue"))

    count = run_collection(
        output_path=output,
        extra_urls=list(url) if url else None,
        append=not no_append,
    )
    console.print(f"  Collected [bold green]{count}[/] new signals")


@main.command()
@click.option("--db", default=None, help="SQLite database path")
def status(db: str | None) -> None:
    """Show current system status and latest assessment."""
    import sqlite3

    db_path = Path(db or DEFAULT_DB)
    if not db_path.exists():
        console.print("[yellow]No database found. Run 'sentinel run' first.[/]")
        return

    conn = sqlite3.connect(str(db_path))
    try:
        signals = conn.execute("SELECT COUNT(*) FROM osint_signal").fetchone()[0]
        nodes = conn.execute("SELECT COUNT(*) FROM supply_chain_node").fetchone()[0]
        assessments = conn.execute("SELECT COUNT(*) FROM risk_assessment").fetchone()[0]

        table = Table(title="Sentinel Database Status")
        table.add_column("Table", style="bold")
        table.add_column("Count", justify="right")
        table.add_row("OSINT Signals", str(signals))
        table.add_row("Supply Chain Nodes", str(nodes))
        table.add_row("Risk Assessments", str(assessments))
        console.print(table)

        # Latest assessment
        row = conn.execute(
            "SELECT assessed_at_utc, adversary_node, chokepoint_status, composite_risk "
            "FROM risk_assessment ORDER BY assessed_at_utc DESC LIMIT 1"
        ).fetchone()
        if row:
            console.print(f"\n  Latest: [{row[2]}] {row[1]} — risk={row[3]:.3f} at {row[0]}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
