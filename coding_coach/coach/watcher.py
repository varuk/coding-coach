from __future__ import annotations

import asyncio
import difflib
import time
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from watchdog.events import FileModifiedEvent, FileSystemEventHandler
from watchdog.observers import Observer

IDLE_THRESHOLD_SECONDS: float = 120.0
MAGIC_COMMENT_PREFIX: str = "# :"
_IDLE_POLL_INTERVAL_SECONDS: float = 10.0


class MagicCommand(str, Enum):
    HINT = "hint"
    SUBMIT = "submit"
    NEXT = "next"
    END = "end"
    SOLUTION = "solution"


@dataclass
class FileChangeEvent:
    new_content: str
    diff: str
    magic_command: MagicCommand | None
    timestamp: float
    is_idle: bool = field(default=False)


def _extract_magic_command(content: str) -> tuple[MagicCommand | None, str]:
    """Scan lines for a magic comment, return (command, content-without-that-line)."""
    clean_lines: list[str] = []
    found: MagicCommand | None = None
    for line in content.splitlines(keepends=True):
        stripped = line.strip()
        if found is None and stripped.startswith(MAGIC_COMMENT_PREFIX):
            candidate = stripped[len(MAGIC_COMMENT_PREFIX) :].split()
            if candidate:
                try:
                    found = MagicCommand(candidate[0].lower())
                    continue  # drop this line from clean_lines
                except ValueError:
                    pass  # not a known command — treat as a normal comment
        clean_lines.append(line)
    return found, "".join(clean_lines)


def _strip_magic_comment(path: Path, cleaned_content: str) -> None:
    """Overwrite the file with the magic comment line removed."""
    try:
        path.write_text(cleaned_content, encoding="utf-8")
    except OSError:
        pass


def _compute_diff(old: str, new: str) -> str:
    """Return a unified diff string between old and new content."""
    old_lines = old.splitlines(keepends=True)
    new_lines = new.splitlines(keepends=True)
    return "".join(
        difflib.unified_diff(old_lines, new_lines, fromfile="previous", tofile="current")
    )


class _SolutionEventHandler(FileSystemEventHandler):
    """Watchdog handler that runs on a background OS thread.

    Bridges file-system events into the asyncio event loop via
    asyncio.run_coroutine_threadsafe so the orchestrator never has to
    deal with threading.
    """

    def __init__(
        self,
        solution_path: Path,
        loop: asyncio.AbstractEventLoop,
        callback: Callable[[FileChangeEvent], Coroutine[Any, Any, None]],
    ) -> None:
        super().__init__()
        self._solution_path = solution_path
        self._loop = loop
        self._callback = callback
        self._previous_content: str = self._read_file()
        self._last_change_time: float = time.monotonic()

    @property
    def current_content(self) -> str:
        return self._previous_content

    @property
    def last_change_time(self) -> float:
        return self._last_change_time

    def reset_idle_timer(self) -> None:
        self._last_change_time = time.monotonic()

    def _read_file(self) -> str:
        try:
            return self._solution_path.read_text(encoding="utf-8")
        except OSError:
            return ""

    def on_modified(self, event: FileModifiedEvent) -> None:
        if event.is_directory:
            return
        if Path(event.src_path).resolve() != self._solution_path.resolve():
            return

        try:
            new_content = self._solution_path.read_text(encoding="utf-8")
        except OSError:
            return

        magic_command, cleaned_content = _extract_magic_command(new_content)

        if magic_command is not None:
            _strip_magic_comment(self._solution_path, cleaned_content)
            new_content = cleaned_content

        diff = _compute_diff(self._previous_content, new_content)
        self._previous_content = new_content
        self._last_change_time = time.monotonic()

        change_event = FileChangeEvent(
            new_content=new_content,
            diff=diff,
            magic_command=magic_command,
            timestamp=self._last_change_time,
        )
        asyncio.run_coroutine_threadsafe(self._callback(change_event), self._loop)


class SolutionWatcher:
    """Public API for watching solution.py.

    Usage:
        watcher = SolutionWatcher(solution_path, on_change=orchestrator.on_file_change)
        await watcher.start()
        ...
        await watcher.stop()
    """

    def __init__(
        self,
        solution_path: Path,
        on_change: Callable[[FileChangeEvent], Coroutine[Any, Any, None]],
        idle_threshold: float = IDLE_THRESHOLD_SECONDS,
    ) -> None:
        self._solution_path = solution_path
        self._on_change = on_change
        self._idle_threshold = idle_threshold
        self._observer: Observer | None = None
        self._handler: _SolutionEventHandler | None = None
        self._idle_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        loop = asyncio.get_running_loop()
        self._handler = _SolutionEventHandler(self._solution_path, loop, self._on_change)
        self._observer = Observer()
        self._observer.schedule(
            self._handler,
            str(self._solution_path.parent),
            recursive=False,
        )
        self._observer.start()
        self._idle_task = asyncio.create_task(self._idle_monitor())

    async def stop(self) -> None:
        if self._idle_task is not None:
            self._idle_task.cancel()
            try:
                await self._idle_task
            except asyncio.CancelledError:
                pass

        if self._observer is not None:
            self._observer.stop()
            self._observer.join()

    async def _idle_monitor(self) -> None:
        """Fire a synthetic idle event when no changes have occurred for idle_threshold seconds."""
        poll_interval = min(self._idle_threshold / 3, _IDLE_POLL_INTERVAL_SECONDS)
        while True:
            await asyncio.sleep(poll_interval)
            if self._handler is None:
                continue
            elapsed = time.monotonic() - self._handler.last_change_time
            if elapsed >= self._idle_threshold:
                idle_event = FileChangeEvent(
                    new_content=self._handler.current_content,
                    diff="",
                    magic_command=None,
                    timestamp=time.monotonic(),
                    is_idle=True,
                )
                await self._on_change(idle_event)
                self._handler.reset_idle_timer()
