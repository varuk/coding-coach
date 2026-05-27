from __future__ import annotations

import json
import os
import re

import anthropic

from coding_coach.coach.models import ComplexityResult, Problem

ANALYSIS_MODEL: str = "claude-haiku-4-5-20251001"
MAX_ANALYSIS_TOKENS: int = 512

_SYSTEM_PROMPT: str = """Analyze the time and space complexity of the given Python code.
You are given the known optimal complexity for this problem as a reference.
Set is_optimal by comparing the user's code against that reference.
Respond ONLY with JSON (no prose, no code fences):
{
  "time_complexity": "O(n)",
  "space_complexity": "O(1)",
  "explanation": "The while loop iterates through each node once...",
  "is_optimal": true,
  "improvement_hint": null
}"""

_COMPLEXITY_RE = re.compile(r"^O\(.+\)$")


def _strip_fences(text: str) -> str:
    text = text.strip()
    if "```" in text:
        lines = text.splitlines()
        inner = [line for line in lines if not line.startswith("```")]
        text = "\n".join(inner).strip()
    return text


def _validate_complexity(value: str) -> bool:
    return bool(_COMPLEXITY_RE.match(value.strip()))


class ComplexityAnalyzer:
    def __init__(self) -> None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. "
                "Please export it in your shell or add it to a .env file before starting a session."
            )
        self._client = anthropic.AsyncAnthropic(api_key=api_key)

    async def analyze(self, problem: Problem, code: str) -> ComplexityResult | None:
        optimal_time = problem.optimal_time_complexity or "unknown"
        optimal_space = problem.optimal_space_complexity or "unknown"

        problem_block: dict = {
            "type": "text",
            "text": (
                f"Problem: {problem.title}\n\n"
                f"Description:\n{problem.description}\n\n"
                f"Known optimal complexity:\n"
                f"  Time:  {optimal_time}\n"
                f"  Space: {optimal_space}"
            ),
            "cache_control": {"type": "ephemeral"},
        }

        code_block: dict = {
            "type": "text",
            "text": f"Code to analyze:\n```python\n{code}\n```",
        }

        try:
            response = await self._client.messages.create(
                model=ANALYSIS_MODEL,
                max_tokens=MAX_ANALYSIS_TOKENS,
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
                    },
                    {
                        "role": "assistant",
                        "content": "{",
                    },
                ],
            )
        except (anthropic.APIError, anthropic.APITimeoutError, anthropic.AuthenticationError):
            return None

        raw = next(
            (block.text for block in response.content if block.type == "text"),
            "",
        )

        try:
            stripped = _strip_fences(raw)
            # If model ignored prefill and returned complete JSON, stripped starts with "{"
            text = stripped if stripped.lstrip().startswith("{") else "{" + stripped
            data = json.loads(text)
        except (json.JSONDecodeError, ValueError):
            return None

        required_fields = {
            "time_complexity",
            "space_complexity",
            "explanation",
            "is_optimal",
            "improvement_hint",
        }
        if not required_fields.issubset(data.keys()):
            return None

        time_c: str = str(data["time_complexity"])
        space_c: str = str(data["space_complexity"])
        if not _validate_complexity(time_c) or not _validate_complexity(space_c):
            return None

        return ComplexityResult(
            time_complexity=time_c,
            space_complexity=space_c,
            explanation=str(data["explanation"]),
            is_optimal=bool(data["is_optimal"]),
            optimal_time=optimal_time,
            optimal_space=optimal_space,
            improvement_hint=data["improvement_hint"] if data["improvement_hint"] else None,
        )
