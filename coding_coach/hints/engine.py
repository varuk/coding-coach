from __future__ import annotations

import os

import anthropic

from coding_coach.coach.models import HintLevel, Problem

HINT_MODEL: str = "claude-haiku-4-5-20251001"
MAX_HINT_TOKENS: int = 512
FALLBACK_MESSAGE: str = "Hint unavailable right now. Try again or use # :solution."

_SYSTEM_PROMPT: str = """You are a coding interview coach. Your job is to guide the student \
toward the solution WITHOUT ever revealing the answer.

RULES:
- NEVER write code, pseudocode (unless level 3), or the solution
- Ask Socratic questions that lead to insight
- Reference what the student has already written
- Be encouraging but honest

HINT LEVELS:
- Level 1 (NUDGE): Vague directional hint. "What data structure would let you look up values in O(1)?"
- Level 2 (TECHNIQUE): Name the technique. "This is a classic two-pointer problem. Where would you place them?"
- Level 3 (PSEUDOCODE): High-level steps without code.
  "1. Initialize two pointers at start and end
   2. While they haven't crossed..."

You are generating hints 4 or 5 of 5 — the student has exhausted all pre-baked hints.
Always operate at the PSEUDOCODE level. You will be told whether this is hint 1 of 2 or hint 2 of 2:
- Hint 1 of 2: Be more specific than the pre-baked pseudocode, but leave room for the student to discover the solution.
- Hint 2 of 2: This is the final hint before solution reveal. Give maximum detail short of runnable code."""


class HintEngine:
    def __init__(self) -> None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. "
                "Please export it in your shell or add it to a .env file before starting a session."
            )
        self._client = anthropic.AsyncAnthropic(api_key=api_key)

    async def generate_hint(
        self,
        problem: Problem,
        current_code: str,
        hint_level: HintLevel,
        llm_hint_number: int,
    ) -> str:
        escalation = (
            "Be more specific than the pre-baked pseudocode, "
            "but leave room for the student to discover the solution."
            if llm_hint_number == 1
            else "This is the final hint before solution reveal. "
            "Give maximum detail short of runnable code."
        )

        problem_block: dict = {
            "type": "text",
            "text": (
                f"Problem: {problem.title}\n\n"
                f"Description:\n{problem.description}\n\n"
                f"Starter code:\n```python\n{problem.starter_code}\n```"
            ),
            "cache_control": {"type": "ephemeral"},
        }

        code_block: dict = {
            "type": "text",
            "text": (
                f"Student's current code:\n```python\n{current_code}\n```\n\n"
                f"Hint level: {hint_level.value}\n"
                f"This is LLM hint {llm_hint_number} of 2. {escalation}"
            ),
        }

        try:
            response = await self._client.messages.create(
                model=HINT_MODEL,
                max_tokens=MAX_HINT_TOKENS,
                system=[
                    {
                        "type": "text",
                        "text": _SYSTEM_PROMPT,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[
                    {
                        "role": "user",
                        "content": [problem_block, code_block],
                    }
                ],
            )
            return next(
                (block.text for block in response.content if block.type == "text"),
                FALLBACK_MESSAGE,
            )
        except (anthropic.APIError, anthropic.APITimeoutError, anthropic.AuthenticationError):
            return FALLBACK_MESSAGE
