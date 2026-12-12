# DarPilot Compliance Note

**Version:** 2.0 (replaces version 1.0 of 2026-11-22)
**Date:** 2026-12-12
**Scope:** Moroccan Law 09-08 (personal data protection) and ISO/IEC 27001:2022 Annex A

---

## Disclaimer

> **This document is for learning purposes only.**
> - DarPilot uses **synthetic data only**: it processes no real personal
>   data.
> - This mapping is a student's interpretation. It **is not legal advice**.
> - Before handling real data, have a qualified Moroccan lawyer review it,
>   and follow the CNDP's own guidance.

**Sources.**
- **Law 09-08:** the French text of the law, promulgated by dahir
  n° 1-09-15 of 22 safar 1430 (18 February 2009).
  - It was read from a copy published by a law firm, which adds titles in
    square brackets.
  - The article numbers and wording below come from the law itself, not
    from those added titles.
  - The CNDP site has its own page on the law: https://www.cndp.ma/loi-09-08/.
- **ISO/IEC 27001:2022:** the Annex A control numbers and titles.
  - Annex A has 93 controls in four themes: 5 organisational, 6 people,
    7 physical, 8 technological.

**What changed from version 1.0:**
- **Law 09-08.** The article numbers followed a GDPR-style numbering that
  does not match the law. For example, version 1.0 cited:
  - "Art. 8 Security", but security is Art. 23 and Art. 8 is the right of
    rectification;
  - "Art. 12 Transfer", but transfers are Art. 43-44 and Art. 12 is prior
    formalities;
  - "Art. 25 DPO", but the law requires no data protection officer, and
    Art. 25 is about people acting under the controller's authority.
- **ISO 27001.** The table mixed 2013 and 2022 numbering, for example:
  - "A.6.2 Mobile devices";
  - "A.7.x" used for people controls, although theme 7 is physical in 2022;
  - "A.8.32 Incident management", although A.8.32 is change management.
- **Implementation claims.** Several claims were not true of the code: HTTPS
  enforced, HSTS, secure cookies, and leads editable from the dashboard.

---

## 1. Law 09-08

**Full title.** *Loi n° 09-08 relative à la protection des personnes
physiques à l'égard du traitement des données à caractère personnel.*

**Supervisory authority.** The *Commission nationale de contrôle de la
protection des données à caractère personnel* (CNDP), established by
Chapter IV, Art. 27-42.

**How the law is organised:**

| Part | Articles | Subject |
|---|---|---|
| Chapter I | 1-4 | Definitions and scope (1-2); data quality (3); consent (4) |
| Chapter II | 5-11 | Rights of the data subject |
| Chapter III | 12-26 | Controller obligations: prior formalities (12), declaration (13-20), authorization (21-22), security, confidentiality and professional secrecy (23-26) |
| Chapter IV | 27-42 | The CNDP |
| Chapter V | 43-44 | Transfers to a foreign State |
| Chapter VI | 45-50 | National register |
| Chapter VII | 51-66 | Sanctions (e.g. Art. 58: breach of the security obligation) |

### Requirements and where DarPilot stands

DarPilot only processes synthetic data, so none of this applies today. The
table describes what the code would do **if** it handled real customers.

| Article | What it requires | DarPilot today | Gap before real data |
|---|---|---|---|
| **Art. 3.1 a** | Fair and lawful processing | A lead is saved when the user submits the form or asks the assistant | A prompt injection can make the assistant save a lead the user did not ask for (red team L04, H10) |
| **Art. 3.1 b** | Specified, explicit, legitimate purposes; no incompatible further use | Leads are used only so an agent can follow up on a listing | The purpose is not shown to the user (see Art. 5) |
| **Art. 3.1 c** | Adequate, relevant, not excessive | A lead holds a name, an email, an optional phone, a message and a listing. No ID numbers, no sensitive data. Emails and phones are replaced by placeholders before any LLM call | — |
| **Art. 3.1 d** | Accurate and kept up to date; wrong data erased or corrected | No way to correct or delete a lead (the API has no update or delete route) | Add correction and deletion |
| **Art. 3.1 e** | Kept no longer than the purpose needs | No retention period; leads, visits and the audit log are kept forever | Set a retention period and purge |
| **Art. 4** | Unambiguous consent, unless an exception applies (e.g. 4 b: steps taken at the person's request before a contract) | The user asks to be contacted, so 4 b may apply | Record the consent or the legal basis with each lead |
| **Art. 5** | Inform the person at collection: controller, purposes, recipients, whether answers are mandatory, their rights | No notice on the lead form or in the chat | Add a notice |
| **Art. 7, 8, 9** | Right of access (7), of rectification and erasure (8, within ten days), of opposition (9) | Not implemented | Add a way to exercise these rights |
| **Art. 10** | No direct marketing by email or automated calls without prior consent | DarPilot sends no messages; the assistant may not promise contact (prompt v3, rule 9) | — |
| **Art. 11** | No decision with legal effects based solely on automated profiling | No such decision. Booking a visit needs human approval | — |
| **Art. 12** | Prior **authorization** for some processing (12.1: sensitive data, use for another purpose, national ID numbers, file interconnection); prior **declaration** to the CNDP otherwise (12.2; Art. 13-20) | No such processing, so a declaration would be needed | Declare to the CNDP before processing real data |
| **Art. 23.1** | Appropriate technical and organisational measures against loss, alteration, disclosure or unauthorised access, "taking into account the state of the art and the cost" | Roles checked on the server, parameterized SQL, bcrypt, rate limits, PII placeholders, audit log without personal data ([security report](security-report.md)) | No HTTPS; JWT readable by scripts (`localStorage`); no backups |
| **Art. 23.2-23.4** | A processor acting for the controller must give sufficient guarantees, under a written contract | The LLM providers (Gemini, OpenRouter) process prompts for DarPilot | Review their terms and the processor contract |
| **Art. 24** | Extra measures for sensitive or health data | No such data | — |
| **Art. 26** | Professional secrecy for everyone who handles the data | — | Staff confidentiality commitments |
| **Art. 43-44** | Transfer abroad only to a State with an adequate level of protection, on the CNDP's list (43), or under an exception such as the person's express consent (44) | Prompts go to LLM providers outside Morocco. Emails and phones are replaced first, but **names and free text in the chat are sent** | Check the CNDP list or obtain express consent; or keep personal data out of prompts |

---

## 2. ISO/IEC 27001:2022, Annex A (selected controls)

ISO 27001 certifies a management system: clauses 4-10 plus a Statement of
Applicability. DarPilot has neither. The table below only says which
Annex A controls the project addresses, and how far.

Status key:
- ✅ in place;
- **Partial**: some of it;
- ❌ not in place;
- N/A: does not apply to a local demo.

### Organisational controls (5)

| Control | Title | Status | Evidence / note |
|---|---|---|---|
| 5.1 | Policies for information security | Partial | Development rules in `CONTEXT.md`; no written policy |
| 5.7 | Threat intelligence | Partial | Red-team categories from the OWASP Top 10 for LLM Applications 2025; no external feed |
| 5.8 | Information security in project management | ✅ | Every milestone has security tasks; threat model written first (M0) |
| 5.9 | Inventory of information and other associated assets | Partial | Assets listed in `threat-model.md` |
| 5.12 | Classification of information | Partial | Personal vs non-personal data is handled differently in the code; no formal scheme |
| 5.14 | Information transfer | Partial | Emails and phones replaced before LLM calls; names and free text sent; no TLS locally |
| 5.15 | Access control | ✅ | Roles enforced on the server (`require_role`) |
| 5.16 | Identity management | ✅ | Unique accounts; self-registration only creates viewers; admins and agents via `scripts/create_user.py` |
| 5.17 | Authentication information | Partial | bcrypt; password never passed on the command line; JWT stored in `localStorage` |
| 5.18 | Access rights | Partial | Rights by role and ownership; no periodic review or revocation process |
| 5.19 | Information security in supplier relationships | ❌ | LLM providers used under their free-tier terms; not assessed |
| 5.23 | Information security for use of cloud services | ❌ | Same as 5.19 |
| 5.24 | Information security incident management planning and preparation | ❌ | n8n alerts detect some events; no response plan |
| 5.28 | Collection of evidence | Partial | `audit_log` of agent actions |
| 5.31 | Legal, statutory, regulatory and contractual requirements | Partial | This note |
| 5.34 | Privacy and protection of PII | Partial | See section 1: placeholders and an audit log without personal data, but no notice, no rights handling, no retention |
| 5.35 | Independent review of information security | ❌ | Self-assessed only |

### People controls (6)

| Control | Title | Status | Evidence / note |
|---|---|---|---|
| 6.3 | Information security awareness, education and training | Partial | Learning journal (`docs/journal.md`) |
| 6.8 | Information security event reporting | Partial | n8n alerts to the admin for blocked prompts and failed logins |

### Physical controls (7)

N/A: the project runs on a developer's computer.

### Technological controls (8)

| Control | Title | Status | Evidence / note |
|---|---|---|---|
| 8.2 | Privileged access rights | ✅ | Admin role separate; created only by script |
| 8.3 | Information access restriction | ✅ | Agents see only their own listings' leads and visits (tests in `tests/test_api.py`) |
| 8.4 | Access to source code | Partial | GitHub; gitleaks before each commit and in CI |
| 8.5 | Secure authentication | Partial | bcrypt, JWT valid for 30 minutes, login rate limit; no MFA |
| 8.7 | Protection against malware | ❌ | Not addressed |
| 8.8 | Management of technical vulnerabilities | ✅ | pip-audit, npm audit, Bandit and Semgrep fail the CI build |
| 8.9 | Configuration management | Partial | `.env.example`; secrets only in the git-ignored `.env` |
| 8.10 | Information deletion | ❌ | No deletion or retention |
| 8.11 | Data masking | ✅ | Placeholders for emails and phones before LLM calls; personal fields stored as their length in the audit log |
| 8.12 | Data leakage prevention | Partial | Masking as above; no check of the model's answer (system prompt can leak) |
| 8.13 | Information backup | ❌ | No backups |
| 8.15 | Logging | Partial | Agent tool calls and blocked messages; logins not logged |
| 8.16 | Monitoring activities | Partial | n8n alerts: blocked prompts and failed logins counted over 10 minutes (M11.3), LLM provider failures alerted automatically (M11.2); local demo, no on-call process |
| 8.24 | Use of cryptography | Partial | bcrypt, HS256 JWT; no TLS |
| 8.25 | Secure development life cycle | ✅ | Milestones, pull requests, CI gates |
| 8.26 | Application security requirements | Partial | Size limits, validation, threat model; requirements not written as such |
| 8.27 | Secure system architecture and engineering principles | ✅ | Routes → services → repositories; tools limited by role |
| 8.28 | Secure coding | ✅ | Parameterized SQL, input validation, static analysis |
| 8.29 | Security testing in development and acceptance | ✅ | Test suite and red team in CI; held-out set run once ([redteam.md](redteam.md)) |
| 8.31 | Separation of development, test and production environments | Partial | Tests and red team use throwaway databases; there is no production |
| 8.32 | Change management | ✅ | Every change goes through a pull request and CI; the owner merges |
| 8.33 | Test information | ✅ | Synthetic data only |

---

## 3. Gaps before handling real personal data

| Gap | Law 09-08 / ISO 27001 | Remediation |
|---|---|---|
| No declaration to the CNDP | Art. 12.2, 13-20 | Declare before processing real data |
| No information notice | Art. 5 | Notice on the lead form and in the chat |
| No access, rectification, erasure or opposition | Art. 7-9 | Request process, plus update and delete routes |
| No retention period | Art. 3.1 e; ISO 8.10 | Define periods (leads, visits, audit log) and purge |
| Names and free text sent to LLM providers abroad | Art. 43-44; ISO 5.14 | Check the CNDP adequacy list or get express consent; or mask names too |
| No processor contract or terms review for the LLM providers | Art. 23.2-23.4; ISO 5.19, 5.23 | Review terms; choose providers accordingly |
| No HTTPS, JWT in `localStorage` | Art. 23.1; ISO 8.5, 8.24 | TLS, HttpOnly cookies |
| No backups | ISO 8.13 | Automated SQLite backups and a restore test |
| No incident response plan | ISO 5.24 | Write who does what when an alert fires |
| No independent review | ISO 5.35 | External review before deployment |

---

## 4. Evidence

| Artifact | Location | Relates to |
|---|---|---|
| Threat model (STRIDE) | `docs/threat-model.md` | ISO 5.8, 5.9 |
| Risk register | `docs/risk-register.md` | ISO 5.8 |
| Security report | `docs/security-report.md` | Law 09-08 Art. 23; ISO 8.29 |
| Red-team suite and results | `tests/test_redteam.py`, `docs/redteam.md` | ISO 8.29 |
| CI security pipeline | `.github/workflows/ci.yml` | ISO 8.8, 8.25, 8.32 |
| Gitleaks pre-commit | `.git/hooks/pre-commit` | ISO 8.4 |
| Audit log | `ai/agent.py` (`log_agent_action`), `backend/schema.sql` | ISO 8.15; Law 09-08 Art. 23 |
| PII placeholders | `ai/agent.py` (`PIIVault`, `redact_pii`) | Law 09-08 Art. 3.1 c, 43; ISO 8.11 |
| Roles and ownership checks | `backend/auth.py`, `backend/routes.py`, `backend/services.py` | ISO 5.15, 8.2, 8.3 |

---

## 5. Status

This is a student's self-assessment, made to learn how controls map to
Law 09-08 and ISO 27001:2022. Nobody outside the project has reviewed it.

**Next review:** before any use with real personal data.
