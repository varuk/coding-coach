from __future__ import annotations

import json
import random
from pathlib import Path

from src.coach.models import Hint, Problem, TestCase

PROBLEMS_FILE: Path = Path(__file__).parent / "problems.json"


def _parse_test_case(data: dict) -> TestCase:
    return TestCase(
        input=data["input"],
        expected_output=data["expected_output"],
        is_hidden=data["is_hidden"],
        description=data["description"],
    )


def _parse_hint(data: dict) -> Hint:
    return Hint(
        level=data["level"],
        text=data["text"],
    )


def _parse_problem(data: dict) -> Problem:
    return Problem(
        id=data["id"],
        title=data["title"],
        topic=data["topic"],
        difficulty=data["difficulty"],
        description=data["description"],
        starter_code=data["starter_code"],
        test_cases=[_parse_test_case(tc) for tc in data["test_cases"]],
        time_limit_minutes=data["time_limit_minutes"],
        hints=[_parse_hint(h) for h in data["hints"]],
        param_types=data.get("param_types", {}),
        return_type=data.get("return_type"),
        unordered_output=data.get("unordered_output", False),
        optimal_time_complexity=data.get("optimal_time_complexity"),
        optimal_space_complexity=data.get("optimal_space_complexity"),
    )


def _filter_by_topic(problems: list[Problem], topic: str) -> list[Problem]:
    filtered = [p for p in problems if p.topic == topic]
    if not filtered:
        raise ValueError(f"No problems found for topic {topic!r}")
    return filtered


def _filter_by_difficulty(problems: list[Problem], difficulty: str) -> list[Problem]:
    filtered = [p for p in problems if p.difficulty == difficulty]
    if not filtered:
        raise ValueError(f"No problems found with difficulty {difficulty!r}")
    return filtered


def _filter_by_topic_and_difficulty(
    problems: list[Problem], topic: str, difficulty: str
) -> list[Problem]:
    filtered = [p for p in problems if p.topic == topic and p.difficulty == difficulty]
    if not filtered:
        raise ValueError(
            f"No problems found for topic {topic!r} with difficulty {difficulty!r}"
        )
    return filtered


def _filter_by_exclusion(problems: list[Problem], exclude_ids: list[str]) -> list[Problem]:
    return [p for p in problems if p.id not in exclude_ids]


class ProblemBank:
    def __init__(self) -> None:
        self._problems: list[Problem] = self.load_problems()

    def load_problems(self) -> list[Problem]:
        raw_data: list[dict] = json.loads(PROBLEMS_FILE.read_text(encoding="utf-8"))
        return [_parse_problem(item) for item in raw_data]

    def get_topics(self) -> list[str]:
        topics: set[str] = {problem.topic for problem in self._problems}
        return sorted(topics)

    def get_topic_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for problem in self._problems:
            counts[problem.topic] = counts.get(problem.topic, 0) + 1
        return counts

    def get_problem_by_id(self, problem_id: str) -> Problem | None:
        return next((p for p in self._problems if p.id == problem_id), None)

    def select_problem(
        self,
        topic: str,
        difficulty: str | None = None,
        exclude_ids: list[str] | None = None,
    ) -> Problem:
        if difficulty is not None:
            candidates = _filter_by_topic_and_difficulty(self._problems, topic, difficulty)
        else:
            candidates = _filter_by_topic(self._problems, topic)
        if exclude_ids is not None:
            candidates = _filter_by_exclusion(candidates, exclude_ids)
        if not candidates:
            raise ValueError(
                f"No problems found for topic={topic!r}, difficulty={difficulty!r}, "
                f"after excluding {exclude_ids!r}"
            )
        return random.choice(candidates)
