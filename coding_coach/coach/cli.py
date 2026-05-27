from __future__ import annotations

import asyncio
import datetime
import os
import uuid
from pathlib import Path

import click
from rich.console import Console
from rich.prompt import Prompt
from rich.table import Table

from coding_coach.analytics.reporter import generate_lifetime_report, generate_session_report
from coding_coach.analytics.tracker import ProgressTracker
from coding_coach.coach.editor import open_editor
from coding_coach.coach.models import Session
from coding_coach.coach.orchestrator import Orchestrator
from coding_coach.coach.watcher import FileChangeEvent, SolutionWatcher
from coding_coach.coach.workspace import create_workspace
from coding_coach.problems.bank import ProblemBank

console = Console()

VERSION: str = "1.0.0"


@click.group()
@click.version_option(VERSION)
def cli() -> None:
    """AI-powered coding interview coach."""


@cli.command()
@click.option("--topic", default=None, help="Problem topic (e.g. arrays, trees)")
@click.option("--difficulty", default=None, help="Difficulty: easy, medium, hard")
@click.option("--editor", default="code", show_default=True, help="Editor command to launch")
@click.option(
    "--language",
    default="python",
    show_default=True,
    type=click.Choice(["python"]),
    help="Programming language (only Python supported)",
)
@click.option("--timer", default=None, type=int, help="Override time limit (minutes)")
def start(
    topic: str | None,
    difficulty: str | None,
    editor: str,
    language: str,
    timer: int | None,
) -> None:
    """Start a new coaching session."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        console.print("[bold red]Error:[/bold red] ANTHROPIC_API_KEY is not set.")
        console.print("\nSet it with:")
        console.print("  [cyan]export ANTHROPIC_API_KEY=sk-ant-...[/cyan]")
        console.print("  [dim]Or add it to a .env file and run: source .env[/dim]")
        raise SystemExit(1)

    bank = ProblemBank()
    available_topics = bank.get_topics()
    tracker = ProgressTracker()

    if topic is None:
        weakness = tracker.get_weakness()
        if weakness:
            console.print(
                f"\n[yellow]Tip:[/yellow] Your weakest topic is [bold]{weakness}[/bold] — consider practicing it."
            )
        console.print("\n[bold]Available topics:[/bold]")
        for t in available_topics:
            console.print(f"  • {t}")
        topic = Prompt.ask("\nChoose a topic", choices=available_topics)

    if difficulty is None:
        difficulty = Prompt.ask(
            "Choose difficulty", choices=["easy", "medium", "hard"], default="easy"
        )

    with console.status("[bold green]Selecting problem...[/bold green]", spinner="dots"):
        try:
            problem = bank.select_problem(topic=topic, difficulty=difficulty)
        except ValueError as exc:
            console.print(f"[red]Error:[/red] {exc}")
            console.print(f"[dim]Available topics: {', '.join(available_topics)}[/dim]")
            raise SystemExit(1)

    if timer is not None:
        problem.time_limit_minutes = timer

    console.print(f"\n[green]Loading:[/green] {problem.title} ({problem.difficulty})")
    console.print(f"[dim]Language: {language}[/dim]")

    workspace_path = create_workspace(problem)
    console.print(f"[dim]Workspace:[/dim] {workspace_path}")

    try:
        open_editor(workspace_path, editor=editor)
        console.print(f"[dim]Opened {editor}[/dim]")
    except RuntimeError as exc:
        console.print(f"[yellow]Warning:[/yellow] {exc} — open the files manually.")

    console.print(
        "\n[bold]Watching for changes...[/bold] "
        "Edit [cyan]solution.py[/cyan] and save. "
        "Add [yellow]# :hint[/yellow] and save to get a hint."
    )

    session = Session(
        id=uuid.uuid4().hex[:12],
        timestamp=datetime.datetime.now(),
        problems_attempted=[],
        total_time=datetime.timedelta(0),
        weakness_areas={},
    )
    orchestrator = Orchestrator(problem, workspace_path, session, bank, tracker)

    asyncio.run(_watch_session(workspace_path / "solution.py", orchestrator))

    generate_session_report(orchestrator.session, tracker)

    patterns = tracker.get_patterns()
    if patterns.per_topic:
        plan = asyncio.run(tracker.generate_study_plan(patterns))
        if plan:
            console.print(f"\n[bold]Study Plan:[/bold]\n{plan}")


@cli.command()
def report() -> None:
    """Show lifetime practice statistics."""
    tracker = ProgressTracker()
    generate_lifetime_report(tracker)


@cli.command()
def topics() -> None:
    """Show available problem topics and problem counts."""
    bank = ProblemBank()
    counts = bank.get_topic_counts()
    table = Table(title="Available Topics", show_header=True, header_style="bold")
    table.add_column("Topic", style="cyan")
    table.add_column("Problems", justify="right")
    for topic_name in sorted(counts.keys()):
        table.add_row(topic_name, str(counts[topic_name]))
    console.print()
    console.print(table)


@cli.command()
def history() -> None:
    """Show recent session history."""
    tracker = ProgressTracker()
    sessions = tracker.get_recent_sessions(limit=10)
    if not sessions:
        console.print("[dim]No history yet. Run [bold]coding-coach start[/bold] to begin.[/dim]")
        return
    table = Table(title="Recent Sessions", show_header=True, header_style="bold")
    table.add_column("ID", style="dim")
    table.add_column("Date")
    table.add_column("Duration")
    table.add_column("Problems", justify="right")
    table.add_column("Solved", justify="right")
    for s in sessions:
        dt = datetime.datetime.fromtimestamp(s.timestamp).strftime("%Y-%m-%d %H:%M")
        mins, secs = divmod(s.duration_seconds, 60)
        table.add_row(
            s.id[:8],
            dt,
            f"{mins}m {secs}s",
            str(s.problems_attempted),
            str(s.problems_solved),
        )
    console.print()
    console.print(table)


async def _watch_session(solution_path: Path, orchestrator: Orchestrator) -> None:
    async def _safe_on_change(event: FileChangeEvent) -> None:
        try:
            await orchestrator.on_file_change(event)
        except Exception as exc:
            console.print(f"[yellow]Warning:[/yellow] Error handling save: {exc}")

    watcher = SolutionWatcher(solution_path, on_change=_safe_on_change)
    try:
        await watcher.start()
        while not orchestrator.stop_requested:
            await asyncio.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        await watcher.stop()
        console.print("\n[bold]Session ended.[/bold]")


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
