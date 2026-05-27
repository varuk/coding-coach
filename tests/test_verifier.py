from __future__ import annotations

import pytest

from src.coach.models import Hint, Problem, TestCase
from src.problems.bank import ProblemBank
from src.verifier.runner import _build_harness, _extract_function_name, run_tests
from src.verifier.sandbox import execute_code


def _make_graph_problem() -> Problem:
    """Inline clone-graph problem fixture (independent of the bank)."""
    return Problem(
        id="test-clone-graph",
        title="Clone Graph",
        topic="graphs",
        difficulty="medium",
        description="Clone a graph.",
        starter_code="def cloneGraph(node): pass",
        time_limit_minutes=20,
        hints=[
            Hint(level="NUDGE", text="Think about BFS."),
            Hint(level="TECHNIQUE", text="Use a hash map."),
            Hint(level="PSEUDOCODE", text="1. BFS\n2. Clone"),
        ],
        param_types={"node": "GraphNode"},
        return_type="GraphNode",
        test_cases=[
            # 2-node cycle: node 1 <-> node 2; adj[0]=[2], adj[1]=[1]
            TestCase(
                input={"node": [[2], [1]]},
                expected_output=[[1], [0]],
                is_hidden=False,
                description="Two-node cycle",
            ),
            # 4-node cycle: 1-2-3-4-1
            TestCase(
                input={"node": [[2], [1, 3], [2, 4], [3]]},
                expected_output=[[1], [0, 2], [1, 3], [2]],
                is_hidden=False,
                description="Four-node path",
            ),
            # Single node, no neighbors
            TestCase(
                input={"node": [[]]},
                expected_output=[[]],
                is_hidden=True,
                description="Single node",
            ),
        ],
    )


def _make_adjacency_list_problem() -> Problem:
    """Inline problem: count nodes from adjacency list (list[list[int]], no custom type)."""
    return Problem(
        id="test-count-nodes",
        title="Count Nodes",
        topic="graphs",
        difficulty="easy",
        description="Return the number of nodes.",
        starter_code="def count_nodes(graph): pass",
        time_limit_minutes=10,
        hints=[
            Hint(level="NUDGE", text="Count."),
            Hint(level="TECHNIQUE", text="len()."),
            Hint(level="PSEUDOCODE", text="1. return len(graph)"),
        ],
        test_cases=[
            TestCase(
                input={"graph": [[1, 2], [0, 2], [0, 1]]},
                expected_output=3,
                is_hidden=False,
                description="Three nodes",
            ),
            TestCase(
                input={"graph": []},
                expected_output=0,
                is_hidden=False,
                description="Empty graph",
            ),
        ],
    )


# ─── Fixtures ────────────────────────────────────────────────────────────────


@pytest.fixture()
def two_sum_problem():
    return ProblemBank().get_problem_by_id("two-sum")


@pytest.fixture()
def linked_list_problem():
    return ProblemBank().get_problem_by_id("reverse-linked-list")


@pytest.fixture()
def tree_problem():
    return ProblemBank().get_problem_by_id("max-depth-binary-tree")


# ─── Sandbox ─────────────────────────────────────────────────────────────────


class TestExecuteCode:
    def test_runs_simple_code_and_captures_stdout(self) -> None:
        result = execute_code("print('hello')")
        assert result.stdout.strip() == "hello"
        assert result.exit_code == 0
        assert not result.timed_out

    def test_captures_stderr(self) -> None:
        result = execute_code("import sys; sys.stderr.write('err')")
        assert "err" in result.stderr

    def test_timeout_enforced(self) -> None:
        result = execute_code("while True: pass", timeout=1)
        assert result.timed_out
        assert result.exit_code == -1

    def test_nonzero_exit_code_on_unhandled_exception(self) -> None:
        result = execute_code("raise RuntimeError('boom')")
        assert result.exit_code != 0

    def test_never_uses_shell_injection(self) -> None:
        result = execute_code("print('$(echo injected)')")
        assert result.stdout.strip() == "$(echo injected)"

    def test_duration_ms_populated(self) -> None:
        result = execute_code("pass")
        assert result.duration_ms >= 0

    def test_temp_file_removed_after_execution(self, tmp_path, monkeypatch) -> None:
        import tempfile
        created: list[str] = []
        original_ntf = tempfile.NamedTemporaryFile

        def tracking_ntf(*args, **kwargs):
            f = original_ntf(*args, **kwargs)
            created.append(f.name)
            return f

        monkeypatch.setattr(tempfile, "NamedTemporaryFile", tracking_ntf)
        execute_code("pass")
        from pathlib import Path

        assert not any(Path(p).exists() for p in created)


# ─── ExtractFunctionName ──────────────────────────────────────────────────────


class TestExtractFunctionName:
    def test_simple_function(self) -> None:
        assert _extract_function_name("def two_sum(nums, target): pass") == "two_sum"

    def test_ignores_class_methods_returns_top_level(self) -> None:
        code = (
            "class ListNode:\n"
            "    def __init__(self): pass\n"
            "\n"
            "def reverse_list(head): pass\n"
        )
        assert _extract_function_name(code) == "reverse_list"

    def test_raises_when_no_function(self) -> None:
        with pytest.raises(ValueError, match="No top-level function"):
            _extract_function_name("x = 1")


# ─── RunTests — plain types ───────────────────────────────────────────────────


class TestRunTestsPlain:
    def test_syntax_error_returns_error_without_subprocess(self, two_sum_problem) -> None:
        results = run_tests("def foo(: pass", two_sum_problem)
        assert results.error is not None
        assert "Syntax error" in results.error
        assert results.passed == 0
        assert results.tests == []

    def test_correct_solution_all_pass(self, two_sum_problem) -> None:
        solution = (
            "def two_sum(nums: list[int], target: int) -> list[int]:\n"
            "    seen = {}\n"
            "    for i, num in enumerate(nums):\n"
            "        complement = target - num\n"
            "        if complement in seen:\n"
            "            return [seen[complement], i]\n"
            "        seen[num] = i\n"
            "    return []\n"
        )
        results = run_tests(solution, two_sum_problem)
        assert results.error is None
        assert results.failed == 0
        assert results.passed == len(two_sum_problem.test_cases)

    def test_wrong_solution_produces_failures(self, two_sum_problem) -> None:
        solution = "def two_sum(nums, target): return [0, 1]"
        results = run_tests(solution, two_sum_problem)
        assert results.error is None
        assert results.failed > 0

    def test_unordered_output_accepts_reversed_indices(self, two_sum_problem) -> None:
        # Returns indices in opposite order — should still pass because unordered_output=True
        solution = (
            "def two_sum(nums: list[int], target: int) -> list[int]:\n"
            "    seen = {}\n"
            "    for i, num in enumerate(nums):\n"
            "        complement = target - num\n"
            "        if complement in seen:\n"
            "            return [i, seen[complement]]\n"
            "        seen[num] = i\n"
            "    return []\n"
        )
        results = run_tests(solution, two_sum_problem)
        assert results.error is None
        assert results.failed == 0

    def test_timeout_produces_failure_with_message(self, two_sum_problem) -> None:
        solution = "def two_sum(nums, target):\n    while True: pass"
        results = run_tests(solution, two_sum_problem)
        assert results.failed > 0
        timed_out = [r for r in results.tests if r.error and "timed out" in r.error]
        assert len(timed_out) > 0

    def test_runtime_error_produces_failure(self, two_sum_problem) -> None:
        solution = "def two_sum(nums, target): raise ValueError('oops')"
        results = run_tests(solution, two_sum_problem)
        assert results.failed > 0
        assert all(r.error is not None for r in results.tests if not r.passed)

    def test_hidden_tests_tracked_separately(self, two_sum_problem) -> None:
        solution = "def two_sum(nums, target): return [0, 1]"
        results = run_tests(solution, two_sum_problem)
        hidden_in_problem = sum(1 for tc in two_sum_problem.test_cases if tc.is_hidden)
        hidden_in_results = sum(1 for r in results.tests if r.test_case.is_hidden)
        assert hidden_in_results == hidden_in_problem

    def test_user_print_does_not_corrupt_output(self, two_sum_problem) -> None:
        solution = (
            "def two_sum(nums, target):\n"
            "    print('debug output')\n"
            "    seen = {}\n"
            "    for i, num in enumerate(nums):\n"
            "        complement = target - num\n"
            "        if complement in seen:\n"
            "            return [seen[complement], i]\n"
            "        seen[num] = i\n"
            "    return []\n"
        )
        results = run_tests(solution, two_sum_problem)
        assert results.error is None
        assert results.failed == 0

    def test_list_of_lists_passthrough(self) -> None:
        problem = _make_adjacency_list_problem()
        solution = "def count_nodes(graph): return len(graph)"
        results = run_tests(solution, problem)
        assert results.error is None
        assert results.failed == 0


# ─── RunTests — complex types ─────────────────────────────────────────────────


class TestRunTestsComplexTypes:
    def test_listnode_correct_solution_all_pass(self, linked_list_problem) -> None:
        solution = (
            "from typing import Optional\n"
            "\n"
            "class ListNode:\n"
            "    def __init__(self, val=0, next=None):\n"
            "        self.val = val\n"
            "        self.next = next\n"
            "\n"
            "def reverse_list(head: Optional[ListNode]) -> Optional[ListNode]:\n"
            "    prev = None\n"
            "    curr = head\n"
            "    while curr:\n"
            "        next_node = curr.next\n"
            "        curr.next = prev\n"
            "        prev = curr\n"
            "        curr = next_node\n"
            "    return prev\n"
        )
        results = run_tests(solution, linked_list_problem)
        assert results.error is None
        assert results.failed == 0

    def test_listnode_wrong_solution_fails(self, linked_list_problem) -> None:
        solution = (
            "from typing import Optional\n"
            "\n"
            "class ListNode:\n"
            "    def __init__(self, val=0, next=None):\n"
            "        self.val = val\n"
            "        self.next = next\n"
            "\n"
            "def reverse_list(head: Optional[ListNode]) -> Optional[ListNode]:\n"
            "    return head\n"
        )
        results = run_tests(solution, linked_list_problem)
        assert results.error is None
        # Most test cases should fail (only single-node and empty pass)
        multi_node_failures = [
            r for r in results.tests
            if not r.passed and isinstance(r.test_case.input.get("head"), list)
            and len(r.test_case.input["head"]) > 1
        ]
        assert len(multi_node_failures) > 0

    def test_treenode_correct_solution_visible_tests_pass(self, tree_problem) -> None:
        solution = (
            "from typing import Optional\n"
            "\n"
            "class TreeNode:\n"
            "    def __init__(self, val=0, left=None, right=None):\n"
            "        self.val = val\n"
            "        self.left = left\n"
            "        self.right = right\n"
            "\n"
            "def max_depth(root: Optional[TreeNode]) -> int:\n"
            "    if root is None:\n"
            "        return 0\n"
            "    return 1 + max(max_depth(root.left), max_depth(root.right))\n"
        )
        results = run_tests(solution, tree_problem)
        assert results.error is None
        visible = [r for r in results.tests if not r.test_case.is_hidden]
        assert all(r.passed for r in visible)

    def test_treenode_empty_input_returns_none(self, tree_problem) -> None:
        solution = (
            "from typing import Optional\n"
            "\n"
            "class TreeNode:\n"
            "    def __init__(self, val=0, left=None, right=None):\n"
            "        self.val = val\n"
            "        self.left = left\n"
            "        self.right = right\n"
            "\n"
            "def max_depth(root: Optional[TreeNode]) -> int:\n"
            "    if root is None:\n"
            "        return 0\n"
            "    return 1 + max(max_depth(root.left), max_depth(root.right))\n"
        )
        results = run_tests(solution, tree_problem)
        empty_case = next(
            r for r in results.tests if r.test_case.input.get("root") == []
        )
        assert empty_case.passed

    def test_graphnode_correct_solution_all_pass(self) -> None:
        problem = _make_graph_problem()
        solution = (
            "from collections import deque\n"
            "\n"
            "class GraphNode:\n"
            "    def __init__(self, val=0, neighbors=None):\n"
            "        self.val = val\n"
            "        self.neighbors = neighbors if neighbors is not None else []\n"
            "\n"
            "def cloneGraph(node):\n"
            "    if node is None:\n"
            "        return None\n"
            "    clones = {}\n"
            "    queue = deque([node])\n"
            "    clones[node.val] = GraphNode(node.val)\n"
            "    while queue:\n"
            "        curr = queue.popleft()\n"
            "        for nb in curr.neighbors:\n"
            "            if nb.val not in clones:\n"
            "                clones[nb.val] = GraphNode(nb.val)\n"
            "                queue.append(nb)\n"
            "            clones[curr.val].neighbors.append(clones[nb.val])\n"
            "    return clones[node.val]\n"
        )
        results = run_tests(solution, problem)
        assert results.error is None
        assert results.failed == 0

    def test_graphnode_wrong_solution_fails(self) -> None:
        problem = _make_graph_problem()
        # Returns None for all inputs — all non-empty test cases should fail
        solution = (
            "class GraphNode:\n"
            "    def __init__(self, val=0, neighbors=None):\n"
            "        self.val = val\n"
            "        self.neighbors = neighbors if neighbors is not None else []\n"
            "\n"
            "def cloneGraph(node):\n"
            "    return None\n"
        )
        results = run_tests(solution, problem)
        assert results.failed > 0


# ─── BuildHarness ─────────────────────────────────────────────────────────────


class TestBuildHarness:
    def test_harness_includes_type_preamble_for_listnode(self, linked_list_problem) -> None:
        test_case = linked_list_problem.test_cases[0]
        harness = _build_harness("def reverse_list(head): pass", test_case, linked_list_problem, "reverse_list")
        assert "_build_ListNode" in harness
        assert "_serialize_ListNode" in harness

    def test_harness_omits_type_preamble_for_plain_types(self, two_sum_problem) -> None:
        test_case = two_sum_problem.test_cases[0]
        harness = _build_harness("def two_sum(n, t): pass", test_case, two_sum_problem, "two_sum")
        assert "_build_" not in harness
        assert "_serialize_" not in harness

    def test_harness_redirects_stdout_around_call(self, two_sum_problem) -> None:
        test_case = two_sum_problem.test_cases[0]
        harness = _build_harness("def two_sum(n, t): pass", test_case, two_sum_problem, "two_sum")
        assert "_sys.stdout = _sys.stderr" in harness
        assert "_sys.stdout = _original_stdout" in harness
        # The redirect must happen before the actual function call, not just definition
        redirect_pos = harness.index("_sys.stdout = _sys.stderr")
        call_pos = harness.index("_result = two_sum(")
        assert redirect_pos < call_pos
