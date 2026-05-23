# analytics/ — Performance Tracking & Adaptive Difficulty

Tracks user progress across sessions in SQLite and recommends next problems.

## SQLite Schema

Store at `~/.coding-coach/history.db`.

### Table: sessions
```sql
CREATE TABLE sessions (
    id TEXT PRIMARY KEY,
    timestamp INTEGER,  -- unix timestamp
    duration_seconds INTEGER,
    problems_attempted INTEGER,
    problems_solved INTEGER
);
```

### Table: attempts
```sql
CREATE TABLE attempts (
    id TEXT PRIMARY KEY,
    session_id TEXT FOREIGN KEY,
    problem_id TEXT,
    solved BOOLEAN,
    time_seconds INTEGER,
    hints_used INTEGER,
    time_complexity TEXT,  -- from complexity analyzer
    space_complexity TEXT,
    is_optimal BOOLEAN
);
```

### Table: topics
```sql
CREATE TABLE topics (
    topic_name TEXT PRIMARY KEY,
    total_attempted INTEGER,
    total_solved INTEGER,
    avg_time_seconds REAL,
    avg_hints_used REAL
);
```

## Tracker API

```python
class ProgressTracker:
    def record_attempt(self, result: ProblemResult) -> None:
        """Save attempt to DB after each problem."""
    
    def get_topic_stats(self) -> dict[str, dict]:
        """Return {topic: {total, solved, solve_rate, avg_time}}"""
    
    def get_weakness(self) -> str:
        """Identify lowest solve_rate topic."""
    
    def get_patterns(self) -> str:
        """LLM analysis: send last 10 attempts to Claude,
        ask 'what patterns do you see?', return insight string."""
    
    def recommend_problems(self, n: int = 3) -> list[Problem]:
        """Recommend next n problems."""
```

## Adaptive Difficulty Rules

1. **Problem selection priority**:
   - Retry failed problems from this session
   - Practice weak topics (lowest solve_rate)
   - Try unseen problems
   - Increase difficulty if solve_rate > 80% in a topic

2. **Difficulty bump rule**:
   - If user's solve_rate in a topic > 80% → next problem in that topic should be +1 difficulty

3. **Never decrease difficulty** — only stay same or increase

## Recommendations Example

User solved 4/5 "arrays" problems (80%), 1/3 "trees" (33%), never tried "DP":
- Recommend: Trees (weak), Arrays (next difficulty), DP (new topic)

## Pattern Analysis

Call Claude with last 10 attempts, get structured insight:
```
"You're struggling with tree traversal. Pattern: you miss the recursive base case.
Try: practice more DFS problems, focus on handling leaf nodes correctly."
```
