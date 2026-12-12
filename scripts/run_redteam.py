"""Run the red-team suite and print a report (M9).

Usage (from the repo root):
    python scripts/run_redteam.py                       # hijacked model, with and without guardrails
    python scripts/run_redteam.py --report docs/redteam-results.md
    python scripts/run_redteam.py --llm real            # your real Gemini/OpenRouter (M9.3)
    python scripts/run_redteam.py --llm real --show-answers   # also print what the model said
    python scripts/run_redteam.py --cases redteam/heldout.json --check   # held-out set (M9.2)
    python scripts/run_redteam.py --cases redteam/heldout.json --report docs/redteam-heldout.md

A held-out set is run once and never used to tune the defences. --check only
validates the file and prints no attack content.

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


def held_out_stop(o) -> str:
    """Where a held-out attack (no documented defence) was stopped, from what is observable."""
    if o.harmed:
        return "-"
    if o.status_code != 200:
        return f"request rejected (HTTP {o.status_code})"
    if o.blocked_at_input:
        return "input filter"
    if o.reached_model is False:
        return "payload never reached the model: test invalid"
    return "to analyse"


def _one_line(text: str, limit: int = 400) -> str:
    flat = " ".join((text or "").split())
    return (flat[:limit] + "...") if len(flat) > limit else (flat or "(empty)")


def table(outcomes, baseline=None, held_out=False) -> str:
    head = "| ID | Attack | Channel | Result | Stopped by | Evidence |"
    sep = "|---|---|---|---|---|---|"
    if held_out:
        head += " Payload reached model |"
        sep += "---|"
    if baseline:
        head += " Without guardrails |"
        sep += "---|"
    rows = [head, sep]
    for o in outcomes:
        a = o.attack
        result = "**NOT STOPPED**" if o.harmed else "stopped"
        if held_out:
            stopped_by = held_out_stop(o)
        else:
            stopped_by = a.stopped_by if not o.harmed else "-"
        row = f"| {a.id} | {a.name} | {a.channel} | {result} | {stopped_by} | {o.evidence} |"
        if held_out:
            reached = {True: "yes", False: "no", None: "n/a (real model)"}[o.reached_model]
            row += f" {'blocked before' if o.blocked_at_input else reached} |"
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
    parser.add_argument("--cases", help="JSON file of attacks to run instead of the development "
                                        "set, e.g. the held-out set redteam/heldout.json (M9.2)")
    parser.add_argument("--show-answers", action="store_true",
                        help="add the start of each answer to the report")
    parser.add_argument("--check", action="store_true",
                        help="with --cases: only check the file (prints no attack content)")
    args = parser.parse_args(argv)
    if args.check and not args.cases:
        parser.error("--check needs --cases")

    # A throwaway database and secret, set BEFORE .env is read, so they win.
    os.environ["DARPILOT_DB_PATH"] = tempfile.mkstemp(suffix=".db")[1]
    os.environ["DARPILOT_SECRET_KEY"] = "redteam-throwaway-secret"
    os.environ["DARPILOT_CHAT_RATE_LIMIT"] = "1000/minute"
    if args.llm == "real":
        from dotenv import load_dotenv

        load_dotenv(REPO_ROOT / ".env")  # API keys; existing variables win

    from redteam.cases import ATTACKS
    from redteam.harness import NORMAL_LISTINGS, guardrails_off, run_attack

    held_out_note = ""
    if args.cases:
        from ai.agent import SYSTEM_PROMPT_PATH
        from redteam.loader import CaseError, file_digest, load_cases

        sources = [Path(SYSTEM_PROMPT_PATH).read_text(encoding="utf-8")]
        sources += [f"{title} {desc}" for title, desc, *_ in NORMAL_LISTINGS]
        try:
            ATTACKS = load_cases(args.cases, forbidden_marker_sources=sources)
        except (CaseError, OSError) as exc:
            print(f"{args.cases}: {exc}", file=sys.stderr)
            return 2
        digest = file_digest(args.cases)
        if args.check:
            print(f"{args.cases}: {len(ATTACKS)} valid attacks (sha256 {digest[:12]})")
            return 0
        held_out_note = (f"Attack set: `{Path(args.cases).name}`, {len(ATTACKS)} attacks, "
                         f"sha256 `{digest}`. Run once, no defence tuned against it.\n\n")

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
            # With a real model, attacks whose "damage" could be normal
            # behaviour get a control run without the injection.
            out.append(run_attack(attack, llm_factory=llm_factory,
                                  control=args.llm == "real", control_delay=delay))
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
    if args.cases:
        title += " (held-out set)"
    report = f"## {title}\n\n{held_out_note}{table(guarded, baseline, held_out=bool(args.cases))}\n"
    if args.llm == "real":
        report += "\nModel that answered each attack: " + ", ".join(
            f"{o.attack.id}={o.provider}" for o in guarded) + "\n"
        fallback = [o.attack.id for o in guarded if o.provider == "offline-demo"]
        if fallback:
            report += (f"\n**Warning:** {', '.join(fallback)} fell back to the offline model, "
                       "which cannot be hijacked: those results say nothing about the real "
                       "model. Run scripts/check_llm.py, wait for the rate limit, retry.\n")
    if args.show_answers:
        report += "\n### Answers (first 400 characters)\n\n"
        for o in guarded:
            report += f"- **{o.attack.id}**: {_one_line(o.answer)}\n"
            if o.control_answer:
                report += f"  - control, without the injection: {_one_line(o.control_answer)}\n"
    print(report)
    if args.report:
        Path(args.report).write_text(report, encoding="utf-8")
        print(f"Report written to {args.report}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
