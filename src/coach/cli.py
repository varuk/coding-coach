from __future__ import annotations

import asyncio
import datetime
import uuid
from pathlib import Path

import click
from rich.console import Console
from rich.prompt import Prompt

from src.analytics.reporter import generate_lifetime_report, generate_session_report
from src.analytics.tracker import ProgressTracker
from src.coach.editor import open_editor
from src.coach.models import Session
from src.coach.orchestrator import Orchestrator
from src.coach.watcher import SolutionWatcher
from src.coach.workspace import create_workspace
from src.problems.bank import ProblemBank

console = Console()

VERSION: str = "0.1"


@click.group()
@click.version_option(VERSION)
def cli() -> None:
    """AI-powered coding interview coach."""


@cli.command()
@click.option("--topic", default=None, help="Problem topic (e.g. arrays, trees)")
@click.option("--difficulty", default=None, help="Difficulty: easy, medium, hard")
@click.option("--editor", default="code", show_default=True, help="Editor command to launch")
def start(topic: str | None, difficulty: str | None, editor: str) -> None:
    """Start a new coaching session."""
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

    try:
        problem = bank.select_problem(topic=topic, difficulty=difficulty)
    except ValueError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise SystemExit(1)

    console.print(f"\n[green]Loading:[/green] {problem.title} ({problem.difficulty})")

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

    plan = asyncio.run(tracker.generate_study_plan(tracker.get_patterns()))
    if plan:
        console.print(f"\n[bold]Study Plan:[/bold]\n{plan}")


@cli.command()
def report() -> None:
    """Show lifetime practice statistics."""
    tracker = ProgressTracker()
    generate_lifetime_report(tracker)


async def _watch_session(solution_path: Path, orchestrator: Orchestrator) -> None:
    watcher = SolutionWatcher(solution_path, on_change=orchestrator.on_file_change)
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
