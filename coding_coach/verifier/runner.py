from __future__ import annotations

import ast
import json
from typing import Any

from coding_coach.coach.models import Problem, TestCase, TestResult, TestResults
from coding_coach.verifier.sandbox import execute_code
from coding_coach.verifier.type_registry import TYPE_REGISTRY

TIMEOUT_MESSAGE: str = "Your solution timed out (>5s). Consider a more efficient approach."


def _extract_function_name(starter_code: str) -> str:
    tree = ast.parse(starter_code)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            return node.name
    raise ValueError("No top-level function definition found in starter_code")


def _compare_outputs(actual: Any, expected: Any, unordered: bool) -> bool:
    if unordered and isinstance(expected, list) and isinstance(actual, list):
        return sorted(actual) == sorted(expected)
    return actual == expected


def _build_harness(
    user_code: str,
    test_case: TestCase,
    problem: Problem,
    fn_name: str,
) -> str:
    lines: list[str] = [
        "import json as _json",
        "import sys as _sys",
        "",
    ]

    needed_types: set[str] = set(problem.param_types.values())
    if problem.return_type and problem.return_type in TYPE_REGISTRY:
        needed_types.add(problem.return_type)

    for type_name in sorted(needed_types):
        spec = TYPE_REGISTRY[type_name]
        lines.append(spec.class_code)
        lines.append(spec.builder_code)
        lines.append(spec.serializer_code)

    lines.append(user_code)
    lines.append("")

    # Embed test inputs using repr() — safe for all JSON-loaded basic types
    lines.append(f"_raw_inputs = {repr(test_case.input)}")
    lines.append("")

    if isinstance(test_case.input, dict):
        call_parts: list[str] = []
        for param_name in test_case.input:
            if param_name in problem.param_types:
                type_name = problem.param_types[param_name]
                call_parts.append(f"{param_name}=_build_{type_name}(_raw_inputs[{param_name!r}])")
            else:
                call_parts.append(f"{param_name}=_raw_inputs[{param_name!r}]")
        call_str = f"{fn_name}({', '.join(call_parts)})"
    else:
        call_str = f"{fn_name}(*_raw_inputs)"

    if problem.return_type and problem.return_type in TYPE_REGISTRY:
        output_expr = f"_serialize_{problem.return_type}(_result)"
    else:
        output_expr = "_result"

    # Redirect user print() to stderr during execution so it doesn't corrupt JSON output
    lines.extend(
        [
            "try:",
            "    _original_stdout = _sys.stdout",
            "    _sys.stdout = _sys.stderr",
            f"    _result = {call_str}",
            "    _sys.stdout = _original_stdout",
            f"    print(_json.dumps({output_expr}))",
            "except Exception as _e:",
            "    try:",
            "        _sys.stdout = _original_stdout",
            "    except NameError:",
            "        pass",
            "    print(",
            '        _json.dumps({"__error__": str(_e), "__type__": type(_e).__name__}),',
            "        file=_sys.stderr,",
            "    )",
            "    _sys.exit(1)",
        ]
    )

    return "\n".join(lines)


def _format_test_results(results: TestResults) -> str:
    if results.error:
        return f"## Test Results\n\n❌ {results.error}"

    total = results.passed + results.failed
    status = "✅" if results.failed == 0 else "❌"
    lines = [f"## Test Results\n\n{status} **{results.passed}/{total} tests passed**\n"]

    for result in results.tests:
        label = result.test_case.description
        if result.passed:
            lines.append(f"- ✓ {label}")
        elif result.test_case.is_hidden:
            lines.append("- ✗ Hidden test failed")
        elif result.error:
            lines.append(f"- ✗ {label}: {result.error}")
        else:
            lines.append(f"- ✗ {label}")
            lines.append(f"  - Expected: `{result.test_case.expected_output}`")
            lines.append(f"  - Got: `{result.actual_output}`")

    return "\n".join(lines)


def run_tests(user_code: str, problem: Problem) -> TestResults:
    try:
        ast.parse(user_code)
    except SyntaxError as e:
        line_info = f" on line {e.lineno}" if e.lineno else ""
        return TestResults(
            passed=0,
            failed=len(problem.test_cases),
            tests=[],
            error=f"Syntax error{line_info}: {e.msg}",
        )

    fn_name = _extract_function_name(problem.starter_code)
    results: list[TestResult] = []

    for test_case in problem.test_cases:
        harness = _build_harness(user_code, test_case, problem, fn_name)
        sandbox_result = execute_code(harness)

        if sandbox_result.timed_out:
            results.append(
                TestResult(
                    test_case=test_case,
                    passed=False,
                    actual_output=None,
                    error=TIMEOUT_MESSAGE,
                    duration_ms=sandbox_result.duration_ms,
                )
            )
            continue

        if sandbox_result.exit_code != 0:
            results.append(
                TestResult(
                    test_case=test_case,
                    passed=False,
                    actual_output=None,
                    error=sandbox_result.stderr.strip() or "Runtime error",
                    duration_ms=sandbox_result.duration_ms,
                )
            )
            continue

        try:
            actual = json.loads(sandbox_result.stdout.strip())
        except json.JSONDecodeError:
            results.append(
                TestResult(
                    test_case=test_case,
                    passed=False,
                    actual_output=None,
                    error=f"Could not parse output: {sandbox_result.stdout.strip()!r}",
                    duration_ms=sandbox_result.duration_ms,
                )
            )
            continue

        passed = _compare_outputs(actual, test_case.expected_output, problem.unordered_output)
        results.append(
            TestResult(
                test_case=test_case,
                passed=passed,
                actual_output=actual,
                error=None,
                duration_ms=sandbox_result.duration_ms,
            )
        )

    passed_count = sum(1 for r in results if r.passed)
    return TestResults(
        passed=passed_count,
        failed=len(results) - passed_count,
        tests=results,
    )
