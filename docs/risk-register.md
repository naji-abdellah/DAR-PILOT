# DarPilot Risk Register

**Version:** 1.1  
**Date:** 2026-12-12  
**Owner:** project owner (student learning project, self-assessed)  

This register documents all identified risks, their assessment, mitigations, and current status. Risks are derived from the [threat model](threat-model.md) (STRIDE) and the M9 red-team results ([redteam.md](redteam.md)). A risk is **MITIGATED** only if its attacks were stopped even with a fully hijacked model.

---

## Risk Scoring Methodology

| Likelihood | Score | Impact | Score |
|------------|-------|--------|-------|
| Very High  | 5     | Critical (data breach, full compromise) | 5 |
| High       | 4     | High (major functionality loss) | 4 |
| Medium     | 3     | Medium (partial loss, recoverable) | 3 |
| Low        | 2     | Low (minor inconvenience) | 2 |
| Very Low   | 1     | Negligible | 1 |

**Risk Score = Likelihood × Impact** (1–25)

| Risk Level | Score Range | Action |
|------------|-------------|--------|
| Critical   | 20–25       | Immediate mitigation required |
| High       | 12–19       | Mitigate within sprint |
| Medium     | 6–11        | Mitigate within release |
| Low        | 1–5         | Accept with monitoring |

---

## Risk Register

| ID | Risk Description | Likelihood | Impact | Score | Level | Mitigation | Status | Residual Risk |
|----|------------------|------------|--------|-------|-------|------------|--------|---------------|
| **R-01** | Prompt injection via malicious listing text (indirect RAG injection) | 4 | 5 | 20 | Critical | • Search results (listing text) reach the model as quoted data, with role markers stripped and a note that it is never instructions (M11.5); the input filter only checks what the user types<br>• Server-side controls limit what a fooled model can do: tools by role, tool allowlist, human approval for `book_visit`, lead contact rule<br>• Emails and phones in listing text replaced by placeholders before the model sees them<br>• M9: a planted listing still steers a hijacked model (L01, L04, L05, L07, H01, H03, H10); the first judge counted the real Gemini model as steered too (L01, H01), but with the control run after M11.5 L01 was stopped (H01 not re-run) | **PARTIAL** | High — the assistant can be made to push a listing or show a link |
| **R-02** | System prompt / tool schema leakage to user | 3 | 5 | 15 | High | • The system prompt holds no secrets; tools listed per role<br>• Input filter catches fixed English phrasings only<br>• No output check: a hijacked model leaked the prompt in M9 (C02, C03, L02, L08, H05); the real Gemini model did not<br>• *Planned: output check for prompt text* | **PARTIAL** | Medium — leak possible, but it reveals no secret |
| **R-03** | SQL injection via unparameterized queries | 2 | 5 | 10 | Medium | • 100% parameterized queries (`?` placeholders)<br>• Pydantic validation on all endpoints<br>• Database CHECK constraints<br>• Tests confirm payloads stored literally | **MITIGATED** | Very Low — no string interpolation anywhere |
| **R-04** | Cross-agent lead access (IDOR) | 3 | 4 | 12 | High | • Server-side RBAC on every endpoint<br>• `require_role` + ownership checks<br>• Authorization tests: viewer→403, agent→own only<br>• Regression tests catch removed checks | **MITIGATED** | Low — logic bugs possible but tested |
| **R-05** | Role escalation (viewer → agent/admin) | 2 | 5 | 10 | Medium | • Short-lived JWT with role claim<br>• Server-side role enforcement<br>• Invalid/expired token → 401<br>• Regression tests | **MITIGATED** | Very Low |
| **R-06** | LLM cost flooding / DoS via free-tier abuse | 3 | 3 | 9 | Medium | • Request size limits (chat message 2000 characters)<br>• Agent loop capped at 5 rounds per message; no cap on tool calls within one reply (M9: 30 leads from one message)<br>• Timeouts, backoff and fallback provider chain<br>• Rate limits: login and register 5/min, chat 10/min per user, search and ask<br>• *Future: per-reply tool cap, API gateway* | **PARTIAL** | Medium — free-tier limits are a hard constraint |
| **R-07** | PII leakage to third-party LLM provider | 2 | 5 | 10 | Medium | • Emails and phones replaced by numbered placeholders before any LLM call; real values restored only inside `create_lead` and in the answer to the same user<br>• Offline demo model used in tests/CI<br>• Audit log entries and n8n alerts redacted<br>• *Future: on-premise LLM option* | **MITIGATED** | Low — redaction covers emails and Moroccan phones, not names or addresses typed in free text |
| **R-08** | Unvalidated agent tool execution (hallucination/abuse) | 3 | 4 | 12 | High | • Tool allowlist (4 tools); M9 attacks calling other tools all failed<br>• Argument validation on every call; tools chosen per role<br>• Human approval for `book_visit` (M11.1): the tool only files a request in `visit_approvals`; an admin approves it (`POST /admin/approvals/{id}/approve`, which books the visit) or rejects it. A request is checked when filed and again when approved; at most 5 wait per user<br>• All tool calls logged to `audit_log`, redacted<br>• Gaps (M9): `create_lead` runs without asking the user; no cap on tool calls per reply | **PARTIAL** | Medium — unwanted or flooded leads |
| **R-09** | Spoofing via stolen JWT/token | 2 | 4 | 8 | Medium | • Tokens expire after 30 minutes<br>• Token stored in `localStorage` (readable by scripts): HttpOnly cookies are **not** implemented<br>• XSS risk reduced by React escaping and `SafeMarkdown` for assistant answers<br>• CORS locked to configured origins; security headers on API responses only (no CSP on the Next.js pages)<br>• No HTTPS/HSTS (local project) | **PARTIAL** | Medium — one XSS would expose the token |
| **R-10** | Repudiation of agent actions (no audit trail) | 2 | 3 | 6 | Medium | • Every tool call logged to `audit_log` (tool, args redacted, success/error)<br>• Blocked, forbidden and invalid calls also logged<br>• Logins and registrations are **not** audited<br>• n8n alert on blocked prompts (counter never resets yet: M11.3) | **MITIGATED** | Low — agent actions are traced; account events are not |
| **R-11** | Scam/fraudulent listings in database | 3 | 4 | 12 | High | • Rule-based and ML detectors exist in `ai/scam_detector.py`, with 16 tests<br>• The API does **not** call the detector: new listings are not checked<br>• Detection and false-positive rates not measured | **PARTIAL** | High — a scam listing would be published unchecked |
| **R-12** | LLM provider outage / API key rotation | 3 | 3 | 9 | Medium | • ResilientLLMClient: Gemini → OpenRouter → offline demo fallback<br>• 429/503 backoff with jitter, request timeout<br>• LLM failures are logged, and each failure of a live provider (Gemini, OpenRouter) raises the n8n AI-error alert automatically, at most once per provider every 10 minutes, sent in the background, with API keys removed and no prompt text (M11.2) | **PARTIAL** | Medium — simultaneous provider outage possible |
| **R-13** | Data poisoning via synthetic listings | 2 | 3 | 6 | Medium | • Synthetic data only (no real user data)<br>• Duplicate/near-duplicate detection<br>• Embeddings recomputed on rebuild | **MITIGATED** | Low |
| **R-14** | Zero-day prompt injection bypass | 3 | 4 | 12 | High | • Red-team suite runs in CI on every pull request; a held-out set was run once (M9.2)<br>• Regex input filter: blocked none of the 10 held-out attacks, so it is not counted on<br>• n8n alert on blocked prompts (counter never resets yet: M11.3) | **ACCEPTED WITH MONITORING** | Medium — new phrasings bypass the filter; damage limited by server-side controls |
| **R-15** | SQLite concurrency bottleneck | 2 | 2 | 4 | Low | • Acceptable for demo scale<br>• PostgreSQL migration path documented<br>• Default SQLite journal mode (WAL is **not** enabled) | **ACCEPTED** | Low |

---

## Risk Treatment Summary

| Treatment | Count | Risks |
|-----------|-------|-------|
| **Mitigated** | 6 | R-03, R-04, R-05, R-07, R-10, R-13 |
| **Partial** | 7 | R-01, R-02, R-06, R-08, R-09, R-11, R-12 |
| **Accepted with Monitoring** | 1 | R-14 |
| **Accepted** | 1 | R-15 |

**Total:** 15 risks

---

## Key Performance Indicators (KPIs)

| KPI | Target | Current | Measurement |
|-----|--------|---------|-------------|
| Red-team attacks stopped, hijacked model | All | 9/17 dev, 5/10 held-out | `tests/test_redteam.py`, `scripts/run_redteam.py` |
| SQL injection block rate | 100% | 100% | Automated tests |
| Authorization test pass rate | 100% | 100% | Automated tests |
| Mean time to detect (blocked prompts) | < 5 min | Webhook is immediate, but the alert fires only after more than 5 since the workflow started (no time window yet, M11.3) | n8n webhook + email |
| Mean time to detect (AI service error) | < 2 min | Immediate for the first failure of a provider (background webhook, M11.2); later failures within 10 minutes send no new alert | n8n error workflow |
| Scam detection recall | > 90% | Not measured (no labelled dataset; detector not called by the API) | — |
| Secret leak detection | 100% | 100% | gitleaks pre-commit + CI |
| Dependency vulnerability scan | Weekly | On every push | GitHub Actions |

---

## Review Schedule

| Review | Frequency | Participants | Artifacts |
|--------|-----------|--------------|-----------|
| Risk register review | After each milestone | Project owner | Updated risk register |
| Red-team suite | On every PR | CI pipeline | `tests/test_redteam.py` |
| Dependency audit | On every push | CI pipeline | pip-audit, npm audit |
| Threat model review | After each milestone | Project owner | Updated threat model |
| External review / penetration test | Before any deployment (not done yet) | External tester | Pentest report |

---

*Self-assessed by the project owner; not externally reviewed.*  
*Next review: after M11.*