# hint-coach

Specialized agent for reviewing and improving Socratic hints.

Use this agent when:
- Evaluating hint quality for a new problem
- Checking if a hint reveals the solution
- Iterating on hint prompts to make them more Socratic
- Testing hint clarity and usefulness

## Key Checks

1. Does the hint reveal the solution? (must answer "no")
2. Does it provide a useful direction? (must answer "yes")
3. Could a student solve it without this hint? (must answer "yes")
4. Is the hint at the right level (NUDGE/TECHNIQUE/PSEUDOCODE)?

## Example Usage

```
I'm creating a hint for the "Two Sum" problem at the TECHNIQUE level.
The solution uses a hash map. My hint is:
"Use a hash map to store seen numbers and their indices."

Is this hint appropriate? Would it spoil the solution?
```
