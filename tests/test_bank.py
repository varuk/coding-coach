from __future__ import annotations

import pytest

from src.coach.models import Hint, HintLevel, Problem, TestCase
from src.problems.bank import PROBLEMS_FILE, ProblemBank


@pytest.fixture(scope="module")
def bank() -> ProblemBank:
    return ProblemBank()


@pytest.fixture(scope="module")
def problems(bank: ProblemBank) -> list[Problem]:
    return bank.load_problems()


# --- Loading ---

def test_load_returns_five_problems(problems: list[Problem]) -> None:
    assert len(problems) == 5


def test_all_problems_have_required_fields(problems: list[Problem]) -> None:
    for problem in problems:
        assert problem.id
        assert problem.title
        assert problem.topic
        assert problem.difficulty
        assert problem.description
        assert problem.starter_code
        assert problem.time_limit_minutes > 0


def test_all_problems_have_minimum_test_cases(problems: list[Problem]) -> None:
    for problem in problems:
        assert len(problem.test_cases) >= 8, (
            f"Problem {problem.id!r} has only {len(problem.test_cases)} test cases"
        )


def test_all_problems_have_exactly_three_hints(problems: list[Problem]) -> None:
    for problem in problems:
        assert len(problem.hints) == 3, (
            f"Problem {problem.id!r} has {len(problem.hints)} hints"
        )


def test_hint_levels_are_valid(problems: list[Problem]) -> None:
    valid_levels: set[str] = {level.value for level in HintLevel}
    for problem in problems:
        for hint in problem.hints:
            assert hint.level in valid_levels, (
                f"Problem {problem.id!r} has invalid hint level {hint.level!r}"
            )


def test_problems_deserialize_to_dataclasses(problems: list[Problem]) -> None:
    for problem in problems:
        assert isinstance(problem, Problem)
        for tc in problem.test_cases:
            assert isinstance(tc, TestCase)
        for hint in problem.hints:
            assert isinstance(hint, Hint)


# --- Topics ---

def test_get_topics_returns_list(bank: ProblemBank) -> None:
    assert isinstance(bank.get_topics(), list)


def test_get_topics_returns_sorted(bank: ProblemBank) -> None:
    topics = bank.get_topics()
    assert topics == sorted(topics)


def test_get_topics_contains_expected_topics(bank: ProblemBank) -> None:
    expected = {"arrays", "linked-lists", "stacks-queues", "trees", "dynamic-programming"}
    assert expected.issubset(set(bank.get_topics()))


def test_get_topics_no_duplicates(bank: ProblemBank) -> None:
    topics = bank.get_topics()
    assert len(topics) == len(set(topics))


# --- select_problem ---

def test_select_problem_by_topic(bank: ProblemBank) -> None:
    problem = bank.select_problem(topic="arrays")
    assert problem.topic == "arrays"
    assert isinstance(problem, Problem)


def test_select_problem_by_topic_and_difficulty(bank: ProblemBank) -> None:
    problem = bank.select_problem(topic="arrays", difficulty="easy")
    assert problem.topic == "arrays"
    assert problem.difficulty == "easy"


def test_select_problem_excludes_nonexistent_id(bank: ProblemBank) -> None:
    problem = bank.select_problem(topic="arrays", exclude_ids=["nonexistent-id"])
    assert problem.topic == "arrays"


def test_select_problem_empty_exclude_list_works(bank: ProblemBank) -> None:
    problem = bank.select_problem(topic="trees", exclude_ids=[])
    assert problem.topic == "trees"


def test_select_problem_invalid_topic_raises(bank: ProblemBank) -> None:
    with pytest.raises(ValueError, match="No problems found for topic"):
        bank.select_problem(topic="graphs")


def test_select_problem_invalid_difficulty_raises(bank: ProblemBank) -> None:
    with pytest.raises(ValueError, match="No problems found"):
        bank.select_problem(topic="arrays", difficulty="hard")


def test_select_problem_all_excluded_raises(bank: ProblemBank) -> None:
    with pytest.raises(ValueError):
        bank.select_problem(topic="dynamic-programming", exclude_ids=["climbing-stairs"])


# --- Problem content spot-checks ---

@pytest.mark.parametrize("problem_id", [
    "two-sum",
    "reverse-linked-list",
    "valid-parentheses",
    "max-depth-binary-tree",
    "climbing-stairs",
])
def test_required_problem_ids_present(problems: list[Problem], problem_id: str) -> None:
    ids = {p.id for p in problems}
    assert problem_id in ids


def test_two_sum_test_cases_structure(problems: list[Problem]) -> None:
    two_sum = next(p for p in problems if p.id == "two-sum")
    for tc in two_sum.test_cases:
        assert "nums" in tc.input
        assert "target" in tc.input
        assert isinstance(tc.expected_output, list)
        assert len(tc.expected_output) == 2


def test_all_problems_have_hidden_and_visible_cases(problems: list[Problem]) -> None:
    for problem in problems:
        has_visible = any(not tc.is_hidden for tc in problem.test_cases)
        has_hidden = any(tc.is_hidden for tc in problem.test_cases)
        assert has_visible, f"Problem {problem.id!r} has no visible test cases"
        assert has_hidden, f"Problem {problem.id!r} has no hidden test cases"


# --- get_topic_counts ---

def test_get_topic_counts_returns_dict(bank: ProblemBank) -> None:
    counts = bank.get_topic_counts()
    assert isinstance(counts, dict)
    assert all(isinstance(k, str) for k in counts)
    assert all(isinstance(v, int) for v in counts.values())


def test_get_topic_counts_sum_equals_total_problems(bank: ProblemBank) -> None:
    counts = bank.get_topic_counts()
    total = sum(counts.values())
    assert total == len(bank.load_problems())


def test_get_topic_counts_keys_match_get_topics(bank: ProblemBank) -> None:
    assert set(bank.get_topic_counts().keys()) == set(bank.get_topics())


# --- File path ---

def test_problems_file_exists() -> None:
    assert PROBLEMS_FILE.exists()
    assert PROBLEMS_FILE.suffix == ".json"
