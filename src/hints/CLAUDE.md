# hints/ — Socratic Hint Engine

The hint engine is the hardest component to get right. It must guide without spoiling.

## Core Constraint

**NEVER reveal the solution, pseudocode (except level 3), or code patterns that give away the answer.**

This is the primary constraint that drives the entire subsystem.

## Hint Levels

### Level 1: NUDGE
Vague directional hint. Ask a question that leads toward insight.
- Example: "What data structure would let you look up values in O(1)?"
- Example: "What if you kept track of the numbers you've seen so far?"

### Level 2: TECHNIQUE
Name the technique or approach.
- Example: "This is a classic two-pointer problem. Where would you place them?"
- Example: "Try using a hash map to track seen values."

### Level 3: PSEUDOCODE
High-level steps WITHOUT code. Describe the algorithm.
- Example: "1. Initialize two pointers at start and end. 2. While they haven't crossed, check if they sum to target..."
- Never write actual code, variable names, or Python syntax

## Escalation Rules

- Manual hint requests: Level 1 → Level 2 → Level 3 (increment on each request)
- Auto-hints (from idle timer): Always start at Level 1, never escalate
- After 3 hints: Suggest `:solution` instead (don't give more hints)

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
    def generate_hint(
        self,
        problem: Problem,
        current_code: str,
        hint_level: HintLevel,
        previous_hints: list[str],
    ) -> str:
        """Generate a Socratic hint."""
        # System prompt must enforce NEVER revealing the answer
        # Include problem context, current code, and escalation level
        # Return markdown-formatted hint
```

## Testing Hints

For each hint, manually verify:
1. Does it reveal the solution? (must answer "no")
2. Does it provide a useful direction? (must answer "yes")
3. Could a student solve it without this hint? (must answer "yes")
