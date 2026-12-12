"""Check which LLM providers actually work with your .env, and how fast.

The app falls back to the offline demo client when a provider fails, so a
missing key, a retired model name or a too-slow model is easy to miss. This
script calls each configured provider with two prompts and reports the result
and the time taken:

1. a tiny prompt ("Reply with the single word OK."),
2. a prompt the size of a real agent request (system rules, tool
   descriptions and a sample question). No tool is executed.

Usage (from the repo root):
    python scripts/check_llm.py
    python scripts/check_llm.py --gemini-model gemini-flash-lite-latest

``--gemini-model`` tries another model without editing .env. It never prints
your API keys. Each run uses up to two requests of your free-tier quota per
provider.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

TINY_PROMPT = "Reply with the single word OK."
SAMPLE_QUESTION = "Je cherche un riad à Marrakech"


def agent_sized_prompt() -> str:
    """Build a prompt shaped like the agent's first request (no tools run)."""
    from ai.agent import Agent
    from ai.llm import FakeLLMClient

    agent = Agent(llm_client=FakeLLMClient())
    messages = [
        ("SYSTEM", agent._build_system_prompt()),
        ("USER", SAMPLE_QUESTION),
        ("SYSTEM", f"Available tools:\n{agent._build_tool_descriptions()}"),
    ]
    return "\n\n".join(f"{role}: {content}" for role, content in messages)


def check(provider, label: str, prompt: str, expect_tool_call: bool = False) -> bool:
    """Call ``provider`` once with ``prompt`` and print a one-line result.

    With ``expect_tool_call``, also report whether the agent could parse a
    tool call from the answer (the sample question should trigger a search).
    """
    started = time.monotonic()
    try:
        answer = provider.generate(prompt)
    except Exception as exc:  # noqa: BLE001 - report any failure
        elapsed = time.monotonic() - started
        print(f"  FAIL  {label:<12} after {elapsed:5.1f} s  "
              f"{type(exc).__name__}: {str(exc)[:200]}")
        return False
    elapsed = time.monotonic() - started
    print(f"  OK    {label:<12} in    {elapsed:5.1f} s  "
          f"replied: {answer.strip()[:60]!r}")
    info = getattr(provider, "last_info", None)
    if info:
        print("        model used: {model_version}  tokens: prompt={prompt_tokens} "
              "thinking={thinking_tokens} answer={answer_tokens}".format(**info))
    if expect_tool_call:
        from ai.agent import Agent
        from ai.llm import FakeLLMClient

        calls = Agent(llm_client=FakeLLMClient())._extract_tool_calls(answer)
        if calls:
            print(f"        tool call parsed: {calls[0]['tool']} {calls[0]['args']}")
        else:
            print("        WARNING: no tool call parsed; the agent would not search")
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gemini-model", help="try this Gemini model instead of GEMINI_MODEL")
    args = parser.parse_args(argv)

    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env")  # existing environment variables win

    from ai.llm import GeminiLLMClient, OpenRouterLLMClient

    print("Checking LLM providers configured in .env ...")
    providers = []
    if os.environ.get("GEMINI_API_KEY"):
        providers.append(GeminiLLMClient(model=args.gemini_model))
    else:
        print("  SKIP  gemini      (GEMINI_API_KEY is not set)")
    if os.environ.get("OPENROUTER_API_KEY"):
        providers.append(OpenRouterLLMClient())
    else:
        print("  SKIP  openrouter  (OPENROUTER_API_KEY is not set)")

    big_prompt = agent_sized_prompt()
    working = []
    for provider in providers:
        extra = f" thinking={provider.thinking_level or 'none'}" if hasattr(provider, "thinking_level") else ""
        print(f"\n{provider.name}: model={provider.model} timeout={provider.timeout}s{extra}")
        if check(provider, "tiny prompt", TINY_PROMPT):
            working.append(provider.name)
            check(provider, f"agent prompt ({len(big_prompt)} chars)", big_prompt,
                  expect_tool_call=True)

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
