from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from coding_coach.coach.models import Hint, HintLevel, Problem, TestCase
from coding_coach.hints.engine import FALLBACK_MESSAGE, HINT_MODEL, HintEngine


# ─── Fixtures ────────────────────────────────────────────────────────────────


@pytest.fixture()
def sample_problem() -> Problem:
    return Problem(
        id="two-sum",
        title="Two Sum",
        topic="arrays",
        difficulty="easy",
        description="Given an array of integers nums and an integer target, return indices of the two numbers such that they add up to target.",
        starter_code="def two_sum(nums: list[int], target: int) -> list[int]:\n    pass",
        test_cases=[
            TestCase(
                input={"nums": [2, 7, 11, 15], "target": 9},
                expected_output=[0, 1],
                is_hidden=False,
                description="Basic case",
            )
        ],
        time_limit_minutes=30,
        hints=[
            Hint(level="NUDGE", text="Think about what data structure allows O(1) lookups."),
            Hint(level="TECHNIQUE", text="A hash map lets you trade space for time."),
            Hint(
                level="PSEUDOCODE",
                text="1. Create a hash map\n2. For each number, check if target - num is in the map.",
            ),
        ],
    )


def _make_mock_response(text: str) -> MagicMock:
    block = MagicMock()
    block.type = "text"
    block.text = text
    response = MagicMock()
    response.content = [block]
    return response


# ─── HintEngine init ─────────────────────────────────────────────────────────


def test_hint_engine_raises_without_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        HintEngine()


def test_hint_engine_init_with_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    engine = HintEngine()
    assert engine._client is not None


# ─── generate_hint: model and caching ────────────────────────────────────────


@pytest.mark.asyncio
async def test_generate_hint_uses_correct_model(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    mock_create = AsyncMock(return_value=_make_mock_response("Consider the edge cases."))

    with patch("coding_coach.hints.engine.anthropic.AsyncAnthropic") as mock_client_class:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_client_class.return_value = mock_client

        engine = HintEngine()
        await engine.generate_hint(
            problem=sample_problem,
            current_code="def two_sum(nums, target): pass",
            hint_level=HintLevel.PSEUDOCODE,
            llm_hint_number=1,
        )

    call_kwargs = mock_create.call_args.kwargs
    assert call_kwargs["model"] == HINT_MODEL


@pytest.mark.asyncio
async def test_block1_has_cache_control_block2_does_not(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    mock_create = AsyncMock(return_value=_make_mock_response("Great start!"))

    with patch("coding_coach.hints.engine.anthropic.AsyncAnthropic") as mock_client_class:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_client_class.return_value = mock_client

        engine = HintEngine()
        await engine.generate_hint(
            problem=sample_problem,
            current_code="def two_sum(nums, target): pass",
            hint_level=HintLevel.PSEUDOCODE,
            llm_hint_number=1,
        )

    call_kwargs = mock_create.call_args.kwargs

    # System block should have cache_control
    system_blocks = call_kwargs["system"]
    assert any(b.get("cache_control") == {"type": "ephemeral"} for b in system_blocks)

    # First user content block (problem context) should have cache_control
    user_content = call_kwargs["messages"][0]["content"]
    assert user_content[0].get("cache_control") == {"type": "ephemeral"}

    # Second user content block (dynamic code) must NOT have cache_control
    assert "cache_control" not in user_content[1]


@pytest.mark.asyncio
async def test_no_previous_hints_param_sent(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    mock_create = AsyncMock(return_value=_make_mock_response("Think about it."))

    with patch("coding_coach.hints.engine.anthropic.AsyncAnthropic") as mock_client_class:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_client_class.return_value = mock_client

        engine = HintEngine()
        await engine.generate_hint(
            problem=sample_problem,
            current_code="def two_sum(nums, target): pass",
            hint_level=HintLevel.PSEUDOCODE,
            llm_hint_number=2,
        )

    call_kwargs = mock_create.call_args.kwargs
    all_text = " ".join(b.get("text", "") for b in call_kwargs["messages"][0]["content"])
    assert "previous_hints" not in all_text


# ─── generate_hint: escalation ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_llm_hint_number_1_uses_discovery_language(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    mock_create = AsyncMock(return_value=_make_mock_response("Think harder."))

    with patch("coding_coach.hints.engine.anthropic.AsyncAnthropic") as mock_client_class:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_client_class.return_value = mock_client

        engine = HintEngine()
        await engine.generate_hint(
            problem=sample_problem,
            current_code="pass",
            hint_level=HintLevel.PSEUDOCODE,
            llm_hint_number=1,
        )

    user_text = mock_create.call_args.kwargs["messages"][0]["content"][1]["text"]
    assert "1 of 2" in user_text
    assert "leave room" in user_text


@pytest.mark.asyncio
async def test_llm_hint_number_2_uses_maximum_detail_language(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    mock_create = AsyncMock(return_value=_make_mock_response("Very specific hint."))

    with patch("coding_coach.hints.engine.anthropic.AsyncAnthropic") as mock_client_class:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_client_class.return_value = mock_client

        engine = HintEngine()
        await engine.generate_hint(
            problem=sample_problem,
            current_code="pass",
            hint_level=HintLevel.PSEUDOCODE,
            llm_hint_number=2,
        )

    user_text = mock_create.call_args.kwargs["messages"][0]["content"][1]["text"]
    assert "2 of 2" in user_text
    assert "final hint" in user_text


# ─── generate_hint: error handling ───────────────────────────────────────────


@pytest.mark.asyncio
async def test_api_error_returns_fallback(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    import anthropic as anthropic_lib

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    mock_create = AsyncMock(
        side_effect=anthropic_lib.APIError(
            message="Server error",
            request=MagicMock(),
            body=None,
        )
    )

    with patch("coding_coach.hints.engine.anthropic.AsyncAnthropic") as mock_client_class:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_client_class.return_value = mock_client

        engine = HintEngine()
        result = await engine.generate_hint(
            problem=sample_problem,
            current_code="pass",
            hint_level=HintLevel.PSEUDOCODE,
            llm_hint_number=1,
        )

    assert result == FALLBACK_MESSAGE


@pytest.mark.asyncio
async def test_authentication_error_returns_fallback(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    import anthropic as anthropic_lib

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-bad-key")

    mock_response = MagicMock()
    mock_response.status_code = 401
    mock_response.headers = {}
    mock_response.text = "Unauthorized"

    mock_create = AsyncMock(
        side_effect=anthropic_lib.AuthenticationError(
            message="Invalid API key",
            response=mock_response,
            body=None,
        )
    )

    with patch("coding_coach.hints.engine.anthropic.AsyncAnthropic") as mock_client_class:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_client_class.return_value = mock_client

        engine = HintEngine()
        result = await engine.generate_hint(
            problem=sample_problem,
            current_code="pass",
            hint_level=HintLevel.PSEUDOCODE,
            llm_hint_number=1,
        )

    assert result == FALLBACK_MESSAGE


# ─── solution-leak check ─────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hint_does_not_contain_starter_code_body(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Automated check: hint must not reproduce the function body from starter_code."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    hint_text = "Consider what data structure helps you find complements efficiently."
    mock_create = AsyncMock(return_value=_make_mock_response(hint_text))

    with patch("coding_coach.hints.engine.anthropic.AsyncAnthropic") as mock_client_class:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_client_class.return_value = mock_client

        engine = HintEngine()
        result = await engine.generate_hint(
            problem=sample_problem,
            current_code="def two_sum(nums, target): pass",
            hint_level=HintLevel.PSEUDOCODE,
            llm_hint_number=1,
        )

    # The hint must not contain a direct answer or the full starter code
    starter_body = sample_problem.starter_code
    assert starter_body not in result
    assert "seen[target - num] = i" not in result
