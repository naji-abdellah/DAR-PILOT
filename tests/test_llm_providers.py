"""LLM provider configuration and fallback visibility.

No real API calls: live providers are replaced by stubs, and HTTP is mocked.
"""

import logging

import pytest
import requests

from ai import llm
from ai.llm import (
    DEFAULT_GEMINI_MODEL,
    DEFAULT_OPENROUTER_MODEL,
    FakeLLMClient,
    GeminiLLMClient,
    LLMClient,
    OpenRouterLLMClient,
    ResilientLLMClient,
)

_REAL_DISPATCH = llm._dispatch  # kept before the autouse fixture replaces it


class Broken(LLMClient):
    name = "broken"

    def generate(self, prompt: str) -> str:
        raise RuntimeError("404 model not found")


class Working(LLMClient):
    name = "working"

    def generate(self, prompt: str) -> str:
        return "real answer"


@pytest.fixture(autouse=True)
def no_real_alerts(monkeypatch):
    """No test sends a real n8n alert; alerts run in the test thread."""
    sent = []
    monkeypatch.setattr(llm, "_last_alert", {})
    monkeypatch.setattr(llm, "_dispatch", lambda target, *args: target(*args))
    monkeypatch.setattr(llm, "_send_alert", lambda endpoint, error: sent.append((endpoint, error)))
    return sent


# ── Model names come from the environment ────────────────────────────────


def test_gemini_uses_moving_alias_by_default(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    client = GeminiLLMClient(api_key="k")
    assert client.model == DEFAULT_GEMINI_MODEL == "gemini-flash-lite-latest"
    assert f"/models/{DEFAULT_GEMINI_MODEL}:generateContent" in client.url


def test_gemini_model_can_be_overridden(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "gemini-some-other-model")
    client = GeminiLLMClient(api_key="k")
    assert client.model == "gemini-some-other-model"
    assert "gemini-some-other-model" in client.url


def test_openrouter_uses_free_router_by_default(monkeypatch):
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)
    assert OpenRouterLLMClient(api_key="k").model == DEFAULT_OPENROUTER_MODEL == "openrouter/free"


def test_openrouter_model_can_be_overridden(monkeypatch):
    monkeypatch.setenv("OPENROUTER_MODEL", "vendor/model:free")
    assert OpenRouterLLMClient(api_key="k").model == "vendor/model:free"


# ── Fallback is visible, not silent ──────────────────────────────────────


def test_records_which_provider_answered():
    client = ResilientLLMClient(providers=[Working(), FakeLLMClient()])
    assert client.generate("hi") == "real answer"
    assert client.last_provider == "working"


def test_falls_back_and_logs_the_failure(caplog):
    client = ResilientLLMClient(providers=[Broken(), Working(), FakeLLMClient()])
    with caplog.at_level(logging.WARNING, logger="darpilot.llm"):
        assert client.generate("hi") == "real answer"
    assert client.last_provider == "working"
    assert "broken failed" in caplog.text
    assert "404 model not found" in caplog.text


def test_all_live_providers_failing_means_offline_demo(caplog):
    client = ResilientLLMClient(providers=[Broken(), FakeLLMClient()])
    with caplog.at_level(logging.WARNING, logger="darpilot.llm"):
        client.generate("Question: villa?")
    assert client.last_provider == "offline-demo"
    assert "broken failed" in caplog.text


def test_no_keys_means_offline_demo_only(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    client = ResilientLLMClient()
    assert [p.name for p in client.providers] == ["offline-demo"]


def test_failure_log_never_contains_the_api_key(monkeypatch, caplog):
    """A retired model returns 404; the logged error must not leak the key."""
    secret = "AIza-test-secret-key-do-not-log"

    def fake_post(url, json=None, headers=None, timeout=None):
        assert headers["x-goog-api-key"] == secret  # key travels in a header
        resp = requests.Response()
        resp.status_code = 404
        resp.reason = "Not Found"
        resp.url = url
        return resp

    monkeypatch.setattr(llm.requests, "post", fake_post)
    client = ResilientLLMClient(providers=[GeminiLLMClient(api_key=secret), FakeLLMClient()])
    with caplog.at_level(logging.WARNING, logger="darpilot.llm"):
        client.generate("hi")
    assert client.last_provider == "offline-demo"
    assert "gemini failed" in caplog.text
    assert secret not in caplog.text


# ── Timeout and thinking level (agent prompts timed out at 30 s) ──────────


def _json_response(status, body):
    resp = requests.Response()
    resp.status_code = status
    resp.reason = "OK" if status == 200 else "Error"
    resp._content = __import__("json").dumps(body).encode()
    return resp


ANSWER = {"candidates": [{"content": {"parts": [{"text": "hello"}]}}]}


def test_timeout_default_and_override(monkeypatch):
    monkeypatch.delenv("DARPILOT_LLM_TIMEOUT", raising=False)
    assert GeminiLLMClient(api_key="k").timeout == llm.DEFAULT_LLM_TIMEOUT == 60
    monkeypatch.setenv("DARPILOT_LLM_TIMEOUT", "90")
    assert GeminiLLMClient(api_key="k").timeout == 90
    assert OpenRouterLLMClient(api_key="k").timeout == 90
    monkeypatch.setenv("DARPILOT_LLM_TIMEOUT", "not-a-number")
    assert GeminiLLMClient(api_key="k").timeout == 60


def test_gemini_sends_low_thinking_level_and_timeout(monkeypatch):
    monkeypatch.delenv("GEMINI_THINKING_LEVEL", raising=False)
    monkeypatch.delenv("DARPILOT_LLM_TIMEOUT", raising=False)
    seen = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        seen["payload"], seen["timeout"] = json, timeout
        return _json_response(200, ANSWER)

    monkeypatch.setattr(llm.requests, "post", fake_post)
    assert GeminiLLMClient(api_key="k").generate("hi") == "hello"
    assert seen["payload"]["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "low"}
    assert seen["timeout"] == 60


def test_empty_thinking_level_sends_no_setting(monkeypatch):
    monkeypatch.setenv("GEMINI_THINKING_LEVEL", "")
    seen = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        seen["payload"] = json
        return _json_response(200, ANSWER)

    monkeypatch.setattr(llm.requests, "post", fake_post)
    GeminiLLMClient(api_key="k").generate("hi")
    assert "generationConfig" not in seen["payload"]


def test_model_rejecting_thinking_level_is_retried_without_it(monkeypatch, caplog):
    payloads = []

    def fake_post(url, json=None, headers=None, timeout=None):
        payloads.append(json)
        if "generationConfig" in json:
            return _json_response(400, {"error": {"message": "unknown field"}})
        return _json_response(200, ANSWER)

    monkeypatch.setattr(llm.requests, "post", fake_post)
    client = GeminiLLMClient(api_key="k", thinking_level="low")
    with caplog.at_level(logging.WARNING, logger="darpilot.llm"):
        assert client.generate("hi") == "hello"
    assert len(payloads) == 2
    assert "rejected thinkingLevel" in caplog.text
    # Later calls no longer send the setting.
    client.generate("again")
    assert len(payloads) == 3 and "generationConfig" not in payloads[-1]


def test_timeout_falls_back_and_is_logged(monkeypatch, caplog):
    def fake_post(url, json=None, headers=None, timeout=None):
        raise requests.exceptions.ReadTimeout("Read timed out. (read timeout=60)")

    monkeypatch.setattr(llm.requests, "post", fake_post)
    client = ResilientLLMClient(providers=[GeminiLLMClient(api_key="k"), FakeLLMClient()])
    with caplog.at_level(logging.WARNING, logger="darpilot.llm"):
        client.generate("Question: villa?")
    assert client.last_provider == "offline-demo"
    assert "ReadTimeout" in caplog.text


@pytest.mark.parametrize(
    "body, expected",
    [
        ({"promptFeedback": {"blockReason": "SAFETY"}}, "blockReason: SAFETY"),
        ({"candidates": [{"finishReason": "SAFETY"}]}, "finishReason: SAFETY"),
        ({"candidates": [{"content": {"parts": []}, "finishReason": "MAX_TOKENS"}]},
         "finishReason: MAX_TOKENS"),
    ],
)
def test_answer_without_text_gives_a_clear_error(monkeypatch, body, expected):
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: _json_response(200, body))
    with pytest.raises(RuntimeError, match=expected):
        GeminiLLMClient(api_key="k").generate("hi")


def test_thought_parts_are_not_part_of_the_answer(monkeypatch):
    body = {"candidates": [{"content": {"parts": [
        {"text": "let me think...", "thought": True},
        {"text": "final answer"},
    ]}}]}
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: _json_response(200, body))
    assert GeminiLLMClient(api_key="k").generate("hi") == "final answer"


# ── Diagnostics: real model, token counts, slow answers ──────────────────


def test_gemini_records_model_version_and_tokens(monkeypatch):
    body = dict(ANSWER, modelVersion="gemini-x.y-flash",
                usageMetadata={"promptTokenCount": 400, "thoughtsTokenCount": 900,
                               "candidatesTokenCount": 20})
    monkeypatch.setattr(llm.requests, "post", lambda *a, **k: _json_response(200, body))
    client = GeminiLLMClient(api_key="k")
    client.generate("hi")
    assert client.last_info == {"model_version": "gemini-x.y-flash", "prompt_tokens": 400,
                                "thinking_tokens": 900, "answer_tokens": 20}


def test_slow_answer_is_logged(monkeypatch, caplog):
    clock = iter([100.0, 125.0])
    monkeypatch.setattr(llm.time, "monotonic", lambda: next(clock))
    client = ResilientLLMClient(providers=[Working(), FakeLLMClient()])
    with caplog.at_level(logging.WARNING, logger="darpilot.llm"):
        client.generate("hi")
    assert "working answered slowly (25.0 s)" in caplog.text


def test_check_llm_builds_an_agent_sized_prompt():
    from scripts.check_llm import SAMPLE_QUESTION, agent_sized_prompt

    prompt = agent_sized_prompt()
    assert SAMPLE_QUESTION in prompt
    assert "search_listings" in prompt


# ── Provider failures raise an n8n alert (M11.2) ─────────────────────────


def test_provider_failure_sends_an_ai_error_alert(no_real_alerts):
    client = ResilientLLMClient(providers=[Broken(), Working(), FakeLLMClient()])
    assert client.generate("hi") == "real answer"
    assert no_real_alerts == [("llm/broken", "RuntimeError: 404 model not found")]


def test_working_provider_sends_no_alert(no_real_alerts):
    ResilientLLMClient(providers=[Working(), FakeLLMClient()]).generate("hi")
    assert no_real_alerts == []


def test_one_alert_per_provider_per_cooldown(no_real_alerts, monkeypatch):
    client = ResilientLLMClient(providers=[Broken(), FakeLLMClient()])
    for _ in range(5):
        client.generate("hi")
    assert len(no_real_alerts) == 1  # an outage does not send one e-mail per message

    monkeypatch.setattr(llm, "AI_ALERT_COOLDOWN_SECONDS", 0.0)
    client.generate("hi")
    assert len(no_real_alerts) == 2


def test_alert_never_contains_the_api_key(no_real_alerts):
    secret = "sk-test-secret-key-do-not-send"

    class LeakyError(LLMClient):
        name = "leaky"
        api_key = secret

        def generate(self, prompt):
            raise RuntimeError(f"bad request for key {secret}")

    ResilientLLMClient(providers=[LeakyError(), FakeLLMClient()]).generate("hi")
    [(endpoint, error)] = no_real_alerts
    assert secret not in error and "[redacted]" in error


def test_a_failing_alert_does_not_break_the_answer():
    def broken_alert(provider, exc):
        raise ConnectionError("n8n is down")

    client = ResilientLLMClient(providers=[Broken(), Working(), FakeLLMClient()],
                                on_provider_error=broken_alert)
    assert client.generate("hi") == "real answer"


def test_alert_is_sent_in_the_background(monkeypatch):
    """The real dispatcher starts a thread: a slow n8n does not delay answers."""
    started = []

    class FakeThread:
        def __init__(self, target, args, daemon):
            started.append((target, args, daemon))

        def start(self):
            pass

    monkeypatch.setattr(llm, "_dispatch", _REAL_DISPATCH)
    monkeypatch.setattr(llm.threading, "Thread", FakeThread)
    assert llm.alert_provider_error(Broken(), RuntimeError("x")) is True
    [(target, args, daemon)] = started
    assert target is llm._send_alert and args[0] == "llm/broken" and daemon is True
