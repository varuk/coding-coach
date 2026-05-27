from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from coding_coach.coach.models import Hint, Problem, TestCase
from coding_coach.coach.workspace import (
    COACH_MD_FILENAME,
    MAGIC_COMMANDS_HEADER,
    SOLUTION_FILENAME,
    _build_initial_coach_md,
    _make_session_id,
    build_solution_file,
    create_workspace,
)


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


class TestMakeSessionId:
    def test_returns_12_character_string(self) -> None:
        assert len(_make_session_id()) == 12

    def test_returns_hex_string(self) -> None:
        int(_make_session_id(), 16)  # raises ValueError if not valid hex

    def test_each_call_is_unique(self) -> None:
        ids = {_make_session_id() for _ in range(50)}
        assert len(ids) == 50


class TestBuildStarterCode:
    def test_contains_magic_commands_header(self, sample_problem: Problem) -> None:
        assert MAGIC_COMMANDS_HEADER in build_solution_file(sample_problem)

    def test_contains_problem_starter_code(self, sample_problem: Problem) -> None:
        assert sample_problem.starter_code in build_solution_file(sample_problem)

    def test_header_precedes_starter_code(self, sample_problem: Problem) -> None:
        code = build_solution_file(sample_problem)
        assert code.index(MAGIC_COMMANDS_HEADER) < code.index(sample_problem.starter_code)

    def test_ends_with_newline(self, sample_problem: Problem) -> None:
        assert build_solution_file(sample_problem).endswith("\n")


class TestBuildInitialCoachMd:
    def test_contains_problem_title(self, sample_problem: Problem) -> None:
        assert sample_problem.title in _build_initial_coach_md(sample_problem)

    def test_contains_difficulty_uppercased(self, sample_problem: Problem) -> None:
        assert sample_problem.difficulty.upper() in _build_initial_coach_md(sample_problem)

    def test_contains_topic(self, sample_problem: Problem) -> None:
        assert sample_problem.topic in _build_initial_coach_md(sample_problem)

    def test_contains_description(self, sample_problem: Problem) -> None:
        assert sample_problem.description in _build_initial_coach_md(sample_problem)

    def test_contains_time_limit(self, sample_problem: Problem) -> None:
        assert str(sample_problem.time_limit_minutes) in _build_initial_coach_md(sample_problem)


class TestCreateWorkspace:
    def test_returns_path(self, sample_problem: Problem, tmp_path: Path) -> None:
        with patch("coding_coach.coach.workspace.SESSIONS_BASE_DIR", tmp_path):
            workspace = create_workspace(sample_problem)
        assert isinstance(workspace, Path)

    def test_workspace_directory_exists(self, sample_problem: Problem, tmp_path: Path) -> None:
        with patch("coding_coach.coach.workspace.SESSIONS_BASE_DIR", tmp_path):
            workspace = create_workspace(sample_problem)
        assert workspace.is_dir()

    def test_solution_py_created(self, sample_problem: Problem, tmp_path: Path) -> None:
        with patch("coding_coach.coach.workspace.SESSIONS_BASE_DIR", tmp_path):
            workspace = create_workspace(sample_problem)
        assert (workspace / SOLUTION_FILENAME).is_file()

    def test_coach_md_created(self, sample_problem: Problem, tmp_path: Path) -> None:
        with patch("coding_coach.coach.workspace.SESSIONS_BASE_DIR", tmp_path):
            workspace = create_workspace(sample_problem)
        assert (workspace / COACH_MD_FILENAME).is_file()

    def test_solution_py_contains_starter_code(
        self, sample_problem: Problem, tmp_path: Path
    ) -> None:
        with patch("coding_coach.coach.workspace.SESSIONS_BASE_DIR", tmp_path):
            workspace = create_workspace(sample_problem)
        content = (workspace / SOLUTION_FILENAME).read_text(encoding="utf-8")
        assert sample_problem.starter_code in content

    def test_coach_md_contains_problem_title(self, sample_problem: Problem, tmp_path: Path) -> None:
        with patch("coding_coach.coach.workspace.SESSIONS_BASE_DIR", tmp_path):
            workspace = create_workspace(sample_problem)
        content = (workspace / COACH_MD_FILENAME).read_text(encoding="utf-8")
        assert sample_problem.title in content

    def test_each_workspace_has_unique_path(self, sample_problem: Problem, tmp_path: Path) -> None:
        with patch("coding_coach.coach.workspace.SESSIONS_BASE_DIR", tmp_path):
            path1 = create_workspace(sample_problem)
            path2 = create_workspace(sample_problem)
        assert path1 != path2
