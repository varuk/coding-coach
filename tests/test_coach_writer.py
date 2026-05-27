from __future__ import annotations

from pathlib import Path

import pytest

from coding_coach.coach.coach_writer import (
    STATUS_ICONS,
    _format_hints_section,
    _format_problem_section,
    _format_results_section,
    _format_status_section,
    update_coach_md,
)
from coding_coach.coach.models import Hint, Problem, TestCase
from coding_coach.coach.workspace import COACH_MD_FILENAME


@pytest.fixture
def sample_problem() -> Problem:
    return Problem(
        id="two-sum",
        title="Two Sum",
        topic="arrays",
        difficulty="easy",
        description="Return indices of two numbers that add up to target.",
        starter_code="def two_sum(nums: list[int], target: int) -> list[int]:\n    pass",
        test_cases=[
            TestCase(
                input={"nums": [2, 7], "target": 9},
                expected_output=[0, 1],
                is_hidden=False,
                description="Basic case",
            )
        ],
        time_limit_minutes=20,
        hints=[
            Hint(level="NUDGE", text="What gives O(1) lookup?"),
            Hint(level="TECHNIQUE", text="Use a hash map."),
            Hint(level="PSEUDOCODE", text="1. Create map. 2. Check complement."),
        ],
    )


class TestFormatProblemSection:
    def test_contains_title(self, sample_problem: Problem) -> None:
        assert sample_problem.title in _format_problem_section(sample_problem)

    def test_difficulty_is_uppercased(self, sample_problem: Problem) -> None:
        assert sample_problem.difficulty.upper() in _format_problem_section(sample_problem)

    def test_contains_topic(self, sample_problem: Problem) -> None:
        assert sample_problem.topic in _format_problem_section(sample_problem)

    def test_contains_description(self, sample_problem: Problem) -> None:
        assert sample_problem.description in _format_problem_section(sample_problem)

    def test_contains_time_limit(self, sample_problem: Problem) -> None:
        assert str(sample_problem.time_limit_minutes) in _format_problem_section(sample_problem)


class TestFormatHintsSection:
    def test_empty_hints_shows_placeholder(self) -> None:
        assert "No hints used yet" in _format_hints_section([])

    def test_single_hint_appears(self) -> None:
        assert "Think about hash maps." in _format_hints_section(["Think about hash maps."])

    def test_hints_are_numbered(self) -> None:
        section = _format_hints_section(["First", "Second"])
        assert "Hint 1" in section
        assert "Hint 2" in section

    def test_all_hints_present(self) -> None:
        hints = ["Alpha", "Beta", "Gamma"]
        section = _format_hints_section(hints)
        for hint in hints:
            assert hint in section


class TestFormatResultsSection:
    def test_none_shows_placeholder(self) -> None:
        assert "No submission yet" in _format_results_section(None)

    def test_results_string_included(self) -> None:
        results = "12/12 tests passed"
        assert results in _format_results_section(results)


class TestFormatStatusSection:
    @pytest.mark.parametrize(
        "status", ["PRESENTING", "CODING", "HINTING", "TESTING", "REVIEWING", "COMPLETE"]
    )
    def test_known_status_shows_correct_icon(self, status: str) -> None:
        section = _format_status_section(status)
        assert STATUS_ICONS[status] in section
        assert status in section

    def test_unknown_status_still_includes_label(self) -> None:
        section = _format_status_section("UNKNOWN_STATE")
        assert "UNKNOWN_STATE" in section


class TestUpdateCoachMd:
    def test_creates_coach_md_file(self, sample_problem: Problem, tmp_path: Path) -> None:
        update_coach_md(tmp_path, sample_problem, [], None, "CODING")
        assert (tmp_path / COACH_MD_FILENAME).is_file()

    def test_file_contains_problem_title(self, sample_problem: Problem, tmp_path: Path) -> None:
        update_coach_md(tmp_path, sample_problem, [], None, "CODING")
        content = (tmp_path / COACH_MD_FILENAME).read_text(encoding="utf-8")
        assert sample_problem.title in content

    def test_file_contains_hint_text(self, sample_problem: Problem, tmp_path: Path) -> None:
        update_coach_md(tmp_path, sample_problem, ["Use a hash map."], None, "HINTING")
        content = (tmp_path / COACH_MD_FILENAME).read_text(encoding="utf-8")
        assert "Use a hash map." in content

    def test_file_contains_test_results(self, sample_problem: Problem, tmp_path: Path) -> None:
        update_coach_md(tmp_path, sample_problem, [], "8/8 passed", "REVIEWING")
        content = (tmp_path / COACH_MD_FILENAME).read_text(encoding="utf-8")
        assert "8/8 passed" in content

    def test_second_call_overwrites_first(self, sample_problem: Problem, tmp_path: Path) -> None:
        update_coach_md(tmp_path, sample_problem, [], None, "CODING")
        update_coach_md(tmp_path, sample_problem, ["New hint"], "1/1 passed", "COMPLETE")
        content = (tmp_path / COACH_MD_FILENAME).read_text(encoding="utf-8")
        assert "New hint" in content
        assert "1/1 passed" in content


class TestTimerDisplay:
    def test_no_elapsed_omits_timer_text(self, sample_problem: Problem) -> None:
        section = _format_problem_section(sample_problem, elapsed_seconds=None)
        assert "Elapsed" not in section
        assert "Remaining" not in section

    def test_elapsed_shows_minutes(self, sample_problem: Problem) -> None:
        section = _format_problem_section(sample_problem, elapsed_seconds=65.0)
        assert "Elapsed" in section
        assert "1m" in section

    def test_remaining_computed_correctly(self, sample_problem: Problem) -> None:
        # time_limit_minutes=20, elapsed=65s → 1m elapsed, 19m remaining
        section = _format_problem_section(sample_problem, elapsed_seconds=65.0)
        assert "19m" in section

    def test_remaining_never_negative(self, sample_problem: Problem) -> None:
        # elapsed > limit
        section = _format_problem_section(sample_problem, elapsed_seconds=9999.0)
        assert "0m" in section  # remaining clamped to 0

    def test_update_coach_md_passes_elapsed(self, sample_problem: Problem, tmp_path: Path) -> None:
        update_coach_md(tmp_path, sample_problem, [], None, "CODING", elapsed_seconds=65.0)
        content = (tmp_path / COACH_MD_FILENAME).read_text(encoding="utf-8")
        assert "Elapsed" in content
