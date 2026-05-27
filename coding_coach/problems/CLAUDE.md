# problems/ — Problem Bank & Selection

Manages problem definitions, loading, and selection by topic/difficulty.

## Problem JSON Schema

Each problem in `problems.json` must have this structure:

```json
{
  "id": "two-sum",
  "title": "Two Sum",
  "topic": "arrays",
  "difficulty": "easy",
  "description": "Given an array of integers nums and an integer target, return the indices of the two numbers that add up to target.",
  "starter_code": "def two_sum(nums: list[int], target: int) -> list[int]:\n    pass",
  "test_cases": [
    {
      "input": {"nums": [2, 7, 11, 15], "target": 9},
      "expected_output": [0, 1],
      "is_hidden": false,
      "description": "Basic case with solution"
    }
  ],
  "time_limit_minutes": 20,
  "hints": [
    {
      "level": "NUDGE",
      "text": "What data structure would let you look up a value in O(1)?"
    },
    {
      "level": "TECHNIQUE",
      "text": "Use a hash map to store seen numbers and their indices."
    },
    {
      "level": "PSEUDOCODE",
      "text": "1. Create an empty map. 2. For each number, calculate complement (target - number). 3. If complement is in map, return indices. 4. Add number to map."
    }
  ]
}
```

## Quality Rules

- **Description**: Clear problem statement with at least 2 examples
- **Starter code**: Function signature with type hints, body is `pass`
- **Test cases**: Minimum 8, including:
  - Basic cases (1-2 examples from problem description)
  - Edge cases (empty input, single element, max size)
  - Hidden cases (extra validation not shown to user)
- **Hints**: Exactly 3, following Socratic method (NUDGE → TECHNIQUE → PSEUDOCODE)
- **Difficulty**: "easy", "medium", or "hard" (string)
- **Topic**: Must match available topics in bank

## Available Topics

- arrays
- linked-lists
- trees
- graphs
- dynamic-programming
- stacks-queues
- sorting-searching

## ProblemBank Class

```python
class ProblemBank:
    def load_problems(self) -> list[Problem]:
        """Load all problems from problems.json."""
    
    def get_topics(self) -> list[str]:
        """Return list of available topics."""
    
    def select_problem(
        self,
        topic: str,
        difficulty: str | None = None,
        exclude_ids: list[str] | None = None,
    ) -> Problem:
        """Pick an appropriate problem, excluding already-attempted ones."""
```

## Problem Dataclass

```python
@dataclass
class Problem:
    id: str
    title: str
    topic: str
    difficulty: str
    description: str
    starter_code: str
    test_cases: list[TestCase]
    time_limit_minutes: int
    hints: list[Hint]

@dataclass
class TestCase:
    input: dict | list
    expected_output: any
    is_hidden: bool
    description: str

@dataclass
class Hint:
    level: str  # "NUDGE", "TECHNIQUE", "PSEUDOCODE"
    text: str
```
