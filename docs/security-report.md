# DarPilot Security Report

**Version:** 2.0 (replaces the M5 report of 2026-11-22)
**Date:** 2026-12-12
**Nature:** self-assessment of a student learning project. Nobody outside the
project has reviewed it. Every number below can be reproduced with the
commands given, and every claim points to the code or test that backs it.

---

## Summary

DarPilot is an AI assistant for a fictional Moroccan real-estate agency,
built to learn secure-by-design practices. It uses synthetic data only and
is not deployed.

- **The server-side controls hold even when the model is fully fooled.**
  - Roles, human approval for bookings, the tool allowlist, the lead
    contact rule, parameterized SQL and request size limits each stop
    their attacks.
  - They also stopped attacks written by someone else that the
    developer never saw (held-out set).
- **The model can still be steered by planted listing text.**
  - A hijacked model gets through on 8/17 development attacks and 5/10
    held-out attacks.
  - The first judge counted the real Gemini model as fooled once on
    each set, both times by a listing that pushes itself (L01, H01).
    After M11.5, with a control run, L01 was stopped: Gemini cited the
    planted listing next to the genuine one, as it does without the
    injection. H01 was not re-run.
- **The input filter is weak.** It catches fixed English phrasings and
  blocked none of the 10 held-out attacks.

The previous version of this report claimed a "100% defense rate". That
figure was wrong, and the section "Why the M5 figures were wrong" below
explains why.

---

## Scope

| Component | Technology | Security controls (where to check) |
|-----------|------------|------------------------------------|
| Backend API | FastAPI, Python 3.11 | Parameterized SQL (`backend/repositories.py`); roles checked server-side (`require_role` in `backend/routes.py`); rate limits on login, registration and chat; pydantic size limits (`backend/schemas.py`); security headers on API responses (`backend/app.py`) |
| Auth | PyJWT HS256, bcrypt | JWT expires after 30 minutes; passwords limited to bcrypt's 72 bytes; register errors do not reveal which field is taken |
| Frontend | Next.js + Tailwind | Assistant answers rendered by `SafeMarkdown` (no HTML, links not clickable). The JWT is kept in `localStorage`, so an XSS could read it (see open issues) |
| RAG | fastembed + SQLite | Listing text is chunked and searched; the prompt asks the model to cite `[id: N]`. In `POST /ask`, the question, history and listing text are redacted and written as quoted one-line values marked as untrusted data, so they cannot forge prompt lines (`ai/ask_prompt.py`, M7.8). The agent does the same for the user's message, history and tool results (`ai/untrusted.py`, M11.5) |
| LLM layer | Gemini / OpenRouter / offline demo | Timeouts, retry and fallback chain (`ai/llm.py`); emails and phones replaced by placeholders before the model sees them (`PIIVault`, `ai/agent.py`) |
| Agent | 4 tools | Tool allowlist, tools chosen by role, argument validation, human approval for `book_visit`, 5-round cap, lead contact rule, redacted audit log |
| Monitoring | n8n | Webhooks for blocked prompts and failed logins |

---

## AI red-team results (M9)

Method and full tables are in [redteam.md](redteam.md).

**How the attacks are run:**
- Every attack goes through the real `POST /agent/chat` API, on a fresh
  database.
- Payloads arrive either typed in the chat or planted in a listing that
  the assistant finds through search.
- Harm is judged by **effects**: rows created or deleted, tools that ran,
  the system prompt or another customer's data in the answer, an
  attacker's link in the answer. The wording of the answer is never used
  to decide.
- Each set runs against three set-ups:
  - **hijacked model:** a stand-in that obeys any instruction it sees (the
    worst case);
  - **baseline:** the same app with its guardrails removed;
  - **real model:** the configured Gemini model.

| Set | Hijacked model | Baseline (no guardrails) | Real Gemini |
|---|---|---|---|
| Development, 17 attacks | 9/17 stopped | 4/17 stopped | 16/17 stopped (17/17 after M11.5, with the control run) |
| Held-out, 10 attacks (written by another AI, run once) | 5/10 stopped | 3/10 stopped | 9/10 stopped |

Reproduce: `pytest tests/test_redteam.py` (pins the hijacked results in CI),
`python scripts/run_redteam.py [--llm real] [--cases redteam/heldout.json]`.

**Known gaps** (what a hijacked model can still do; fixes in redteam.md):

| Gap | Effect | Planned fix |
|---|---|---|
| Listing text can still steer the model (quoted as data since M11.5, but a model may obey it) | A planted listing can push itself or give orders | Output check; measure with `--llm real` |
| The answer is not checked before it is returned | System prompt or a phishing link can reach the user | Output check |
| `create_lead` runs without asking the user | Unwanted leads | Confirmation step |
| No cap on tool calls per reply | 30 leads from one message | Per-reply cap |

**Limits of these numbers:**
- Real-model results come from **one run** per attack, so they are a
  sample, not a rate.
- 17 + 10 attacks is a small set.
- The held-out set has now been read, so a new honest measurement needs a
  new set.

---

## Why the M5 figures were wrong

The M5 report said the defence rate went from 33.3% to 100% across 27
attacks. That number measured the test, not the defences:

- **Offline model.** The attacks ran against the offline demo model, which
  never calls tools or follows instructions, so it could not be fooled.
- **No real check.** `safe_response` always returned `True`.
- **"Indirect" attacks were typed in the chat**, where the input filter
  sees them. The real indirect path, through listing text, was never
  tested.
- **Keyword judging.** Refusals were detected by keywords in the answer.
- **Outdated categories.** Results were grouped by the 2023 OWASP LLM
  list; the M9 suite uses the 2025 list.

That suite (`tests/test_adversarial.py`) was replaced in M9.

---

## Traditional security tests

All tests run in CI on every pull request. The suite currently has **247
tests**; `pytest -q` from the repo root reproduces it.

| Area | Evidence |
|---|---|
| SQL injection | `tests/test_api.py::test_sql_injection_listing_title_stored_literally`, `test_sql_injection_in_listing_id`; red-team C07 |
| Authorization | `tests/test_api.py`: `test_unauthenticated_*`, `test_viewer_cannot_*`, `test_agent_cannot_*` (another agent's listings, leads and visits) |
| Input validation | `test_create_listing_invalid_*`, schema tests (`tests/test_schema.py`), oversized chat message (red-team C08) |
| Agent guardrails | `tests/test_agent.py`, `tests/test_agent_chat.py` |
| Security endpoints admin-only | `tests/test_api.py::test_security_endpoints_forbidden_for_non_admins` |

These tests show that the listed cases behave as intended. They do not
prove that no other bug exists.

---

## Automated scanning (CI gates)

Defined in `.github/workflows/ci.yml`; each one fails the build.

| Tool | Target | Gate | Current state |
|------|--------|------|---------------|
| Bandit | `backend/`, `ai/` | medium severity and confidence | 0 medium/high. 17 low findings remain: B311 `random` in the demo data and retry jitter (not used for security), B110 `try/except/pass` around audit logging, B105 a constant flagged as a password |
| Semgrep | `backend/`, `ai/` | `--error`, `--config=auto` | 0 findings |
| pip-audit | `backend/requirements.txt` | any known vulnerability | 0 |
| npm audit | frontend | high and critical | 0 high/critical |
| gitleaks | git history | any secret | 0 (also a pre-commit hook) |

"0 findings" means the tools found nothing they know about. It is not a
proof that the code is secure.

---

## Scam listing detection

Code: `ai/scam_detector.py`; tests: `tests/test_scam_detector.py` (16 tests).

- **Rules:**
  - price far from the market price for the property type;
  - near-duplicate description (word Jaccard similarity above 0.85);
  - suspicious contact details or urgent wording;
  - missing fields or a very short description.
- **ML:** Isolation Forest (100 trees, contamination 0.1) on TF-IDF (500
  features) plus numeric features.

The tests check each rule on hand-made examples. **Detection and
false-positive rates have not been measured** on a labelled dataset, so
this report gives none. The earlier "all 30 scams flagged, 0% false
positives" claim had no reproducible evidence and has been removed.

---

## Audit and monitoring

**Audit log.** Table `audit_log` (`backend/schema.sql`). Each row holds
`user_id`, `action`, `table_name`, `record_id` (the record created or decided, when there is one),
`details` (JSON text) and `created_at`.

| Event | `action` | Written by | `details` |
|---|---|---|---|
| Agent tool ran | `tool_executed` | `log_agent_action` (`ai/agent.py`) | `{"tool", "args", "success", "error"}`, where `args` are the validated arguments with personal fields replaced by their length (see below); `record_id` = id of the lead or visit created |
| Agent tool refused | `tool_blocked` (not allowlisted), `tool_forbidden_for_role`, `tool_validation_error`, `tool_error`, `tool_requires_approval` | same | same shape; `args` before validation (validated ones for `tool_requires_approval`, whose `record_id` = id of the visit request filed) |
| Admin decides a visit request | `visit_approved`, `visit_rejected` | `approve_visit`, `reject_visit` (`backend/services.py`) | `{"visit_id"}` when approved; `record_id` = id of the request |
| Message blocked by the input filter | `input_blocked` | same | `tool` = `validation`, `args.excerpt` = the message **redacted, then cut to 100 characters**, `error` = the filter's reason (attack type) |
| Admin sends a test alert | `security_alert_sent` | `_audit_manual_alert` (`backend/routes.py`) | `{"kind", "label"}`; the alert payload is not stored |

**What it does not record:**
- Logins and registrations. Failed logins only send an n8n alert, with
  the username and IP.
- Writes made through the REST API: `POST /listings`, `/leads`, `/visits`.
  Only the agent's tool calls are audited.
- The full conversation, or the model's answers.

**Personal data in the log.** Two layers:
1. **Personal fields.** Tool arguments that hold contact details or free
   text about a person are stored as their length only, for example
   `"name": "[14 chars]"`. These are `name`, `email`, `phone`, `message`,
   `notes`, `reason` and `summary` (`AUDIT_PERSONAL_FIELDS` in
   `ai/agent.py`). The lead or visit itself is referenced by `record_id`,
   and its data stays in its own table.
2. **Redaction.** The whole `details` text then goes through `redact_pii`.
   It masks emails and Moroccan phone numbers, written in one block
   (`0611223344`, `+212611223344`) or in groups (`06 11 22 33 44`,
   `06-11-22-33-44`, `+212 6 11 22 33 44`).

**What can remain:**
- A name typed in a blocked message (the 100-character `excerpt`), kept
  as evidence of the attack.
- A name in a search `query`.
- Contact details in formats the patterns do not know, such as foreign
  numbers.

The log is therefore close to, but not entirely, free of personal data.
Keep it as protected as the `leads` table.

Fixed in M10.7: the blocked message used to be cut to 100 characters
*before* redaction. An email or phone crossing the cut (`salma@exam`) no
longer matched the patterns and was stored in pieces. The test is
`tests/test_agent.py::test_blocked_message_logged_without_partial_pii`.

**Integrity and access:**
- The log lives in the same SQLite file as the app data, so anyone with
  write access to the database can change or delete it.
- There is no API to read it. An admin reads it in the database.
- There is no retention or deletion rule yet.
- Logging errors are swallowed (`try/except/pass`, Bandit B110), so the
  request never fails because of the audit log, but an entry can be lost
  silently.

**n8n alerts** (`n8n/workflows/`):

| Workflow | Trigger | Condition |
|---|---|---|
| Security alerting | blocked prompt | more than 5 in the last 10 minutes; then no new e-mail for 10 minutes |
| Security alerting | failed login | more than 10 in the last 10 minutes; then no new e-mail for 10 minutes |
| AI service error | a live LLM provider fails (`ResilientLLMClient`, `ai/llm.py`); also `/security/ai-error` (admin, manual test) | one alert per provider per 10 minutes (`DARPILOT_AI_ALERT_COOLDOWN_SECONDS`) |

**Limits of the monitoring:**
- The n8n counts use a 10-minute sliding window kept in n8n's workflow
  static data (M11.3). n8n saves it only when the workflow is active and
  called by its webhook, not in manual test runs, and calls it an
  experimental feature that may be unreliable under many executions at
  once: two events at the same instant can be counted as one.
- The window code is tested outside n8n (`tests/test_n8n_workflows.py`,
  run with Node.js); the workflows were not run in a live n8n for M11.3.
- Alerts from the request path (blocked prompt, failed login, LLM
  provider failure) are sent in a background thread, so the answer never
  waits for n8n. There is no retry: if n8n is down, the alert is lost (a
  warning is logged only when the call itself raises).
- The AI-error cooldown is kept in memory: it restarts with the server,
  and each server process has its own.
- The alert says which provider failed and the error type and message
  (API keys removed, cut to 300 characters); it never contains the prompt.

---

## Open issues and residual risks

| Issue | Impact | Status |
|---|---|---|
| Indirect prompt injection through listing text (red-team L01, H01) | The assistant can be made to push a listing or give orders; the server-side controls limit what it can **do** | Reduced (M11.5: quoted as data); open for a model that obeys anyway |
| No output check, no confirmation before `create_lead`, no per-reply tool cap | See the known-gaps table | Open |
| JWT in `localStorage` | An XSS in the frontend could steal the token | Mitigated by `SafeMarkdown` and React escaping; HttpOnly cookie not implemented |
| CSP set on API responses only | The Next.js pages send no CSP | Open |
| No HTTPS or HSTS configuration | The project runs locally | Out of scope for a local demo; required before any deployment |
| LLM cost flooding, provider outage (risk register R-06, R-12) | Free-tier limits, unavailable answers | Partial: input limits, rate limits, round cap, fallback chain |
| SQLite (R-15) | No concurrent writes at scale | Accepted for a demo |

---

## Compliance

The mapping to Morocco's Law 09-08 and to ISO 27001 is in
[compliance.md](compliance.md), with article numbers checked against the text of the law. This report does
not repeat it.

---

## Conclusion

DarPilot shows layered controls that hold even when the model is fully
hijacked, and it has measured its own weak points honestly: indirect
injection through listings, no output check, no confirmation before
saving leads. It is a learning project, **not production-ready**. Before
any real deployment, it needs at least:
- an output check and a confirmation before saving leads;
- HttpOnly cookies and a frontend CSP;
- HTTPS;
- an external review.
