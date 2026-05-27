from __future__ import annotations

import uuid
from pathlib import Path

from coding_coach.coach.models import Problem

SESSIONS_BASE_DIR: Path = Path.home() / ".coding-coach" / "sessions"
SOLUTION_FILENAME: str = "solution.py"
COACH_MD_FILENAME: str = "COACH.md"

MAGIC_COMMANDS_HEADER: str = """\
# ============================================================
# Coding Coach — Magic Commands (save file to trigger):
#   # :hint      → get a hint for the current problem
#   # :submit     → run test cases against your solution
#   # :next       → move to the next problem
#   # :solution   → reveal the solution (give up)
#   # :end        → end the session and see your report
# ============================================================

"""


def _make_session_id() -> str:
    return uuid.uuid4().hex[:12]


def build_solution_file(problem: Problem) -> str:
    return MAGIC_COMMANDS_HEADER + problem.starter_code + "\n"


def _build_initial_coach_md(problem: Problem) -> str:
    difficulty_badge = f"`{problem.difficulty.upper()}`"
    time_badge = f"`{problem.time_limit_minutes} min`"
    return (
        f"# {problem.title}\n\n"
        f"**Difficulty:** {difficulty_badge}  **Topic:** `{problem.topic}`  "
        f"**Time Limit:** {time_badge}\n\n"
        "---\n\n"
        "## Problem\n\n"
        f"{problem.description}\n\n"
        "---\n\n"
        "## Status\n\n"
        "⌨️ **CODING** — Start writing your solution above!\n"
    )


def create_workspace(problem: Problem) -> Path:
    session_id = _make_session_id()
    workspace_path = SESSIONS_BASE_DIR / session_id
    workspace_path.mkdir(parents=True, exist_ok=True)

    solution_path = workspace_path / SOLUTION_FILENAME
    solution_path.write_text(build_solution_file(problem), encoding="utf-8")

    coach_md_path = workspace_path / COACH_MD_FILENAME
    coach_md_path.write_text(_build_initial_coach_md(problem), encoding="utf-8")

    return workspace_path
