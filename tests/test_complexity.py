from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from coding_coach.coach.models import ComplexityResult, Hint, Problem, TestCase
from coding_coach.complexity.analyzer import ANALYSIS_MODEL, MAX_ANALYSIS_TOKENS, ComplexityAnalyzer


# ─── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture()
def sample_problem() -> Problem:
    return Problem(
        id="two-sum",
        title="Two Sum",
        topic="arrays",
        difficulty="easy",
        description="Return indices of two numbers that add up to target.",
        starter_code="def two_sum(nums: list[int], target: int) -> list[int]:\n    pass",
        test_cases=[
            TestCase(
                input={"nums": [2, 7, 11, 15], "target": 9},
                expected_output=[0, 1],
                is_hidden=False,
                description="Basic case",
            )
        ],
        time_limit_minutes=20,
        hints=[
            Hint(level="NUDGE", text="Think about O(1) lookups."),
            Hint(level="TECHNIQUE", text="Use a hash map."),
            Hint(level="PSEUDOCODE", text="1. Create map. 2. Check complement."),
        ],
        optimal_time_complexity="O(n)",
        optimal_space_complexity="O(n)",
    )


def _make_mock_response(payload: dict) -> MagicMock:
    # The analyzer prefills with "{", so response text should be the rest (without leading "{")
    text = json.dumps(payload)[1:]  # strip leading "{"
    block = MagicMock()
    block.type = "text"
    block.text = text
    response = MagicMock()
    response.content = [block]
    return response


_VALID_PAYLOAD = {
    "time_complexity": "O(n)",
    "space_complexity": "O(n)",
    "explanation": "Single pass with hash map.",
    "is_optimal": True,
    "improvement_hint": None,
}


# ─── Init ──────────────────────────────────────────────────────────────────────


def test_raises_without_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        ComplexityAnalyzer()


def test_init_with_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    analyzer = ComplexityAnalyzer()
    assert analyzer._client is not None


# ─── API call structure ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_uses_correct_model(sample_problem: Problem, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    mock_create = AsyncMock(return_value=_make_mock_response(_VALID_PAYLOAD))

    with patch("coding_coach.complexity.analyzer.anthropic.AsyncAnthropic") as mock_cls:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_cls.return_value = mock_client

        analyzer = ComplexityAnalyzer()
        await analyzer.analyze(sample_problem, "def two_sum(nums, target): pass")

    assert mock_create.call_args.kwargs["model"] == ANALYSIS_MODEL


@pytest.mark.asyncio
async def test_uses_max_analysis_tokens(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    mock_create = AsyncMock(return_value=_make_mock_response(_VALID_PAYLOAD))

    with patch("coding_coach.complexity.analyzer.anthropic.AsyncAnthropic") as mock_cls:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_cls.return_value = mock_client

        analyzer = ComplexityAnalyzer()
        await analyzer.analyze(sample_problem, "def two_sum(nums, target): pass")

    assert mock_create.call_args.kwargs["max_tokens"] == MAX_ANALYSIS_TOKENS


@pytest.mark.asyncio
async def test_block1_has_cache_control_block2_does_not(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    mock_create = AsyncMock(return_value=_make_mock_response(_VALID_PAYLOAD))

    with patch("coding_coach.complexity.analyzer.anthropic.AsyncAnthropic") as mock_cls:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_cls.return_value = mock_client

        analyzer = ComplexityAnalyzer()
        await analyzer.analyze(sample_problem, "def two_sum(nums, target): pass")

    kwargs = mock_create.call_args.kwargs
    system_blocks = kwargs["system"]
    assert any(b.get("cache_control") == {"type": "ephemeral"} for b in system_blocks)

    user_content = kwargs["messages"][0]["content"]
    assert user_content[0].get("cache_control") == {"type": "ephemeral"}
    assert "cache_control" not in user_content[1]


@pytest.mark.asyncio
async def test_prefill_assistant_turn(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    mock_create = AsyncMock(return_value=_make_mock_response(_VALID_PAYLOAD))

    with patch("coding_coach.complexity.analyzer.anthropic.AsyncAnthropic") as mock_cls:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_cls.return_value = mock_client

        analyzer = ComplexityAnalyzer()
        await analyzer.analyze(sample_problem, "def two_sum(nums, target): pass")

    messages = mock_create.call_args.kwargs["messages"]
    assistant_messages = [m for m in messages if m["role"] == "assistant"]
    assert len(assistant_messages) == 1
    assert assistant_messages[0]["content"] == "{"


# ─── Parsing ───────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_valid_json_returns_complexity_result(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    mock_create = AsyncMock(return_value=_make_mock_response(_VALID_PAYLOAD))

    with patch("coding_coach.complexity.analyzer.anthropic.AsyncAnthropic") as mock_cls:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_cls.return_value = mock_client

        analyzer = ComplexityAnalyzer()
        result = await analyzer.analyze(sample_problem, "def two_sum(nums, target): pass")

    assert isinstance(result, ComplexityResult)
    assert result.time_complexity == "O(n)"
    assert result.space_complexity == "O(n)"
    assert result.is_optimal is True
    assert result.improvement_hint is None


@pytest.mark.asyncio
async def test_fenced_json_still_parses(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")

    # Simulate model ignoring prefill and returning complete fenced JSON
    fenced_text = "```json\n" + json.dumps(_VALID_PAYLOAD) + "\n```"

    block = MagicMock()
    block.type = "text"
    block.text = fenced_text
    response = MagicMock()
    response.content = [block]

    mock_create = AsyncMock(return_value=response)

    with patch("coding_coach.complexity.analyzer.anthropic.AsyncAnthropic") as mock_cls:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_cls.return_value = mock_client

        analyzer = ComplexityAnalyzer()
        result = await analyzer.analyze(sample_problem, "def two_sum(nums, target): pass")

    assert isinstance(result, ComplexityResult)
    assert result.time_complexity == "O(n)"


@pytest.mark.asyncio
async def test_optimal_fields_come_from_problem_not_llm(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    payload = {**_VALID_PAYLOAD, "optimal_time": "O(WRONG)", "optimal_space": "O(WRONG)"}
    mock_create = AsyncMock(return_value=_make_mock_response(payload))

    with patch("coding_coach.complexity.analyzer.anthropic.AsyncAnthropic") as mock_cls:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_cls.return_value = mock_client

        analyzer = ComplexityAnalyzer()
        result = await analyzer.analyze(sample_problem, "def two_sum(nums, target): pass")

    assert result is not None
    assert result.optimal_time == sample_problem.optimal_time_complexity
    assert result.optimal_space == sample_problem.optimal_space_complexity


@pytest.mark.asyncio
async def test_suboptimal_result_has_improvement_hint(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    payload = {
        "time_complexity": "O(n^2)",
        "space_complexity": "O(1)",
        "explanation": "Nested loops.",
        "is_optimal": False,
        "improvement_hint": "Try a hash map to reduce to O(n).",
    }
    mock_create = AsyncMock(return_value=_make_mock_response(payload))

    with patch("coding_coach.complexity.analyzer.anthropic.AsyncAnthropic") as mock_cls:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_cls.return_value = mock_client

        analyzer = ComplexityAnalyzer()
        result = await analyzer.analyze(sample_problem, "def two_sum(nums, target): pass")

    assert result is not None
    assert result.is_optimal is False
    assert result.improvement_hint is not None


# ─── Error handling ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_invalid_json_returns_none(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    block = MagicMock()
    block.type = "text"
    block.text = "not json at all"
    response = MagicMock()
    response.content = [block]
    mock_create = AsyncMock(return_value=response)

    with patch("coding_coach.complexity.analyzer.anthropic.AsyncAnthropic") as mock_cls:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_cls.return_value = mock_client

        analyzer = ComplexityAnalyzer()
        result = await analyzer.analyze(sample_problem, "def two_sum(nums, target): pass")

    assert result is None


@pytest.mark.asyncio
async def test_missing_required_field_returns_none(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    incomplete = {"time_complexity": "O(n)"}  # missing other required fields
    mock_create = AsyncMock(return_value=_make_mock_response(incomplete))

    with patch("coding_coach.complexity.analyzer.anthropic.AsyncAnthropic") as mock_cls:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_cls.return_value = mock_client

        analyzer = ComplexityAnalyzer()
        result = await analyzer.analyze(sample_problem, "def two_sum(nums, target): pass")

    assert result is None


@pytest.mark.asyncio
async def test_api_error_returns_none(
    sample_problem: Problem, monkeypatch: pytest.MonkeyPatch
) -> None:
    import anthropic as anthropic_lib

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key")
    mock_create = AsyncMock(
        side_effect=anthropic_lib.APIError(message="Server error", request=MagicMock(), body=None)
    )

    with patch("coding_coach.complexity.analyzer.anthropic.AsyncAnthropic") as mock_cls:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_cls.return_value = mock_client

        analyzer = ComplexityAnalyzer()
        result = await analyzer.analyze(sample_problem, "def two_sum(nums, target): pass")

    assert result is None


@pytest.mark.asyncio
async def test_authentication_error_returns_none(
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
            message="Invalid API key", response=mock_response, body=None
        )
    )

    with patch("coding_coach.complexity.analyzer.anthropic.AsyncAnthropic") as mock_cls:
        mock_client = MagicMock()
        mock_client.messages.create = mock_create
        mock_cls.return_value = mock_client

        analyzer = ComplexityAnalyzer()
        result = await analyzer.analyze(sample_problem, "def two_sum(nums, target): pass")

    assert result is None
