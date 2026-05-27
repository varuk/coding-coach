# complexity/ — Big-O Analysis Sub-Agent

Uses Claude (async Anthropic SDK) to analyze time and space complexity of user code.
Called by the orchestrator ONCE, on the first successful solve only (see the project-root
Token Efficiency Constraints). Returns a typed `ComplexityResult`, never a raw dict.

## ComplexityResult

`analyze` returns a `ComplexityResult` dataclass (defined in `coach/models.py`, the canonical
home for all dataclasses) or `None` on any failure. Fields:

```python
@dataclass
class ComplexityResult:
    time_complexity: str       # what the user's code achieves, e.g. "O(n²)", "O(n log n)"
    space_complexity: str      # extra space used, e.g. "O(n)" for a hash map
    explanation: str           # plain-English justification of the complexities
    is_optimal: bool           # user's code vs. the known optimal reference for this problem
    optimal_time: str          # the problem's known optimal time (see field provenance below)
    optimal_space: str         # the problem's known optimal space
    improvement_hint: str | None  # how to improve if not optimal; None if already optimal
```

### Field provenance (important)

The LLM is trusted ONLY for `time_complexity`, `space_complexity`, `explanation`,
`is_optimal`, and `improvement_hint`. `optimal_time` / `optimal_space` are filled from
`problem.optimal_time_complexity` / `problem.optimal_space_complexity` (the known reference) —
do NOT trust the model to echo them back. The reference is also passed into the prompt so the
model can judge `is_optimal` against it instead of inventing the optimum.

## LLM JSON Output

The model is asked to respond with ONLY this JSON (no prose, no code fences):

```json
{
  "time_complexity": "O(n)",
  "space_complexity": "O(1)",
  "explanation": "The outer loop iterates through each element once (n), and the inner operation (hash lookup) is O(1)...",
  "is_optimal": true,
  "optimal_time": "O(n)",
  "optimal_space": "O(1)",
  "improvement_hint": null
}
```

Use response prefill (start the assistant turn with `{`) to force clean JSON, prepend `{` to
the response text before `json.loads`, and strip ```` ```json ```` fences defensively in case
the model adds them anyway.

## Parsing & Validation Rules

1. Parse JSON (after prefill/fence handling)
2. Validate all required fields are present
3. Complexity-notation check is LOOSE only: `^O\(.+\)$`, or skip it. A strict charset regex
   wrongly rejects valid answers like `O(n log n)`, `O(V + E)`, `O(2^n)`, `O(n!)`.
4. On any failure (`json.JSONDecodeError`, missing fields, `anthropic.APIError`,
   `anthropic.APITimeoutError`, `anthropic.AuthenticationError`) → return `None`.
   The orchestrator then shows test results only and never crashes.

## ComplexityAnalyzer Class

```python
class ComplexityAnalyzer:
    def __init__(self) -> None:
        # Validate ANTHROPIC_API_KEY; raise RuntimeError with a clear message if missing
        # (mirror HintEngine). Wraps anthropic.AsyncAnthropic.
        ...

    async def analyze(
        self,
        problem: Problem,
        code: str,
    ) -> ComplexityResult | None:
        """Analyze code complexity. Returns ComplexityResult, or None on failure."""
        # Model: claude-haiku-4-5-20251001; max_tokens via a named MAX_ANALYSIS_TOKENS constant
        # Prompt caching (kept for consistency; ~no savings for a once-per-problem call):
        #   Block 1 (cacheable, ephemeral): system prompt + problem description + optimal reference
        #   Block 2 (dynamic): the user's code to analyze
        # Takes the Problem and formats context internally (mirrors HintEngine.generate_hint)
```

## Testing Complexity Analysis

`tests/test_complexity.py` mirrors `tests/test_hint_engine.py` (mock the AsyncAnthropic client):
- Raises without API key; correct model used; `MAX_ANALYSIS_TOKENS` passed
- Block 1 has `cache_control: {"type": "ephemeral"}`, Block 2 does not
- Valid JSON → parsed `ComplexityResult`; fenced JSON still parses
- Invalid JSON / `APIError` / `AuthenticationError` → returns `None`

Manual verification with known solutions:
- Correct O(n) solution → `time_complexity == "O(n)"`
- Correct O(n²) solution → `time_complexity == "O(n²)"`
- Suboptimal solution → `is_optimal is False` + non-null `improvement_hint`
