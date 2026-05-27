from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from coding_coach.coach.editor import _build_editor_command, open_editor
from coding_coach.coach.workspace import COACH_MD_FILENAME, SOLUTION_FILENAME


class TestBuildEditorCommand:
    def test_returns_list_of_strings(self, tmp_path: Path) -> None:
        cmd = _build_editor_command(tmp_path, "code")
        assert isinstance(cmd, list)
        assert all(isinstance(part, str) for part in cmd)

    def test_contains_editor_name(self, tmp_path: Path) -> None:
        cmd = _build_editor_command(tmp_path, "code")
        assert "code" in cmd

    def test_contains_solution_path(self, tmp_path: Path) -> None:
        cmd = _build_editor_command(tmp_path, "code")
        assert str(tmp_path / SOLUTION_FILENAME) in cmd

    def test_contains_coach_md_path(self, tmp_path: Path) -> None:
        cmd = _build_editor_command(tmp_path, "code")
        assert str(tmp_path / COACH_MD_FILENAME) in cmd

    def test_custom_editor_is_used(self, tmp_path: Path) -> None:
        cmd = _build_editor_command(tmp_path, "vim")
        assert "vim" in cmd
        assert "code" not in cmd


class TestOpenEditor:
    def test_calls_popen(self, tmp_path: Path) -> None:
        with patch("coding_coach.coach.editor.subprocess.Popen") as mock_popen:
            open_editor(tmp_path, editor="code")
        mock_popen.assert_called_once()

    def test_popen_receives_editor_in_command(self, tmp_path: Path) -> None:
        with patch("coding_coach.coach.editor.subprocess.Popen") as mock_popen:
            open_editor(tmp_path, editor="code")
        cmd = mock_popen.call_args[0][0]
        assert "code" in cmd

    def test_raises_runtime_error_when_editor_not_found(self, tmp_path: Path) -> None:
        with patch("coding_coach.coach.editor.subprocess.Popen", side_effect=FileNotFoundError):
            with pytest.raises(RuntimeError, match="not found"):
                open_editor(tmp_path, editor="nonexistent-editor")

    def test_error_message_includes_editor_name(self, tmp_path: Path) -> None:
        with patch("coding_coach.coach.editor.subprocess.Popen", side_effect=FileNotFoundError):
            with pytest.raises(RuntimeError, match="nonexistent-editor"):
                open_editor(tmp_path, editor="nonexistent-editor")
