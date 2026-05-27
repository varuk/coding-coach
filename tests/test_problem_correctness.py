from __future__ import annotations

import pytest

from coding_coach.problems.bank import ProblemBank
from coding_coach.verifier.runner import run_tests
from tests.reference_solutions import REFERENCE_SOLUTIONS


@pytest.fixture(scope="module")
def bank() -> ProblemBank:
    return ProblemBank()


def test_all_problems_have_reference_solutions(bank: ProblemBank) -> None:
    problems = bank.load_problems()
    missing = [p.id for p in problems if p.id not in REFERENCE_SOLUTIONS]
    assert not missing, f"Problems missing reference solutions: {missing}"


@pytest.mark.parametrize("problem_id", sorted(REFERENCE_SOLUTIONS.keys()))
def test_reference_solution_passes_all_tests(problem_id: str, bank: ProblemBank) -> None:
    problem = bank.get_problem_by_id(problem_id)
    if problem is None:
        pytest.skip(f"Problem {problem_id!r} not yet in bank")
    solution = REFERENCE_SOLUTIONS[problem_id]
    results = run_tests(solution, problem)
    assert results.error is None, f"{problem_id}: error={results.error}"
    assert results.failed == 0, (
        f"{problem_id}: {results.failed}/{results.passed + results.failed} tests failed\n"
        + "\n".join(
            f"  [{r.test_case.description}] expected={r.test_case.expected_output!r} "
            f"got={r.actual_output!r} err={r.error!r}"
            for r in results.tests
            if not r.passed
        )
    )
