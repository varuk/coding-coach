# analytics/ — Performance Tracking & Adaptive Difficulty

Tracks user progress across sessions in SQLite and recommends next problems.

## Token efficiency (non-negotiable — read `TOKEN_EFFICIENCY.md` #7)

All stat aggregation is **pure Python / SQL** (`GROUP BY`). The ONLY LLM call in this module
is `generate_study_plan` — one Sonnet call at session end, on an already-aggregated stats
object. Never call the LLM per-attempt, per-event, or to "find patterns" — that is a `GROUP BY`,
not a token spend.

## SQLite Schema

Store at `~/.coding-coach/history.db`. Create the parent dir if missing; use
`CREATE TABLE IF NOT EXISTS`. Store `timestamp` as unix seconds (from a tz-aware datetime).

### Table: sessions
```sql
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    timestamp INTEGER NOT NULL,         -- unix seconds
    duration_seconds INTEGER NOT NULL,
    problems_attempted INTEGER NOT NULL,
    problems_solved INTEGER NOT NULL
);
```

### Table: attempts
`topic` and `difficulty` are **denormalized onto each row** — analytics groups by topic, and
the problem bank is not in the DB. Complexity is **flattened into columns** (not a JSON blob):
those three fields are all analytics queries, and a blob is opaque to SQL. They are `NULL` when
the problem was never solved or analysis failed (depends on Phase 6 solve-tracking).
```sql
CREATE TABLE IF NOT EXISTS attempts (
    id TEXT PRIMARY KEY,
    session_id TEXT,                    -- references sessions(id)
    problem_id TEXT NOT NULL,
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    solved INTEGER NOT NULL,            -- 0/1
    time_seconds INTEGER NOT NULL,
    hints_used INTEGER NOT NULL,
    attempt_count INTEGER NOT NULL,
    time_complexity TEXT,              -- from ComplexityResult; NULL if unsolved/failed
    space_complexity TEXT,
    is_optimal INTEGER                  -- 0/1/NULL
);
```

### No `topics` table
Per-topic stats are **derived** with a `GROUP BY` over `attempts`. A stored aggregate table
would drift on every insert (update anomaly) for no benefit at student scale. Compute on the
fly, or expose a SQL `VIEW` if you want a named query.

## Return types: dataclasses, never raw dicts

Per the root `CLAUDE.md` mandate. Defined in `coach/models.py` (canonical home for dataclasses):

```python
@dataclass
class TopicStats:
    topic: str
    total_attempted: int
    total_solved: int
    solve_rate: float          # total_solved / total_attempted
    avg_time_seconds: float
    avg_hints: float

@dataclass
class PatternReport:
    per_topic: dict[str, TopicStats]
    weakest_topic: str | None          # lowest solve_rate; None if no history
    most_hinted_topic: str | None
    avg_time_by_difficulty: dict[str, float]
```

A `dict[str, TopicStats]` keyed by topic is fine — the rule forbids ad-hoc `dict[str, Any]`
records, not mappings of key → dataclass.

## Tracker API

```python
class ProgressTracker:
    def record_attempt(self, session_id: str, result: ProblemResult, problem: Problem) -> None:
        """Insert one attempt. `problem` supplies topic/difficulty (denormalized)."""

    def record_session(self, session: Session) -> None:
        """Insert the aggregate sessions row at session end."""

    def get_topic_stats(self) -> dict[str, TopicStats]:
        """GROUP BY topic — pure SQL/Python."""

    def get_weakness(self) -> str | None:
        """Lowest solve_rate topic; None if no history."""

    def get_patterns(self) -> PatternReport:
        """Pure Python (NO LLM): solve rate + avg hints per topic,
        avg time per difficulty, weakest + most-hinted topic."""

    def generate_study_plan(self, report: PatternReport) -> str | None:
        """ONE Sonnet call at session end. Returns None on any anthropic error
        so the report degrades to numbers-only and never crashes."""

    def recommend_problems(self, bank: ProblemBank, n: int = 3) -> list[Problem]:
        """Next n problems: retry-failed > weak topics > unseen, with difficulty bump."""
```

## Study-plan LLM call

- Model: `STUDY_PLAN_MODEL = "claude-sonnet-4-6"` (named constant; Sonnet justified for synthesis
  per `TOKEN_EFFICIENCY.md` #6). Mirror `ComplexityAnalyzer`: validate `ANTHROPIC_API_KEY`,
  wrap `anthropic.AsyncAnthropic`, return `None` on `APIError`/`APITimeoutError`/`AuthenticationError`.
- Input: the aggregated `PatternReport` (small) — **no** prompt caching (a once-per-session call
  on a tiny input won't clear the cache minimum; same reasoning as Phase 6 complexity decision #9).
- Explicit-only: session end. Never per-attempt or background.

## Adaptive Difficulty Rules

Ordering is the named constant `DIFFICULTY_ORDER = ("easy", "medium", "hard")`.

1. **Selection priority** (in `recommend_problems`):
   - Retry failed problems from this session — fetch by id via `ProblemBank.get_problem_by_id`
     (`select_problem` is random and can't target a specific failure)
   - Then weak topics (lowest solve_rate)
   - Then unseen problems
2. **Difficulty bump**: if a topic's solve_rate > 80% → next problem in that topic is +1 in
   `DIFFICULTY_ORDER`, **capped at `hard`** (no +1 beyond the top).
3. **Never decrease difficulty** — only stay the same or increase.

## Concurrency

`sqlite3` is synchronous; the watcher runs an asyncio loop. Confine writes to the session-end
boundary, or wrap mid-session writes in `run_in_executor` (as `run_tests` is). Don't block the
event loop.

## Testing (`tests/test_tracker.py`)

Mirror existing test modules:
- In-memory DB (`sqlite3.connect(":memory:")`); seed attempts → assert `get_topic_stats`,
  `get_weakness`, `get_patterns`
- Deterministic `recommend_problems` (retry-first, bump at >80%, cap at hard, never decrease)
- `generate_study_plan` with a mocked AsyncAnthropic client; `APIError` → `None`
