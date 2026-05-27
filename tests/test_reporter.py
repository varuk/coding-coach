from __future__ import annotations

import datetime
from unittest.mock import MagicMock

import pytest
from rich.console import Console

from coding_coach.analytics import reporter
from coding_coach.analytics.reporter import (
    _mastery_bar,
    generate_lifetime_report,
    generate_session_report,
)
from coding_coach.coach.models import (
    ComplexityResult,
    ProblemResult,
    Session,
    TopicStats,
)


@pytest.fixture()
def captured_console(monkeypatch: pytest.MonkeyPatch) -> Console:
    """Swap the reporter's module-level console for a recording one and return
    it so tests can read rendered text via ``export_text()``."""
    recording = Console(record=True, width=240)
    monkeypatch.setattr(reporter, "console", recording)
    return recording


def _topic_stats(topic: str, solve_rate: float) -> TopicStats:
    return TopicStats(
        topic=topic,
        total_attempted=10,
        total_solved=round(solve_rate * 10),
        solve_rate=solve_rate,
        avg_time_seconds=125.0,
        avg_hints=1.5,
    )


def _result(solved: bool, complexity: ComplexityResult | None) -> ProblemResult:
    return ProblemResult(
        problem_id="two-sum",
        solved=solved,
        time_taken=datetime.timedelta(seconds=83),
        hints_used=2,
        attempts=3,
        complexity_analysis=complexity,
    )


# ─── _mastery_bar ────────────────────────────────────────────────────────────


class TestMasteryBar:
    def test_high_rate_is_green(self) -> None:
        assert "green" in _mastery_bar(0.9)

    def test_mid_rate_is_yellow(self) -> None:
        assert "yellow" in _mastery_bar(0.6)

    def test_low_rate_is_red(self) -> None:
        assert "red" in _mastery_bar(0.3)

    def test_fill_width_full(self) -> None:
        assert _mastery_bar(1.0, width=10).count("█") == 10

    def test_fill_width_empty(self) -> None:
        bar = _mastery_bar(0.0, width=10)
        assert bar.count("█") == 0
        assert bar.count("░") == 10

    def test_fill_width_rounds(self) -> None:
        # 0.55 * 10 = 5.5 → rounds to 6 filled
        assert _mastery_bar(0.55, width=10).count("█") == 6


# ─── generate_lifetime_report ────────────────────────────────────────────────


class TestLifetimeReport:
    def test_empty_stats_shows_friendly_message(self, captured_console: Console) -> None:
        tracker = MagicMock()
        tracker.get_topic_stats.return_value = {}

        generate_lifetime_report(tracker)

        assert "No practice history" in captured_console.export_text()

    def test_renders_topic_rows(self, captured_console: Console) -> None:
        tracker = MagicMock()
        tracker.get_topic_stats.return_value = {"arrays": _topic_stats("arrays", 0.8)}

        generate_lifetime_report(tracker)
        out = captured_console.export_text()

        assert "arrays" in out
        assert "80%" in out
        assert "█" in out  # mastery bar


# ─── generate_session_report ─────────────────────────────────────────────────


class TestSessionReport:
    def _session(self, results: list[ProblemResult]) -> Session:
        return Session(
            id="abc123",
            timestamp=datetime.datetime.now(),
            problems_attempted=results,
            total_time=datetime.timedelta(seconds=83),
            weakness_areas={},
        )

    def test_solved_and_unsolved_glyphs(self, captured_console: Console) -> None:
        tracker = MagicMock()
        tracker.get_weakness.return_value = None
        session = self._session([_result(True, None), _result(False, None)])

        generate_session_report(session, tracker)
        out = captured_console.export_text()

        assert "✓" in out and "✗" in out
        assert "1m 23s" in out  # 83 seconds formatting

    def test_complexity_column_only_when_present(self, captured_console: Console) -> None:
        tracker = MagicMock()
        tracker.get_weakness.return_value = None
        no_cx = self._session([_result(True, None)])

        generate_session_report(no_cx, tracker)
        assert "Complexity" not in captured_console.export_text()

    def test_complexity_column_shows_when_analyzed(self, captured_console: Console) -> None:
        tracker = MagicMock()
        tracker.get_weakness.return_value = None
        cx = ComplexityResult(
            time_complexity="O(n)",
            space_complexity="O(1)",
            explanation="single pass",
            is_optimal=True,
            optimal_time="O(n)",
            optimal_space="O(1)",
            improvement_hint=None,
        )
        session = self._session([_result(True, cx)])

        generate_session_report(session, tracker)
        out = captured_console.export_text()

        assert "Complexity" in out
        assert "O(n)" in out

    def test_weakness_tip_panel(self, captured_console: Console) -> None:
        tracker = MagicMock()
        tracker.get_weakness.return_value = "graphs"
        session = self._session([_result(True, None)])

        generate_session_report(session, tracker)
        out = captured_console.export_text()

        assert "graphs" in out
        assert "weakest topic" in out
