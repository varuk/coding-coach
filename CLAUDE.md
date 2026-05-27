# coding-coach: AI-Powered Coding Interview Coach

An interactive CLI tool that guides users through coding problems with real-time hints, sandboxed execution, and adaptive difficulty. Uses Claude as a Socratic hint engine and complexity analyzer.

## Architecture Overview

- **coach/** — CLI, file watcher, orchestrator state machine, session models
- **hints/** — Socratic hint generation sub-agent (Anthropic SDK)
- **verifier/** — Safe code execution in subprocess, test case runner
- **complexity/** — Big-O analysis sub-agent (Anthropic SDK, structured JSON)
- **analytics/** — Performance tracking (SQLite), adaptive problem selection
- **problems/** — Problem bank with test cases and graduated hints

## Commands

```bash
pip install -e ".[dev]"   # install package + dev tools into the venv
pytest                    # run the full test suite (asyncio_mode=auto)
pytest tests/test_hint_engine.py -q   # run one module
ruff check coding_coach tests      # lint
ruff format coding_coach tests     # format
coding-coach --help       # run the CLI (entry point: coding_coach.coach.cli:main)
```

## Python Best Practices (Mandatory)

- **Type hints**: Every function and return type must have explicit type annotations
- **`from __future__ import annotations`**: Required as the first import in every module. `pyproject` targets Python 3.9, but the codebase uses 3.10+ union syntax (`str | None`); without this import that syntax raises `TypeError` at runtime on 3.9.
- **Data structures**: Use `dataclasses` or Pydantic models; never raw dicts
- **Paths**: Use `pathlib.Path` instead of `os.path`
- **Async**: Use `async/await` for Anthropic SDK calls; prefer async patterns
- **Exceptions**: Catch specific exceptions; no bare `except:`
- **Constants**: Magic strings/numbers must be named constants or enums
- **Functions**: Keep ≤ 30 lines, single responsibility
- **Names**: No abbreviations; prefer clarity over brevity

## Token Efficiency (Mandatory before any Anthropic SDK work)

Target user is a budget-constrained student — every token is a real cost. **Read `TOKEN_EFFICIENCY.md` before touching SDK code.** Non-negotiables:

- **Pre-baked first**: Use `problems.json` hints for requests 1–3; only call the LLM for hints 4–5, capped at 2 LLM hints per problem.
- **Explicit triggers only**: No idle/background API calls. Every LLM call is user-initiated.
- **Prompt caching**: Split every call into a cacheable prefix (system prompt + problem + starter code, marked `cache_control: {"type": "ephemeral"}`) and a dynamic suffix (current code).
- **Model tiers**: Haiku (`claude-haiku-4-5-20251001`) for hints + complexity analysis; Sonnet only for the end-of-session study plan.
- **No unbounded context**: Pass `(problem, current_code, diff_from_starter)` — never accumulate snapshots.
- **SQL over LLM**: Aggregate analytics in SQLite/Python, not via the model.

## Development Workflow (Per Phase)

1. **Plan** — Enter plan mode (or use the `Plan` subagent) to design interfaces before touching code. (There is no `/plan` skill.)
2. **Implement** — Use Explore agents to find existing patterns first. For SDK changes, invoke the `claude-api` skill (enforces prompt caching + correct model tier).
3. **Review** — `/code-review` before marking task complete
4. **Verify** — `/verify` to confirm feature works end-to-end
5. **Security** — `/security-review` before committing (mandatory for any `verifier/` or file-I/O change)
6. **Commit** — Descriptive message, then update `coding-coach-build-roadmap.md`

## Sub-Agent Usage

- **Explore**: Research existing patterns; grep for implementations before writing
- **Plan**: Design interfaces and contracts before implementation
- **code-review**: After every implementation block
- **verify**: After every Phase milestone (run app, test feature)
- **security-review**: Before commits that touch sandbox or file I/O

## API Key Setup

Requires `ANTHROPIC_API_KEY` environment variable (set in `.env` or shell).

## Running

```bash
source .venv/bin/activate
coding-coach --help
coding-coach start
```
