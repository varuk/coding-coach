from __future__ import annotations

from pathlib import Path

from coding_coach.coach.models import ComplexityResult, Problem
from coding_coach.coach.workspace import COACH_MD_FILENAME

STATUS_ICONS: dict[str, str] = {
    "PRESENTING": "📋",
    "CODING": "⌨️",
    "HINTING": "💡",
    "TESTING": "🧪",
    "REVIEWING": "📊",
    "COMPLETE": "✅",
}

_SECTION_SEPARATOR: str = "\n---\n\n"


def _format_problem_section(problem: Problem, elapsed_seconds: float | None = None) -> str:
    difficulty_badge = f"`{problem.difficulty.upper()}`"
    time_badge = f"`{problem.time_limit_minutes} min`"
    if elapsed_seconds is not None:
        elapsed_min = int(elapsed_seconds // 60)
        remaining = max(0, problem.time_limit_minutes - elapsed_min)
        time_badge += f"  **Elapsed:** `{elapsed_min}m`  **Remaining:** `{remaining}m`"
    return (
        f"# {problem.title}\n\n"
        f"**Difficulty:** {difficulty_badge}  **Topic:** `{problem.topic}`  "
        f"**Time Limit:** {time_badge}\n\n"
        "---\n\n"
        "## Problem\n\n"
        f"{problem.description}\n"
    )


def _format_hints_section(hints: list[str]) -> str:
    if not hints:
        return "## Hints\n\n*No hints used yet.*\n"
    lines = ["## Hints\n"]
    for index, hint_text in enumerate(hints, start=1):
        lines.append(f"### Hint {index}\n\n> {hint_text}\n")
    return "\n".join(lines)


def _format_results_section(test_results: str | None) -> str:
    if test_results is None:
        return "## Test Results\n\n*No submission yet. Add `# :submit` and save to run tests.*\n"
    # _format_test_results in runner.py already emits "## Test Results"; avoid doubling the header
    if test_results.lstrip().startswith("## "):
        return test_results if test_results.endswith("\n") else test_results + "\n"
    return f"## Test Results\n\n{test_results}\n"


def _format_complexity_section(result: ComplexityResult) -> str:
    optimal_badge = "✅ Optimal" if result.is_optimal else "⚠️ Not optimal"
    lines = [
        "## Complexity\n",
        f"**Time:** `{result.time_complexity}`  **Space:** `{result.space_complexity}`  — {optimal_badge}\n",
        f"\n{result.explanation}\n",
    ]
    if not result.is_optimal and result.improvement_hint:
        lines.append(f"\n> **Can you do better?** {result.improvement_hint}\n")
    return "\n".join(lines)


def _format_status_section(status: str) -> str:
    icon = STATUS_ICONS.get(status, "❓")
    return f"## Status\n\n{icon} **{status}**\n"


def update_coach_md(
    workspace_path: Path,
    problem: Problem,
    hints: list[str],
    test_results: str | None,
    status: str,
    complexity: ComplexityResult | None = None,
    elapsed_seconds: float | None = None,
) -> None:
    sections = [
        _format_problem_section(problem, elapsed_seconds=elapsed_seconds),
        _format_hints_section(hints),
        _format_results_section(test_results),
    ]
    if complexity is not None:
        sections.append(_format_complexity_section(complexity))
    sections.append(_format_status_section(status))
    content = _SECTION_SEPARATOR.join(sections)
    coach_md_path = workspace_path / COACH_MD_FILENAME
    coach_md_path.write_text(content, encoding="utf-8")
