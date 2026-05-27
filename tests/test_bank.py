from __future__ import annotations

import ast
import re

import pytest

from src.coach.models import Hint, HintLevel, Problem, TestCase
from src.problems.bank import PROBLEMS_FILE, ProblemBank
from src.verifier.type_registry import TYPE_REGISTRY

CANONICAL_TOPICS: frozenset[str] = frozenset({
    "arrays",
    "dynamic-programming",
    "graphs",
    "linked-lists",
    "sorting-searching",
    "stacks-queues",
    "trees",
})
CANONICAL_DIFFICULTIES: frozenset[str] = frozenset({"easy", "medium", "hard"})
HINT_LEVELS_IN_ORDER: list[str] = ["NUDGE", "TECHNIQUE", "PSEUDOCODE"]
REQUIRED_PROBLEM_IDS: frozenset[str] = frozenset({
    "two-sum",
    "reverse-linked-list",
    "valid-parentheses",
    "max-depth-binary-tree",
    "climbing-stairs",
})


@pytest.fixture(scope="module")
def bank() -> ProblemBank:
    return ProblemBank()


@pytest.fixture(scope="module")
def problems(bank: ProblemBank) -> list[Problem]:
    return bank.load_problems()


# --- Loading ---

def test_load_returns_problems(problems: list[Problem]) -> None:
    assert len(problems) >= 5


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
    assert CANONICAL_TOPICS.issubset(set(bank.get_topics()))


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
        bank.select_problem(topic="nonexistent-topic-xyz")


def test_select_problem_invalid_difficulty_raises(bank: ProblemBank) -> None:
    with pytest.raises(ValueError, match="No problems found"):
        bank.select_problem(topic="arrays", difficulty="impossible-difficulty")


def test_select_problem_all_excluded_raises(bank: ProblemBank) -> None:
    dp_ids = [p.id for p in bank.load_problems() if p.topic == "dynamic-programming"]
    with pytest.raises(ValueError):
        bank.select_problem(topic="dynamic-programming", exclude_ids=dp_ids)


# --- Problem content spot-checks ---

def test_required_problem_ids_present(problems: list[Problem]) -> None:
    ids = {p.id for p in problems}
    missing = REQUIRED_PROBLEM_IDS - ids
    assert not missing, f"Required problem IDs missing: {missing}"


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


# --- Per-problem invariants ---

def test_all_problem_ids_are_unique(problems: list[Problem]) -> None:
    ids = [p.id for p in problems]
    assert len(ids) == len(set(ids)), "Duplicate problem IDs detected"


def test_all_problem_ids_are_kebab_case(problems: list[Problem]) -> None:
    pattern = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
    for problem in problems:
        assert pattern.match(problem.id), (
            f"Problem id {problem.id!r} is not kebab-case"
        )


def test_all_problem_topics_are_canonical(problems: list[Problem]) -> None:
    for problem in problems:
        assert problem.topic in CANONICAL_TOPICS, (
            f"Problem {problem.id!r} has non-canonical topic {problem.topic!r}"
        )


def test_all_problem_difficulties_are_valid(problems: list[Problem]) -> None:
    for problem in problems:
        assert problem.difficulty in CANONICAL_DIFFICULTIES, (
            f"Problem {problem.id!r} has invalid difficulty {problem.difficulty!r}"
        )


def test_all_hints_are_in_correct_order(problems: list[Problem]) -> None:
    for problem in problems:
        levels = [h.level for h in problem.hints]
        assert levels == HINT_LEVELS_IN_ORDER, (
            f"Problem {problem.id!r} hints are {levels}, expected {HINT_LEVELS_IN_ORDER}"
        )


def test_all_problems_have_optimal_complexities(problems: list[Problem]) -> None:
    for problem in problems:
        assert problem.optimal_time_complexity, (
            f"Problem {problem.id!r} missing optimal_time_complexity"
        )
        assert problem.optimal_space_complexity, (
            f"Problem {problem.id!r} missing optimal_space_complexity"
        )


def test_all_starter_codes_parse_with_one_top_level_function(problems: list[Problem]) -> None:
    for problem in problems:
        try:
            tree = ast.parse(problem.starter_code)
        except SyntaxError as e:
            pytest.fail(f"Problem {problem.id!r} starter_code has SyntaxError: {e}")
        top_level_fns = [
            node for node in tree.body if isinstance(node, ast.FunctionDef)
        ]
        assert len(top_level_fns) >= 1, (
            f"Problem {problem.id!r} starter_code has no top-level function"
        )


def test_all_param_types_are_registered(problems: list[Problem]) -> None:
    for problem in problems:
        for param, type_name in problem.param_types.items():
            assert type_name in TYPE_REGISTRY, (
                f"Problem {problem.id!r} param {param!r} references "
                f"unregistered type {type_name!r}"
            )
        if problem.return_type is not None:
            assert problem.return_type in TYPE_REGISTRY, (
                f"Problem {problem.id!r} return_type {problem.return_type!r} is not registered"
            )


# --- Per-topic tier coverage (Phase 9 completion gate) ---

def test_each_topic_has_easy_medium_and_hard(problems: list[Problem]) -> None:
    from collections import defaultdict
    topic_difficulties: dict[str, set[str]] = defaultdict(set)
    for problem in problems:
        topic_difficulties[problem.topic].add(problem.difficulty)
    for topic in CANONICAL_TOPICS:
        if topic not in topic_difficulties:
            pytest.fail(f"Topic {topic!r} has no problems at all")
        missing = {"easy", "medium", "hard"} - topic_difficulties[topic]
        assert not missing, (
            f"Topic {topic!r} is missing difficulty tiers: {missing}"
        )
