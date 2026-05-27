from __future__ import annotations

import os
import sqlite3
import uuid
from pathlib import Path

import anthropic

from coding_coach.coach.models import (
    DIFFICULTY_ORDER,
    PatternReport,
    Problem,
    ProblemResult,
    Session,
    SessionSummary,
    TopicStats,
)
from coding_coach.problems.bank import ProblemBank

DEFAULT_DB_PATH: Path = Path.home() / ".coding-coach" / "history.db"
IN_MEMORY: str = ":memory:"

STUDY_PLAN_MODEL: str = "claude-sonnet-4-6"
MAX_STUDY_PLAN_TOKENS: int = 1024
HIGH_SOLVE_RATE: float = 0.8  # bump difficulty above this

_SCHEMA: str = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    timestamp INTEGER NOT NULL,
    duration_seconds INTEGER NOT NULL,
    problems_attempted INTEGER NOT NULL,
    problems_solved INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS attempts (
    id TEXT PRIMARY KEY,
    session_id TEXT,
    problem_id TEXT NOT NULL,
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    solved INTEGER NOT NULL,
    time_seconds INTEGER NOT NULL,
    hints_used INTEGER NOT NULL,
    attempt_count INTEGER NOT NULL,
    time_complexity TEXT,
    space_complexity TEXT,
    is_optimal INTEGER
);
"""

_STUDY_PLAN_SYSTEM_PROMPT: str = (
    "You are a coding-interview coach. Given a student's aggregated practice "
    "statistics, write a short (<= 200 words), encouraging, specific practice plan. "
    "Lead with their weakest topic and give concrete next steps. "
    "Plain text only — no markdown headers."
)


def _format_report(report: PatternReport) -> str:
    lines: list[str] = ["Practice statistics:"]
    for stats in report.per_topic.values():
        lines.append(
            f"- {stats.topic}: solved {stats.total_solved}/{stats.total_attempted} "
            f"({stats.solve_rate:.0%}), avg {stats.avg_hints:.1f} hints, "
            f"avg {stats.avg_time_seconds:.0f}s"
        )
    lines.append(f"Weakest topic: {report.weakest_topic or 'n/a'}")
    lines.append(f"Most-hinted topic: {report.most_hinted_topic or 'n/a'}")
    return "\n".join(lines)


class ProgressTracker:
    def __init__(self, db_path: Path | None = None) -> None:
        target = db_path if db_path is not None else DEFAULT_DB_PATH
        if str(target) != IN_MEMORY:
            target.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(str(target), check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.executescript(_SCHEMA)
        self._connection.commit()

    # ── Writes ──────────────────────────────────────────────────────────────

    def record_attempt(self, session_id: str, result: ProblemResult, problem: Problem) -> None:
        complexity = result.complexity_analysis
        self._connection.execute(
            "INSERT INTO attempts (id, session_id, problem_id, topic, difficulty, "
            "solved, time_seconds, hints_used, attempt_count, "
            "time_complexity, space_complexity, is_optimal) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                uuid.uuid4().hex,
                session_id,
                problem.id,
                problem.topic,
                problem.difficulty,
                int(result.solved),
                int(result.time_taken.total_seconds()),
                result.hints_used,
                result.attempts,
                complexity.time_complexity if complexity else None,
                complexity.space_complexity if complexity else None,
                int(complexity.is_optimal) if complexity else None,
            ),
        )
        self._connection.commit()

    def record_session(self, session: Session) -> None:
        attempted = len(session.problems_attempted)
        solved = sum(1 for result in session.problems_attempted if result.solved)
        self._connection.execute(
            "INSERT OR REPLACE INTO sessions (id, timestamp, duration_seconds, "
            "problems_attempted, problems_solved) VALUES (?, ?, ?, ?, ?)",
            (
                session.id,
                int(session.timestamp.timestamp()),
                int(session.total_time.total_seconds()),
                attempted,
                solved,
            ),
        )
        self._connection.commit()

    # ── Pure-Python aggregation (no LLM) ────────────────────────────────────

    def get_topic_stats(self) -> dict[str, TopicStats]:
        rows = self._connection.execute(
            "SELECT topic, COUNT(*) AS attempted, SUM(solved) AS solved, "
            "AVG(time_seconds) AS avg_time, AVG(hints_used) AS avg_hints "
            "FROM attempts GROUP BY topic"
        ).fetchall()
        stats: dict[str, TopicStats] = {}
        for row in rows:
            attempted = row["attempted"]
            solved = row["solved"] or 0
            stats[row["topic"]] = TopicStats(
                topic=row["topic"],
                total_attempted=attempted,
                total_solved=solved,
                solve_rate=solved / attempted if attempted else 0.0,
                avg_time_seconds=row["avg_time"] or 0.0,
                avg_hints=row["avg_hints"] or 0.0,
            )
        return stats

    def get_weakness(self) -> str | None:
        stats = self.get_topic_stats()
        if not stats:
            return None
        return min(stats.values(), key=lambda s: (s.solve_rate, s.topic)).topic

    def get_patterns(self) -> PatternReport:
        stats = self.get_topic_stats()
        most_hinted = (
            max(stats.values(), key=lambda s: (s.avg_hints, s.topic)).topic if stats else None
        )
        return PatternReport(
            per_topic=stats,
            weakest_topic=self.get_weakness(),
            most_hinted_topic=most_hinted,
            avg_time_by_difficulty=self._avg_time_by_difficulty(),
        )

    def _avg_time_by_difficulty(self) -> dict[str, float]:
        rows = self._connection.execute(
            "SELECT difficulty, AVG(time_seconds) AS avg_time FROM attempts GROUP BY difficulty"
        ).fetchall()
        return {row["difficulty"]: row["avg_time"] or 0.0 for row in rows}

    # ── Recommendation (no LLM) ─────────────────────────────────────────────

    def recommend_problems(self, bank: ProblemBank, n: int = 3) -> list[Problem]:
        stats = self.get_topic_stats()
        seen = self._seen_problem_ids()
        chosen: list[Problem] = []
        chosen_ids: set[str] = set()

        def add(problem: Problem | None) -> None:
            if problem is not None and problem.id not in chosen_ids:
                chosen.append(problem)
                chosen_ids.add(problem.id)

        for problem_id in self._failed_problem_ids():
            if len(chosen) >= n:
                break
            add(bank.get_problem_by_id(problem_id))

        for topic in self._topics_by_ascending_solve_rate(stats):
            if len(chosen) >= n:
                break
            difficulty = self._target_difficulty(topic, stats)
            add(self._pick_unseen(bank, topic, difficulty, seen | chosen_ids))

        for topic in bank.get_topics():
            if len(chosen) >= n:
                break
            add(self._pick_unseen(bank, topic, None, seen | chosen_ids))

        return chosen[:n]

    def _seen_problem_ids(self) -> set[str]:
        rows = self._connection.execute("SELECT DISTINCT problem_id FROM attempts").fetchall()
        return {row["problem_id"] for row in rows}

    def _failed_problem_ids(self) -> list[str]:
        rows = self._connection.execute(
            "SELECT problem_id FROM attempts WHERE solved = 0 "
            "AND problem_id NOT IN (SELECT problem_id FROM attempts WHERE solved = 1) "
            "GROUP BY problem_id ORDER BY MAX(rowid) DESC"
        ).fetchall()
        return [row["problem_id"] for row in rows]

    def _topics_by_ascending_solve_rate(self, stats: dict[str, TopicStats]) -> list[str]:
        return [s.topic for s in sorted(stats.values(), key=lambda s: (s.solve_rate, s.topic))]

    def _target_difficulty(self, topic: str, stats: dict[str, TopicStats]) -> str:
        floor_index = self._max_difficulty_index(topic)
        topic_stats = stats.get(topic)
        if topic_stats is not None and topic_stats.solve_rate > HIGH_SOLVE_RATE:
            index = min(floor_index + 1, len(DIFFICULTY_ORDER) - 1)
        else:
            index = floor_index
        return DIFFICULTY_ORDER[index]

    def _max_difficulty_index(self, topic: str) -> int:
        rows = self._connection.execute(
            "SELECT DISTINCT difficulty FROM attempts WHERE topic = ?", (topic,)
        ).fetchall()
        indices = [
            DIFFICULTY_ORDER.index(row["difficulty"])
            for row in rows
            if row["difficulty"] in DIFFICULTY_ORDER
        ]
        return max(indices) if indices else 0

    def _pick_unseen(
        self, bank: ProblemBank, topic: str, difficulty: str | None, exclude_ids: set[str]
    ) -> Problem | None:
        exclude = sorted(exclude_ids)
        try:
            return bank.select_problem(topic=topic, difficulty=difficulty, exclude_ids=exclude)
        except ValueError:
            if difficulty is None:
                return None
        try:
            return bank.select_problem(topic=topic, difficulty=None, exclude_ids=exclude)
        except ValueError:
            return None

    def get_recent_sessions(self, limit: int = 10) -> list[SessionSummary]:
        rows = self._connection.execute(
            "SELECT id, timestamp, duration_seconds, problems_attempted, problems_solved "
            "FROM sessions ORDER BY timestamp DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [
            SessionSummary(
                id=row["id"],
                timestamp=row["timestamp"],
                duration_seconds=row["duration_seconds"],
                problems_attempted=row["problems_attempted"],
                problems_solved=row["problems_solved"],
            )
            for row in rows
        ]

    # ── Single LLM call: end-of-session study plan ──────────────────────────

    async def generate_study_plan(self, report: PatternReport) -> str | None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            return None
        client = anthropic.AsyncAnthropic(api_key=api_key)
        try:
            response = await client.messages.create(
                model=STUDY_PLAN_MODEL,
                max_tokens=MAX_STUDY_PLAN_TOKENS,
                system=[{"type": "text", "text": _STUDY_PLAN_SYSTEM_PROMPT}],
                messages=[{"role": "user", "content": _format_report(report)}],
            )
        except (anthropic.APIError, anthropic.APITimeoutError, anthropic.AuthenticationError):
            return None
        return next((block.text for block in response.content if block.type == "text"), None)
