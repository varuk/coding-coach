# coding-coach: AI-Powered Coding Interview Coach

An interactive CLI tool that guides users through coding problems with real-time hints, sandboxed execution, and adaptive difficulty. Uses Claude as a Socratic hint engine and complexity analyzer.

## Architecture Overview

- **coach/** — CLI, file watcher, orchestrator state machine, session models
- **hints/** — Socratic hint generation sub-agent (Anthropic SDK)
- **verifier/** — Safe code execution in subprocess, test case runner
- **complexity/** — Big-O analysis sub-agent (Anthropic SDK, structured JSON)
- **analytics/** — Performance tracking (SQLite), adaptive problem selection
- **problems/** — Problem bank with test cases and graduated hints

## Python Best Practices (Mandatory)

- **Type hints**: Every function and return type must have explicit type annotations
- **Data structures**: Use `dataclasses` or Pydantic models; never raw dicts
- **Paths**: Use `pathlib.Path` instead of `os.path`
- **Async**: Use `async/await` for Anthropic SDK calls; prefer async patterns
- **Exceptions**: Catch specific exceptions; no bare `except:`
- **Constants**: Magic strings/numbers must be named constants or enums
- **Functions**: Keep ≤ 30 lines, single responsibility
- **Names**: No abbreviations; prefer clarity over brevity

## Development Workflow (Per Phase)

1. **Plan** — `/plan` before touching code
2. **Implement** — Use Explore agents to find existing patterns first
3. **Review** — `/code-review` before marking task complete
4. **Verify** — `/verify` to confirm feature works end-to-end
5. **Security** — `/security-review` before committing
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
