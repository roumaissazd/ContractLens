import httpx
import pytest

from contractlens import llm as llm_module
from contractlens.llm import LLMError, OpenAICompatibleLLM, retry_delay


def make_llm(monkeypatch, handler):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    client = OpenAICompatibleLLM("groq")
    client._client = httpx.Client(base_url="https://test", transport=httpx.MockTransport(handler))
    return client


def ok(content='{"items": []}'):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def test_retries_after_rate_limit(monkeypatch):
    monkeypatch.setattr(llm_module.time, "sleep", lambda s: None)
    answers = iter([httpx.Response(429, text="Please try again in 2s"), ok("{}")])
    client = make_llm(monkeypatch, lambda request: next(answers))
    assert client.complete_json("s", "u") == "{}"


def test_api_error_message_is_readable(monkeypatch):
    error = {"error": {"message": "The model does not exist"}}
    client = make_llm(monkeypatch, lambda request: httpx.Response(404, json=error))
    with pytest.raises(LLMError, match="HTTP 404: The model does not exist"):
        client.complete_json("s", "u")


def test_missing_key_is_reported(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(LLMError, match="GROQ_API_KEY"):
        OpenAICompatibleLLM("groq")


def test_retry_delay_reads_header_then_message():
    assert retry_delay(httpx.Response(429, headers={"retry-after": "3"})) == 3.5
    assert retry_delay(httpx.Response(429, text="try again in 6.2s")) == pytest.approx(6.7)
    assert retry_delay(httpx.Response(429, text="try again in 14m24s")) == pytest.approx(864.5)
    assert retry_delay(httpx.Response(429, text="try again in 1h2m")) == pytest.approx(3720.5)
    assert retry_delay(httpx.Response(429, text="slow down")) == 10.0


def test_daily_quota_fails_fast_with_a_clear_message(monkeypatch):
    slept = []
    monkeypatch.setattr(llm_module.time, "sleep", slept.append)
    quota = httpx.Response(429, headers={"retry-after": "864"}, text="requests per day")
    client = make_llm(monkeypatch, lambda request: quota)
    with pytest.raises(LLMError, match="Quota reached .* 14 min"):
        client.complete_json("s", "u")
    assert slept == []  # no silent waiting
