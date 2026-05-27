from __future__ import annotations

import asyncio
import datetime
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from coding_coach.coach.models import Session, SessionState, TestResults
from coding_coach.coach.orchestrator import (
    MAX_PREBAKED_HINTS,
    Orchestrator,
    _analyze_progress,
)
from coding_coach.coach.watcher import FileChangeEvent, MagicCommand
from coding_coach.coach.workspace import create_workspace
from coding_coach.problems.bank import ProblemBank


# ─── Fixtures ────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def mock_hint_engine():
    with patch("coding_coach.coach.orchestrator.HintEngine") as mock:
        instance = MagicMock()
        instance.generate_hint = AsyncMock(return_value="LLM hint text")
        mock.return_value = instance
        yield mock


@pytest.fixture(autouse=True)
def mock_complexity_analyzer():
    from coding_coach.coach.models import ComplexityResult

    with patch("coding_coach.coach.orchestrator.ComplexityAnalyzer") as mock:
        instance = MagicMock()
        instance.analyze = AsyncMock(
            return_value=ComplexityResult(
                time_complexity="O(n)",
                space_complexity="O(n)",
                explanation="Single pass.",
                is_optimal=True,
                optimal_time="O(n)",
                optimal_space="O(n)",
                improvement_hint=None,
            )
        )
        mock.return_value = instance
        yield mock


@pytest.fixture(autouse=True)
def mock_run_tests():
    with patch("coding_coach.coach.orchestrator.run_tests") as mock:
        mock.return_value = TestResults(passed=10, failed=0, tests=[])
        yield mock


@pytest.fixture()
def bank():
    return ProblemBank()


@pytest.fixture()
def tracker():
    from coding_coach.analytics.tracker import ProgressTracker

    return ProgressTracker(Path(":memory:"))


@pytest.fixture()
def problem(bank):
    return bank.select_problem(topic="arrays", difficulty="easy")


@pytest.fixture()
def session():
    return Session(
        id=uuid.uuid4().hex[:12],
        timestamp=datetime.datetime.now(),
        problems_attempted=[],
        total_time=datetime.timedelta(0),
        weakness_areas={},
    )


@pytest.fixture()
def orchestrator(problem, session, bank, tracker, tmp_path):
    workspace_path = create_workspace(problem)
    return Orchestrator(problem, workspace_path, session, bank, tracker)


def _change_event(
    new_content: str = "code",
    diff: str = "+x",
    command: MagicCommand | None = None,
    is_idle: bool = False,
) -> FileChangeEvent:
    return FileChangeEvent(
        new_content=new_content,
        diff=diff,
        magic_command=command,
        timestamp=0.0,
        is_idle=is_idle,
    )


# ─── _analyze_progress ────────────────────────────────────────────────────────


class TestAnalyzeProgress:
    def test_net_lines_added_counts_new_lines(self) -> None:
        starter = "def foo():\n    pass\n"
        current = "def foo():\n    x = 1\n    return x\n"
        result = _analyze_progress(current, starter, [])
        assert result.net_lines_added >= 2

    def test_no_change_returns_zero_lines(self) -> None:
        code = "def foo():\n    pass\n"
        result = _analyze_progress(code, code, [])
        assert result.net_lines_added == 0

    def test_going_in_circles_detected(self) -> None:
        same_diff = "+x = 1"
        diffs = [same_diff, same_diff, same_diff]
        result = _analyze_progress("code", "starter", diffs)
        assert result.is_going_in_circles is True

    def test_varied_diffs_not_circles(self) -> None:
        diffs = ["+x = 1", "+y = 2", "+z = 3"]
        result = _analyze_progress("code", "starter", diffs)
        assert result.is_going_in_circles is False

    def test_empty_diffs_not_circles(self) -> None:
        result = _analyze_progress("code", "starter", [])
        assert result.is_going_in_circles is False


# ─── Orchestrator init ────────────────────────────────────────────────────────


class TestOrchestratorInit:
    def test_initial_state_is_presenting(self, orchestrator: Orchestrator) -> None:
        assert orchestrator._state == SessionState.PRESENTING

    def test_coach_md_created(self, problem, session, bank, tracker) -> None:
        workspace_path = create_workspace(problem)
        Orchestrator(problem, workspace_path, session, bank, tracker)
        assert (workspace_path / "COACH.md").exists()

    def test_no_hints_on_start(self, orchestrator: Orchestrator) -> None:
        assert orchestrator._hints_delivered == []

    def test_stop_not_requested_on_start(self, orchestrator: Orchestrator) -> None:
        assert orchestrator.stop_requested is False


# ─── Idle events ──────────────────────────────────────────────────────────────


class TestIdleEvents:
    def test_idle_event_ignored(self, orchestrator: Orchestrator) -> None:
        initial_state = orchestrator._state
        asyncio.run(orchestrator.on_file_change(_change_event(is_idle=True)))
        assert orchestrator._state == initial_state
        assert orchestrator._hints_delivered == []


# ─── Code change (no command) ─────────────────────────────────────────────────


class TestCodeChange:
    def test_code_change_stays_in_coding(self, orchestrator: Orchestrator) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(diff="+x = 1")))
        assert orchestrator._state == SessionState.CODING

    def test_empty_diff_does_not_change_state(self, orchestrator: Orchestrator) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(diff="")))
        assert orchestrator._state == SessionState.PRESENTING

    def test_code_change_updates_current_code(self, orchestrator: Orchestrator) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(new_content="new code", diff="+x")))
        assert orchestrator._current_code == "new code"


# ─── Hint delivery ───────────────────────────────────────────────────────────


class TestHintDelivery:
    def test_first_hint_is_prebaked(self, orchestrator: Orchestrator, problem) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.HINT)))
        assert orchestrator._hints_delivered[0] == problem.hints[0].text

    def test_second_hint_is_prebaked(self, orchestrator: Orchestrator, problem) -> None:
        for _ in range(2):
            asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.HINT)))
        assert orchestrator._hints_delivered[1] == problem.hints[1].text

    def test_third_hint_is_prebaked(self, orchestrator: Orchestrator, problem) -> None:
        for _ in range(3):
            asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.HINT)))
        assert orchestrator._hints_delivered[2] == problem.hints[2].text

    def test_fourth_hint_calls_llm_with_hint_number_1(
        self, orchestrator: Orchestrator, mock_hint_engine: MagicMock
    ) -> None:
        for _ in range(4):
            asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.HINT)))
        calls = mock_hint_engine.return_value.generate_hint.call_args_list
        assert calls[0].kwargs["llm_hint_number"] == 1
        assert len(orchestrator._hints_delivered) == 4

    def test_fifth_hint_calls_llm_with_hint_number_2(
        self, orchestrator: Orchestrator, mock_hint_engine: MagicMock
    ) -> None:
        for _ in range(5):
            asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.HINT)))
        calls = mock_hint_engine.return_value.generate_hint.call_args_list
        last_call_kwargs = calls[-1].kwargs
        assert last_call_kwargs["llm_hint_number"] == 2
        assert len(orchestrator._hints_delivered) == 5

    def test_sixth_hint_is_max_reached_message(self, orchestrator: Orchestrator) -> None:
        for _ in range(6):
            asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.HINT)))
        assert "Max hints reached" in orchestrator._hints_delivered[5]

    def test_hint_returns_to_coding_state(self, orchestrator: Orchestrator) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.HINT)))
        assert orchestrator._state == SessionState.CODING

    def test_prebaked_hints_never_call_llm(self, orchestrator: Orchestrator, problem) -> None:
        for _ in range(MAX_PREBAKED_HINTS):
            asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.HINT)))
        assert len(orchestrator._hints_delivered) == MAX_PREBAKED_HINTS
        for i, hint in enumerate(orchestrator._hints_delivered):
            assert hint == problem.hints[i].text


# ─── Submit command ───────────────────────────────────────────────────────────


class TestSubmit:
    def test_submit_transitions_to_reviewing(self, orchestrator: Orchestrator) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        assert orchestrator._state == SessionState.REVIEWING

    def test_submit_increments_attempt_count(self, orchestrator: Orchestrator) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        assert orchestrator._attempt_count == 1

    def test_submit_sets_test_results(self, orchestrator: Orchestrator) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        assert orchestrator._test_results is not None

    def test_multiple_submits_count_correctly(self, orchestrator: Orchestrator) -> None:
        for _ in range(3):
            asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        assert orchestrator._attempt_count == 3

    def test_all_pass_transitions_to_reviewing(
        self, orchestrator: Orchestrator, mock_run_tests: MagicMock
    ) -> None:
        mock_run_tests.return_value = TestResults(passed=10, failed=0, tests=[])
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        assert orchestrator._state == SessionState.REVIEWING

    def test_syntax_error_stays_in_coding(
        self, orchestrator: Orchestrator, mock_run_tests: MagicMock
    ) -> None:
        mock_run_tests.return_value = TestResults(
            passed=0, failed=10, tests=[], error="Syntax error on line 1: invalid syntax"
        )
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        assert orchestrator._state == SessionState.CODING

    def test_some_failures_transitions_to_reviewing(
        self, orchestrator: Orchestrator, mock_run_tests: MagicMock
    ) -> None:
        mock_run_tests.return_value = TestResults(passed=8, failed=2, tests=[])
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        assert orchestrator._state == SessionState.REVIEWING


# ─── End / Next commands ──────────────────────────────────────────────────────


class TestEndAndNext:
    def test_end_requests_stop(self, orchestrator: Orchestrator, session: Session) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.END)))
        assert orchestrator.stop_requested is True

    def test_end_records_problem_result(self, orchestrator: Orchestrator, session: Session) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.END)))
        assert len(session.problems_attempted) == 1

    def test_next_loads_another_problem(self, orchestrator: Orchestrator, problem) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.NEXT)))
        assert orchestrator.stop_requested is False
        assert orchestrator._state == SessionState.PRESENTING
        assert orchestrator._problem.id != problem.id

    def test_next_records_problem_result(
        self, orchestrator: Orchestrator, session: Session
    ) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.NEXT)))
        assert len(session.problems_attempted) == 1

    def test_problem_result_has_correct_problem_id(
        self, orchestrator: Orchestrator, session: Session, problem
    ) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.END)))
        assert session.problems_attempted[0].problem_id == problem.id


# ─── Solution command ─────────────────────────────────────────────────────────


class TestSolution:
    def test_solution_transitions_to_reviewing(self, orchestrator: Orchestrator) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SOLUTION)))
        assert orchestrator._state == SessionState.REVIEWING

    def test_solution_sets_test_results(self, orchestrator: Orchestrator) -> None:
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SOLUTION)))
        assert orchestrator._test_results is not None
        assert "Solution" in orchestrator._test_results


# ─── Complexity integration ───────────────────────────────────────────────────


class TestComplexityIntegration:
    def test_first_all_pass_calls_analyzer_once(
        self,
        orchestrator: Orchestrator,
        mock_complexity_analyzer: MagicMock,
        mock_run_tests: MagicMock,
    ) -> None:
        mock_run_tests.return_value = TestResults(passed=10, failed=0, tests=[])
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        mock_complexity_analyzer.return_value.analyze.assert_called_once()

    def test_first_all_pass_caches_result(
        self,
        orchestrator: Orchestrator,
        mock_run_tests: MagicMock,
    ) -> None:
        mock_run_tests.return_value = TestResults(passed=10, failed=0, tests=[])
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        assert orchestrator._complexity_cache is not None

    def test_retry_submit_does_not_call_analyzer_again(
        self,
        orchestrator: Orchestrator,
        mock_complexity_analyzer: MagicMock,
        mock_run_tests: MagicMock,
    ) -> None:
        mock_run_tests.return_value = TestResults(passed=10, failed=0, tests=[])
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        mock_complexity_analyzer.return_value.analyze.assert_called_once()

    def test_failed_submit_does_not_call_analyzer(
        self,
        orchestrator: Orchestrator,
        mock_complexity_analyzer: MagicMock,
        mock_run_tests: MagicMock,
    ) -> None:
        mock_run_tests.return_value = TestResults(passed=8, failed=2, tests=[])
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        mock_complexity_analyzer.return_value.analyze.assert_not_called()

    def test_analyzer_returning_none_does_not_crash(
        self,
        orchestrator: Orchestrator,
        mock_complexity_analyzer: MagicMock,
        mock_run_tests: MagicMock,
    ) -> None:
        mock_run_tests.return_value = TestResults(passed=10, failed=0, tests=[])
        mock_complexity_analyzer.return_value.analyze = AsyncMock(return_value=None)
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        assert orchestrator._state == SessionState.REVIEWING
        assert orchestrator._complexity_cache is None

    def test_handle_end_after_solve_records_solved_true(
        self,
        orchestrator: Orchestrator,
        session: Session,
        mock_run_tests: MagicMock,
    ) -> None:
        mock_run_tests.return_value = TestResults(passed=10, failed=0, tests=[])
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.END)))
        assert session.problems_attempted[0].solved is True

    def test_handle_end_without_solve_records_solved_false(
        self,
        orchestrator: Orchestrator,
        session: Session,
        mock_run_tests: MagicMock,
    ) -> None:
        mock_run_tests.return_value = TestResults(passed=8, failed=2, tests=[])
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.END)))
        assert session.problems_attempted[0].solved is False

    def test_handle_next_after_solve_records_solved_true(
        self,
        orchestrator: Orchestrator,
        session: Session,
        mock_run_tests: MagicMock,
    ) -> None:
        mock_run_tests.return_value = TestResults(passed=10, failed=0, tests=[])
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.SUBMIT)))
        asyncio.run(orchestrator.on_file_change(_change_event(command=MagicCommand.NEXT)))
        assert session.problems_attempted[0].solved is True
