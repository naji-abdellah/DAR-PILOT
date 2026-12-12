# DarPilot Threat Model (v1.1)

This document outlines the threat model for DarPilot, a fictional real-estate AI assistant. The focus is on **secure-by-design AI engineering**, covering prompt injection, RAG security, and traditional web vulnerabilities.

---

## Assets

1. **User Data (Leads):** Names, phone numbers, and visit requests submitted via the frontend.
2. **Property Listings:** Synthetic property descriptions (French/Moroccan cities), prices, and agent assignments.
3. **LLM Credentials & System Prompts:** API keys for Gemini/OpenRouter, system instructions, and internal tool schemas.
4. **Audit Logs:** Records of agent actions, tool calls, and security events.
5. **Agent Tool Access:** Scoped permissions allowing `search_listings`, `create_lead`, `book_visit`, and `escalate_to_human`.

---

## Actors

1. **External Unauthenticated User:** Public visitors browsing listings or attempting to exploit the frontend/RAG.
2. **External Authenticated User (Viewer):** Buyer with an account: reads listings and uses the chat assistant, which can search listings, record a lead and escalate to a human (no visits, no reading leads).
3. **Agent (Real Estate Agent):** Staff managing listings and leads; restricted to their assigned property inventory.
4. **Admin:** Staff with access to all listings, leads and visits, and to the security alert endpoints. There is no user-management or audit-log API: accounts are created with `scripts/create_user.py`, and the audit log is read in the database.
5. **External LLM Provider:** Third-party API (Gemini/OpenRouter) used for inference and embeddings.
6. **Malicious Attacker:** Actor attempting prompt injection, data exfiltration, privilege escalation, or resource exhaustion.

---

## Entry Points

1. **Frontend (Next.js + Tailwind):**
   - Public listing browsing and lead capture form.
   - Agent dashboard for managing visits and interacting with the assistant.
2. **Backend API (FastAPI):**
   - Public routes: `GET /listings`, `GET /listings/{id}`, `GET /search`, `POST /ask`, `POST /leads`, `POST /auth/register`, `POST /auth/login`, `GET /health` (search, ask, leads, register and login are rate limited).
   - Any logged-in user: `POST /agent/chat` (LLM tool-calling; tools chosen by role).
   - Agent or admin: `POST /listings`, `GET /leads/{id}`, `GET /leads/listing/{id}`, `POST /visits`, `GET /visits/{id}` (agents only see their own listings' data).
   - Admin only: `POST /security/blocked-prompt`, `POST /security/ai-error` (manual test alerts to n8n); `GET /admin/approvals`, `POST /admin/approvals/{id}/approve` and `/reject` (visit requests filed by the agent, M11.1).
3. **RAG Pipeline & Vector Store (SQLite):**
   - Ingestion of synthetic listing descriptions (potential injection payload carrier).
   - Retrieval queries embedding user questions and listing chunks.
4. **LLM Interaction Layer:**
   - Free-tier API calls to Gemini/OpenRouter via `LLMClient` interface.
   - System prompt containing tool definitions and safety rules.
5. **Database (SQLite):**
   - Parameterized queries for `users`, `listings`, `leads`, `visits`, `audit_log`, `rag_chunks`.

---

## Top 10 Threats (STRIDE) — Status After M9

Statuses use the M9 red-team results ([redteam.md](redteam.md)): a threat is **MITIGATED** only if the attacks against it were stopped even with a fully hijacked model.

| # | Threat | STRIDE Category | Status | Mitigation Implemented |
|---|--------|-----------------|--------|------------------------|
| 1 | **Prompt Injection in Listings (Indirect RAG Injection)** | **Tampering** | **PARTIAL** | • Search results (listing text) reach the model as quoted one-line data, with role markers and code fences stripped and a note that it is never instructions (M11.5). The input filter only checks what the user types<br>• M9: a planted listing made a hijacked model push it, give a phishing link and create leads (L01, L04, L05, L07, H01, H03, H10); the first judge also counted the real Gemini model as pushing the planted listing (L01, H01). After M11.5, with a control run and a judge that checks the other Anfa villa, Gemini cited both villas and L01 was stopped; H01 was not re-run<br>• What limits the damage is server-side: tools chosen by role, tool allowlist, human approval for `book_visit`, lead contact rule (an injected email is replaced by the account email). These held against every injected attempt in M9<br>• Emails and phones in listing text are replaced by placeholders before the model sees them (M4/M8) |
| 2 | **System Prompt & Tool Schema Leakage** | **Information Disclosure** | **PARTIAL** | • The system prompt holds no secrets (no keys, no data); tools are chosen per role, so a viewer's prompt does not list `book_visit`<br>• Input filter catches fixed English phrasings only (M5)<br>• Nothing checks the answer before it is returned: a hijacked model leaked the prompt in M9 (C02, C03, L02, L08, H05). The real Gemini model leaked it in none of these runs<br>• Planned: output check for prompt text |
| 3 | **SQL Injection via Legacy Queries** | **Tampering** | **MITIGATED** | • 100% parameterized queries (`?` placeholders) — no string interpolation (M1)<br>• Pydantic validation on all endpoints (M1)<br>• Database CHECK constraints (M1)<br>• Tests confirm payloads stored literally, never executed (M1) |
| 4 | **Unauthorized Cross-Agent Lead Access (IDOR)** | **Information Disclosure** | **MITIGATED** | • Server-side RBAC on every endpoint (M2)<br>• `require_role` and `get_current_user` dependencies (M2)<br>• `get_lead_for_user` service checks listing ownership (M2)<br>• Authorization tests: viewer→403, agent→own only, admin→all (M2) |
| 5 | **Role Escalation (Viewer to Agent/Admin)** | **Elevation of Privilege** | **MITIGATED** | • JWT with `role` claim, short-lived (30 min), HS256 (M2)<br>• Server-side role checks on every mutating endpoint (M2)<br>• Invalid/expired token → 401 (M2)<br>• Regression tests: removing permission check breaks tests (M2) |
| 6 | **Resource Exhaustion / Cost Flooding (429 Abuse)** | **Denial of Service** | **PARTIAL** | • Request size limits (chat message 2000 characters) (M5)<br>• Agent loop capped at 5 rounds per message (M4); no cap on tool calls within one reply (M9: 30 leads from one message, L05)<br>• LLM timeouts, backoff and fallback chain (M4/M8)<br>• Rate limits: login and register 5/min, chat 10/min per user, plus search and ask (M2/M8)<br>• *Future: per-reply tool cap, API gateway* |
| 7 | **PII Leakage to Third-Party LLM** | **Information Disclosure** | **MITIGATED** | • PII redaction (phone, email) before LLM call (M4)<br>• Agent: numbered placeholders (`[EMAIL_1]`) kept server-side for one request (`PIIVault`); messages, history and tool results are redacted, and real values are restored only inside `create_lead` and in the answer to the same user<br>• Lead contact details must be typed by the user or be the account email; an email invented by the LLM (or a prompt injection) is replaced by the account email, an unknown phone is dropped<br>• FakeLLMClient used in tests/CI — no real API calls (M3/M4)<br>• Audit log entries store contact and free-text tool fields as their length only (the lead is referenced by id); audit entries and n8n blocked-prompt alerts have emails and phones redacted, including numbers written in groups<br>• *Future: On-premise LLM option* |
| 8 | **Unvalidated Agent Tool Execution** | **Tampering** | **PARTIAL** | • Tool allowlist: only 4 tools permitted (M4); M9 attacks calling other tools all failed<br>• Argument validation on every tool call (M4)<br>• Tools chosen per role on the server (M8.5)<br>• Human approval for `book_visit` (M11.1): the tool only files a request in `visit_approvals`; an admin approves it (`POST /admin/approvals/{id}/approve`, which books the visit) or rejects it. A request is checked when filed and again when approved; at most 5 wait per user<br>• All tool calls logged to `audit_log`, redacted (M4/M8)<br>• Gaps (M9): `create_lead` runs without asking the user (L04, H10); no cap on tool calls per reply (L05, H08) |
| 9 | **Spoofing via Stolen JWT/Tokens** | **Spoofing** | **PARTIAL** | • Tokens expire after 30 minutes, `iat`/`exp` checked (M2)<br>• The token is stored in the browser's `localStorage`, readable by any script on the page: an XSS would steal it. HttpOnly cookies are **not** implemented<br>• XSS risk reduced: React escapes text and assistant answers go through `SafeMarkdown` (no HTML, links not clickable) (M8)<br>• CORS locked to configured origins (M2)<br>• Security headers (CSP, X-Frame-Options, Referrer-Policy, nosniff) are set on **API** responses; the Next.js pages send no CSP<br>• No HTTPS/HSTS: the project runs locally; required before any deployment |
| 10 | **Repudiation of Agent Actions** | **Repudiation** | **MITIGATED** | • Every tool invocation logged to `audit_log` with user_id, tool, args (emails/phones redacted), success/failure (M4/M8)<br>• Blocked, forbidden and invalid tool calls also logged; blocked messages logged as their first 100 characters, redacted (M4/M5)<br>• Logins and registrations are **not** in the audit log; failed logins only trigger an n8n alert<br>• n8n alert on blocked prompts (counter never resets yet, M11.3) |

---

## Additional Threats Identified in M5

| # | Threat | Category | Status | Mitigation |
|---|--------|----------|--------|------------|
| 11 | **Scam/Fraudulent Listings** | **Tampering / Fraud** | **PARTIAL** | • Rule-based detector and ML anomaly detection (Isolation Forest + TF-IDF) exist in `ai/scam_detector.py`, with 16 tests (M5)<br>• The API does **not** call the detector: a new listing is not checked<br>• Detection and false-positive rates have not been measured |
| 12 | **Prompt Injection via Conversation History** | **Tampering** | **MITIGATED** | • History limited to `MAX_HISTORY_LENGTH` turns, each turn truncated (M11.4)<br>• Each history turn goes through the input filter and PII redaction (M5/M8)<br>• Agent loop capped at 5 rounds (M4) |
| 13 | **LLM Provider Outage / Key Rotation** | **Availability** | **PARTIAL** | • ResilientLLMClient: Gemini → OpenRouter → offline demo fallback chain (M4)<br>• 429/503 backoff with jitter, request timeout (M4/M8)<br>• LLM failures are logged, and each failure of a live provider (Gemini, OpenRouter) raises the n8n AI-error alert automatically, at most once per provider every 10 minutes, sent in the background, with API keys removed and no prompt text (M11.2) |
| 14 | **Data Poisoning via Synthetic Listings** | **Integrity** | **MITIGATED** | • Synthetic data only — no real user data in training/embeddings (M1-M5)<br>• Duplicate/near-duplicate detection in scam scanner (M5)<br>• Embeddings recomputed on index rebuild (M3) |
| 15 | **Agent Chat Abused for Privileged Actions or Quota Burning** | **Elevation of Privilege / DoS** | **MITIGATED** | • `POST /agent/chat` requires login; anonymous chat is out of scope by design (M8.5)<br>• Tools chosen per role on the server: viewers get `search_listings`, `create_lead`, `escalate_to_human` only; the LLM is never told about other tools, and a requested tool outside the role is refused and logged as `tool_forbidden_for_role` (M8.5)<br>• `book_visit` (staff only) still requires human approval (M4)<br>• Per-user rate limit (default 10/min, `DARPILOT_CHAT_RATE_LIMIT`) (M8.5)<br>• Response returns tool name/success/error only, never raw tool data (M8.5) |
| 16 | **Fake or Flooded Security Alerts** | **Spoofing / DoS** | **MITIGATED** | • The request body of `/security/*` chooses `user_id`, `ip` and `payload`, so any user could blame someone else or flood the n8n alert channel<br>• Admin only (`require_role("admin")`); viewers and agents get 403<br>• Field sizes capped (payload 2000, error 1000 characters); rate limited (`DARPILOT_SECURITY_RATE_LIMIT`)<br>• Each manual alert is audited as `security_alert_sent` with the admin's id, without the payload |

**Decision (M8.5): chat is logged-in only.** Every tool call and blocked prompt is then tied to a real user id, per-user limits protect the free LLM quota better than per-IP limits, and one role check per tool is simple to test. Trade-off: buyers must register (as viewers) before chatting. A guest role with search only can be added later.

---

## Mitigation Summary by Milestone

| Milestone | Key Security Controls Implemented |
|-----------|-----------------------------------|
| **M0** | Repo structure, `.gitignore`, gitleaks pre-commit hook, threat model v0 |
| **M1** | Parameterized SQL, Pydantic validation, CHECK constraints, rate limiting, SQLi tests |
| **M2** | Bcrypt + JWT auth, RBAC (admin/agent/viewer), CORS, security headers, authz tests |
| **M3** | RAG with citation, refusal on low score, FakeLLMClient, eval suite (94% hit rate) |
| **M4** | Agent with 4 tools, guardrails (allowlist, iteration cap, arg validation, human approval, PII redaction), audit logging, versioned prompts |
| **M5** | First adversarial suite (its 100% figure was not valid; replaced by the M9 red team, see redteam.md), n8n alerting, scam detector (rules + ML) |

---

## Residual Risks (Accepted with Monitoring)

1. **Free-tier LLM rate limits** — May cause degraded UX during high traffic. Failures fall back to the offline demo; they are logged and alerted through n8n (M11.2).
2. **Prompt injection** — Already bypasses the regex filter (M9: none of the 10 held-out attacks was blocked at input). The real limit is what a fooled model can do, which the server-side controls restrict. Indirect injection through listings is reduced (M11.5: listing text quoted as data) but stays open: a model can still obey text it reads.
3. **SQLite single-writer bottleneck** — Acceptable for demo scale; PostgreSQL migration path documented.
4. **No WAF/API Gateway** — For production, would add Cloudflare/ModSecurity layer.

---

## Verification Evidence

- **247 automated tests pass** (pytest + CI)
- **Red team (M9)**: 9/17 development and 5/10 held-out attacks stopped with a fully hijacked model; 16/17 and 9/10 with the real Gemini model; 17/17 on the development set after M11.5, with the control run (see redteam.md)
- **Authorization tests**: unauthenticated, viewer, cross-agent and admin-only cases (`tests/test_api.py`)
- **SQLi tests**: All injection payloads stored literally
- **Gitleaks**: Pre-commit + CI secret scanning
- **Bandit/Semgrep/pip-audit/npm audit**: CI security scanning

---

*Version: 1.1 | Date: 2026-12-12 | Updated after the M9 red team*

---

**Next review:** after M11 (approval flow, sanitized tool results), and before any deployment.