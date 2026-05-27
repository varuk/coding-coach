from __future__ import annotations

import asyncio
import datetime
import time
from dataclasses import dataclass
from pathlib import Path

from coding_coach.analytics.tracker import ProgressTracker
from coding_coach.coach.coach_writer import update_coach_md
from coding_coach.coach.models import (
    ComplexityResult,
    HintLevel,
    Problem,
    ProblemResult,
    Session,
    SessionState,
    TestResults,
)
from coding_coach.coach.watcher import FileChangeEvent, MagicCommand
from coding_coach.coach.workspace import SOLUTION_FILENAME, build_solution_file
from coding_coach.complexity.analyzer import ComplexityAnalyzer
from coding_coach.hints.engine import HintEngine
from coding_coach.problems.bank import ProblemBank
from coding_coach.verifier.runner import _format_test_results, run_tests

MAX_PREBAKED_HINTS: int = 3
MAX_LLM_HINTS: int = 2
MAX_TOTAL_HINTS: int = MAX_PREBAKED_HINTS + MAX_LLM_HINTS

_CIRCLE_WINDOW: int = 3  # consecutive saves to check for repetition


@dataclass
class _ProgressAnalysis:
    net_lines_added: int
    is_going_in_circles: bool


def _analyze_progress(
    current_code: str, starter_code: str, recent_diffs: list[str]
) -> _ProgressAnalysis:
    starter_lines = set(starter_code.splitlines())
    current_lines = set(current_code.splitlines())
    net_lines_added = len(current_lines - starter_lines)

    is_going_in_circles = False
    if len(recent_diffs) >= _CIRCLE_WINDOW:
        window = recent_diffs[-_CIRCLE_WINDOW:]
        if len(set(window)) == 1 and window[0] != "":
            is_going_in_circles = True

    return _ProgressAnalysis(
        net_lines_added=net_lines_added,
        is_going_in_circles=is_going_in_circles,
    )


class Orchestrator:
    def __init__(
        self,
        problem: Problem,
        workspace_path: Path,
        session: Session,
        bank: ProblemBank,
        tracker: ProgressTracker,
    ) -> None:
        self._workspace_path = workspace_path
        self._session = session
        self._bank = bank
        self._tracker = tracker
        self._stop_requested: bool = False
        self._hint_engine = HintEngine()
        self._complexity_analyzer = ComplexityAnalyzer()
        self._last_programmatic_write: str | None = None
        self._start_problem(problem)

    def _start_problem(self, problem: Problem) -> None:
        self._problem = problem
        self._state = SessionState.PRESENTING
        self._hints_delivered: list[str] = []
        self._complexity_cache: ComplexityResult | None = None
        self._test_results: str | None = None
        self._attempt_count: int = 0
        self._problem_solved: bool = False
        self._problem_start_time: float = time.monotonic()
        self._recent_diffs: list[str] = []

        solution_contents = build_solution_file(problem)
        (self._workspace_path / SOLUTION_FILENAME).write_text(solution_contents, encoding="utf-8")
        self._current_code = solution_contents
        self._last_programmatic_write = solution_contents

        self._write_coach_md()

    @property
    def stop_requested(self) -> bool:
        return self._stop_requested

    async def on_file_change(self, event: FileChangeEvent) -> None:
        if event.is_idle:
            return

        if (
            event.magic_command is None
            and self._last_programmatic_write is not None
            and event.new_content == self._last_programmatic_write
        ):
            self._last_programmatic_write = None
            return

        self._current_code = event.new_content

        if len(self._recent_diffs) >= _CIRCLE_WINDOW * 2:
            self._recent_diffs.pop(0)
        self._recent_diffs.append(event.diff)

        if event.magic_command is not None:
            await self._handle_command(event.magic_command)
        else:
            self._handle_code_change(event.diff)

    async def _handle_command(self, command: MagicCommand) -> None:
        if command == MagicCommand.HINT:
            await self._deliver_hint()
        elif command == MagicCommand.SUBMIT:
            await self._handle_submit()
        elif command == MagicCommand.NEXT:
            await self._handle_next()
        elif command == MagicCommand.END:
            await self._handle_end()
        elif command == MagicCommand.SOLUTION:
            self._handle_solution()

    async def _deliver_hint(self) -> None:
        hint_index = len(self._hints_delivered)

        if hint_index < MAX_PREBAKED_HINTS:
            hint_text = self._problem.hints[hint_index].text
            self._hints_delivered.append(hint_text)
            self._state = SessionState.HINTING
        elif hint_index < MAX_TOTAL_HINTS:
            llm_hint_number = hint_index - MAX_PREBAKED_HINTS + 1
            hint_text = await self._hint_engine.generate_hint(
                problem=self._problem,
                current_code=self._current_code,
                hint_level=HintLevel.PSEUDOCODE,
                llm_hint_number=llm_hint_number,
            )
            self._hints_delivered.append(hint_text)
            self._state = SessionState.HINTING
        else:
            self._hints_delivered.append(
                "Max hints reached. Type `# :solution` and save to reveal the answer."
            )
            self._state = SessionState.HINTING

        self._write_coach_md()
        self._state = SessionState.CODING
        self._write_coach_md()

    async def _handle_submit(self) -> None:
        self._state = SessionState.TESTING
        self._attempt_count += 1
        self._write_coach_md()

        loop = asyncio.get_running_loop()
        test_results: TestResults = await loop.run_in_executor(
            None, run_tests, self._current_code, self._problem
        )

        self._test_results = _format_test_results(test_results)

        is_syntax_error = test_results.error is not None and "Syntax error" in test_results.error
        if is_syntax_error:
            self._state = SessionState.CODING
            self._write_coach_md()
            return

        self._state = SessionState.REVIEWING

        first_solve = (
            test_results.failed == 0
            and test_results.error is None
            and self._complexity_cache is None
        )

        if first_solve:
            self._problem_solved = True
            self._write_coach_md()
            result = await self._complexity_analyzer.analyze(self._problem, self._current_code)
            if result is not None:
                self._complexity_cache = result

        self._write_coach_md()

    async def _handle_next(self) -> None:
        await self._record_problem_result(solved=self._problem_solved)
        next_problem = self._next_problem()
        if next_problem is None:
            await self._finish_session()
            return
        self._start_problem(next_problem)

    async def _handle_end(self) -> None:
        await self._record_problem_result(solved=self._problem_solved)
        await self._finish_session()

    def _next_problem(self) -> Problem | None:
        for candidate in self._tracker.recommend_problems(self._bank, n=3):
            if candidate.id != self._problem.id:
                return candidate
        return None

    async def _finish_session(self) -> None:
        self._session.total_time = datetime.datetime.now() - self._session.timestamp
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._tracker.record_session, self._session)
        self._state = SessionState.COMPLETE
        self._write_coach_md()
        self._stop_requested = True

    def _handle_solution(self) -> None:
        solution_note = (
            "## Solution\n\n"
            f"```python\n{self._problem.starter_code}\n```\n\n"
            "_Solution revealed. Use `# :next` to move to the next problem._"
        )
        self._test_results = solution_note
        self._state = SessionState.REVIEWING
        self._write_coach_md()

    def _handle_code_change(self, diff: str) -> None:
        if not diff:
            return
        self._state = SessionState.CODING
        progress = _analyze_progress(
            self._current_code,
            self._problem.starter_code,
            self._recent_diffs,
        )
        _ = progress  # logged here; richer UI coming in Phase 8
        self._write_coach_md()

    @property
    def session(self) -> Session:
        return self._session

    @property
    def tracker(self) -> ProgressTracker:
        return self._tracker

    async def _record_problem_result(self, *, solved: bool) -> None:
        elapsed = time.monotonic() - self._problem_start_time
        result = ProblemResult(
            problem_id=self._problem.id,
            solved=solved,
            time_taken=datetime.timedelta(seconds=elapsed),
            hints_used=len(self._hints_delivered),
            attempts=self._attempt_count,
            complexity_analysis=self._complexity_cache,
        )
        self._session.problems_attempted.append(result)
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None, self._tracker.record_attempt, self._session.id, result, self._problem
        )

    def _write_coach_md(self) -> None:
        update_coach_md(
            workspace_path=self._workspace_path,
            problem=self._problem,
            hints=self._hints_delivered,
            test_results=self._test_results,
            status=self._state.value,
            complexity=self._complexity_cache,
            elapsed_seconds=time.monotonic() - self._problem_start_time,
        )
