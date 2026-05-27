# coding-coach

> An AI-powered coding-interview coach that lives in your editor. Practice problems in your own IDE while a Socratic hint engine, a sandboxed test runner, and a Big-O analyzer coach you through each one — without ever spoiling the answer.

[![CI](https://github.com/varadkabade/coding-coach/actions/workflows/ci.yml/badge.svg)](https://github.com/varadkabade/coding-coach/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

`coding-coach` scaffolds a problem into a workspace (`solution.py` + a live `COACH.md`),
watches the file as you edit, and reacts to **magic comments** you type inline. Hints,
test results, and complexity analysis stream into `COACH.md` — open it in a Markdown
preview pane next to your code and everything happens without leaving your editor.

It is built to be **cheap to run for students**: pre-baked hints are served first, LLM
calls are explicit-only and prompt-cached, and analytics never touch the model.

---

## Install

```bash
pip install coding-coach          # from PyPI (once published)
# or, for local development:
git clone https://github.com/varadkabade/coding-coach && cd coding-coach
pip install -e ".[dev]"
```

Set your Anthropic API key (required for LLM hints, complexity analysis, and the
end-of-session study plan):

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

Requires **Python 3.11+**.

---

## Quick start

```bash
coding-coach start --topic arrays --difficulty easy
```

This selects a problem, creates a workspace, and opens it in your editor (VS Code by
default — override with `--editor`). You'll see two files:

- **`solution.py`** — the starter code. Write your solution here.
- **`COACH.md`** — the problem description and your live coaching feed. Open it in a
  Markdown preview pane.

Drive the session by typing a **magic comment** in `solution.py` and saving:

| Comment | What it does |
|---|---|
| `# :hint` | Deliver the next hint (3 pre-baked → up to 2 LLM, then points you to `:solution`) |
| `# :submit` | Run your code against all test cases; on first pass, analyze its complexity |
| `# :next` | Record this attempt and load the next recommended problem |
| `# :end` | End the session, show the report + a personalized study plan |
| `# :solution` | Reveal the reference solution |

The comment is stripped from your file automatically once detected, so it never
interferes with your code.

### Other commands

```bash
coding-coach topics     # list available topics and problem counts
coding-coach report     # lifetime stats by topic, with mastery bars
coding-coach history    # your 10 most recent sessions
```

---

## How it works

```
            you edit & save solution.py
                      │
                      ▼
              ┌───────────────┐   reads file, diffs it, extracts the
              │  file watcher │   magic comment, strips it from the file
              └───────┬───────┘
                      ▼
              ┌───────────────┐   a state machine:
              │  orchestrator │   PRESENTING → CODING → (HINTING | TESTING)
              └───────┬───────┘            → REVIEWING → COMPLETE
                      ▼
   ┌──────────┬───────────────┬─────────────┐
   ▼          ▼               ▼             ▼
 hints/    verifier/      complexity/    analytics/
 Socratic  sandboxed      Big-O          SQLite stats +
 hints     test runner    analyzer       adaptive selection
                      │
                      ▼
              COACH.md is rewritten → you read it in the preview pane
```

- **File watcher** (`watchdog`) — detects each save, diffs against the last version,
  and pulls out magic comments.
- **Orchestrator** — a state machine that decides what to do on each save and is the
  single writer of `COACH.md`.
- **Verifier** — runs your code in a **subprocess sandbox** (timeout + memory cap, no
  shell), against visible and hidden test cases.

---

## Architecture & design notes

Four specialized components sit behind the orchestrator, each with a deliberate
model tier and cost profile:

| Component | Job | Model |
|---|---|---|
| **Hint engine** (`hints/`) | Socratic hints that guide without revealing the answer | Haiku |
| **Complexity analyzer** (`complexity/`) | Time/space Big-O vs. the known optimum, as structured JSON | Haiku |
| **Analytics** (`analytics/`) | Per-topic stats, weakness detection, adaptive difficulty | **no LLM** (SQLite) |
| **Study plan** (`analytics/`) | One personalized plan at session end | Sonnet |

### Token efficiency (a first-class constraint)

The target user is a budget-constrained student, so every token is treated as a real
cost:

- **Pre-baked first.** The first three `# :hint` requests serve hand-written hints from
  the problem bank. The LLM is only called for hints 4–5, capped at 2 per problem.
- **Explicit triggers only.** No idle/background API calls — every LLM call is started
  by you.
- **Prompt caching.** Each call splits into a cacheable prefix (system prompt + problem
  + starter code) and a small dynamic suffix (your current code).
- **Analyze once.** Complexity analysis runs a single time, on your first passing
  submission, and is cached.
- **SQL over LLM.** All stats are `GROUP BY` aggregations in SQLite, never a model call.

### Adaptive difficulty

The analytics layer tracks solve rate, hints used, and time per topic across sessions.
`:next` recommends the next problem — retrying failures first, then your weakest topics —
and bumps difficulty by one tier once a topic's solve rate passes 80% (capped at hard).

The bank ships **50 problems across 7 topics** (`arrays`, `linked-lists`, `trees`,
`graphs`, `dynamic-programming`, `stacks-queues`, `sorting-searching`), each spanning
easy → medium → hard.

---

## Development

```bash
pip install -e ".[dev]"
pytest                                  # full suite
ruff check coding_coach tests           # lint
ruff format coding_coach tests          # format
```

The suite runs without an API key — the Anthropic SDK is mocked in tests.

## Contributing

New problems are welcome. See [`.claude/skills/add-problem/SKILL.md`](.claude/skills/add-problem/SKILL.md)
for the schema and authoring conventions. Every new problem **must** ship with a
reference solution in `tests/reference_solutions.py`; the correctness harness
(`tests/test_problem_correctness.py`) runs that solution through the real verifier and
asserts every test case passes, so expected outputs are proven, not assumed.

## License

[MIT](LICENSE) © 2026 Varad Kabade
