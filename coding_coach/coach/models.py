from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any


DIFFICULTY_ORDER: tuple[str, ...] = ("easy", "medium", "hard")


class HintLevel(str, Enum):
    NUDGE = "NUDGE"
    TECHNIQUE = "TECHNIQUE"
    PSEUDOCODE = "PSEUDOCODE"


class SessionState(str, Enum):
    PRESENTING = "PRESENTING"
    CODING = "CODING"
    HINTING = "HINTING"
    TESTING = "TESTING"
    REVIEWING = "REVIEWING"
    COMPLETE = "COMPLETE"


@dataclass
class TestCase:
    input: dict[str, Any] | list[Any]
    expected_output: Any
    is_hidden: bool
    description: str


@dataclass
class Hint:
    level: str  # "NUDGE", "TECHNIQUE", "PSEUDOCODE"
    text: str


@dataclass
class Problem:
    id: str
    title: str
    topic: str
    difficulty: str
    description: str
    starter_code: str
    test_cases: list[TestCase]
    time_limit_minutes: int
    hints: list[Hint]
    param_types: dict[str, str] = field(default_factory=dict)
    return_type: str | None = None
    unordered_output: bool = False
    optimal_time_complexity: str | None = None
    optimal_space_complexity: str | None = None


@dataclass
class TestResult:
    test_case: TestCase
    passed: bool
    actual_output: Any
    error: str | None
    duration_ms: float


@dataclass
class TestResults:
    passed: int
    failed: int
    tests: list[TestResult]
    error: str | None = None


@dataclass
class ComplexityResult:
    time_complexity: str
    space_complexity: str
    explanation: str
    is_optimal: bool
    optimal_time: str
    optimal_space: str
    improvement_hint: str | None


@dataclass
class ProblemResult:
    problem_id: str
    solved: bool
    time_taken: timedelta
    hints_used: int
    attempts: int
    complexity_analysis: ComplexityResult | None


@dataclass
class Session:
    id: str
    timestamp: datetime
    problems_attempted: list[ProblemResult]
    total_time: timedelta
    weakness_areas: dict[str, float]  # topic → solve_rate


@dataclass
class TopicStats:
    topic: str
    total_attempted: int
    total_solved: int
    solve_rate: float
    avg_time_seconds: float
    avg_hints: float


@dataclass
class PatternReport:
    per_topic: dict[str, TopicStats]
    weakest_topic: str | None
    most_hinted_topic: str | None
    avg_time_by_difficulty: dict[str, float]


@dataclass
class SessionSummary:
    id: str
    timestamp: int  # unix seconds
    duration_seconds: int
    problems_attempted: int
    problems_solved: int
