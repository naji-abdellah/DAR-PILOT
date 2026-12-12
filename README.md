# DarPilot 🇲🇦

DarPilot is a **secure-by-design AI assistant** for a fictional Moroccan real-estate agency. It answers questions about property listings using RAG, captures leads, and books visits through a tool-using AI agent.

## Core Focus: Secure-by-Design AI Engineering

- **Threat Modeling**: Systematic STRIDE evaluation of LLM & web application risks.
- **Authorization & Access Control**: Server-enforced role-based access control (RBAC).
- **Adversarial Robustness**: Red-teaming through the real API, judged by effects, with a worst-case hijacked model, a no-guardrails baseline and a held-out set ([results](docs/redteam.md)).
- **Guardrails & Auditing**: Strict tool argument validation, iteration caps, and detailed action audit logging.
- **Automated CI Security**: Automated secret scanning (Gitleaks), static analysis (Semgrep/Bandit), and dependency auditing.

---

## Architecture

```mermaid
graph TB
    subgraph "Frontend (Next.js + Tailwind + shadcn/ui)"
        UI[User Interface]
        Dashboard[Agent Dashboard]
        Listings[Listings Page]
        LeadForm[Lead Capture Form]
    end

    subgraph "Backend API (FastAPI)"
        Auth[Auth: JWT + bcrypt]
        ListingsAPI[Listings CRUD]
        LeadsAPI[Leads CRUD]
        VisitsAPI[Visits CRUD]
        SearchAPI[/search + /ask]
        SecurityAPI[/security/*]
    end

    subgraph "AI Layer"
        Agent[Tool-Using Agent]
        Guardrails[Guardrails: allowlist, validation, PII redaction]
        Tools[Tools: search, create_lead, book_visit, escalate]
        LLMClient[ResilientLLMClient: Gemini → OpenRouter → Fake]
    end

    subgraph "RAG Pipeline"
        Embedder[fastembed bge-small-en-v1.5]
        VectorStore[(SQLite: rag_chunks)]
        Retriever[Cosine Similarity Search]
    end

    subgraph "Data Layer"
        DB[(SQLite: users, listings, leads, visits, audit_log)]
    end

    subgraph "Monitoring (n8n)"
        Alerting[Security Alerting Workflow]
        ErrorWF[AI Error Workflow]
    end

    UI --> Auth
    UI --> ListingsAPI
    UI --> LeadsAPI
    UI --> VisitsAPI
    Dashboard --> Agent
    Listings --> ListingsAPI
    LeadForm --> LeadsAPI
    SearchAPI --> Retriever
    Agent --> Guardrails
    Guardrails --> Tools
    Tools --> SearchAPI
    Tools --> LeadsAPI
    Tools --> VisitsAPI
    SearchAPI --> Retriever
    Retriever --> VectorStore
    Embedder --> VectorStore
    ListingsAPI --> DB
    LeadsAPI --> DB
    VisitsAPI --> DB
    SecurityAPI --> Alerting
    SecurityAPI --> ErrorWF
    Agent --> LLMClient
    LLMClient -->|Fallback Chain| Agent
```

---

## Quick Start

### Prerequisites

- **Python 3.11+** (tested on 3.11/3.12)
- **Node.js 20+** (for frontend)
- **Git**
- **No Docker required** — runs directly on host

Run every command below **from the repo root** (the code imports `backend.*` and `ai.*`).

### 1. Install the backend

```bash
git clone https://github.com/naji-abdellah/DAR-PILOT.git
cd DAR-PILOT

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
```

### 2. Configure the environment

```bash
cp .env.example .env             # Windows: copy .env.example .env
```

Edit `.env` and set at least `DARPILOT_SECRET_KEY` (the app refuses to start without it):

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

LLM keys (`GEMINI_API_KEY`, `OPENROUTER_API_KEY`) are optional; without a working one the app runs in **offline demo mode** (template answers, no search or tools), and the chat shows a banner saying so. A free Gemini key comes from https://aistudio.google.com/apikey. Check which providers work with:

```bash
python scripts/check_llm.py
```

Model IDs change often, so they are configurable (`GEMINI_MODEL`, `OPENROUTER_MODEL`); the defaults are aliases that follow the current model. `.env` is never committed.

### 3. Create accounts, then generate data

Self-registration through the API always creates a **viewer**. Admin and agent accounts are created with a script (you are prompted for the password; it is never passed on the command line):

```bash
python scripts/create_user.py --role admin --username admin --email admin@example.com
python scripts/create_user.py --role agent --username agent1 --email agent1@example.com

python data/generate_listings.py # 100 listings, shared among the agents
```

Create the agents **before** generating listings, so each agent owns some listings. The scripts read `.env` themselves and create the database tables if needed.

### 4. Start the backend

```bash
uvicorn backend.app:app --reload --port 8000 --env-file .env
```

API docs: http://localhost:8000/docs

### 5. Start the frontend

```bash
# In a new terminal
cd frontend
npm install
npm run dev                      # http://localhost:3000
```

Then open http://localhost:3000/login: log in with an account from step 3, or create a viewer account, and chat with the assistant at `/chat`. Without an LLM key the assistant uses the offline fake client, which cannot call tools, so it can only answer that nothing matched.

### 6. (Optional) Start n8n for monitoring

```bash
# In a new terminal
npx n8n start                    # http://localhost:5678
# Import workflows from n8n/workflows/, then activate them:
# n8n keeps the 10-minute alert counts only for active workflows.
```

---

## Accounts and Roles

| Role | How it is created | Capabilities |
|------|-------------------|--------------|
| **Admin** | `scripts/create_user.py --role admin` | All listings, all leads; approves or rejects the visits the assistant requests (screen: `/dashboard/approvals`; API: `/admin/approvals`) |
| **Agent** | `scripts/create_user.py --role agent` | Own listings, leads for own listings, visits; through the assistant, visit requests that an admin must approve |
| **Viewer** | `POST /auth/register` | Read listings; chat with the assistant, which can search listings, record a lead and escalate (no visits, cannot read leads) |

---

## Running Tests

```bash
# From the repo root, with the venv active.
# Tests use their own throwaway databases and secret key; they do not read .env.
pytest

# Or one suite at a time
pytest tests/test_api.py -v
pytest tests/test_redteam.py -v

# Red-team report (see docs/redteam.md); add --llm real to test your Gemini key,
# --cases FILE to run a held-out attack set instead of the development set
python scripts/run_redteam.py

# Frontend checks
cd frontend
npm run lint
npm run build
```

---

## Security Features Summary

| Feature | Implementation |
|---------|----------------|
| **Prompt Injection Defense** | Server-side controls (roles, tool allowlist, human approval, lead contact rule) plus a regex input filter; red team: 9/17 development and 5/10 held-out attacks stopped with a fully hijacked model; 16/17 and 9/10 with the real Gemini model in M9 (17/17 on the development set after M11.5, with the control run) |
| **SQL Injection Prevention** | 100% parameterized queries, Pydantic validation |
| **RBAC** | Admin/Agent/Viewer enforced server-side |
| **PII Protection** | Emails and phones replaced by placeholders before LLM calls; restored only to save a lead the user asked for |
| **Audit Logging** | Every agent tool call and blocked message, without names, contact details or free text ([details](docs/security-report.md#audit-and-monitoring)) |
| **LLM Resilience** | Exponential backoff + Gemini→OpenRouter→Fake fallback |
| **Secret Scanning** | Gitleaks pre-commit + CI |
| **SAST** | Bandit, Semgrep, pip-audit, npm audit in CI |
| **Monitoring** | n8n alerts for blocked prompts (more than 5 in 10 minutes), failed logins (more than 10 in 10 minutes) and LLM provider failures (at most one per provider every 10 minutes) |

---

## Project Structure

```
darpilot/
├── backend/           # FastAPI application
│   ├── app.py         # Main app, CORS, security headers
│   ├── routes.py      # API endpoints
│   ├── services.py    # Business logic, validation, n8n alerts
│   ├── repositories.py# Parameterized SQL queries
│   ├── auth.py        # JWT, bcrypt, RBAC
│   ├── database.py    # SQLite connection management
│   ├── schema.sql     # Database schema
│   └── requirements.txt
├── frontend/          # Next.js + Tailwind + shadcn/ui (components in frontend/components/ui)
│   ├── app/           # App Router pages
│   ├── components/    # React components
│   └── lib/api.ts     # Typed API client
├── ai/                # AI Layer
│   ├── agent.py       # Tool-using agent + guardrails
│   ├── llm.py         # LLMClient implementations
│   ├── rag.py         # RAG pipeline (chunk, embed, search)
│   ├── ask_prompt.py  # /ask prompt: untrusted values redacted and quoted
│   ├── untrusted.py   # quoting of untrusted text for /ask and the agent
│   └── scam_detector.py # Rule-based + ML scam detection
├── prompts/           # Versioned prompt files
│   ├── agent_system_v1.txt
│   ├── agent_system_v2.txt  # neutral tool-call marker
│   └── agent_system_v3.txt  # in use: no promises of contact
├── data/              # Synthetic data generator
│   └── generate_listings.py
├── tests/             # Pytest test suites
│   ├── test_api.py           # API, authorization, SQL injection
│   ├── test_agent.py         # agent tools, guardrails, PII redaction, audit log
│   ├── test_agent_chat.py    # POST /agent/chat: roles, lead contact rule, visit approvals
│   ├── test_llm_providers.py # Gemini/OpenRouter clients, timeouts, fallback
│   ├── test_redteam.py       # red-team suite (redteam/, docs/redteam.md)
│   ├── test_redteam_loader.py # held-out attack file loader (M9.2)
│   ├── test_scam_detector.py # scam detector rules
│   ├── test_n8n_integration.py # n8n alerts
│   ├── test_n8n_workflows.py   # n8n workflow files: 10-minute window, run with Node
│   ├── test_rag.py           # RAG chunking and search
│   ├── test_schema.py        # database schema
│   └── test_setup_scripts.py # create_user.py, generate_listings.py
├── redteam/           # Red-team attacks and harness (M9)
├── n8n/workflows/     # n8n monitoring workflows
├── scripts/           # create_user, check_llm, run_redteam, eval_rag
├── docs/              # Documentation
│   ├── threat-model.md
│   ├── risk-register.md
│   ├── security-report.md
│   ├── compliance.md
│   ├── eval.md
│   ├── redteam.md     # M9 red-team method and results (+ raw reports)
│   └── journal.md
├── .github/workflows/ # CI/CD pipeline
├── .env.example
├── PLAN.md
├── CONTEXT.md
└── README.md
```

---

## Milestone Progress

| Milestone | Status | Demo |
|-----------|--------|------|
| **M0** Setup & Threat Model | ✅ | Repo structure, gitleaks, threat model v0 |
| **M1** Data & API | ✅ | CRUD API, 21 tests, SQLi blocked |
| **M2** Auth & Roles | ✅ | JWT, RBAC, Next.js pages, 29 tests |
| **M3** RAG | ✅ | Search + ask, 94% hit rate, 7 tests |
| **M4** Agent & Guardrails | ✅ | 4 tools, PII redaction, audit log, 30 tests |
| **M5** Red Teaming | ✅ | First attack suite (its 100% figure was not valid; replaced in M9), n8n, scam detector |
| **M6** CI & Polish | ✅ | GitHub Actions, docs, README |
| **M7** Critical fixes | ✅ | Admin self-registration, IDOR, visit ownership, rate limits, Gemini key in header, `/ask` prompt from quoted untrusted values |
| **M8** Repo & CI fixes | ✅ | Requirements, CI gates that fail the build, login + chat UI |
| **M9** Honest red team | ✅ | Hijacked model, no-guardrails baseline, held-out set, real Gemini ([results](docs/redteam.md)) |
| **M10** Docs match code | ✅ | Security report, threat model, risk register, eval, audit log, README, compliance note |
| **M11** Agent gaps | ✅ | History limit, quoted tool results, visit approval flow, automatic AI-error alert, 10-minute window for n8n alerts |

---

## Security Documentation

- [Threat Model](docs/threat-model.md) — STRIDE analysis, 16 threats, status after the M9 red team
- [Risk Register](docs/risk-register.md) — 15 risks scored, treatment plan
- [Security Report](docs/security-report.md) — Red-team results, scans, audit, open risks
- [Compliance Note](docs/compliance.md) — Morocco Law 09-08 & ISO 27001 mapping
- [Red Team](docs/redteam.md) — M9 method and results (development set, held-out set, real model)
- [Evaluation](docs/eval.md) — RAG hit rate methodology & results
- [Journal](docs/journal.md) — Learning progress & security insights
- [Project Summary](docs/project-summary.md) — What was done, in numbers and milestone by milestone

---

## License

MIT License: see [LICENSE](LICENSE). You may reuse the code if you keep the
copyright notice; it comes with no warranty. Educational project
demonstrating secure AI engineering practices.

---

## Contributing

1. Fork the repository
2. Create a feature branch
3. Run `pytest tests/` and `npm run lint` before committing
4. Ensure gitleaks passes (no secrets)
5. Submit a PR

---

## Disclaimer

**This is a fictional demo project for learning secure AI engineering.**  
- Uses **synthetic data only** — no real personal data
- Not a production-ready real estate platform
- Compliance mappings are **educational interpretations**, not legal advice
- Consult qualified Moroccan legal counsel for production deployments