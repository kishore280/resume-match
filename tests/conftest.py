import pytest

LLM_VARS = (
    "LLM_PROVIDER", "LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL", "LLM_MODEL_FAST", "LLM_MODEL_STRONG",
    "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "LLM_EXTRA_BODY",
)


@pytest.fixture(autouse=True)
def isolated_llm_config(tmp_path, monkeypatch):
    """Tests never read the developer's real .env or environment."""
    for k in LLM_VARS:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.chdir(tmp_path)
