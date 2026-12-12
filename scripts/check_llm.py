"""Check which LLM providers actually work with your .env.

The app falls back to the offline demo client when a provider fails, so a
missing key or a retired model name is easy to miss. This script calls each
configured provider once with a tiny prompt and reports the result.

Usage (from the repo root):
    python scripts/check_llm.py

It never prints your API keys. Each successful check uses one request of
your free-tier quota per provider.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

PROMPT = "Reply with the single word OK."


def check(provider) -> bool:
    """Call ``provider`` once and print a one-line result."""
    label = f"{provider.name:<11} model={provider.model}"
    try:
        answer = provider.generate(PROMPT)
    except Exception as exc:  # noqa: BLE001 - report any failure
        print(f"  FAIL  {label}\n        {type(exc).__name__}: {str(exc)[:200]}")
        return False
    print(f"  OK    {label}\n        replied: {answer.strip()[:60]!r}")
    return True


def main() -> int:
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env")  # existing environment variables win

    from ai.llm import GeminiLLMClient, OpenRouterLLMClient

    print("Checking LLM providers configured in .env ...")
    providers = []
    if os.environ.get("GEMINI_API_KEY"):
        providers.append(GeminiLLMClient())
    else:
        print("  SKIP  gemini      (GEMINI_API_KEY is not set)")
    if os.environ.get("OPENROUTER_API_KEY"):
        providers.append(OpenRouterLLMClient())
    else:
        print("  SKIP  openrouter  (OPENROUTER_API_KEY is not set)")

    working = [p.name for p in providers if check(p)]
    if working:
        print(f"\nThe app will answer with: {working[0]}")
        return 0
    print(
        "\nNo working provider: the app will run in offline demo mode "
        "(it cannot search or call tools).\n"
        "Get a free Gemini key at https://aistudio.google.com/apikey and set "
        "GEMINI_API_KEY in .env. If a model name fails, set GEMINI_MODEL or "
        "OPENROUTER_MODEL in .env."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
