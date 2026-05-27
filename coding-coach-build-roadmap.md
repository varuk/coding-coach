# Coding Coach — Build Roadmap

A phased plan to build the AI-powered coding interview coach from scratch using Claude Code as your peer programmer.

**Estimated total time:** 3–4 weeks (evenings/weekends)
**Prerequisite:** Python 3.11+, an Anthropic API key, VS Code

---

## Phase 0: Project scaffold
**Goal:** Set up the repo, dependencies, and project structure so everything is wired before you write logic.
**Time:** ~1 hour
**Status:** ✅ COMPLETED

### Tasks

- [x] Create the repo and initialize git
  ```
  mkdir coding-coach && cd coding-coach && git init
  ```
- [x] Set up Python project with pyproject.toml
  - Dependencies: `anthropic`, `watchdog`, `rich`, `click`
  - Dev dependencies: `pytest`, `ruff`
- [x] Create the folder structure:
  ```
  src/
    coach/
      __init__.py
      cli.py              # click CLI entry point
      watcher.py           # file watcher (watchdog)
      orchestrator.py      # main agent loop
      models.py            # dataclasses: Problem, Session, HintLevel
    hints/
      __init__.py
      engine.py            # hint generation sub-agent
    verifier/
      __init__.py
      sandbox.py           # safe code execution
      runner.py            # test case runner
    complexity/
      __init__.py
      analyzer.py          # Big-O analysis sub-agent
    analytics/
      __init__.py
      tracker.py           # session stats + weakness tracking
    problems/
      __init__.py
      bank.py              # problem loading + selection
      problems.json        # starter problem bank (5 problems)
  tests/
  ```
- [x] Create a minimal `cli.py` with click that prints "coding-coach v0.1"
- [x] Verify `pip install -e .` works and `coding-coach --help` runs
- [x] First commit: "scaffold: project structure and dependencies"

### Claude Code prompt
```
Help me set up a Python project called "coding-coach" with pyproject.toml.
It's a CLI tool using click. Dependencies: anthropic, watchdog, rich, click.
Create the folder structure I described. Make the CLI entry point print
a version string. I want to install it with pip install -e .
```

### Milestone
✅ `coding-coach --help` works from terminal — **ACHIEVED**

---

## Phase 1: Data models + problem bank
**Goal:** Define the core data structures and create a small bank of problems with test cases.
**Time:** ~2 hours
**Status:** ✅ COMPLETED

### Tasks

- [x] Define dataclasses in `models.py`:
  - `Problem` — id, title, description, difficulty, topic, starter_code, test_cases, time_limit_minutes, hints (list of 3 progressive hints)
  - `TestCase` — input, expected_output, is_hidden, description
  - `Session` — id, timestamp, problems_attempted, results, total_time
  - `ProblemResult` — problem_id, solved, time_taken, hints_used, attempts, complexity_analysis
  - `HintLevel` — enum: NUDGE, TECHNIQUE, PSEUDOCODE
- [x] Create `problems.json` with 5 hand-crafted problems:
  1. Two Sum (Easy, Arrays)
  2. Reverse Linked List (Medium, Linked Lists)
  3. Valid Parentheses (Easy, Stacks)
  4. Max Depth of Binary Tree (Easy, Trees)
  5. Climbing Stairs (Easy, Dynamic Programming)
- [x] Each problem needs:
  - Clear description with examples
  - Python starter code (function signature + ListNode/TreeNode class if needed)
  - 8–12 test cases (including edge cases: empty input, single element, large input)
  - 3 graduated hints (nudge → technique → pseudocode)
- [x] Write `bank.py`:
  - `load_problems()` — reads problems.json
  - `select_problem(topic, difficulty, history)` — picks an appropriate problem
  - `get_topics()` — returns list of available topics
- [x] Write tests for problem loading and selection
- [x] Commit: "feat: data models and problem bank with 5 problems"

### Claude Code prompt
```
I'm building a coding interview coach. Help me define Python dataclasses
for Problem, TestCase, Session, and ProblemResult in models.py.
Then help me create a problems.json with 5 well-crafted problems
(Two Sum, Reverse Linked List, Valid Parentheses, Max Depth Binary Tree,
Climbing Stairs). Each needs a description, starter code, 10+ test cases,
and 3 graduated hints (vague → specific → pseudocode).
```

### Milestone
✅ You can load problems and pick one by topic from Python.

---

## Phase 2: File watcher + workspace manager
**Goal:** The core mechanic — watch a file for saves and detect magic comments.
**Time:** ~3 hours
**Concepts learned:** File system events, watchdog library, diffing
**Status:** ✅ COMPLETED

### Tasks

- [x] Write `workspace.py`:
  - `create_workspace(problem)` — creates a temp session folder
  - Generates `solution.py` with starter code + command comments at top
  - Generates `COACH.md` with problem description formatted as markdown
  - Returns the workspace path
- [x] Write `watcher.py` using `watchdog`:
  - Watch `solution.py` for modifications
  - On each save:
    - Read the new file content
    - Diff against the previous version (use `difflib`)
    - Check for magic comments: `# :hint`, `# :submit`, `# :next`, `# :end`, `# :solution`
    - If magic comment found → strip it from the file and trigger the action
    - If no magic comment → pass the diff to the orchestrator
  - Track time since last meaningful change (for auto-hint)
- [x] Write `coach_writer.py`:
  - `update_coach_md(workspace_path, problem, hints, test_results, status)` — rewrites COACH.md
  - Uses markdown formatting with emoji status indicators
  - Problem description at top, hints/results/status sections below
- [x] Write `editor.py`:
  - `open_editor(workspace_path, editor="code")` — opens VS Code with both files
  - Non-blocking via `subprocess.Popen`
- [x] Integration test: create workspace → modify solution.py → verify watcher fires
- [x] Commit: "feat: file watcher, workspace manager, and editor launcher"

### Claude Code prompt
```
Help me build a file watcher using Python's watchdog library.
It should watch solution.py for changes. On each save, it should:
1. Read the file and diff it against the last version
2. Check for magic comments like # :hint or # :submit
3. Strip magic comments from the file after detecting them
4. Track idle time since last meaningful change
Show me how to set this up as an async-friendly class.
```

### Milestone
✅ You save solution.py → the watcher prints what changed and detects `# :hint`.

---

## Token Efficiency Constraints (applies to all phases)

> These rules are non-negotiable for every phase that touches the Anthropic SDK.
> Violating them makes the tool unaffordable for students.

1. **Pre-baked hints are the default; LLM hints are last resort.**
   Use the 3 hints already in `problems.json` for the first three `:hint` requests.
   Only call the LLM if all 3 pre-baked hints are exhausted AND the student explicitly
   types `:hint` again. Cap LLM-generated hints at 2 per problem max.

2. **All LLM calls must use prompt caching.**
   Structure every API call as: `[system prompt + problem context]` (cacheable prefix) |
   `[current code snapshot]` (dynamic suffix). Use `cache_control: {"type": "ephemeral"}`
   on the cacheable block. The hint engine and complexity analyzer must both follow this pattern.

3. **Complexity analysis runs once, on first successful solve only.**
   Do not call the complexity analyzer on failed attempts, retries, or any `:submit` that
   doesn't result in all tests passing. Cache the result in the session — never re-analyze
   code the student already solved.

---

## Phase 3: Orchestrator — the brain
**Goal:** The central agent loop that decides what to do on each save event.
**Time:** ~3 hours
**Concepts learned:** Agent loop pattern, state machines, token-efficient LLM integration
**Status:** ✅ COMPLETED

### Tasks

- [x] Define session states as an enum in `models.py`:
  - `PRESENTING` → showing the problem
  - `CODING` → user is working
  - `HINTING` → delivering a hint
  - `TESTING` → running test cases
  - `REVIEWING` → showing results
  - `COMPLETE` → problem solved, waiting for next/end
- [x] Write `orchestrator.py`:
  - `Orchestrator` class holds:
    - Current session state
    - Current problem
    - Current code snapshot (single string — not a history list)
    - Diff from starter code (computed fresh each save, not accumulated)
    - Hints delivered so far (count + which levels)
    - Timer info
    - Complexity result cache (set once on first solve, never overwritten)
  - Main method: `on_file_change(new_code, diff, magic_command)`
    - State machine logic:
      - If magic command is `:hint` → transition to HINTING, use pre-baked hint by index;
        only call LLM hint engine if pre-baked hints exhausted (see token efficiency rule #1)
      - If magic command is `:submit` → transition to TESTING, call verifier
      - If magic command is `:next` → load next problem, reset state
      - If magic command is `:end` → generate report, stop watcher
      - If magic command is `:solution` → reveal solution
      - **NO auto-hint on idle** — hints are explicit only (removes silent token burn)
      - If no command + code changed → stay in CODING, log progress
  - After each decision → call `coach_writer.update_coach_md()`
- [x] Write the progress analyzer (simple, no LLM yet):
  - Compare current code against starter code (diff only, no history accumulation)
  - Count meaningful lines added
  - Detect if user is going in circles (same code pattern repeated)
- [x] Wire up: CLI `start` command → create workspace → open editor → start watcher → orchestrator handles events
- [x] Manual test: full loop from `coding-coach start` to editing and seeing COACH.md update
- [x] Commit: "feat: orchestrator with state machine and CLI integration"

### Claude Code prompt
```
I need to build the orchestrator for my coding coach. It's a state machine
with states: PRESENTING, CODING, HINTING, TESTING, REVIEWING, COMPLETE.
On each file save, it receives the new code, a diff, and any magic command.
It decides what to do based on the current state and input.
Key constraint: hints come from pre-baked data first; the LLM is only called
after all 3 pre-baked hints are exhausted. No auto-hints on idle — explicit only.
Help me implement this as a Python class with an on_file_change method.
```

### Milestone
✅ `coding-coach start` → VS Code opens → you type `# :hint` + save → COACH.md updates with a placeholder hint.

---

## Phase 4: Hint engine — Socratic sub-agent
**Goal:** The hint agent that guides without revealing answers.
**Time:** ~3 hours
**Concepts learned:** Sub-agent design, prompt engineering, constraint-based agents

### Tasks

- [x] Hint resolution order in orchestrator (done in Phase 3):
  - `:hint` #1 → return `problem.hints[0]` (pre-baked NUDGE)
  - `:hint` #2 → return `problem.hints[1]` (pre-baked TECHNIQUE)
  - `:hint` #3 → return `problem.hints[2]` (pre-baked PSEUDOCODE)
  - `:hint` #4 → LLM stub (first LLM call — wired in this phase)
  - `:hint` #5 → LLM stub (second and final LLM call — wired in this phase)
  - `:hint` #6+ → "Max hints reached. Type `# :solution` to reveal the answer."
  - **Cap is 5 total hints per problem** (3 pre-baked + 2 LLM); roadmap section
    that said "don't exceed 3" was wrong and has been removed.
- [x] Hint tracking in orchestrator (done in Phase 3):
  - `MAX_PREBAKED_HINTS = 3`, `MAX_LLM_HINTS = 2`, `MAX_TOTAL_HINTS = 5`
  - Escalation ladder and max-reached message already implemented.
- [x] Make `_deliver_hint` async in orchestrator before wiring hint engine:
  - Change `def _deliver_hint(self)` → `async def _deliver_hint(self)`
  - Change `self._deliver_hint()` in `_handle_command` → `await self._deliver_hint()`
  - Required because `HintEngine.generate_hint` is an async SDK call; without this
    the coroutine is silently dropped and the LLM is never called.
- [x] Write `hints/engine.py`:
  - `HintEngine` class wraps the Anthropic SDK
  - **Validate `ANTHROPIC_API_KEY` at `__init__`** — raise `RuntimeError` with a clear
    setup message if missing; do not wait until the 4th hint to crash.
  - **Token efficiency**: called only after all 3 pre-baked hints exhausted.
    Orchestrator resolves pre-baked hints directly without touching this class.
  - **Model**: use `claude-haiku-4-5-20251001` (narrow task, no need for Sonnet)
  - **Prompt caching**: structure the API call as two blocks:
    - Block 1 (cacheable): system prompt + problem description + starter code
      → `cache_control: {"type": "ephemeral"}`
    - Block 2 (dynamic): current code snapshot + hint level (no cache header)
  - System prompt (critical — this is the hardest prompt in the project):
    ```
    You are a coding interview coach. Your job is to guide the student
    toward the solution WITHOUT ever revealing the answer.

    RULES:
    - NEVER write code, pseudocode (unless level 3), or the solution
    - Ask Socratic questions that lead to insight
    - Reference what the student has already written
    - Be encouraging but honest

    HINT LEVELS:
    - Level 1 (NUDGE): Vague directional hint. "What data structure
      would let you look up values in O(1)?"
    - Level 2 (TECHNIQUE): Name the technique. "This is a classic
      two-pointer problem. Where would you place them?"
    - Level 3 (PSEUDOCODE): High-level steps without code.
      "1. Initialize two pointers at start and end
       2. While they haven't crossed..."
    ```
  - **LLM hints (4th and 5th) escalate via prompt, not enum** — both use `HintLevel.PSEUDOCODE`
    as the level, but `generate_hint` also receives `llm_hint_number: int` (1 or 2).
    The prompt instructs: hint 1 of 2 → more specific than pre-baked pseudocode but leave
    room for discovery; hint 2 of 2 → maximum detail short of runnable code.
    No new enum values needed; escalation is tuned entirely in the system prompt.
  - Method: `async def generate_hint(problem, current_code, hint_level, llm_hint_number) -> str`
    — no `previous_hints` param; token efficiency, pre-baked hints cover prior context
  - **Error handling**: catch `anthropic.APIError`, `anthropic.APITimeoutError`, and
    `anthropic.AuthenticationError` — return a safe fallback string instead of crashing:
    `"Hint unavailable right now. Try again or use # :solution."`
  - Returns: a markdown-formatted hint string
- [x] Wire `HintEngine` into orchestrator:
  - Replace LLM stubs in `_deliver_hint` with real `await self._hint_engine.generate_hint(...)`
  - Pass `HintLevel.PSEUDOCODE` for both calls; pass `llm_hint_number=1` for hint #4, `llm_hint_number=2` for hint #5
- [x] Write mock-based unit tests for `HintEngine`:
  - Mock `anthropic.AsyncAnthropic` client — verify correct model is used
  - Verify Block 1 has `cache_control: {"type": "ephemeral"}` and Block 2 does not
  - Verify `previous_hints` is never sent in any API call
  - Automated solution-leak check: assert hint response does not contain the function
    body from `problem.starter_code` or known solution keywords
- [x] Create Claude Code sub-agent file `.claude/agents/hint-coach.md`:
  ```yaml
  ---
  name: hint-coach
  description: Reviews and improves Socratic hint prompts.
    Use when working on hint generation quality.
  tools: Read, Grep, Glob
  ---
  You are an expert at Socratic teaching methods...
  ```
- [x] Commit: "feat: Socratic hint engine with 5-level escalation"

### Claude Code prompt
```
I'm building the hint engine for my coding coach. The critical constraint:
it must NEVER reveal the answer. It gives Socratic hints — 3 pre-baked
(already resolved by the orchestrator) then up to 2 LLM-generated ones.
Help me write the async generate_hint method that takes the problem,
current code, hint level (always PSEUDOCODE for LLM hints), and
llm_hint_number (1 or 2). Use the Anthropic Python SDK with prompt caching:
system prompt + problem context as cacheable blocks, current code +
llm_hint_number escalation instruction as the dynamic block. Handle API
errors with a safe fallback string.
```

### Milestone
✅ You're stuck on a problem → `# :hint` four times → first 3 are instant pre-baked, 4th calls Claude and returns a genuinely helpful Socratic hint that doesn't spoil the answer.

---

## Phase 5: Code verifier — sandboxed execution
**Goal:** Safely run user code against test cases in a subprocess.
**Time:** ~3 hours
**Concepts learned:** Sandboxed execution, subprocess management, security

### Pre-implementation decisions (resolved in design review)

1. **`execute_code` signature** — takes `code: str` only (the full harness script), not a
   separate `test_input`. The runner composes the harness; the sandbox just runs a code string.
   `execute_code(code: str, timeout: int = 5) -> SandboxResult`

2. **Function name extraction** — use `ast` to find the first top-level `FunctionDef` in
   `problem.starter_code`. No `function_name` field added to `Problem`. Extracts
   `two_sum`, `reverse_list`, etc. automatically.

3. **Scalable type system for complex inputs/outputs** — three additions:
   - New file `verifier/type_registry.py`: `TypeSpec(class_code, builder_code, serializer_code)`
     and `TYPE_REGISTRY: dict[str, TypeSpec]`. Adding a new type = one registry entry.
   - New optional fields on `Problem` (with defaults, backwards-compatible):
     - `param_types: dict[str, str]` — maps param name to type name, e.g. `{"head": "ListNode"}`
     - `return_type: str | None` — type name if return value needs serialization, else `None`
     - `unordered_output: bool` — `True` for problems like Two Sum where order doesn't matter
   - Problems with plain types (Climbing Stairs, Valid Parentheses) need no changes.
   - Test harness embeds only the types it needs; builders/serializers use Python's dynamic
     name resolution — if user code redefines `ListNode`, builders use the user's version.

4. **`TestResult` / `TestResults` dataclasses** — live in `models.py` (canonical home for
   all dataclasses), not in the verifier CLAUDE.md where they were specified.

5. **`_handle_submit` must be async** — same fix as `_deliver_hint` in Phase 4. Use
   `asyncio.get_running_loop().run_in_executor(None, run_tests, ...)` to avoid blocking
   the event loop during subprocess execution.

6. **Resource limits** — Linux-only via `resource` module. macOS guard: check
   `sys.platform == "linux"` before calling `preexec_fn`. No silent failure.

7. **Output comparison** — default: exact match. When `problem.unordered_output is True`
   and both actual/expected are lists: use `sorted()` comparison.

8. **User `print()` isolation** — harness redirects `sys.stdout → sys.stderr` before
   pasting user code, then restores it. Only the harness result goes to stdout. This
   prevents user debug prints from corrupting the JSON output parsing.

### Tasks

- [x] Add `TestResult`, `TestResults` dataclasses to `models.py`
- [x] Add `param_types`, `return_type`, `unordered_output` optional fields to `Problem` in `models.py`
- [x] Update `bank.py` `_parse_problem` to read the three new optional fields
- [x] Update `problems.json`:
  - `two-sum`: add `"unordered_output": true`
  - `reverse-linked-list`: add `"param_types": {"head": "ListNode"}`, `"return_type": "ListNode"`
  - `max-depth-binary-tree`: add `"param_types": {"root": "TreeNode"}`
- [x] Write `verifier/type_registry.py`:
  - `TypeSpec` frozen dataclass with `class_code`, `builder_code`, `serializer_code`
  - `TYPE_REGISTRY` with `ListNode` and `TreeNode` entries (more types added here as needed)
- [x] Write `verifier/sandbox.py`:
  - `SandboxResult` dataclass: `stdout`, `stderr`, `exit_code`, `duration_ms`, `timed_out`
  - `execute_code(code: str, timeout: int = 5) -> SandboxResult`:
    - Write to temp file, run via `subprocess.run()` with `capture_output=True`
    - Never `shell=True`; temp file cleaned up in `finally` block
    - `preexec_fn=_apply_memory_limit` on Linux only (256 MB cap via `resource.RLIMIT_AS`)
    - `subprocess.TimeoutExpired` → return `SandboxResult(timed_out=True, exit_code=-1)`
- [x] Write `verifier/runner.py`:
  - `_extract_function_name(starter_code)` — finds first top-level `FunctionDef` via `ast`
  - `_compare_outputs(actual, expected, unordered)` — sorted-list comparison when `unordered=True`
  - `_build_harness(user_code, test_case, problem, fn_name) -> str`:
    - Preamble: `import json as _json`, `import sys as _sys`
    - Embed `TypeSpec` code blocks for each type in `param_types` + `return_type`
    - Paste user code; redirect stdout → stderr inside try block wrapping the call; restore after
    - Embed `_raw_inputs = {repr(test_case.input)}`
    - Call `fn_name(param=_build_TypeName(_raw_inputs["param"]) or _raw_inputs["param"])`
    - Serialize result via `_serialize_TypeName` if `return_type` set, else `json.dumps` directly
    - Wrap call in `try/except Exception` → print error JSON to stderr + `sys.exit(1)`
  - `run_tests(user_code, problem) -> TestResults`:
    - `ast.parse(user_code)` → catch `SyntaxError` → return early with `error` set
    - Loop test cases: build harness → `execute_code` → parse stdout as JSON
    - `timed_out` → error message; non-zero exit → stderr as error; else compare outputs
  - Also fixed two bugs in `problems.json` found during testing:
    - `two-sum` hidden test: `[1, 5, 3, 2, 8]` target 10 expected `[1, 4]` → corrected to `[3, 4]`
    - `max-depth-binary-tree` hidden test: `[1, null, 2, null, null, null, 3]` → corrected to `[1, null, 2, null, 3]`
- [x] Make `_handle_submit` async in orchestrator and wire `run_tests`:
  - `async def _handle_submit(self)` — `await self._handle_submit()` in `_handle_command`
  - `run_in_executor(None, run_tests, self._current_code, self._problem)`
  - Syntax error → stay in `CODING`; all else → `REVIEWING`
  - Add `_format_test_results(results: TestResults) -> str` module-level function in `runner.py`
  - Phase 6 hook comment left in place: if all pass and `_complexity_cache is None` → (Phase 6)
- [x] Write `tests/test_verifier.py`:
  - `TestExecuteCode`: runs simple code, captures stderr, timeout enforced, no `shell=True`
  - `TestRunTestsPlain`: syntax error short-circuits, correct two_sum all-pass, wrong solution
    some-fail, unordered output accepted, timeout returns failure, runtime error handled,
    hidden tests tracked, user print isolation
  - `TestRunTestsComplexTypes`: ListNode correct/wrong, TreeNode correct/empty
  - `TestBuildHarness`: type preamble inclusion/exclusion, stdout redirect placement
  - `TestExtractFunctionName`: simple function, top-level function after class definition
- [x] Update `tests/test_orchestrator.py`:
  - Added autouse `mock_run_tests` fixture that patches `src.coach.orchestrator.run_tests`
  - Added test cases: all-pass → REVIEWING, syntax error → CODING, some failures → REVIEWING
- [x] Commit: "feat: sandboxed code verifier with test runner"

### Milestone
✅ You write a correct solution → `# :submit` → "12/12 tests passed". You write a buggy one → it shows which tests failed.

---

## Phase 6: Complexity analyzer — Big-O sub-agent
**Goal:** An LLM-powered agent that analyzes time and space complexity.
**Time:** ~2 hours
**Concepts learned:** Code analysis prompting, structured output from LLMs
**Status:** ✅ COMPLETED

### Pre-implementation decisions (resolved in design review)

These resolve gaps found auditing Phase 6 against the actual code/data model. Several
original tasks referenced data and mechanisms that don't exist yet.

1. **Optimal-complexity reference must be ADDED to the data model first.** The original
   Block-1 prompt and JSON schema both assume a known optimal, but `Problem` has no such
   field and `problems.json` has no such data. Add two optional fields to `Problem`
   (backwards-compatible, like the Phase 5 additions):
   - `optimal_time_complexity: str | None = None`
   - `optimal_space_complexity: str | None = None`
   Populate all 5 problems in `problems.json` and read them in `bank.py` `_parse_problem`.
   The analyzer compares the user's code against this reference instead of inventing the
   optimum — otherwise `is_optimal` is the model grading its own guess.

2. **Analyzer returns a `ComplexityResult` dataclass, NOT a raw dict.** The `-> dict`
   signature in `complexity/CLAUDE.md` violates the global "never raw dicts" rule. Add a
   `ComplexityResult` dataclass to `models.py` (canonical home for all dataclasses) with
   fields matching the JSON schema. This decision overrides `complexity/CLAUDE.md`.

3. **Retype the cache fields.** `Orchestrator._complexity_cache` and
   `ProblemResult.complexity_analysis` are currently `str | None` but must hold the
   structured result: change both to `ComplexityResult | None`. A module-level
   `_format_complexity_section(result) -> str` produces the display markdown.

4. **Solve tracking is a Phase 6 PREREQUISITE.** `_handle_next`/`_handle_end` currently
   hardcode `_record_problem_result(solved=False)`, and nothing ever records a solve.
   Add `_problem_solved: bool` to `Orchestrator`, set it `True` inside `_handle_submit`
   when `results.failed == 0 and results.error is None`, and pass
   `solved=self._problem_solved` when recording. Without this, `ProblemResult.solved` is
   always `False` even when `complexity_analysis` is populated (contradictory), and Phase 7
   analytics report a permanent 0% solve rate.

5. **`analyze` is async and awaited directly.** It is a native async SDK call — use
   `await self._complexity_analyzer.analyze(...)`, NOT `run_in_executor` (that wrapper is
   only for the synchronous `run_tests`). Instantiate `ComplexityAnalyzer()` in
   `Orchestrator.__init__` alongside `HintEngine` (API key already required there).

6. **`_handle_submit` writes COACH.md TWICE on a first solve.** Write test results first
   (state `REVIEWING`), then `await` the ~1–2s analysis, then write again with the
   complexity section. Otherwise the user stares at "all passed" with no signal that
   analysis is running.

7. **Structured JSON via response prefill + defensive parsing.** Haiku frequently wraps
   JSON in ```` ```json ```` fences or adds prose. Prefill the assistant turn with `{`,
   prepend `{` to the response text before `json.loads`, and strip code fences defensively.
   Invalid/unparseable JSON → return `None`; the orchestrator then shows test results only
   and never crashes.

8. **Loose complexity-notation validation only.** A strict charset regex rejects valid
   answers like `O(n log n)`, `O(V + E)`, `O(2^n)`, `O(n!)`. Validate with `^O\(.+\)$` or
   skip notation validation entirely. This overrides the strict rule in `complexity/CLAUDE.md`.

9. **Caching is kept for pattern-consistency but yields ~no savings here.** The
   once-per-problem guard (decision: analyze only on first solve) means the cacheable
   `system + problem` prefix is never reused for the same problem; cross-problem reuse of
   the system block is marginal and likely below the ~1024-token cache minimum. The real
   token lever is "analyze once on first solve" (Token Efficiency Constraints rule #3),
   not caching. Don't over-invest.

10. **`:next` ENDS the session today — there is no multi-problem loop.** `cli.py` runs one
    `Orchestrator` then exits; both `_handle_next` and `_handle_end` set
    `_stop_requested = True`. So the only real "subsequent solve" is a *retry re-submit of
    the same problem*, which the `_complexity_cache is None` guard already covers.
    Multi-problem sessions are deferred to Phase 7+. (Original wording "re-runs after
    `:next`" was wrong and is corrected below.)

### Tasks

- [x] Add optimal-complexity fields to `models.py` and data:
  - `optimal_time_complexity: str | None = None`, `optimal_space_complexity: str | None = None` on `Problem`
  - Populate all 5 problems in `problems.json` with their known optimal complexities
  - Read both fields in `bank.py` `_parse_problem` (via `.get(...)`, backwards-compatible)
- [x] Add `ComplexityResult` dataclass to `models.py`:
  ```python
  @dataclass
  class ComplexityResult:
      time_complexity: str
      space_complexity: str
      explanation: str
      is_optimal: bool
      optimal_time: str
      optimal_space: str
      improvement_hint: str | None
  ```
  - Retype `ProblemResult.complexity_analysis` to `ComplexityResult | None`
- [x] Write `complexity/analyzer.py`:
  - `ComplexityAnalyzer` class wraps `anthropic.AsyncAnthropic`; validate `ANTHROPIC_API_KEY`
    at `__init__` with a clear `RuntimeError` (mirror `HintEngine`)
  - **Token efficiency**: only called on first successful solve (orchestrator enforces the
    `_complexity_cache is None` guard); never re-analyzes a solved problem
  - **Model**: `claude-haiku-4-5-20251001`; add a named `MAX_ANALYSIS_TOKENS` constant (no magic numbers)
  - **Prompt caching**: two blocks (kept for consistency — see decision #9):
    - Block 1 (cacheable): system prompt + problem description + optimal-complexity reference
      → `cache_control: {"type": "ephemeral"}`
    - Block 2 (dynamic): the user's code to analyze
  - **Structured output** (decision #7): prefill assistant turn with `{`; prepend `{` before
    parse; strip ```` ```json ```` fences defensively
  - System prompt:
    ```
    Analyze the time and space complexity of the given Python code.
    You are given the known optimal complexity for this problem as a reference.
    Set is_optimal by comparing the user's code against that reference.
    Respond ONLY with JSON (no prose, no code fences):
    {
      "time_complexity": "O(n)",
      "space_complexity": "O(1)",
      "explanation": "The while loop iterates through each node once...",
      "is_optimal": true,
      "optimal_time": "O(n)",
      "optimal_space": "O(1)",
      "improvement_hint": null
    }
    ```
  - **Error handling**: catch `anthropic.APIError`, `anthropic.APITimeoutError`,
    `anthropic.AuthenticationError`, and `json.JSONDecodeError` → return `None`
  - **Field provenance**: trust the LLM only for `time_complexity`, `space_complexity`,
    `explanation`, `is_optimal`, and `improvement_hint`. Fill `optimal_time`/`optimal_space`
    in `ComplexityResult` from `problem.optimal_time_complexity`/`optimal_space_complexity`
    (the known reference) — do not trust the model to echo them back accurately.
  - Method: `async def analyze(self, problem: Problem, code: str) -> ComplexityResult | None`
    (takes the `Problem` and formats context internally, mirroring `HintEngine.generate_hint`)
- [x] Wire into orchestrator:
  - Add `_problem_solved: bool` (decision #4); set `True` in `_handle_submit` on `failed == 0 and error is None`
  - Instantiate `self._complexity_analyzer = ComplexityAnalyzer()` in `__init__`
  - In `_handle_submit`: on first all-pass solve AND `self._complexity_cache is None` →
    write test results, `await` analysis, store `ComplexityResult` in `_complexity_cache`, write again
  - Retype `_complexity_cache` to `ComplexityResult | None`
  - `_handle_next`/`_handle_end` pass `solved=self._problem_solved` to `_record_problem_result`
  - On a retry re-submit of an already-solved problem → cache hit, no API call (guard)
  - If analysis returns `None` → COACH.md shows test results only, no crash
- [x] Render complexity in COACH.md:
  - Add a `complexity: ComplexityResult | None` parameter to `update_coach_md` and a
    `_format_complexity_section` in `coach_writer.py` (do NOT overload `_test_results`,
    which already doubles as the `:solution` note holder)
  - `_format_complexity_section` must emit its OWN `## Complexity` header exactly once and be
    appended to the `sections` list directly — follow the clean `_format_*` pattern, do not
    re-wrap. **Pre-existing bug to fix while here**: `_format_test_results` (runner.py) already
    emits `## Test Results`, and `_format_results_section` (coach_writer.py) wraps it in
    `## Test Results` again → production COACH.md has a doubled header (unit tests miss it
    because they pass plain strings). Fix the results path too while editing this file.
  - If `is_optimal` is `False` → render the `improvement_hint` as a "Can you do better?" prompt
    (informational only — acting on it requires a future re-analysis path; see decision #10)
- [x] `.claude/agents/complexity-reviewer.md` — **already created**; review for accuracy
- [x] Write `tests/test_complexity.py` (mirror `test_hint_engine.py`):
  - Raises without API key; correct model used; `MAX_ANALYSIS_TOKENS` passed
  - Block 1 has `cache_control`, Block 2 does not
  - Valid JSON → parsed `ComplexityResult`; fenced JSON (```` ```json ````) still parses
  - Invalid JSON / `APIError` / `AuthenticationError` → returns `None`
- [x] Update `tests/test_orchestrator.py`:
  - **Add an autouse `mock_complexity_analyzer` fixture** patching
    `src.coach.orchestrator.ComplexityAnalyzer` (mirror the existing `mock_hint_engine`
    fixture) — without it, every all-pass submit test (the `mock_run_tests` fixture defaults
    to `failed=0`) now triggers the real analyzer, hitting the API or failing on no API key
  - Test: first all-pass solve calls analyzer once and caches; retry re-submit does NOT call again
  - Test: `_handle_next`/`_handle_end` after a solve record `solved=True`; without a solve record `solved=False`
- [x] Test with known solutions (verify it correctly identifies O(n), O(n²), O(n log n), etc.)
- [x] Commit: "feat: complexity analyzer sub-agent"

### Claude Code prompt
```
Build a complexity analyzer that uses Claude to analyze Python code's
time and space complexity. It returns a ComplexityResult dataclass (not a
dict) with the complexity, explanation, whether it's optimal (compared
against a known-optimal reference passed in the problem), and an
improvement hint if not. Use the Anthropic AsyncAnthropic SDK with prompt
caching and response prefill to force clean JSON; on any API or JSON error
return None so the orchestrator degrades gracefully.
```

### Milestone
✅ After solving a problem, you see "O(n) time, O(1) space — optimal!" or "O(n²) — can you do better?"

---

## Phase 7: Analytics + adaptive difficulty
**Goal:** Track performance across sessions and adapt problem selection.
**Time:** ~3 hours
**Concepts learned:** Persistent state, SQLite, recommendation algorithms
**Status:** ✅ COMPLETED

### Pre-implementation decisions (resolved in design review)

These resolve gaps found auditing Phase 7 against the actual code/data model and against
`TOKEN_EFFICIENCY.md`. Several original tasks (and `analytics/CLAUDE.md`) reference data,
schemas, and a multi-problem loop that don't exist yet, and one contradicts the token mandate.

1. **`get_patterns()` is pure Python — NO LLM. This overrides `analytics/CLAUDE.md`.**
   `analytics/CLAUDE.md` currently specifies `get_patterns()` as an LLM call ("send last 10
   attempts to Claude"). That directly violates `TOKEN_EFFICIENCY.md` #7 (aggregation is a
   `GROUP BY`, not a token spend). The ONLY analytics LLM call is `generate_study_plan`,
   once, at session end, on Sonnet. `analytics/CLAUDE.md` must be rewritten to match.

2. **Build the multi-problem session loop FIRST — it does not exist (Phase 6 decision #10).**
   `cli.py` instantiates one `Orchestrator` for one problem; `_handle_next` and `_handle_end`
   both set `_stop_requested = True` and the process exits. Phase 7's "after each problem →
   record attempt" and `recommend_problems` presume a loop that isn't there. Add it explicitly:
   - On `:next`: record the attempt, call `recommend_problems(n=1)`, load that `Problem`,
     reset orchestrator state to `PRESENTING` (reset `_hints_delivered`, `_complexity_cache`,
     `_test_results`, `_attempt_count`, `_problem_solved`, `_problem_start_time`) — do NOT stop.
   - On `:end`: record the current attempt, write the `sessions` row, generate + show report, stop.
   - The orchestrator needs a `ProblemBank` + `ProgressTracker` reference (inject in `__init__`).

3. **One `attempts` schema, with `topic`/`difficulty` denormalized.** `analytics/CLAUDE.md`
   and the original task list disagreed (flattened complexity columns vs. a JSON blob). Decision:
   **flattened columns**, because `is_optimal`/complexities are the only fields analytics queries
   and a JSON blob is opaque to SQL. And store `topic` + `difficulty` on each row — `attempts`
   only has `problem_id`, but `get_topic_stats`/`get_weakness` are defined *by topic* and the
   problem bank is not in the DB. Without this the core `GROUP BY topic` is impossible.

4. **Drop the `topics` table — derive it.** Everything in it (`total_attempted`, `avg_time`,
   etc.) is computable from `attempts` with a `GROUP BY`. A separate stored aggregate invites
   update-anomaly drift on every insert for zero benefit at student scale. Compute on the fly
   (or expose a SQL `VIEW`).

5. **Return dataclasses, not raw dicts (root `CLAUDE.md` mandate).** `get_topic_stats` and
   `get_patterns` returned raw dicts. Add `TopicStats` and `PatternReport` dataclasses to
   `models.py`. A `dict[str, TopicStats]` keyed by topic is fine; an ad-hoc `dict[str, Any]`
   record is not.

6. **`recommend_problems` needs problem-id lookup + a difficulty order.**
   - Retry-failed-first requires fetching a *specific* problem; `ProblemBank.select_problem`
     only picks randomly. Add `ProblemBank.get_problem_by_id(problem_id) -> Problem | None`.
   - The "+1 difficulty" bump needs an order. Add `DIFFICULTY_ORDER = ("easy", "medium", "hard")`
     as a named constant; bump is capped at `hard` (no +1 beyond the top).

7. **`generate_study_plan` degrades gracefully + pins its model.** Mirror the complexity
   analyzer: return `None` (or a plain numeric report) on any `anthropic` error so the report
   never crashes. Pin `STUDY_PLAN_MODEL = "claude-sonnet-4-6"` as a named constant. Skip prompt
   caching (a once-per-session call on a tiny stats dict won't clear the cache minimum — same
   reasoning as Phase 6 decision #9). It is explicit-only: session end, never per-attempt.

8. **Don't block the event loop with SQLite.** During a session the watcher runs an asyncio
   loop and `sqlite3` is synchronous. Either confine DB writes to the session-end boundary, or
   wrap mid-session writes in `run_in_executor` (as `run_tests` is, orchestrator.py:130).
   Use `CREATE TABLE IF NOT EXISTS`, create the parent dir (`Path.home() / ".coding-coach"`),
   and store `timestamp` as unix seconds from a timezone-aware datetime.

### Tasks

> **Audit status (session interrupted mid-phase):** Tasks 1–4 and 6 (multi-problem loop) are
> fully implemented and all tests pass. Tasks 5, 7, 8, and the test gaps below still need work.
> Start this phase by confirming `pytest` is green, then pick up from task 5.

- [x] Add analytics dataclasses to `coach/models.py` and a difficulty-order constant:
  - `TopicStats(topic, total_attempted, total_solved, solve_rate, avg_time_seconds, avg_hints)`
  - `PatternReport(per_topic: dict[str, TopicStats], weakest_topic, most_hinted_topic,
    avg_time_by_difficulty: dict[str, float])`
  - `DIFFICULTY_ORDER = ("easy", "medium", "hard")` (single source of truth for bump/cap)
- [x] Set up SQLite database (`~/.coding-coach/history.db`), `CREATE TABLE IF NOT EXISTS`:
  - `sessions` — id TEXT PK, timestamp INTEGER (unix), duration_seconds INTEGER,
    problems_attempted INTEGER, problems_solved INTEGER
  - `attempts` — id TEXT PK, session_id TEXT, problem_id TEXT, **topic TEXT, difficulty TEXT**,
    solved INTEGER (0/1), time_seconds INTEGER, hints_used INTEGER, attempt_count INTEGER,
    **time_complexity TEXT NULL, space_complexity TEXT NULL, is_optimal INTEGER NULL**
    (complexity columns come straight off `ProblemResult.complexity_analysis`, or NULL when
    the problem was never solved / analysis failed — depends on Phase 6 solve-tracking)
  - NO `topics` table (decision #4 — derive via `GROUP BY`)
- [x] Write `analytics/tracker.py` — `ProgressTracker`:
  - `record_attempt(session_id, result: ProblemResult, problem: Problem)` — needs `problem`
    to denormalize `topic`/`difficulty` (decision #3)
  - `record_session(session: Session)` — writes the aggregate `sessions` row at session end
  - `get_topic_stats() -> dict[str, TopicStats]` — `GROUP BY topic`, pure SQL/Python
  - `get_weakness() -> str | None` — lowest solve_rate topic (None if no history)
  - `get_patterns() -> PatternReport` — pure Python, NO LLM (decision #1):
    solve rate + avg hints per topic, avg time per difficulty, weakest + most-hinted topic
  - `generate_study_plan(report: PatternReport) -> str | None` — ONE Sonnet call, session end
    only; `STUDY_PLAN_MODEL` constant; returns `None` on any `anthropic` error (decision #7)
  - `recommend_problems(bank: ProblemBank, n: int = 3) -> list[Problem]`:
    priority retry-failed (via `get_problem_by_id`) > weak topics > unseen; bump difficulty
    when topic solve_rate > 80% using `DIFFICULTY_ORDER`, capped at `hard`, never decreased
- [x] Add `ProblemBank.get_problem_by_id(problem_id) -> Problem | None` (decision #6)
- [x] Write `analytics/reporter.py` (file does not exist yet):
  - `generate_session_report(session: Session, tracker: ProgressTracker) -> None` — Rich table
    of per-problem results (id, solved, time, hints, attempts) + weakest-topic tip panel
  - `generate_lifetime_report(tracker: ProgressTracker) -> None` — Rich table of per-topic
    stats (attempted, solved, solve_rate, avg_hints, avg_time); friendly message if DB empty
- [x] Build the multi-problem loop (decision #2) — **DONE, with one bug to fix:**
  - Inject `ProblemBank` + `ProgressTracker` into `Orchestrator.__init__` ✅
  - `:next` → record attempt, recommend + load next problem, reset per-problem state ✅
  - `:end` → record attempt, write `sessions` row, stop ✅
  - **BUG — Decision #8 not enforced:** `_record_problem_result` calls
    `tracker.record_attempt(...)` synchronously inside the async event loop, and
    `_finish_session` calls `tracker.record_session(...)` the same way. Both must be wrapped
    with `await loop.run_in_executor(None, ...)` (mirror how `run_tests` is handled).
  - **BUG — end-of-session report never displayed:** `_finish_session` sets
    `_stop_requested = True` but never calls `generate_study_plan` or the reporter. Fix: after
    `_watch_session` exits in `cli.py`, call `generate_session_report` then
    `await tracker.generate_study_plan(tracker.get_patterns())` and print the result.
    The orchestrator exposes `session` and `tracker` as read-only properties so `cli.py` can
    access them. Do NOT print from inside the orchestrator — display is the CLI's job.
- [x] Wire session start in `cli.py`: load history; if it exists and `--topic` was not passed
  explicitly, call `tracker.get_weakness()` and print it as the default suggestion before
  the topic prompt (don't silently override the user's choice)
- [x] Add `coding-coach report` CLI command (lifetime stats; graceful on empty DB):
  - Instantiates `ProgressTracker()` and calls `reporter.generate_lifetime_report(tracker)`
- [x] Expand `tests/test_tracker.py` — the following cases specified in the roadmap are
  **missing** and must be added:
  - `recommend_problems` difficulty bump: seed a topic at >80% solve rate, verify next
    recommendation for that topic is one step harder than the highest difficulty seen
  - Difficulty cap at `"hard"`: bump from `"hard"` stays at `"hard"`, never goes out of bounds
  - `generate_study_plan` with a mocked `AsyncAnthropic` client — verify `STUDY_PLAN_MODEL`
    is passed, response text is returned, and the system-prompt text appears in the call
  - `generate_study_plan` returns `None` on `anthropic.APIError`
  - `generate_study_plan` returns `None` on `anthropic.AuthenticationError`
- [x] Commit: "feat: analytics tracking, adaptive difficulty, and reports"

### Claude Code prompt
```
Help me build SQLite-backed analytics for coding practice. Read
TOKEN_EFFICIENCY.md #7 first: all stat aggregation is pure Python/SQL,
and the ONLY LLM call is one Sonnet study-plan generation at session end.
Tables: sessions and attempts (denormalize topic/difficulty onto attempts;
no separate topics table — derive with GROUP BY). Return dataclasses, not
dicts. Then add the multi-problem session loop (:next loads the next
recommended problem instead of exiting) and adaptive difficulty bumps.
```

### Milestone
✅ After 3 sessions, the coach accurately identifies your weak areas and recommends targeted problems.

---

## Phase 8: CLI polish + terminal UX
**Goal:** Make the terminal experience beautiful and professional.
**Time:** ~2 hours
**Concepts learned:** Rich library, CLI design, user experience
**Status:** ✅ COMPLETED

### Tooling assessment (resolved in design review)

**No new external tools/dependencies are needed.** `rich` (already a dep) covers every UX
item: `console.status(...)` for spinners, `rich.progress` for progress bars, `Table`/`Panel`
for layout. `click` already handles flags.

**No marketplace skills are needed.** Existing project skills cover the workflow —
`code-review`, `verify`, `add-problem`, `run`. Phase 8 introduces **no new Anthropic SDK
work**, so `claude-api` is not triggered. `security-review` is optional here: Phase 8 touches
no sandbox/file-I/O code, and the new `history`/`topics` reads take no untrusted input.

The real risks in Phase 8 are **scope** (`--language`) and a **hidden API-key crash** — not
tooling.

### Pre-implementation decisions (resolved in design review)

These resolve gaps found auditing the original Phase 8 tasks against the actual code. Two
listed commands have no data layer, three flags were underspecified (one is scope creep), and
`start` has a hidden crash.

1. **`start` crashes today without `ANTHROPIC_API_KEY` → add a friendly upfront guard.**
   `Orchestrator.__init__` (orchestrator.py:63-64) eagerly constructs `HintEngine()` and
   `ComplexityAnalyzer()`, both of which `raise RuntimeError` when the key is missing.
   `cli.py` never catches it → raw traceback. Fix in `start`: check
   `os.environ.get("ANTHROPIC_API_KEY")` *before* building the orchestrator; if absent, print
   Rich setup instructions (`export ANTHROPIC_API_KEY=...` / `.env`) and `raise SystemExit(1)`.
   **Accepted tradeoff:** this blocks keyless students entirely, even from pre-baked hints 1–3
   and the verifier that need no API. (Lazy-init of the engines was the alternative; deferred
   to keep this change small — revisit if keyless practice becomes a goal.)

2. **`--language` = validated stub only — NOT real multi-language.** The verifier, harness,
   `type_registry`, function extraction, and complexity prompts are all Python-only; real JS
   support is a multi-phase effort, not CLI polish. Add the flag with
   `type=click.Choice(["python"])` (default `python`); any other value is rejected by click
   with a clear message. **Keep it purely CLI-level** — do NOT thread a `language` field onto
   `Problem`/workspace yet (no premature schema change). The flag documents intent without
   faking capability.

3. **`--timer` = display only.** Add an int `--timer` option that overrides
   `problem.time_limit_minutes`. Surface it in COACH.md: show the limit in the header and, on
   each save, an "elapsed Xm / remaining Ym" line computed from
   `Orchestrator._problem_start_time`. **No enforcement/cutoff.** Requires passing the limit +
   elapsed into `coach_writer.update_coach_md`. **Documented caveat:** COACH.md only re-renders
   on save, so "remaining" is stale between saves — this is a soft guide, not a live clock.
   (A live clock / auto-end is the enforcement path, deferred to its own phase.)

4. **`history` command has no data layer — build it first.** `ProgressTracker` has no query
   for past sessions. Add a `SessionSummary` dataclass to `coach/models.py`
   (`id, timestamp, duration_seconds, problems_attempted, problems_solved`) — dataclass, not
   raw dict, per the root mandate. Add
   `ProgressTracker.get_recent_sessions(limit: int = 10) -> list[SessionSummary]`
   (`SELECT ... FROM sessions ORDER BY timestamp DESC LIMIT ?`). The `sessions` table already
   exists; only the read is missing.

5. **`topics` command needs per-topic counts.** `ProblemBank.get_topics()` returns names only.
   Add `ProblemBank.get_topic_counts() -> dict[str, int]` (derive from `self._problems`).

6. **Guard the end-of-session study-plan call (token efficiency).** `cli.py:94` calls
   `generate_study_plan(...)` unconditionally after *every* session — including ones with zero
   attempts → a wasted Sonnet call. Only call it when `report.per_topic` is non-empty. Aligns
   with the budget-student mandate in `TOKEN_EFFICIENCY.md`.

7. **Watcher graceful recovery.** `_watch_session` (cli.py:106) only catches `KeyboardInterrupt`.
   Wrap per-event handling so one bad save logs and continues instead of killing the session.

### Tasks

- [x] **Data layer first** (decisions #4, #5):
  - Add `SessionSummary` dataclass to `coach/models.py`
  - Add `ProgressTracker.get_recent_sessions(limit: int = 10) -> list[SessionSummary]`
  - Add `ProblemBank.get_topic_counts() -> dict[str, int]`
- [x] New CLI commands with Rich:
  - `coding-coach topics` — Rich table: topic + problem count (uses `get_topic_counts`)
  - `coding-coach history` — Rich table: last 10 sessions (uses `get_recent_sessions`)
- [x] Rich polish on existing commands:
  - `coding-coach start` — `console.status(...)` spinner during problem selection, colored output
  - `coding-coach report` — progress bars for topic mastery (solve_rate) in
    `reporter.generate_lifetime_report`
  - Session report (`reporter.generate_session_report`) — complexity column, color-coded pass/fail
- [x] Flags on `start` (decisions #2, #3):
  - `--language` — `type=click.Choice(["python"])`, default `python`; CLI-level stub only
  - `--timer` — int override of `time_limit_minutes`, threaded into COACH.md via
    `coach_writer.update_coach_md` (display only, no enforcement)
- [x] Error handling:
  - Missing API key → upfront guard in `start` with setup instructions (decision #1)
  - No problems for selected topic → suggest available topics (reuse the `available_topics`
    list already in `start`)
  - File watcher crashes → graceful recovery in `_watch_session` (decision #7)
- [x] Token efficiency: guard `generate_study_plan` on non-empty `report.per_topic` (decision #6)
- [x] Commit: "feat: polished CLI with Rich formatting"

### Claude Code prompt
```
Polish the coding-coach CLI with Rich. No new dependencies — Rich + click cover everything.
First build the data layer the new commands need: a SessionSummary dataclass +
ProgressTracker.get_recent_sessions, and ProblemBank.get_topic_counts. Then add `topics`
and `history` commands (Rich tables), progress bars for topic mastery in the reports, a
spinner during problem selection, and a `--timer` flag that displays the limit + elapsed in
COACH.md (no enforcement). Add a `--language` flag that only accepts "python" (stub for a
future JS phase — do not change the Problem schema). Finally, add an upfront ANTHROPIC_API_KEY
guard in `start` so a missing key prints setup instructions instead of a traceback, and only
call generate_study_plan when there's at least one recorded attempt.
```

### Milestone
✅ The terminal output looks professional — colored, formatted, with progress bars — and
`start` fails gracefully with setup instructions when the API key is missing.
✅ **ACHIEVED** — All tasks complete; 217 tests pass.

---

## Phase 9: Expand problem bank
**Goal:** Grow the bank from 5 problems to 50+ across the canonical 7 topics, every problem
schema-valid, every topic spanning easy→hard, and every expected output proven correct by a
reference solution run through the real verifier in CI.
**Time:** ~20–40 hours (authoring 45 verified problems is the bulk; the 3h original estimate
was wrong). Plan in topic batches with a verify→review→commit cadence per batch.
**Status:** ✅ COMPLETED — 50 problems across 7 topics, 277 tests green

### Pre-implementation decisions (resolved in design review)

These resolve gaps found auditing the original Phase 9 sketch against the actual code/data
model and against the features built in Phases 5–8. The original four-bullet task list
referenced display-style topic buckets, an unsupported graph type, a circular validation
story, and a generator — several of which would corrupt earlier-phase features.

1. **AI generator is OUT OF SCOPE this phase.** No `problems/generator.py`, no
   `generated_problems.json`, no new Anthropic SDK call. Phase 9 touches **zero** SDK code, so
   `TOKEN_EFFICIENCY.md` and the `claude-api` skill do not apply to the implementation.
   (Deferred deliberately — revisit as its own phase if infinite-practice generation becomes a
   goal. The generator's only real value, validating generated outputs, is replaced here by the
   reference-solution CI harness in decision #6, which we need for hand-authored problems anyway.)

2. **Canonical 7 kebab-case topics only** (single source of truth, matches
   `.claude/skills/add-problem/SKILL.md`): `arrays`, `linked-lists`, `trees`, `graphs`,
   `dynamic-programming`, `stacks-queues`, `sorting-searching`. The original display buckets
   are mapped, not used as data: "Arrays & Strings" → `arrays` (there is **no** `strings`
   topic); "Trees & Graphs" **splits** into distinct `trees` and `graphs` topics so Phase 7
   analytics (`GROUP BY topic`) and weakness detection stay granular. Human-friendly labels
   ("Trees & Graphs") belong in a display-name map in the Rich layer (`reporter.py` / the
   `topics` command), **never** in the `topic` field.

3. **Per-topic difficulty coverage is MANDATORY.** The bank is currently 4 easy + 1 medium,
   **zero hard**. Phase 7's `recommend_problems` bumps difficulty on >80% solve rate and calls
   `select_problem(topic, difficulty="hard")`, which **raises `ValueError`** when no problem
   exists at that tier (`bank.py` `select_problem`). Every topic must therefore have at least
   one `easy`, one `medium`, and one `hard` problem.

4. **Harden selection so a missing tier never crashes.** In `recommend_problems`
   (`analytics/tracker.py`), when a bumped difficulty has no candidate, fall back to the
   nearest available tier (or the unbumped tier) rather than letting `select_problem` raise.
   Keep `select_problem`'s `ValueError` for the genuinely-empty-topic case; callers must not
   reach it via the difficulty bump.

5. **Graph support — most shapes need NO new verifier type.** Correcting the "graphs are
   unsupported" assumption: `runner.py` `_build_harness` embeds inputs as Python literals and
   passes any param **not** in `param_types` straight through, and JSON round-trips nested
   lists fine. So:
   - Adjacency list → `list[list[int]]` (node `i`'s neighbors at index `i`). **No type.**
   - Edge list / `n` + edges → `int` + `list[list[int]]`. **No type.**
   - 2D grid / matrix → `list[list[int|str]]`. **No type.**
   - Object graph (`Node` with `.neighbors`, e.g. clone-graph) → register **`GraphNode`** in
     `verifier/type_registry.py`. Build this only because we author clone-graph-style problems.

6. **Reference-solution CI harness replaces the generator's validation (CORE TASK).** Starter
   code is just a signature with `pass`, so expected outputs can only be proven by running a
   *correct solution* through the verifier. Phase 5 already found two expected-output bugs in
   just 5 problems; with 45 new problems, bugs are a certainty without automation. Maintain
   reference solutions in **tests only** (never shipped in `problems.json`); a CI test runs each
   through `verifier.run_tests` and asserts `failed == 0 and error is None`.

7. **Single `problems.json` file** (matches the add-problem skill's append workflow). No
   per-topic file split this phase; defer if the file becomes unwieldy.

8. **No new `problem-design` skill — extend `add-problem` instead.** `add-problem` already
   documents the schema + validation; a second skill invites drift (the topic list already
   drifts between skill and data). Fold all Phase 9 guidance into `add-problem`.

### Problem count targets (sum = 45 new → 50 total; each topic spans easy→hard)

| topic | total | new |
|---|---|---|
| `arrays` (incl. strings) | 9 | 8 |
| `linked-lists` | 7 | 6 |
| `trees` | 7 | 6 |
| `graphs` | 7 | 7 |
| `dynamic-programming` | 8 | 7 |
| `stacks-queues` | 6 | 5 |
| `sorting-searching` | 6 | 6 |
| **total** | **50** | **45** |

### Tasks

**A. Verifier readiness (do FIRST — touches sandbox/IO → `/security-review` mandatory)**
- [ ] If clone-graph-style problems are in scope (recommended), add a `GraphNode` entry to
  `src/verifier/type_registry.py` (mirror the `TreeNode` `TypeSpec` shape):
  - `class_code`: `class GraphNode` with `__init__(self, val=0, neighbors=None)`
  - `builder_code` `_build_GraphNode(adj)`: build nodes from an adjacency list, wire
    `.neighbors`, return node 0 (BFS style, like `_build_TreeNode`)
  - `serializer_code` `_serialize_GraphNode(node)`: BFS back to an adjacency list with stable
    node ordering so comparison is deterministic
- [ ] Add a `GraphNode` correct/wrong case to `TestRunTestsComplexTypes` in `tests/test_verifier.py`
- [ ] Add a `list[list[int]]` pass-through test to `tests/test_verifier.py` (grids/adjacency
  lists currently work but are untested — lock the behavior in)
- [ ] Verify `_compare_outputs` (`runner.py`) handles every new output shape. Its `unordered`
  path only `sorted()`s a flat list. Prefer authoring deterministic output ordering; extend
  `_compare_outputs` with a canonical recursive sort **only if** a needed problem has genuinely
  doubly-unordered output (e.g. list-of-lists where inner order also varies)
- [ ] Respect sandbox limits (`sandbox.py`: 5s timeout, 256 MB, Python ~1000-frame recursion).
  Cap test-case input sizes; prefer iterative reference solutions for deep inputs. No sandbox
  code change expected — document this as an authoring constraint in the `add-problem` skill

**B. Reference-solution correctness harness (build BEFORE bulk authoring)**
- [ ] Add `tests/reference_solutions.py` (or a `tests/reference_solutions/` dir): a mapping of
  `problem_id → reference solution source string`. Not shipped in `problems.json`
- [ ] Add `tests/test_problem_correctness.py`: for every problem in the bank, look up its
  reference solution and assert `run_tests(reference, problem).failed == 0 and .error is None`.
  Fail loudly if a problem has no reference solution (forces coverage)

**C. Convert `tests/test_bank.py` from hardcoded counts to invariants**
- [ ] Remove "exactly 5 problems" and the 5 hardcoded IDs. Assert, for *every* problem:
  - unique kebab-case `id`; `topic` in the canonical 7; `difficulty` in `{easy, medium, hard}`
  - exactly 3 hints with levels `NUDGE`, `TECHNIQUE`, `PSEUDOCODE` in order
  - ≥8 test cases including ≥1 visible and ≥1 hidden
  - non-empty `optimal_time_complexity` and `optimal_space_complexity`
  - `starter_code` parses via `ast` and exposes exactly one top-level function
  - every `param_types` value is a registered type and names a real signature param;
    `return_type` is `None` or a registered type
- [ ] Add a per-topic tier-coverage test: each topic has ≥1 easy, ≥1 medium, ≥1 hard

**D. Author the 45 new problems (50 total), in topic batches**
- [ ] Per problem, follow `.claude/skills/add-problem/SKILL.md`: description with ≥2 examples;
  starter code (signature + any `param_types` class); ≥8 test cases (visible + hidden, with
  edge cases: empty / single / max-size / negatives / duplicates); 3 graduated Socratic hints;
  `optimal_time_complexity` + `optimal_space_complexity`; plus a reference solution added to the
  task-B fixture
- [ ] Per-batch cadence: author topic → add reference solutions →
  `pytest tests/test_problem_correctness.py tests/test_bank.py` green → `/code-review` →
  `/security-review` if the verifier was touched → commit

**E. Skill consolidation (no new skill)**
- [ ] Update `.claude/skills/add-problem/SKILL.md`: add the graph/grid representation
  conventions (decision #5), the per-topic difficulty-coverage rule, the
  input-size/recursion caveats, and the reference-solution test requirement. Do **not** create
  `problem-design/SKILL.md`

**F. Wrap up**
- [ ] Commit: "feat: expanded problem bank to 50+ verified problems across 7 topics"

### Claude Code prompt
```
Expand the coding-coach problem bank from 5 to 50+ problems across the canonical 7 kebab
topics (arrays, linked-lists, trees, graphs, dynamic-programming, stacks-queues,
sorting-searching). No AI generator this phase. First, verifier readiness: add a GraphNode
type to type_registry.py for clone-graph-style problems (adjacency lists and 2D grids are
plain list[list[int]] and need NO type). Then build a reference-solution CI harness
(tests/test_problem_correctness.py) that runs a correct solution for every problem through
verifier.run_tests and asserts all pass — this is how we guarantee hand-authored expected
outputs are correct. Convert tests/test_bank.py from hardcoded counts to per-problem
invariants plus per-topic easy/medium/hard coverage. Harden recommend_problems so a missing
difficulty tier falls back instead of raising ValueError. Then author problems in topic
batches, each batch verified by the correctness harness before committing.
```

### Milestone
✅ 50+ problems across all 7 canonical topics, each spanning easy→hard, with a CI harness that
proves every problem's expected outputs are correct and the adaptive-difficulty path never
crashes on a missing tier.

---

## Phase 10: Testing + documentation + ship
**Goal:** A clean, installable, CI-backed v1.0 — close the real test gaps, make the
package PyPI-ready, and document it.
**Time:** ~4 hours
**Status:** ✅ COMPLETED — 297 tests green at 91% coverage; package builds and installs.

### Pre-implementation decisions (resolved in design review)

The original Phase 10 was **stale** — written before Phases 1–9 existed. Auditing it
against the real codebase showed most of its "write tests" list was already done and the
shipping half was under-specified. Resolutions:

1. **Most of the test work is ALREADY DONE (Phases 1–9).** The repo had **277 passing
   tests** before this phase, including: unit tests for models/bank/sandbox/hint
   engine/complexity; the full-session-flow integration coverage in
   `tests/test_orchestrator.py`; the **hint solution-leak check**
   (`tests/test_hint_engine.py`); **sandbox safety** (timeout, no `shell=True`, temp
   cleanup in `tests/test_verifier.py`); and the **reference-solution correctness
   harness** (`tests/test_problem_correctness.py`). Do NOT re-author these. The only
   real test gaps were `coach/cli.py` and `analytics/reporter.py` (both 0% coverage).

2. **PyPI-ready: rename the install namespace `src.*` → `coding_coach`.** The package
   installed as `import src.coach` with entry point `src.coach.cli:main` — fine for a
   GitHub checkout, wrong for PyPI (`src` is generic and collides). The rename is
   mechanical; steps are embedded verbatim below so a cheaper model can run it.

3. **Skip mypy.** Lint with `ruff` only. (Type hints are mandated and present; a strict
   mypy pass over ~2,100 LOC is its own project — revisit later as advisory.)

4. **Python 3.11–3.12.** Bump `requires-python` to `>=3.11` and CI-matrix only versions
   we actually test. The old `>=3.9` claim was never verified (dev runs 3.12). The
   harmless `from __future__ import annotations` stays.

5. **Skip the demo GIF.** The tool needs VS Code + a live API key, so it can't be
   captured headlessly. README ships with text + code-block examples; add a GIF later
   without blocking the release.

6. **Make the package ready, don't auto-publish.** `python -m build` + `twine check` +
   a clean-venv install prove the package works. The actual `twine upload` to PyPI is a
   manual, tokened step left to the maintainer.

### Tasks

**A. Package rename `src` → `coding_coach` (mechanical — do FIRST, isolated commit)**
- [x] `git mv src coding_coach`
- [x] Repo-wide replace in every `.py` under `coding_coach/` and `tests/`:
  `from src.` → `from coding_coach.`, `import src.` → `import coding_coach.`, and patch
  target strings `"src.<mod>..."` → `"coding_coach.<mod>..."` (the autouse mocks in
  `tests/test_orchestrator.py` and `patch(...)` targets in the engine/tracker tests).
- [x] `pyproject.toml`: entry point → `coding_coach.coach.cli:main`; replace the manual
  `packages = [...]` with `[tool.setuptools.packages.find] include = ["coding_coach*"]`;
  add `[tool.setuptools.package-data] coding_coach = ["problems/*.json"]` so the bank
  ships in the wheel.
- [x] Confirm `bank.py` loads `problems.json` package-relative
  (`Path(__file__).parent / "problems.json"`) — it already did.
- [x] Update `src.`-references in `CLAUDE.md`.
- [x] Gate: `pip install -e .`, `pytest` fully green, no stray `src.` references.

**B. Close the two real test gaps**
- [x] `tests/test_cli.py` (Click `CliRunner`): `--version`/`--help`; `start` missing-key
  guard exits 1; `start` unknown-topic `ValueError` path; `topics`/`history`
  (empty + seeded)/`report`. SDK + tracker mocked; the interactive watcher loop is out
  of scope (already covered by orchestrator tests).
- [x] `tests/test_reporter.py`: empty-state messages; `_mastery_bar` color thresholds +
  fill width; complexity column only when present; weakness Tip panel — asserted against
  a recording `rich.Console`.

**C. Shared fixtures**
- [x] `tests/conftest.py` — session-autouse fixture injecting a dummy `ANTHROPIC_API_KEY`
  so the SDK-backed engines construct without a real key (CI runs keyless). The
  missing-key tests still `delenv` per-test, overriding it.

**D. pyproject metadata + version alignment**
- [x] Version unified to `1.0.0` (pyproject + `cli.py VERSION`); `requires-python>=3.11`;
  added `readme`, `license`, `authors`, `keywords`, `classifiers`, `[project.urls]`;
  added `pytest-cov` to the `dev` extra; added `[tool.ruff]` (`line-length=100`,
  `target-version="py311"`). One-time `ruff format` normalization applied repo-wide.

**E. LICENSE + build sanity**
- [x] `LICENSE` (MIT, 2026).
- [x] `python -m build` + `twine check dist/*` PASS; clean-venv `pip install` of the
  wheel → `coding-coach --version` and `coding-coach topics` work (proves
  `problems.json` shipped in the wheel).

**F. GitHub Actions CI** (`.github/workflows/ci.yml`)
- [x] `push` + `pull_request`; matrix py3.11/3.12; `ruff check` + `ruff format --check` +
  `pytest --cov`. No `ANTHROPIC_API_KEY` secret needed (SDK mocked, conftest dummy key).
  Second `build` job runs `python -m build` + `twine check` on push.

**G. README.md**
- [x] Pitch + badges; install (`pip install coding-coach` / editable dev); quick start
  with the magic-comment table; "How it works" (watcher → orchestrator state machine →
  sub-agents → COACH.md); architecture + **token-efficiency** design notes; commands;
  contributing (add-problem skill + reference-solution requirement). No GIF.

**H. Ship**
- [ ] Create the GitHub repo, push, confirm CI green, tag `v1.0.0`.
- [ ] OPTIONAL/MANUAL: `twine upload dist/*` to publish on PyPI (needs a PyPI token).

### Milestone
✅ 297 tests pass at 91% coverage; `ruff` clean; `python -m build` + `twine check` pass
and the wheel installs and runs in a clean venv. Remaining to "live": create the GitHub
repo + push (CI then runs), and the optional manual PyPI upload.

---

## Phase summary

| Phase | What you build | Agent concept learned | Time |
|-------|---------------|----------------------|------|
| 0 | Project scaffold | — | 1h |
| 1 | Data models + problems | — | 2h |
| 2 | File watcher + workspace | File system events | 3h |
| 3 | Orchestrator | Agent loop, state machine | 3h |
| 4 | Hint engine | Sub-agent constraints, prompt eng | 3h |
| 5 | Code verifier | Sandboxed execution | 3h |
| 6 | Complexity analyzer | Structured LLM output | 2h |
| 7 | Analytics + adaptive | Persistent state, recommendations | 3h |
| 8 | CLI polish | Developer UX | 2h |
| 9 | Problem bank expansion | AI-powered generation, skills | 3h |
| 10 | Testing + docs + ship | CI/CD, documentation | 4h |
| **Total** | | | **~29h** |

---

## Claude Code sub-agents to create along the way

```
.claude/agents/hint-coach.md        # Reviews hint quality (Phase 4)
.claude/agents/complexity-reviewer.md  # Reviews complexity analysis (Phase 6)
.claude/agents/test-writer.md       # Helps write test cases (Phase 10)
```

## Claude Code skills to create

```
.claude/skills/add-problem/SKILL.md      # How to design good problems (extended in Phase 9; no separate problem-design skill)
.claude/skills/debugging/SKILL.md        # How to debug the agent (Phase 3)
```

---

## Interview talking points

After building this, you can speak to:

1. **Agent architecture**: "I built a state machine orchestrator that coordinates 4 specialized sub-agents — each with different constraints and responsibilities."

2. **Prompt engineering**: "The hardest part was the hint agent's system prompt. It knows the solution but is constrained to never reveal it — only ask Socratic questions. I iterated on this prompt extensively."

3. **Safety**: "I run untrusted user code in a sandboxed subprocess with timeouts and memory limits. I considered attack vectors like infinite loops and memory bombs."

4. **Adaptive systems**: "The analytics agent tracks performance across sessions and adjusts problem difficulty. It identifies weakness patterns using an LLM and generates targeted practice plans."

5. **Developer experience**: "I designed the UX so everything happens inside the user's IDE. The magic comment system means zero context-switching — hints appear in a markdown preview pane while you code."

6. **Trade-offs**: "I chose the file-watcher approach over a VS Code extension because it's editor-agnostic and much simpler to maintain, even though an extension would allow richer integration."
