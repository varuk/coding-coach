from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from coding_coach.analytics.tracker import ProgressTracker
from coding_coach.coach.models import Session

console = Console()


def _mastery_bar(rate: float, width: int = 10) -> str:
    filled = round(rate * width)
    color = "green" if rate >= 0.8 else "yellow" if rate >= 0.5 else "red"
    return f"[{color}]{'█' * filled}{'░' * (width - filled)}[/{color}]"


def generate_session_report(session: Session, tracker: ProgressTracker) -> None:
    has_complexity = any(r.complexity_analysis for r in session.problems_attempted)

    table = Table(title="Session Results", show_header=True, header_style="bold")
    table.add_column("Problem", style="cyan")
    table.add_column("Solved", justify="center")
    table.add_column("Time")
    table.add_column("Hints", justify="right")
    table.add_column("Attempts", justify="right")
    if has_complexity:
        table.add_column("Complexity")

    for result in session.problems_attempted:
        solved_cell = "[green]✓[/green]" if result.solved else "[red]✗[/red]"
        minutes, seconds = divmod(int(result.time_taken.total_seconds()), 60)
        time_str = f"{minutes}m {seconds}s"
        row: list[str] = [
            result.problem_id,
            solved_cell,
            time_str,
            str(result.hints_used),
            str(result.attempts),
        ]
        if has_complexity:
            cx = result.complexity_analysis
            if cx is not None:
                color = "green" if cx.is_optimal else "yellow"
                row.append(f"[{color}]{cx.time_complexity}[/{color}]")
            else:
                row.append("[dim]—[/dim]")
        table.add_row(*row)

    console.print()
    console.print(table)

    weakness = tracker.get_weakness()
    if weakness:
        console.print(
            Panel(
                f"Your weakest topic is [bold yellow]{weakness}[/bold yellow]. "
                "Focus more practice here next session.",
                title="Tip",
                border_style="yellow",
            )
        )


def generate_lifetime_report(tracker: ProgressTracker) -> None:
    stats = tracker.get_topic_stats()

    if not stats:
        console.print(
            "[dim]No practice history yet. Run [bold]coding-coach start[/bold] to begin.[/dim]"
        )
        return

    table = Table(title="Lifetime Stats by Topic", show_header=True, header_style="bold")
    table.add_column("Topic", style="cyan")
    table.add_column("Attempted", justify="right")
    table.add_column("Solved", justify="right")
    table.add_column("Solve Rate", justify="right")
    table.add_column("Mastery")
    table.add_column("Avg Hints", justify="right")
    table.add_column("Avg Time")

    for topic_stats in sorted(stats.values(), key=lambda s: s.topic):
        rate_color = (
            "green"
            if topic_stats.solve_rate >= 0.8
            else "yellow"
            if topic_stats.solve_rate >= 0.5
            else "red"
        )
        minutes, seconds = divmod(int(topic_stats.avg_time_seconds), 60)
        avg_time_str = f"{minutes}m {seconds}s"
        table.add_row(
            topic_stats.topic,
            str(topic_stats.total_attempted),
            str(topic_stats.total_solved),
            f"[{rate_color}]{topic_stats.solve_rate:.0%}[/{rate_color}]",
            _mastery_bar(topic_stats.solve_rate),
            f"{topic_stats.avg_hints:.1f}",
            avg_time_str,
        )

    console.print()
    console.print(table)
