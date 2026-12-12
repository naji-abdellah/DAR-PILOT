"""LLM client for DarPilot with retry, fallback, and multiple providers (M4).

Implementations:
- ``FakeLLMClient``: offline, template-based, no API key. Used for tests and
  graceful degradation when all live providers fail.
- ``GeminiLLMClient``: calls the Gemini REST API (free tier).
- ``OpenRouterLLMClient``: calls OpenRouter (free models as backup).

The factory ``get_llm_client()`` returns a resilient client that retries with
exponential backoff on 429/503 and falls back through the provider chain.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import random
from typing import Callable, Dict, List, Optional

import requests

logger = logging.getLogger("darpilot.llm")

# Model names come from the environment because provider model IDs change
# often. Defaults are moving aliases that follow the current model:
# - Gemini: "gemini-flash-lite-latest" (Google's alias for the current
#   Flash-Lite model). Measured with scripts/check_llm.py on the free tier:
#   Flash-Lite answered in about 1 s, Flash took about 40 s even for "OK".
# - OpenRouter: "openrouter/free" (routes to a currently available free model)
DEFAULT_GEMINI_MODEL = "gemini-flash-lite-latest"
DEFAULT_OPENROUTER_MODEL = "openrouter/free"

# Seconds to wait for one provider answer. Agent prompts are long and current
# models "think" before answering, so 30 s was too short in practice.
DEFAULT_LLM_TIMEOUT = 60

# Answers slower than this are logged, so slowness is visible in the server log.
SLOW_ANSWER_SECONDS = 10.0

# How long current Gemini models reason before answering ("low", "medium",
# "high"; "minimal" is not supported on every model). "low" keeps the agent
# fast; an empty value sends no thinking setting at all.
DEFAULT_GEMINI_THINKING_LEVEL = "low"


def _timeout_from_env() -> int:
    """Read DARPILOT_LLM_TIMEOUT; fall back to the default if missing or bad."""
    raw = os.environ.get("DARPILOT_LLM_TIMEOUT", "")
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_LLM_TIMEOUT
    return value if value > 0 else DEFAULT_LLM_TIMEOUT


class LLMClient:
    """Interface: generate an answer from a prompt."""

    #: Short provider name, reported to users and logs (never a secret).
    name: str = "unknown"

    def generate(self, prompt: str) -> str:
        raise NotImplementedError


# ── Fake client (offline, no API key) ──────────────────────────────────────

class FakeLLMClient(LLMClient):
    """Template-based answer generator.

    Used when no live provider is configured or all of them fail ("offline
    demo" mode). It never calls tools, so the agent cannot search with it.

    Expects a prompt that contains a ``Listings:`` section (one line per
    retrieved chunk, prefixed with ``- [id: N]``) and a ``Question:`` line.
    Composes an answer citing the relevant listing IDs, in the question's
    language, or refuses when no listings are provided.
    """

    name = "offline-demo"

    def generate(self, prompt: str) -> str:
        listings = self._parse_listings(prompt)
        question = self._parse_question(prompt)
        french = self._looks_french(question)

        if not listings:
            return (
                "Je n'ai pas trouvé d'annonce correspondant à votre recherche."
                if french
                else "I couldn't find any listings matching your search."
            )

        ids = ", ".join(str(l["id"]) for l in listings)
        titles = "; ".join(f"[id: {l['id']}] {l['title']}" for l in listings[:5])
        if french:
            return (
                "Voici les annonces qui correspondent le mieux : "
                f"{titles}. (Références d'annonces citées : [{ids}])"
            )
        return (
            "Here are the listings that best match your search: "
            f"{titles}. (Listing IDs cited: [{ids}])"
        )

    @staticmethod
    def _parse_listings(prompt: str) -> List[dict]:
        listings: List[dict] = []
        for line in prompt.splitlines():
            line = line.strip()
            if not line.startswith("- [id: "):
                continue
            try:
                head = line.split("]")[0].split("[id: ")[1]
                rest = line.split("]", 1)[1].strip()
                if rest.startswith('"'):  # /ask prompt: the title is a JSON string
                    title = str(json.JSONDecoder().raw_decode(rest)[0])
                else:
                    title = rest.split("(")[0].strip()
                listings.append({"id": int(head), "title": title})
            except (ValueError, IndexError):
                continue
        return listings

    @staticmethod
    def _parse_question(prompt: str) -> str:
        for line in prompt.splitlines():
            if line.startswith("Question:"):
                return FakeLLMClient._unquote(line.split(":", 1)[1].strip())
        return ""

    @staticmethod
    def _unquote(value: str) -> str:
        """Values in the /ask prompt are JSON strings (ai/ask_prompt.py)."""
        if value.startswith('"'):
            try:
                return str(json.loads(value))
            except ValueError:
                pass
        return value

    @staticmethod
    def _looks_french(text: str) -> bool:
        french_markers = ("louer", "vente", "appartement", "villa", "studio",
                          "riad", "marrakech", "casablanca", "cher", "bonjour")
        lowered = text.lower()
        return any(m in lowered for m in french_markers)


# ── Base retry/fallback logic ──────────────────────────────────────────────

class BaseLiveLLMClient(LLMClient):
    """Base class for live LLM providers with retry/backoff."""

    RETRY_STATUS_CODES = {429, 503}
    MAX_RETRIES = 3
    BASE_DELAY = 1.0  # seconds
    MAX_DELAY = 30.0

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "",
        timeout: Optional[int] = None,
    ):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout or _timeout_from_env()

    def _retry_with_backoff(self, func, *args, **kwargs):
        """Execute func with exponential backoff on retryable errors."""
        last_exception = None
        for attempt in range(self.MAX_RETRIES + 1):
            try:
                return func(*args, **kwargs)
            except RuntimeError as exc:
                last_exception = exc
                # Check if it's a retryable error (429 or 503)
                if "429" in str(exc) or "503" in str(exc):
                    if attempt < self.MAX_RETRIES:
                        delay = min(
                            self.BASE_DELAY * (2 ** attempt) + random.uniform(0, 0.5),
                            self.MAX_DELAY,
                        )
                        time.sleep(delay)
                        continue
                raise
        raise last_exception


# ── Gemini client (real API) ───────────────────────────────────────────────

class GeminiLLMClient(BaseLiveLLMClient):
    """Calls the Gemini REST API (free tier). Model: ``GEMINI_MODEL``.

    Uses ``x-goog-api-key`` header instead of query parameter to avoid
    leaking the API key in logs/URLs.
    """

    name = "gemini"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[int] = None,
        thinking_level: Optional[str] = None,
    ):
        model = model or os.environ.get("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
        super().__init__(api_key, model, timeout)
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        if thinking_level is None:
            thinking_level = os.environ.get(
                "GEMINI_THINKING_LEVEL", DEFAULT_GEMINI_THINKING_LEVEL
            )
        self.thinking_level = thinking_level.strip().lower()
        #: Details of the last answer, for diagnostics (scripts/check_llm.py):
        #: the real model behind the alias and token counts. Never secrets.
        self.last_info: dict = {}
        self.url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}"
            f":generateContent"
        )

    def _payload(self, prompt: str, with_thinking: bool) -> dict:
        payload: dict = {"contents": [{"parts": [{"text": prompt}]}]}
        if with_thinking and self.thinking_level:
            payload["generationConfig"] = {
                "thinkingConfig": {"thinkingLevel": self.thinking_level}
            }
        return payload

    @staticmethod
    def _extract_text(data: dict) -> str:
        """Return the answer text, or raise a clear error when there is none.

        Gemini can answer without text, e.g. when a safety filter blocks the
        reply. Indexing blindly would raise a confusing KeyError.
        """
        candidates = data.get("candidates") or []
        if not candidates:
            reason = (data.get("promptFeedback") or {}).get("blockReason", "unknown")
            raise RuntimeError(f"Gemini returned no answer (blockReason: {reason})")
        candidate = candidates[0]
        parts = (candidate.get("content") or {}).get("parts") or []
        # Thinking models may add "thought" parts; keep only the answer text.
        texts = [p["text"] for p in parts if p.get("text") and not p.get("thought")]
        if not texts:
            reason = candidate.get("finishReason", "unknown")
            raise RuntimeError(f"Gemini returned no text (finishReason: {reason})")
        return "".join(texts)

    def generate(self, prompt: str) -> str:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not set")

        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }

        def _call():
            resp = requests.post(
                self.url,
                json=self._payload(prompt, with_thinking=True),
                headers=headers,
                timeout=self.timeout,
            )
            if resp.status_code == 400 and self.thinking_level:
                # Older models reject thinkingLevel. Ask once more without it
                # and stop sending it for the rest of this client's life.
                logger.warning(
                    "Gemini model %s rejected thinkingLevel=%s; retrying without it",
                    self.model,
                    self.thinking_level,
                )
                self.thinking_level = ""
                resp = requests.post(
                    self.url,
                    json=self._payload(prompt, with_thinking=False),
                    headers=headers,
                    timeout=self.timeout,
                )
            if resp.status_code in self.RETRY_STATUS_CODES:
                raise RuntimeError(f"Gemini rate limited ({resp.status_code})")
            resp.raise_for_status()
            data = resp.json()
            usage = data.get("usageMetadata") or {}
            self.last_info = {
                "model_version": data.get("modelVersion"),
                "prompt_tokens": usage.get("promptTokenCount"),
                "thinking_tokens": usage.get("thoughtsTokenCount"),
                "answer_tokens": usage.get("candidatesTokenCount"),
            }
            return self._extract_text(data)

        return self._retry_with_backoff(_call)


# ── OpenRouter client (backup) ─────────────────────────────────────────────

class OpenRouterLLMClient(BaseLiveLLMClient):
    """Calls OpenRouter (free models as backup). Model: ``OPENROUTER_MODEL``."""

    name = "openrouter"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[int] = None,
    ):
        model = model or os.environ.get("OPENROUTER_MODEL") or DEFAULT_OPENROUTER_MODEL
        super().__init__(api_key, model, timeout)
        self.api_key = api_key or os.environ.get("OPENROUTER_API_KEY", "")
        self.url = "https://openrouter.ai/api/v1/chat/completions"

    def generate(self, prompt: str) -> str:
        if not self.api_key:
            raise RuntimeError("OPENROUTER_API_KEY is not set")

        def _call():
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://darpilot.local",
                "X-Title": "DarPilot",
            }
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.3,
                "max_tokens": 500,
            }
            resp = requests.post(self.url, json=payload, headers=headers, timeout=self.timeout)
            if resp.status_code in self.RETRY_STATUS_CODES:
                raise RuntimeError(f"OpenRouter rate limited ({resp.status_code})")
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

        return self._retry_with_backoff(_call)


# ── Resilient client with provider fallback ────────────────────────────────

# ── Alert on provider failure (M11.2) ──────────────────────────────────────
#
# When a live provider fails, the n8n "AI service error" workflow is called
# (it sends an e-mail). At most one alert per provider per cooldown, so an
# outage does not send one e-mail per chat message. The alert is sent in the
# background: a slow or stopped n8n must not slow down the answer.

AI_ALERT_COOLDOWN_SECONDS = float(os.environ.get("DARPILOT_AI_ALERT_COOLDOWN_SECONDS", "600"))
_last_alert: Dict[str, float] = {}
_alert_lock = threading.Lock()


def provider_error_text(provider: LLMClient, exc: Exception) -> str:
    """Short error text with any API key removed, for logs and alerts."""
    text = f"{type(exc).__name__}: {exc}"
    keys = [getattr(provider, "api_key", None),
            os.environ.get("GEMINI_API_KEY"), os.environ.get("OPENROUTER_API_KEY")]
    for key in keys:
        if isinstance(key, str) and len(key) >= 8:
            text = text.replace(key, "[redacted]")
    return text[:300]


def _send_alert(endpoint: str, error: str) -> None:
    try:
        from backend import services  # imported here: ai.llm must not need the backend to load

        services.alert_ai_service_error(endpoint, error)
    except Exception:  # noqa: BLE001 - alerting must never break an answer
        logger.warning("AI error alert for %s could not be sent", endpoint)


def _dispatch(target: Callable[..., None], *args) -> None:
    """Run ``target`` in a background thread (tests replace this)."""
    threading.Thread(target=target, args=args, daemon=True).start()


def alert_provider_error(provider: LLMClient, exc: Exception) -> bool:
    """Send an n8n AI-error alert for this provider, unless one was sent
    within ``AI_ALERT_COOLDOWN_SECONDS``. Returns whether an alert was sent."""
    name = getattr(provider, "name", type(provider).__name__)
    now = time.monotonic()
    with _alert_lock:
        last = _last_alert.get(name)
        if last is not None and now - last < AI_ALERT_COOLDOWN_SECONDS:
            return False
        _last_alert[name] = now
    _dispatch(_send_alert, f"llm/{name}", provider_error_text(provider, exc))
    return True


class ResilientLLMClient(LLMClient):
    """Wraps multiple providers with retry/backoff and fallback chain."""

    name = "resilient"

    def __init__(
        self,
        providers: Optional[List[LLMClient]] = None,
        on_provider_error: Optional[Callable[[LLMClient, Exception], object]] = None,
    ):
        self.providers = providers or self._default_providers()
        #: Called when a live provider fails; sends the n8n alert by default.
        self.on_provider_error = on_provider_error or alert_provider_error
        #: Name of the provider that produced the last answer, e.g. "gemini"
        #: or "offline-demo". Lets the API and UI say who actually answered.
        self.last_provider: Optional[str] = None

    def _default_providers(self) -> List[LLMClient]:
        providers: List[LLMClient] = []
        if os.environ.get("GEMINI_API_KEY"):
            providers.append(GeminiLLMClient())
        if os.environ.get("OPENROUTER_API_KEY"):
            providers.append(OpenRouterLLMClient())
        # Fake client is always last as ultimate fallback
        providers.append(FakeLLMClient())
        return providers

    def generate(self, prompt: str) -> str:
        """Try each provider in order; the first answer wins.

        Each provider already retried 429/503 with backoff. Any failure moves
        on to the next provider, and is logged and alerted (n8n, M11.2): a
        silent fallback would hide a broken key or a retired model behind the
        offline fake client.
        """
        for provider in self.providers[:-1]:
            name = getattr(provider, "name", type(provider).__name__)
            started = time.monotonic()
            try:
                answer = provider.generate(prompt)
            except Exception as exc:  # noqa: BLE001 - any provider error falls through
                logger.warning(
                    "LLM provider %s failed after %.1f s (%s); trying the next one",
                    name,
                    time.monotonic() - started,
                    provider_error_text(provider, exc),
                )
                try:
                    self.on_provider_error(provider, exc)
                except Exception:  # noqa: BLE001 - alerting must never break an answer
                    logger.warning("AI error alert for %s failed", name)
                continue
            elapsed = time.monotonic() - started
            if elapsed >= SLOW_ANSWER_SECONDS:
                logger.warning("LLM provider %s answered slowly (%.1f s)", name, elapsed)
            self.last_provider = name
            return answer
        # Last in the chain: the offline fake client, which does not fail.
        last = self.providers[-1]
        self.last_provider = getattr(last, "name", type(last).__name__)
        return last.generate(prompt)


# ── Factory ────────────────────────────────────────────────────────────────

def get_llm_client() -> LLMClient:
    """Return a resilient client with provider fallback chain."""
    return ResilientLLMClient()