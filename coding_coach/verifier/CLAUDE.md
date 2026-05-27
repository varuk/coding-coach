# verifier/ — Safe Code Execution & Test Runner

Runs untrusted user code in an isolated subprocess. Security is critical.

## Sandbox Security Rules

1. **Never use `shell=True`** — spawns shell which can escape sandbox
2. **Temp files in isolated dir** — write to tempfile, never user-provided path
3. **Timeout enforcement** — 5 second hard limit, kill subprocess if exceeded
4. **No network access** — subprocess inherits no network, but this isn't enforced in MVP
5. **Resource limits** — on Linux, use `resource` module to cap memory

Violation of any rule = reject the implementation in code review.

## Test Runner Contract

**Input**: 
- user_code: `str` (Python code)
- problem: `Problem` (with test cases)

**Output**: 
- `TestResults` dataclass with:
  - `passed: int` (number of passing tests)
  - `failed: int` (number of failing tests)
  - `tests: list[TestResult]` (per-test details)
  - `error: str | None` (syntax/runtime error if present)

## Test Case Handling

For each test case:
1. Write a test script that imports the user's function
2. Execute the test script in sandbox (subprocess)
3. Capture stdout, stderr, exit code, duration
4. Compare actual output to expected output
5. Mark as pass or fail

## Error Handling

- **SyntaxError**: Catch, extract line number, return user-friendly message
- **TimeoutError**: Message: "Your solution timed out (>5s). Consider a more efficient approach."
- **RuntimeError**: Show error message, but keep session in CODING state
- **ImportError**: User code tried to import something. Block and explain.

## Hidden Test Handling

For hidden test cases (marked `is_hidden=True`):
- Show pass/fail count: "12/12 tests passed" or "10/12 tests passed"
- Do NOT show expected output for failed hidden tests
- Show expected output only for non-hidden tests

Example output:
```
✓ Visible tests: 5/5 passed
○ Hidden tests: 7/12 passed (details hidden)
```

## Key Classes

```python
@dataclass
class TestResult:
    test_case: TestCase
    passed: bool
    actual_output: str | None
    error: str | None
    duration_ms: float

@dataclass
class TestResults:
    passed: int
    failed: int
    tests: list[TestResult]
    error: str | None = None  # SyntaxError, TimeoutError, etc.
```
