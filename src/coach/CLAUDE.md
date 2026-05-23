# coach/ — CLI, Watcher, Orchestrator, Models

Central hub for orchestration, state machine, file watching, and session management.

## State Machine (Orchestrator States)

```
PRESENTING → CODING → (HINTING | TESTING) → REVIEWING → COMPLETE
```

- **PRESENTING**: Showing problem description and starter code
- **CODING**: User is editing solution.py
- **HINTING**: Delivering a hint (transitions back to CODING)
- **TESTING**: Running test cases against user code
- **REVIEWING**: Showing test results or complexity analysis
- **COMPLETE**: Problem solved or user ended session (waiting for :next or :end)

## Orchestrator Contract

**Input**: `on_file_change(new_code: str, diff: str, magic_command: str | None)`
**Output**: Calls `coach_writer.update_coach_md()` with new content

**State Transitions**:
- `:hint` → HINTING, call hint engine, escalate level, return to CODING
- `:submit` → TESTING, run test cases, show results
- `:next` → load next problem, reset state to PRESENTING
- `:end` → generate session report, stop watcher
- `:solution` → reveal solution, stay in REVIEWING
- idle > threshold (auto-hint) → suggest hint in HINTING
- code changed (no command) → stay CODING, log progress

## Watcher Flow

1. Listen for changes to solution.py
2. Read new file content
3. Diff against previous version (use `difflib`)
4. Detect magic comments: `# :hint`, `# :submit`, `# :next`, `# :end`, `# :solution`
5. Strip detected magic comment from file
6. Call orchestrator.on_file_change() with code, diff, command
7. Track idle time since last meaningful change

## Session Model Fields

```python
@dataclass
class Session:
    id: str
    timestamp: datetime
    problems_attempted: list[ProblemResult]
    total_time: timedelta
    weakness_areas: dict[str, float]  # topic → solve_rate
```

## Key Classes

- `Orchestrator` — state machine, event dispatcher, session holder
- `Session` — immutable snapshot of user's progress
- `ProblemResult` — per-problem tracking (solved, time, hints, tests)
- `HintLevel` — enum: NUDGE, TECHNIQUE, PSEUDOCODE
