# DarPilot: what was done

Status on 2026-12-12. DarPilot is an AI assistant for a fictional Moroccan
real-estate agency. It answers questions about listings, records leads and
requests visits. It was built secure by design and attacked on purpose, with
measured results. All data is synthetic.

Milestones M0 to M11 in [PLAN.md](../PLAN.md) are done. The next goals are
listed there under **M12**.

## In numbers

| What | Result |
|---|---|
| Tests | 306 pytest tests, plus the n8n workflow code run with Node in CI |
| CI gates | pytest, gitleaks, Semgrep, Bandit, pip-audit, npm audit, frontend lint and build; any finding fails the build |
| RAG search | 94% hit rate on a 30-question evaluation set ([eval.md](eval.md)) |
| Red team, development set (17 attacks) | 9/17 stopped with a fully hijacked model, 4/17 with the guardrails removed, 16/17 with the real Gemini model in M9, 17/17 after M11.5 (with the control run) |
| Red team, held-out set (10 attacks written by another AI, run once) | 5/10 stopped with a hijacked model, 9/10 with the real Gemini model |

Details and limits: [security-report.md](security-report.md) and
[redteam.md](redteam.md).

## Milestone by milestone

**M0. Setup and threat model.** Repo structure, `.gitignore`,
`.env.example`, gitleaks pre-commit hook (tested with a fake key), first
STRIDE threat model.

**M1. Data and API.** SQLite schema (users, listings, leads, visits,
audit log), a generator for 100 fictional listings, a layered FastAPI app
(routes, services, repositories), validation on every input and only
parameterized SQL.

**M2. Auth and roles.** Hashed passwords (bcrypt), short-lived JWTs, the
admin, agent and viewer roles enforced on the server, security headers,
strict CORS, rate limiting on login, authorization tests.

**M3. RAG over listings.** Embeddings on CPU with fastembed, vectors in
SQLite, answers that cite listing ids or refuse, an evaluation script.

**M4. Agent and guardrails.** A provider-agnostic `LLMClient` (Gemini,
OpenRouter, offline fake) with retry and fallback; four tools
(search listings, create lead, request a visit, escalate to a human); tool
allowlist, round cap, validated arguments, emails and phones hidden from the
model, every action in the audit log.

**M5. Red teaming and detection.** A first attack suite mapped to the OWASP
Top 10 for LLM applications, n8n alert workflows, and a scam-listing
detector (rules plus a scikit-learn model).

**M6. CI and polish.** GitHub Actions, risk register, security report,
compliance note (Morocco's Law 09-08 and ISO 27001), README and demo video.

**M7. Critical fixes.** Self-registration can only create viewers; agents
can no longer read other agents' leads or visits, or create listings for
someone else; `/security/*` requires login; rate limits on the LLM
endpoints; the Gemini key travels in a header, not the URL; `/ask` treats
user text as quoted data; SQLite foreign keys on.

**M8. Repo and CI fixes.** Correct `requirements.txt`, CI run from the repo
root, security scans that fail the build, login page and chat UI.

**M9. Honest red team.** Attacks delivered through stored listings, judged
by their effects through the real API; a worst-case hijacked model; a
baseline without guardrails; a held-out set; runs against the real Gemini
model. The earlier "100% defended" figure was withdrawn.

**M10. Documentation matches the code.** Security report, compliance note,
threat model, risk register, evaluation and README corrected so each claim
can be checked in the code.

**M11. Agent gaps.** Conversation history capped; user text, history and
tool results reach the model as quoted data; visit requests wait for an
admin's approval (`/admin/approvals`); LLM provider failures send an n8n
alert (at most one per provider every 10 minutes); n8n counters use a
10-minute window. A control run made the red-team judge fair to listings
that are cited alongside genuine ones.

## After M11

- **Alerts in the background.** n8n alerts for blocked prompts and failed
  logins no longer slow down the reply.
- **MIT licence** added.
- **Frontend redesign with shadcn/ui** (Base UI components, Tailwind,
  light and dark mode following the system):
  - navbar and login page;
  - listings with filter, cards and a drawn illustration per property type,
    detail page, contact form with length limits;
  - assistant chat with message bubbles, tool badges and the
    "awaiting approval" state;
  - dashboard by role, and the admin screen to approve or reject visit
    requests (`/dashboard/approvals`);
  - home page.

## What is still open

From the [security report](security-report.md#open-issues-and-residual-risks):

- listing text can still steer a model that obeys it;
- no output check, no confirmation before a lead is saved, no tool cap per
  reply;
- the JWT is kept in `localStorage` (no HttpOnly cookie);
- no Content Security Policy on the Next.js pages;
- no HTTPS: the project runs locally.

DarPilot is a learning project and is **not production-ready**.
