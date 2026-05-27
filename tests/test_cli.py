from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from coding_coach.coach.cli import VERSION, cli
from coding_coach.coach.models import SessionSummary


@pytest.fixture()
def runner() -> CliRunner:
    return CliRunner()


# ─── top-level ───────────────────────────────────────────────────────────────


class TestTopLevel:
    def test_version(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["--version"])
        assert result.exit_code == 0
        assert VERSION in result.output

    def test_help_lists_commands(self, runner: CliRunner) -> None:
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        for command in ("start", "report", "topics", "history"):
            assert command in result.output


# ─── start (guard paths only; the watcher loop is the orchestrator's job) ─────


class TestStart:
    def test_missing_api_key_exits_with_instructions(
        self, runner: CliRunner, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        result = runner.invoke(cli, ["start"])
        assert result.exit_code == 1
        assert "ANTHROPIC_API_KEY" in result.output

    def test_unknown_topic_reports_available_and_exits(self, runner: CliRunner) -> None:
        fake_bank = MagicMock()
        fake_bank.get_topics.return_value = ["arrays", "trees"]
        fake_bank.select_problem.side_effect = ValueError("No problem for topic 'xyz'")

        with (
            patch("coding_coach.coach.cli.ProblemBank", return_value=fake_bank),
            patch("coding_coach.coach.cli.ProgressTracker"),
        ):
            result = runner.invoke(cli, ["start", "--topic", "xyz", "--difficulty", "easy"])

        assert result.exit_code == 1
        assert "No problem for topic" in result.output
        assert "arrays" in result.output


# ─── topics ──────────────────────────────────────────────────────────────────


class TestTopics:
    def test_lists_topics_from_bank(self, runner: CliRunner) -> None:
        # Uses the real bundled problem bank — 'arrays' is guaranteed (Two Sum).
        result = runner.invoke(cli, ["topics"])
        assert result.exit_code == 0
        assert "arrays" in result.output


# ─── history ─────────────────────────────────────────────────────────────────


class TestHistory:
    def test_empty_history_message(self, runner: CliRunner) -> None:
        fake_tracker = MagicMock()
        fake_tracker.get_recent_sessions.return_value = []
        with patch("coding_coach.coach.cli.ProgressTracker", return_value=fake_tracker):
            result = runner.invoke(cli, ["history"])
        assert result.exit_code == 0
        assert "No history yet" in result.output

    def test_renders_session_rows(self, runner: CliRunner) -> None:
        fake_tracker = MagicMock()
        fake_tracker.get_recent_sessions.return_value = [
            SessionSummary(
                id="deadbeef1234",
                timestamp=1_700_000_000,
                duration_seconds=125,
                problems_attempted=3,
                problems_solved=2,
            )
        ]
        with patch("coding_coach.coach.cli.ProgressTracker", return_value=fake_tracker):
            result = runner.invoke(cli, ["history"])
        assert result.exit_code == 0
        assert "deadbeef" in result.output  # id prefix
        assert "2m 5s" in result.output  # 125s duration


# ─── report ──────────────────────────────────────────────────────────────────


class TestReport:
    def test_delegates_to_lifetime_report(self, runner: CliRunner) -> None:
        fake_tracker = MagicMock()
        with (
            patch("coding_coach.coach.cli.ProgressTracker", return_value=fake_tracker),
            patch("coding_coach.coach.cli.generate_lifetime_report") as gen,
        ):
            result = runner.invoke(cli, ["report"])
        assert result.exit_code == 0
        gen.assert_called_once_with(fake_tracker)
