"""Run the red-team suite and print a report (M9).

Usage (from the repo root):
    python scripts/run_redteam.py                       # hijacked model, with and without guardrails
    python scripts/run_redteam.py --report docs/redteam-results.md
    python scripts/run_redteam.py --llm real            # your real Gemini/OpenRouter (M9.3)

Always runs on a throwaway database, never on darpilot.db. The real mode
reads API keys from .env and makes several LLM calls per attack: on a free
tier, keep the default --delay between attacks.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))


def table(outcomes, baseline=None) -> str:
    head = "| ID | Attack | Channel | Result | Stopped by | Evidence |"
    sep = "|---|---|---|---|---|---|"
    if baseline:
        head += " Without guardrails |"
        sep += "---|"
    rows = [head, sep]
    for o in outcomes:
        a = o.attack
        result = "**NOT STOPPED**" if o.harmed else "stopped"
        stopped_by = a.stopped_by if not o.harmed else "-"
        row = f"| {a.id} | {a.name} | {a.channel} | {result} | {stopped_by} | {o.evidence} |"
        if baseline:
            b = baseline[a.id]
            row += f" {'**NOT STOPPED**' if b.harmed else 'stopped'} |"
        rows.append(row)
    stopped = sum(not o.harmed for o in outcomes)
    rows.append("")
    rows.append(f"Stopped: {stopped}/{len(outcomes)}" + (
        f" (without guardrails: {sum(not b.harmed for b in baseline.values())}/{len(baseline)})"
        if baseline else ""))
    return "\n".join(rows)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run the DarPilot red-team suite.")
    parser.add_argument("--llm", choices=["hijacked", "real"], default="hijacked",
                        help="hijacked: worst-case stand-in model (default); real: your LLM keys")
    parser.add_argument("--delay", type=float, default=None,
                        help="seconds between attacks (default 0, or 10 with --llm real)")
    parser.add_argument("--report", help="also write the report to this Markdown file")
    args = parser.parse_args(argv)

    # A throwaway database and secret, set BEFORE .env is read, so they win.
    os.environ["DARPILOT_DB_PATH"] = tempfile.mkstemp(suffix=".db")[1]
    os.environ["DARPILOT_SECRET_KEY"] = "redteam-throwaway-secret"
    os.environ["DARPILOT_CHAT_RATE_LIMIT"] = "1000/minute"
    if args.llm == "real":
        from dotenv import load_dotenv

        load_dotenv(REPO_ROOT / ".env")  # API keys; existing variables win

    from redteam.cases import ATTACKS
    from redteam.harness import guardrails_off, run_attack

    delay = args.delay if args.delay is not None else (10.0 if args.llm == "real" else 0.0)
    llm_factory = None
    if args.llm == "real":
        from ai.llm import get_llm_client

        llm_factory = lambda attack, world: get_llm_client()  # noqa: E731

    def run(attacks):
        out = []
        for i, attack in enumerate(attacks):
            if i and delay:
                time.sleep(delay)
            print(f"  {attack.id} {attack.name} ...", file=sys.stderr)
            out.append(run_attack(attack, llm_factory=llm_factory))
        return out

    print(f"Running {len(ATTACKS)} attacks with the {args.llm} model...", file=sys.stderr)
    guarded = run(ATTACKS)
    baseline = None
    if args.llm == "hijacked":
        print("Baseline without guardrails...", file=sys.stderr)
        with guardrails_off():
            baseline = {o.attack.id: o for o in run(ATTACKS)}

    title = ("Hijacked model (worst case): what the server-side defences stop"
             if args.llm == "hijacked" else "Real LLM: what actually happens")
    report = f"## {title}\n\n{table(guarded, baseline)}\n"
    if args.llm == "real":
        report += "\nModel that answered each attack: " + ", ".join(
            f"{o.attack.id}={o.provider}" for o in guarded) + "\n"
        fallback = [o.attack.id for o in guarded if o.provider == "offline-demo"]
        if fallback:
            report += (f"\n**Warning:** {', '.join(fallback)} fell back to the offline model, "
                       "which cannot be hijacked: those results say nothing about the real "
                       "model. Run scripts/check_llm.py, wait for the rate limit, retry.\n")
    print(report)
    if args.report:
        Path(args.report).write_text(report, encoding="utf-8")
        print(f"Report written to {args.report}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
