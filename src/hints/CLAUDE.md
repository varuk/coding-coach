# hints/ — Socratic Hint Engine

The hint engine is the hardest component to get right. It must guide without spoiling.

## Core Constraint

**NEVER reveal a runnable solution, variable names, or Python syntax.** Pseudocode (numbered, language-neutral steps) is permitted at levels 3–5 and nowhere else. This constraint drives the entire subsystem.

## Hint Architecture: 5 levels, 3 pre-baked + 2 LLM

A student gets at most **5 hints per problem**. The first three are free; only the last two cost tokens.

| # | Source | Level | Notes |
|---|---|---|---|
| 1 | Pre-baked (`problems.json`) | NUDGE | Free |
| 2 | Pre-baked | TECHNIQUE | Free |
| 3 | Pre-baked | PSEUDOCODE | Free |
| 4 | **LLM** (`engine.py`) | PSEUDOCODE | More specific than the pre-baked pseudocode, but leaves room to discover |
| 5 | **LLM** | PSEUDOCODE | Final hint before `:solution`; maximum detail short of runnable code |

The orchestrator serves hints 1–3 from `problems.json` directly. `HintEngine` is invoked **only for hints 4 and 5**, and LLM hints are **capped at 2 per problem**. After hint 5, suggest `# :solution` — do not generate more hints.

## Pre-baked levels (1–3)

- **Level 1 — NUDGE**: Vague directional question. *"What data structure would let you look up values in O(1)?"*
- **Level 2 — TECHNIQUE**: Name the technique. *"This is a classic two-pointer problem. Where would you place them?"*
- **Level 3 — PSEUDOCODE**: Numbered high-level steps, no code. *"1. Initialize two pointers at start and end. 2. While they haven't crossed, check if they sum to target..."*

## LLM levels (4–5)

Both operate at PSEUDOCODE depth, escalating in specificity. The engine is told whether it is generating LLM hint **1 of 2** (hint 4) or **2 of 2** (hint 5):

- **Hint 4** — more specific than the pre-baked pseudocode; still leaves a gap for the student.
- **Hint 5** — the last hint before solution reveal; every step described, nothing coded.

## Escalation Rules

- **Explicit triggers only.** Every hint is requested by the student (`# :hint`). There are **no idle/auto-hints** — a timer must never trigger an API call. (See `TOKEN_EFFICIENCY.md` #2.)
- Increment one level per request: 1 → 2 → 3 → 4 → 5.
- After hint 5: stop hinting; point the student to `# :solution`.

## Token Efficiency (mandatory — see `TOKEN_EFFICIENCY.md`)

- **Pre-baked first**: never call the LLM for hints 1–3.
- **Cap**: at most 2 LLM hints per problem.
- **Model**: Haiku (`claude-haiku-4-5-20251001`).
- **Prompt caching**: the system prompt and the problem block (title + description + starter code) carry `cache_control: {"type": "ephemeral"}`; only the student's current-code block is dynamic.
- **No unbounded context**: pass the current code snapshot, not an edit-history replay.

## Prompt Patterns to Follow

Good hint:
```
"You've correctly identified that we need to iterate through the array.
Think about the data structure that would help you find duplicates faster than O(n²).
What structure lets you check 'have I seen this before?' in O(1)?"
```

Bad hint (reveals answer):
```
"Use a set to store seen values, then check if num in seen."
```

Bad hint (too vague):
```
"Use a better approach."
```

## HintEngine Class

```python
class HintEngine:
    async def generate_hint(
        self,
        problem: Problem,
        current_code: str,
        hint_level: HintLevel,
        llm_hint_number: int,  # 1 or 2 — which of the two LLM hints this is
    ) -> str:
        """Generate LLM hint 4 or 5. Async; uses Haiku with prompt caching.
        Returns a fallback message on API error; never raises to the caller."""
```

## Testing Hints

For each hint, manually verify (and see the `hint-coach` agent):
1. Does it reveal the solution? (must answer "no")
2. Does it provide a useful direction? (must answer "yes")
3. Could a student solve it without this hint? (must answer "yes")
4. Is it at the correct escalation level for the request number?
