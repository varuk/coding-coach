from __future__ import annotations

import subprocess
from pathlib import Path

from src.coach.workspace import COACH_MD_FILENAME, SOLUTION_FILENAME

DEFAULT_EDITOR: str = "code"


def _build_editor_command(workspace_path: Path, editor: str) -> list[str]:
    solution_path = workspace_path / SOLUTION_FILENAME
    coach_md_path = workspace_path / COACH_MD_FILENAME
    return [editor, "--new-window", str(solution_path), str(coach_md_path)]


def open_editor(workspace_path: Path, editor: str = DEFAULT_EDITOR) -> None:
    cmd = _build_editor_command(workspace_path, editor)
    try:
        subprocess.Popen(cmd)
    except FileNotFoundError:
        raise RuntimeError(
            f"Editor {editor!r} not found. Is it installed and on PATH?"
        )
