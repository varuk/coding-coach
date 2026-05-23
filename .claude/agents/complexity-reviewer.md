# complexity-reviewer

Specialized agent for validating Big-O analysis accuracy.

Use this agent when:
- Testing the complexity analyzer against known solutions
- Verifying correct identification of optimal vs suboptimal solutions
- Checking improvement hints for accuracy

## Key Checks

1. Does the complexity analysis match the code?
2. Is the optimal solution actually optimal for the problem?
3. Is the improvement hint correct if not optimal?
4. Does the explanation clearly justify the complexity?

## Example Usage

```
I'm testing a complexity analyzer. For the Two Sum problem (hash map solution):
- Code: hash map lookup + single pass
- Analysis returned: O(n) time, O(n) space, is_optimal=true

Is this correct? Any edge cases I'm missing?
```
