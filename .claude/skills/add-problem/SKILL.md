---
name: add-problem
description: Add a new coding problem to src/problems/problems.json with the correct schema, graduated hints, and test coverage. Use when adding, authoring, or scaffolding a problem for the problem bank.
---

# Add a problem to the bank

Appends a well-formed problem to `src/problems/problems.json` (a single JSON array) and validates it. Follow every step — the loader (`src/problems/bank.py`) and verifier are strict about shape.

## 1. Gather the definition

Ask the user for anything missing: title, topic, difficulty, problem statement (with ≥2 examples), the function signature, and the optimal time/space complexity. Derive a kebab-case `id` from the title (e.g. "Two Sum" → `two-sum`) and confirm it is unique against existing `id`s.

## 2. Required fields

| Field | Type | Rule |
|---|---|---|
| `id` | str | Unique, kebab-case |
| `title` | str | Human-readable |
| `topic` | str | Must be one of the topics below |
| `difficulty` | str | `"easy"`, `"medium"`, or `"hard"` |
| `description` | str | Problem statement + ≥2 worked examples (use `\n` for newlines) |
| `starter_code` | str | Function signature with type hints; body is `pass`. Include any helper class (e.g. `ListNode`) the signature needs. |
| `time_limit_minutes` | int | Typically 20–25 |
| `hints` | list | **Exactly 3** — see step 4 |
| `test_cases` | list | **≥8** — see step 5 |
| `optimal_time_complexity` | str | e.g. `"O(n)"` — required; the complexity analyzer compares against it |
| `optimal_space_complexity` | str | e.g. `"O(1)"` — required |

**Valid topics:** `arrays`, `linked-lists`, `trees`, `graphs`, `dynamic-programming`, `stacks-queues`, `sorting-searching`.

## 3. Optional fields (include only when needed)

- `param_types`: `{"paramName": "TypeName"}` — when a parameter is a custom type, not a primitive/list. Test-case `input` for that param is given as the array form the builder accepts.
- `return_type`: `"TypeName"` — when the function returns a custom type.
- `unordered_output`: `true` — when any valid ordering of the output is correct (e.g. Two Sum indices).

**Registered custom types: `ListNode`, `TreeNode`, `GraphNode`** (in `src/verifier/type_registry.py`). Adding a new type requires a `TypeSpec` entry there first.

## 3a. Graph and grid representation

Most graph/grid problems need **no custom type**:
- **Adjacency list** (`graph: list[list[int]]` where `graph[i]` lists node `i`'s neighbors): plain `list[list[int]]` — no `param_types` entry. JSON round-trips fine.
- **Edge list** (`n: int, edges: list[list[int]]`): same — no custom type.
- **2D grid / matrix** (`grid: list[list[int]]` or `list[list[str]]`): same.
- **Object graph** (clone-graph style, where the signature receives/returns a `GraphNode`): use `param_types: {"node": "GraphNode"}` and `return_type: "GraphNode"`. The builder takes an adjacency list where `adj[i]` contains 1-based `val` values of node `i+1`'s neighbors (e.g. `adj = [[2, 4], [1, 3]]` means node 1's neighbors are nodes 2 and 4).

Prefer **deterministic output** (return an int, bool, or sorted list) to avoid unordered comparison issues with nested lists.

## 3b. Per-topic difficulty coverage (MANDATORY)

Every canonical topic must have **at least one easy, one medium, and one hard** problem. Before authoring, check which tiers are missing: `test_each_topic_has_easy_medium_and_hard` in `tests/test_bank.py` fails until all tiers are filled. Fill the most-needed tier first.

## 3c. Input size and recursion constraints (sandbox limits)

The sandbox enforces: 5-second timeout, 256 MB memory, Python's default ~1000-frame recursion limit.

- For recursive reference solutions (e.g. tree DFS): keep test-case inputs shallow enough that recursion depth stays under ~500 frames. For deep inputs (linked lists with 1000+ nodes, deep trees), prefer an **iterative** reference solution.
- Cap large hidden test inputs so the optimal solution finishes comfortably in 1 second.

## 3d. Reference solution requirement (CI gate)

Every problem added to `problems.json` **must** have a corresponding entry in `tests/reference_solutions.py` (`REFERENCE_SOLUTIONS` dict) added in the **same commit**. `test_all_problems_have_reference_solutions` in `tests/test_problem_correctness.py` fails otherwise.

After adding the reference solution, run:
```bash
pytest tests/test_problem_correctness.py -k "<new-problem-id>" -v
```
to confirm all expected outputs are correct before committing.

## 4. Hints — exactly 3, Socratic escalation

These are the free, pre-baked hints (requests 1–3). The LLM only runs for hints 4–5, so these three must stand on their own.

1. `{"level": "NUDGE", "text": "..."}` — a guiding question, no technique named.
2. `{"level": "TECHNIQUE", "text": "..."}` — names the approach/data structure.
3. `{"level": "PSEUDOCODE", "text": "..."}` — numbered high-level steps, **no runnable code or variable assignments in Python syntax**.

None may contain a code block. See `src/hints/CLAUDE.md` for the full anti-pattern list.

## 5. Test cases — ≥8, with edge + hidden coverage

Each: `{"input": {<param>: <value>, ...}, "expected_output": <value>, "is_hidden": <bool>, "description": "..."}`.

- `input` is a dict keyed by parameter name (custom-type params use the array form).
- Cover: the examples from the description, edge cases (empty, single element, max constraint, negatives, duplicates), and at least 3–4 `is_hidden: true` cases.

## 6. Insert and validate

1. Edit `problems.json`: add the object as the last element of the array (insert a comma after the previous closing `}` and before the final `]`). Keep it valid JSON — no trailing comma, no comments.
2. Confirm it loads and the JSON is valid:
   ```bash
   source .venv/bin/activate
   python3 -c "from src.problems.bank import ProblemBank; b=ProblemBank(); print(sorted(p.id for p in b.load_problems()))"
   ```
3. Run the bank tests:
   ```bash
   pytest tests/test_bank.py -q
   ```
4. Run the correctness harness:
   ```bash
   pytest tests/test_problem_correctness.py -q
   ```
5. Confirm the loaded `id` appears in the printed list and all tests pass before reporting done.
