import json

import httpx2 as httpx
import pytest
from matcher.adapters.llm import LLMError, from_env, make_extractor
from matcher.domain.schemas import Profile

BASE = "https://model.test"
VALID = '```json\n{"parse_confidence": 0.9}\n```'


def chat(content) -> httpx.Response:
    message = {"role": "assistant", "content": content}
    return httpx.Response(
        200,
        json={
            "id": "x", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        },
    )


class Server:
    """Answers each request with the next reply. The last reply repeats. Keeps the requests."""

    def __init__(self, *replies: httpx.Response):
        self.replies, self.requests = list(replies), []

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self._handle))

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.replies[min(len(self.requests), len(self.replies)) - 1]

    def body(self, n: int) -> dict:
        return json.loads(self.requests[n].content)


def extract_profile(server: Server, provider: str = "openai"):
    return make_extractor(provider, "key", BASE, server.client())(Profile, "sys", "usr", "m")


def test_openai_compatible_reply_is_parsed_into_the_schema():
    server = Server(chat(VALID))
    assert extract_profile(server).parse_confidence == 0.9
    assert server.requests[0].url.path.endswith("/chat/completions") and server.body(0)["model"] == "m"


def test_invalid_reply_is_retried_with_the_validation_error():
    server = Server(chat("not json at all"), chat(VALID))
    assert extract_profile(server).parse_confidence == 0.9
    assert len(server.requests) == 2 and "validation error" in server.body(1)["messages"][-1]["content"]


def test_persistently_invalid_reply_fails_with_a_clear_error():
    with pytest.raises(LLMError, match="did not return valid data"):
        extract_profile(Server(chat("nope")))


def test_null_content_from_a_reasoning_model_fails_cleanly():
    with pytest.raises(LLMError):
        extract_profile(Server(chat(None)))


def test_rejected_key_is_explained():
    with pytest.raises(LLMError, match="API key was rejected"):
        extract_profile(Server(httpx.Response(401, json={"error": {"message": "bad key"}})))


def test_rate_limit_is_retried_by_the_sdk():
    server = Server(httpx.Response(429, headers={"retry-after": "0"}, json={"error": {"message": "slow"}}), chat(VALID))
    assert extract_profile(server).parse_confidence == 0.9
    assert len(server.requests) == 2


def test_anthropic_reply_is_parsed_and_system_prompt_is_sent_separately():
    reply = {
        "id": "x", "type": "message", "role": "assistant", "model": "m", "stop_reason": "tool_use",
        "content": [{"type": "tool_use", "id": "t1", "name": "Profile", "input": {"parse_confidence": 0.9}}],
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }
    server = Server(httpx.Response(200, json=reply))
    assert make_extractor("anthropic", "key", BASE, server.client())(Profile, "be careful", "usr", "m").parse_confidence == 0.9
    assert server.requests[0].url.path == "/v1/messages" and "be careful" in json.dumps(server.body(0)["system"])


def test_unknown_provider_is_explained():
    with pytest.raises(LLMError, match="LLM_PROVIDER"):
        make_extractor("nope", "key")


def test_missing_model_and_key_messages(monkeypatch):
    with pytest.raises(LLMError, match="LLM_MODEL"):
        from_env()
    monkeypatch.setenv("LLM_MODEL", "x")
    with pytest.raises(LLMError, match="API key"):
        from_env()
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:11434/v1")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    _, models = from_env()
    assert models == {"fast": "x", "strong": "x"}


def test_env_file_is_read_and_real_env_wins(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("LLM_API_KEY=from-file\nLLM_MODEL_FAST=small\nLLM_MODEL_STRONG=big\n")
    assert from_env()[1] == {"fast": "small", "strong": "big"}
    monkeypatch.setenv("LLM_MODEL_FAST", "override")
    assert from_env()[1]["fast"] == "override"


def test_extra_body_is_sent_to_openai_compatible_servers():
    server = Server(chat(VALID))
    extract = make_extractor("openai", "key", BASE, server.client(), extra_body={"reasoning": {"enabled": False}})
    assert extract(Profile, "sys", "usr", "m").parse_confidence == 0.9
    assert server.body(0)["reasoning"] == {"enabled": False}


def test_extra_body_from_the_environment_must_be_a_json_object(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "x")
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_EXTRA_BODY", "not json")
    with pytest.raises(LLMError, match="not valid JSON"):
        from_env()
    monkeypatch.setenv("LLM_EXTRA_BODY", "[1]")
    with pytest.raises(LLMError, match="JSON object"):
        from_env()
