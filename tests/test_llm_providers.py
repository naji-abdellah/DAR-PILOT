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


class Broken(LLMClient):
    name = "broken"

    def generate(self, prompt: str) -> str:
        raise RuntimeError("404 model not found")


class Working(LLMClient):
    name = "working"

    def generate(self, prompt: str) -> str:
        return "real answer"


# ── Model names come from the environment ────────────────────────────────


def test_gemini_uses_moving_alias_by_default(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    client = GeminiLLMClient(api_key="k")
    assert client.model == DEFAULT_GEMINI_MODEL == "gemini-flash-latest"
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
