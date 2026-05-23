# complexity/ — Big-O Analysis Sub-Agent

Uses Claude to analyze time and space complexity of user code.

## Required JSON Output Schema

The complexity analyzer must always return valid JSON with this exact structure:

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

### Field Descriptions

- **time_complexity**: What the user's code achieves (e.g., "O(n²)", "O(n log n)")
- **space_complexity**: Extra space used (e.g., "O(n)" for a hash map)
- **explanation**: Plain English explanation of why those complexities
- **is_optimal**: Boolean — is this solution optimal for the problem?
- **optimal_time**: What the best known solution can achieve (for comparison)
- **optimal_space**: Space complexity of the optimal solution
- **improvement_hint**: If not optimal, suggest how to improve (null if already optimal)

## Validation Rules

Before returning results to the orchestrator:
1. Parse JSON — must be valid JSON
2. Validate all required fields are present
3. Validate complexity notation matches `O(...)` pattern
4. If JSON invalid → return error string instead

## ComplexityAnalyzer Class

```python
class ComplexityAnalyzer:
    def analyze(
        self,
        code: str,
        problem_context: str,
    ) -> dict:
        """Analyze code complexity. Returns dict matching schema above."""
        # System prompt enforces JSON output
        # Include problem context for accuracy
        # Parse and validate JSON before returning
```

## Testing Complexity Analysis

Manual verification (after implementation):
- Correct O(n) solution → returns "O(n)" ✓
- Correct O(n²) solution → returns "O(n²)" ✓
- Suboptimal solution → is_optimal=false + improvement_hint ✓
- Invalid code → error handling ✓
