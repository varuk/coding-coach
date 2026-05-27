from __future__ import annotations

import asyncio
import datetime
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import anthropic
import pytest

from src.analytics.tracker import STUDY_PLAN_MODEL, ProgressTracker
from src.coach.models import DIFFICULTY_ORDER, ProblemResult, Session
from src.problems.bank import ProblemBank


@pytest.fixture()
def bank() -> ProblemBank:
    return ProblemBank()


@pytest.fixture()
def tracker() -> ProgressTracker:
    return ProgressTracker(Path(":memory:"))


def _result(problem_id: str, *, solved: bool, hints: int = 0, seconds: int = 60) -> ProblemResult:
    return ProblemResult(
        problem_id=problem_id,
        solved=solved,
        time_taken=datetime.timedelta(seconds=seconds),
        hints_used=hints,
        attempts=1,
        complexity_analysis=None,
    )


def _record(tracker: ProgressTracker, bank: ProblemBank, problem_id: str, *, solved: bool) -> None:
    problem = bank.get_problem_by_id(problem_id)
    assert problem is not None
    tracker.record_attempt("session-1", _result(problem_id, solved=solved), problem)


class TestEmptyDatabase:
    def test_no_stats(self, tracker: ProgressTracker) -> None:
        assert tracker.get_topic_stats() == {}

    def test_no_weakness(self, tracker: ProgressTracker) -> None:
        assert tracker.get_weakness() is None

    def test_patterns_have_no_weakest(self, tracker: ProgressTracker) -> None:
        assert tracker.get_patterns().weakest_topic is None

    def test_recommends_unseen(self, tracker: ProgressTracker, bank: ProblemBank) -> None:
        recommendations = tracker.recommend_problems(bank, n=3)
        assert 1 <= len(recommendations) <= 3


class TestTopicStats:
    def test_solve_rate(self, tracker: ProgressTracker, bank: ProblemBank) -> None:
        arrays = [p for p in bank._problems if p.topic == "arrays"]
        _record(tracker, bank, arrays[0].id, solved=True)
        if len(arrays) > 1:
            _record(tracker, bank, arrays[1].id, solved=False)
        stats = tracker.get_topic_stats()["arrays"]
        expected = 1 / len(arrays) if len(arrays) > 1 else 1.0
        assert stats.solve_rate == pytest.approx(expected)

    def test_weakness_picks_lowest_solve_rate(
        self, tracker: ProgressTracker, bank: ProblemBank
    ) -> None:
        by_topic: dict[str, list] = {}
        for problem in bank._problems:
            by_topic.setdefault(problem.topic, []).append(problem)
        topics = [t for t, ps in by_topic.items()]
        if len(topics) < 2:
            pytest.skip("need at least two topics")
        _record(tracker, bank, by_topic[topics[0]][0].id, solved=True)
        _record(tracker, bank, by_topic[topics[1]][0].id, solved=False)
        assert tracker.get_weakness() == topics[1]


class TestRecommend:
    def test_failed_problem_recommended_for_retry(
        self, tracker: ProgressTracker, bank: ProblemBank
    ) -> None:
        failed = bank._problems[0]
        _record(tracker, bank, failed.id, solved=False)
        recommended_ids = [p.id for p in tracker.recommend_problems(bank, n=3)]
        assert failed.id in recommended_ids

    def test_solved_problem_not_retried(
        self, tracker: ProgressTracker, bank: ProblemBank
    ) -> None:
        solved = bank._problems[0]
        _record(tracker, bank, solved.id, solved=True)
        recommended_ids = [p.id for p in tracker.recommend_problems(bank, n=3)]
        assert solved.id not in recommended_ids

    def test_difficulty_bump_above_80_percent_solve_rate(
        self, tracker: ProgressTracker, bank: ProblemBank
    ) -> None:
        # Find a topic with at least one easy problem
        easy_problems = [p for p in bank._problems if p.difficulty == "easy"]
        if not easy_problems:
            pytest.skip("need at least one easy problem")
        easy = easy_problems[0]
        topic = easy.topic
        # Seed 5 solves at easy → solve rate 100% (> 80%)
        for _ in range(5):
            _record(tracker, bank, easy.id, solved=True)
        # Target difficulty should bump to the next level above easy
        easy_index = DIFFICULTY_ORDER.index("easy")
        expected_difficulty = DIFFICULTY_ORDER[min(easy_index + 1, len(DIFFICULTY_ORDER) - 1)]
        stats = tracker.get_topic_stats()
        target = tracker._target_difficulty(topic, stats)
        assert target == expected_difficulty

    def test_difficulty_cap_stays_at_hard(
        self, tracker: ProgressTracker, bank: ProblemBank
    ) -> None:
        hard_problems = [p for p in bank._problems if p.difficulty == "hard"]
        if not hard_problems:
            pytest.skip("need at least one hard problem")
        hard = hard_problems[0]
        topic = hard.topic
        # Seed 5 solves at hard → solve rate 100% (> 80%)
        for _ in range(5):
            _record(tracker, bank, hard.id, solved=True)
        stats = tracker.get_topic_stats()
        target = tracker._target_difficulty(topic, stats)
        assert target == "hard"


class TestSessionRow:
    def test_record_session(self, tracker: ProgressTracker, bank: ProblemBank) -> None:
        problem = bank._problems[0]
        result = _result(problem.id, solved=True)
        session = Session(
            id=uuid.uuid4().hex[:12],
            timestamp=datetime.datetime.now(),
            problems_attempted=[result],
            total_time=datetime.timedelta(seconds=120),
            weakness_areas={},
        )
        tracker.record_session(session)
        row = tracker._connection.execute(
            "SELECT problems_attempted, problems_solved FROM sessions WHERE id = ?",
            (session.id,),
        ).fetchone()
        assert row["problems_attempted"] == 1
        assert row["problems_solved"] == 1


class TestStudyPlan:
    def test_no_api_key_returns_none(
        self, tracker: ProgressTracker, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        report = tracker.get_patterns()
        assert asyncio.run(tracker.generate_study_plan(report)) is None

    def test_uses_correct_model_and_returns_text(
        self, tracker: ProgressTracker, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        mock_text_block = MagicMock()
        mock_text_block.type = "text"
        mock_text_block.text = "Focus on dynamic programming next."
        mock_response = MagicMock()
        mock_response.content = [mock_text_block]

        mock_create = AsyncMock(return_value=mock_response)
        mock_messages = MagicMock()
        mock_messages.create = mock_create
        mock_client = MagicMock()
        mock_client.messages = mock_messages

        with patch("src.analytics.tracker.anthropic.AsyncAnthropic", return_value=mock_client):
            report = tracker.get_patterns()
            result = asyncio.run(tracker.generate_study_plan(report))

        assert result == "Focus on dynamic programming next."
        call_kwargs = mock_create.call_args.kwargs
        assert call_kwargs["model"] == STUDY_PLAN_MODEL
        system_text = call_kwargs["system"][0]["text"]
        assert "study" in system_text.lower() or "coach" in system_text.lower()

    def test_api_error_returns_none(
        self, tracker: ProgressTracker, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        mock_create = AsyncMock(side_effect=anthropic.APIError(  # type: ignore[call-arg]
            message="server error", request=MagicMock(), body=None
        ))
        mock_messages = MagicMock()
        mock_messages.create = mock_create
        mock_client = MagicMock()
        mock_client.messages = mock_messages

        with patch("src.analytics.tracker.anthropic.AsyncAnthropic", return_value=mock_client):
            report = tracker.get_patterns()
            result = asyncio.run(tracker.generate_study_plan(report))

        assert result is None

    def test_auth_error_returns_none(
        self, tracker: ProgressTracker, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("ANTHROPIC_API_KEY", "bad-key")
        mock_create = AsyncMock(side_effect=anthropic.AuthenticationError(
            message="invalid key", response=MagicMock(), body=None
        ))
        mock_messages = MagicMock()
        mock_messages.create = mock_create
        mock_client = MagicMock()
        mock_client.messages = mock_messages

        with patch("src.analytics.tracker.anthropic.AsyncAnthropic", return_value=mock_client):
            report = tracker.get_patterns()
            result = asyncio.run(tracker.generate_study_plan(report))

        assert result is None
