from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _dummy_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """Provide a dummy ANTHROPIC_API_KEY for every test so the SDK-backed
    engines can be constructed without a real key (CI runs keyless). Tests that
    assert the missing-key path call ``monkeypatch.delenv`` themselves, which
    overrides this for that test only."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-dummy")
