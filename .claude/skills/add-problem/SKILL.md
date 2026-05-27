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

**Custom types are limited to `ListNode` and `TreeNode`** (registered in `src/verifier/type_registry.py`). If the problem needs a different custom type, you must first add a `TypeSpec` (class + builder + serializer) to `TYPE_REGISTRY` there — do not reference an unregistered type.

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
4. Confirm the loaded `id` appears in the printed list and tests pass before reporting done.
