from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from coding_coach.coach.watcher import (
    FileChangeEvent,
    MagicCommand,
    SolutionWatcher,
    _compute_diff,
    _extract_magic_command,
    _strip_magic_comment,
)


# ─── _extract_magic_command ───────────────────────────────────────────────────


class TestExtractMagicCommand:
    def test_no_magic_comment_returns_none(self) -> None:
        content = "def foo():\n    pass\n"
        command, cleaned = _extract_magic_command(content)
        assert command is None
        assert cleaned == content

    @pytest.mark.parametrize(
        "command_str,expected",
        [
            ("hint", MagicCommand.HINT),
            ("submit", MagicCommand.SUBMIT),
            ("next", MagicCommand.NEXT),
            ("end", MagicCommand.END),
            ("solution", MagicCommand.SOLUTION),
        ],
    )
    def test_detects_all_magic_commands(self, command_str: str, expected: MagicCommand) -> None:
        content = f"def foo():\n    pass\n# :{command_str}\n"
        command, _ = _extract_magic_command(content)
        assert command == expected

    def test_magic_line_removed_from_cleaned_content(self) -> None:
        content = "def foo():\n    pass\n# :hint\n"
        _, cleaned = _extract_magic_command(content)
        assert "# :hint" not in cleaned
        assert "def foo():" in cleaned

    def test_only_first_command_extracted(self) -> None:
        content = "# :hint\n# :submit\n"
        command, cleaned = _extract_magic_command(content)
        assert command == MagicCommand.HINT
        assert "# :submit" in cleaned

    def test_bare_prefix_with_no_command_is_ignored(self) -> None:
        content = "def foo():\n    # : \n    pass\n"
        command, cleaned = _extract_magic_command(content)
        assert command is None
        assert cleaned == content

    def test_unknown_command_word_is_ignored(self) -> None:
        content = "# :foobar\ndef foo(): pass\n"
        command, cleaned = _extract_magic_command(content)
        assert command is None
        assert cleaned == content

    def test_inline_comment_not_detected_as_magic(self) -> None:
        # Magic comment must be at the start of the line (after stripping)
        content = "x = 1  # :hint\n"
        command, _ = _extract_magic_command(content)
        assert command is None

    def test_empty_content_returns_none(self) -> None:
        command, cleaned = _extract_magic_command("")
        assert command is None
        assert cleaned == ""


# ─── _compute_diff ────────────────────────────────────────────────────────────


class TestComputeDiff:
    def test_identical_content_returns_empty_string(self) -> None:
        content = "def foo():\n    pass\n"
        assert _compute_diff(content, content) == ""

    def test_added_line_appears_in_diff(self) -> None:
        old = "def foo():\n    pass\n"
        new = "def foo():\n    pass\n    return 1\n"
        assert "+    return 1" in _compute_diff(old, new)

    def test_removed_line_appears_in_diff(self) -> None:
        old = "def foo():\n    pass\n    return 1\n"
        new = "def foo():\n    pass\n"
        assert "-    return 1" in _compute_diff(old, new)

    def test_returns_string(self) -> None:
        assert isinstance(_compute_diff("a\n", "b\n"), str)


# ─── _strip_magic_comment ─────────────────────────────────────────────────────


class TestStripMagicComment:
    def test_writes_cleaned_content(self, tmp_path: Path) -> None:
        solution = tmp_path / "solution.py"
        cleaned = "def foo():\n    pass\n"
        solution.write_text("def foo():\n    pass\n# :hint\n", encoding="utf-8")
        _strip_magic_comment(solution, cleaned)
        assert solution.read_text(encoding="utf-8") == cleaned

    def test_silently_ignores_oserror(self, tmp_path: Path) -> None:
        nonexistent = tmp_path / "missing_dir" / "solution.py"
        _strip_magic_comment(nonexistent, "content")  # must not raise


# ─── SolutionWatcher (integration) ───────────────────────────────────────────


@pytest.mark.anyio
class TestSolutionWatcher:
    async def test_start_and_stop_does_not_raise(self, tmp_path: Path) -> None:
        solution = tmp_path / "solution.py"
        solution.write_text("def foo(): pass\n", encoding="utf-8")

        async def on_change(event: FileChangeEvent) -> None:
            pass

        watcher = SolutionWatcher(solution, on_change=on_change)
        await watcher.start()
        await watcher.stop()

    async def test_callback_fires_on_file_change(self, tmp_path: Path) -> None:
        solution = tmp_path / "solution.py"
        solution.write_text("def foo():\n    pass\n", encoding="utf-8")

        received: list[FileChangeEvent] = []

        async def on_change(event: FileChangeEvent) -> None:
            received.append(event)

        watcher = SolutionWatcher(solution, on_change=on_change)
        await watcher.start()
        try:
            await asyncio.sleep(0.2)
            solution.write_text("def foo():\n    return 1\n", encoding="utf-8")
            await asyncio.sleep(0.5)
        finally:
            await watcher.stop()

        assert len(received) >= 1
        assert any("return 1" in e.new_content for e in received)

    async def test_magic_command_detected_in_event(self, tmp_path: Path) -> None:
        solution = tmp_path / "solution.py"
        solution.write_text("def foo():\n    pass\n", encoding="utf-8")

        received: list[FileChangeEvent] = []

        async def on_change(event: FileChangeEvent) -> None:
            received.append(event)

        watcher = SolutionWatcher(solution, on_change=on_change)
        await watcher.start()
        try:
            await asyncio.sleep(0.2)
            solution.write_text("def foo():\n    pass\n# :hint\n", encoding="utf-8")
            await asyncio.sleep(0.5)
        finally:
            await watcher.stop()

        assert any(e.magic_command == MagicCommand.HINT for e in received)

    async def test_magic_comment_stripped_from_file(self, tmp_path: Path) -> None:
        solution = tmp_path / "solution.py"
        solution.write_text("def foo():\n    pass\n", encoding="utf-8")

        async def on_change(event: FileChangeEvent) -> None:
            pass

        watcher = SolutionWatcher(solution, on_change=on_change)
        await watcher.start()
        try:
            await asyncio.sleep(0.2)
            solution.write_text("def foo():\n    pass\n# :submit\n", encoding="utf-8")
            await asyncio.sleep(0.5)
        finally:
            await watcher.stop()

        assert "# :submit" not in solution.read_text(encoding="utf-8")

    async def test_idle_event_fired_after_threshold(self, tmp_path: Path) -> None:
        solution = tmp_path / "solution.py"
        solution.write_text("def foo(): pass\n", encoding="utf-8")

        idle_events: list[FileChangeEvent] = []

        async def on_change(event: FileChangeEvent) -> None:
            if event.is_idle:
                idle_events.append(event)

        watcher = SolutionWatcher(
            solution,
            on_change=on_change,
            idle_threshold=0.3,  # short threshold so the test doesn't wait 120s
        )
        await watcher.start()
        try:
            await asyncio.sleep(1.0)
        finally:
            await watcher.stop()

        assert len(idle_events) >= 1
        assert idle_events[0].is_idle is True
        assert idle_events[0].magic_command is None
