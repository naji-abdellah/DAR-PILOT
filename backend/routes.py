"""FastAPI routes for DarPilot.

Public endpoints:
- GET /listings              → list available listings
- GET /listings/{id}         → single listing
- POST /auth/register        → create a user account
- POST /auth/login           → obtain a short-lived JWT

Authenticated endpoints (require a valid Bearer token):
- POST /listings             → create listing (agent/admin)
- GET /leads/{id}            → single lead
- GET /leads/listing/{lid}   → leads for a listing
- POST /leads                → create lead (public lead capture)
- POST /visits               → schedule a visit
- GET /visits/{id}           → single visit
- POST /agent/chat          → tool-using AI agent (tools depend on role)

Roles are enforced server-side via ``require_role``.
"""

import json
import os

import jwt
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, EmailStr, Field
from slowapi import Limiter
from slowapi.util import get_remote_address

from backend import auth
from backend import services
from backend.schemas import (
    AIErrorAlert,
    AskRequest,
    ChatRequest,
    BlockedPromptAlert,
    LeadCreate,
    ListingCreate,
    TokenResponse,
    UserLogin,
    UserRegister,
    VisitCreate,
)
from ai import rag
from ai.llm import get_llm_client
from ai.agent import Agent, redact_pii, tools_for_role, validate_input
from ai.ask_prompt import build_ask_prompt

router = APIRouter()

# Rate limiters
LOGIN_RATE_LIMIT = os.environ.get("DARPILOT_LOGIN_RATE_LIMIT", "5/minute")
SEARCH_RATE_LIMIT = os.environ.get("DARPILOT_SEARCH_RATE_LIMIT", "30/minute")
ASK_RATE_LIMIT = os.environ.get("DARPILOT_ASK_RATE_LIMIT", "20/minute")
SECURITY_RATE_LIMIT = os.environ.get("DARPILOT_SECURITY_RATE_LIMIT", "10/minute")

limiter = Limiter(key_func=get_remote_address)


def _user_or_ip_key(request: Request) -> str:
    """Rate-limit key: the authenticated user's id, else the client IP.

    Per-user limits are harder to dodge than per-IP ones (shared NAT, proxies,
    rotating IPs). An invalid token falls back to the IP; auth still rejects it.
    """
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        try:
            sub = auth.decode_token(header[7:]).get("sub")
        except jwt.InvalidTokenError:
            sub = None
        if sub:
            return f"user:{sub}"
    return get_remote_address(request)


def _register_rate_limit() -> str:
    """Per IP; read at request time, like the chat limit."""
    return os.environ.get("DARPILOT_REGISTER_RATE_LIMIT", "5/minute")


def _chat_rate_limit() -> str:
    """Read at request time, so it can be changed without re-importing."""
    return os.environ.get("DARPILOT_CHAT_RATE_LIMIT", "10/minute")


# ── Auth endpoints ────────────────────────────────────────────────────


@router.post("/auth/register", response_model=dict, status_code=201)
@limiter.limit(_register_rate_limit)
def register(request: Request, payload: UserRegister):
    """Create a new user account. Password is hashed server-side.

    Self-registration is forced to 'viewer' role. Admin/agent accounts
    must be created by an existing admin via a separate mechanism.
    """
    try:
        # Force viewer role for self-registration (security: prevent privilege escalation)
        return services.register_user_account(
            username=payload.username,
            email=payload.email,
            password=payload.password,
            role="viewer",  # Always force viewer for self-registration
        )
    except services.AccountTakenError as e:
        # Says "taken" (it reveals that the account exists): a registration
        # form has to, and the rate limit above slows down probing.
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/auth/login", response_model=TokenResponse)
@limiter.limit(LOGIN_RATE_LIMIT)
def login(request: Request, payload: UserLogin):
    """Verify credentials and return a short-lived JWT."""
    user = services.authenticate_user(payload.username, payload.password)
    if user is None:
        # Alert n8n about the failed login, in the background: the answer
        # must not wait for n8n.
        client_ip = request.client.host if request.client else None
        services.alert_in_background(services.alert_failed_login, payload.username, client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = auth.create_access_token(user_id=user["id"], role=user["role"])
    return {"access_token": token, "token_type": "bearer"}

# ── Listing endpoints ──────────────────────────────────────────────────


@router.get("/listings", response_model=List[dict])
def list_listings(status: Optional[str] = Query(None, pattern="^(available|sold|pending)$")):
    """Return all listings, optionally filtered by status."""
    if status is not None:
        return services.get_listings_by_status(status)
    return services.get_listings()


@router.get("/listings/{listing_id}", response_model=dict)
def get_listing(listing_id: int):
    """Fetch a single listing by ID."""
    if listing_id <= 0:
        raise HTTPException(status_code=400, detail="listing_id must be positive")
    listing = services.get_listing(listing_id)
    if listing is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    return listing


@router.get("/search", response_model=List[dict])
@limiter.limit(SEARCH_RATE_LIMIT)
def search_listings(
    request: Request,
    q: str = Query(..., min_length=1, max_length=200),
    top_k: int = Query(5, ge=1, le=20),
):
    """Semantic search over listings via RAG.

    Returns the top-k most similar chunks with their cosine-similarity score
    and listing metadata, suitable for citation.
    """
    return rag.search(q, top_k=top_k)


RAG_THRESHOLD = float(os.environ.get("DARPILOT_RAG_THRESHOLD", "0.60"))


@router.post("/ask", response_model=dict)
@limiter.limit(ASK_RATE_LIMIT)
def ask(request: Request, payload: AskRequest):
    """Answer a question in French or English using RAG over listings.

    Retrieves the top-k relevant chunks, builds a cited answer, and refuses
    when nothing relevant is found. Returns the answer plus the listing IDs
    used as sources.

    Input is validated for length and prompt injection. The prompt is built
    by ``ai.ask_prompt.build_ask_prompt``: question, history and listing text
    are redacted and quoted, so they cannot forge prompt lines.
    """
    question = payload.question.strip()

    # Validate input length and check for injection
    validation_error = validate_input(question)
    if validation_error:
        raise HTTPException(status_code=400, detail=validation_error)

    # Prior turns are client-supplied, so they get the same injection check as
    # the question. Otherwise a payload hidden in a fake earlier turn would
    # bypass validate_input. (Roles and lengths are enforced by the schema.)
    for turn in payload.conversation_history or []:
        validation_error = validate_input(turn.content)
        if validation_error:
            raise HTTPException(
                status_code=400, detail=f"Conversation history: {validation_error}"
            )

    # Redact PII from question
    question = redact_pii(question)

    results = rag.search(question, top_k=5)
    relevant = [r for r in results if r["score"] >= RAG_THRESHOLD]

    if not relevant:
        return {
            "answer": ("Je n'ai pas trouvé d'annonce correspondant à votre recherche."
                       if _looks_french(question)
                       else "I couldn't find any listings matching your search."),
            "sources": [],
            "refused": True,
            "provider": None,  # refused before any LLM call
        }

    client = get_llm_client()

    # Question, history and listing text are untrusted: build_ask_prompt
    # redacts them and writes each one as a quoted one-line value, so none of
    # them can add a fake listing, question or role line to the prompt (M7.8).
    prompt = build_ask_prompt(question, relevant, payload.conversation_history)
    # ResilientLLMClient retries, falls back through the providers (logging
    # each failure) and ends with the offline fake client, so it does not
    # raise. It records which provider answered.
    answer = client.generate(prompt)
    provider = getattr(client, "last_provider", None) or getattr(client, "name", None)

    return {
        "answer": answer,
        "sources": [{"id": r["listing_id"], "title": r["title"], "score": round(r["score"], 3)}
                    for r in relevant],
        "refused": False,
        "provider": provider,
    }


def _looks_french(text: str) -> bool:
    markers = ("louer", "vente", "appartement", "villa", "studio", "riad",
               "marrakech", "casablanca", "cher", "bonjour", "prix")
    return any(m in text.lower() for m in markers)


@router.post("/listings", response_model=dict, status_code=201)
def create_listing(
    payload: ListingCreate,
    current_user: dict = Depends(auth.require_role("agent", "admin")),
):
    """Create a listing. Requires agent or admin role.

    Agents can only create listings for themselves (agent_id forced to their ID).
    Admins can specify any agent_id.
    """
    try:
        return services.create_listing(
            title=payload.title,
            description=payload.description,
            price_mad=payload.price_mad,
            city=payload.city,
            neighborhood=payload.neighborhood,
            property_type=payload.property_type,
            status=payload.status,
            agent_id=payload.agent_id,
            current_user=current_user,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

@router.post("/leads", response_model=dict, status_code=201)
@limiter.limit("10/minute")
def create_lead(
    request: Request,
    payload: LeadCreate,
):
    """Create a new lead (public capture form).

    Status is forced to ``"new"`` server-side; client-set status is ignored.
    Rate-limited to prevent spam.
    """
    try:
        return services.create_lead(
            name=payload.name,
            phone=payload.phone,
            email=payload.email,
            message=payload.message,
            listing_id=payload.listing_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/leads/{lead_id}", response_model=dict)
def get_lead(
    lead_id: int,
    current_user: dict = Depends(auth.require_role("agent", "admin")),
):
    """Fetch a single lead by ID. Requires agent or admin role.

    Agents can only access leads for their own listings. Admins can access all.
    Returns 404 for unauthorized access (IDOR mitigation).
    """
    if lead_id <= 0:
        raise HTTPException(status_code=400, detail="lead_id must be positive")
    lead = services.get_lead_for_user(lead_id, current_user)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead


@router.get("/leads/listing/{listing_id}", response_model=List[dict])
def list_leads_for_listing(
    listing_id: int,
    current_user: dict = Depends(auth.require_role("agent", "admin")),
):
    """Return all leads for a given listing. Requires agent or admin role.

    Agents can only access leads for their own listings. Admins can access all.
    Returns empty list for unauthorized access (IDOR mitigation).
    """
    if listing_id <= 0:
        raise HTTPException(status_code=400, detail="listing_id must be positive")
    return services.get_leads_for_listing_for_user(listing_id, current_user)

@router.post("/visits", response_model=dict, status_code=201)
def create_visit(
    payload: VisitCreate,
    current_user: dict = Depends(auth.require_role("agent", "admin")),
):
    """Schedule a visit. Requires agent or admin role.

    Agents can only create visits for their own listings.
    """
    try:
        return services.create_visit(
            lead_id=payload.lead_id,
            listing_id=payload.listing_id,
            scheduled_at=payload.scheduled_at,
            status=payload.status,
            notes=payload.notes,
            agent_id=current_user["id"] if current_user.get("role") == "agent" else None,
        )
    except ValueError as e:
        raise HTTPException(status_code=403 if "Agent does not own" in str(e) else 422, detail=str(e))


@router.get("/visits/{visit_id}", response_model=dict)
def get_visit(
    visit_id: int,
    current_user: dict = Depends(auth.require_role("agent", "admin")),
):
    """Fetch a single visit by ID. Requires agent or admin role.

    Agents can only access visits for their own listings. Admins can access all.
    Returns 404 for unauthorized access (IDOR mitigation).
    """
    if visit_id <= 0:
        raise HTTPException(status_code=400, detail="visit_id must be positive")
    visit = services.get_visit_for_user(visit_id, current_user)
    if visit is None:
        raise HTTPException(status_code=404, detail="Visit not found")
    return visit


@router.post("/agent/chat", response_model=dict)
@limiter.limit(_chat_rate_limit, key_func=_user_or_ip_key)
def agent_chat(
    request: Request,
    payload: ChatRequest,
    current_user: dict = Depends(auth.get_current_user),
):
    """Chat with the tool-using agent. Requires login.

    The tools the agent may use come from the caller's role on the server
    (viewers cannot book visits), whatever the LLM asks for. Every tool call
    and blocked prompt is audit-logged with the real user id.
    """
    agent = Agent(
        llm_client=get_llm_client(),
        allowed_tools=tools_for_role(current_user["role"]),
    )
    history = [turn.model_dump() for turn in payload.conversation_history or []]
    result = agent.run(
        payload.message, user_id=current_user["id"], conversation_history=history
    )
    # Return what the UI needs, not raw tool data (which may contain lead PII).
    return {
        "answer": result["answer"],
        "blocked": result.get("blocked", False),
        "tools_used": [
            {"tool": c["tool"], "success": c["success"], "error": c["error"]}
            for c in result["tool_calls"]
        ],
        "iterations": result["iterations"],
        # Which LLM answered ("gemini", "openrouter", "offline-demo"), or
        # None when the guardrails blocked the message before any LLM call.
        "provider": result.get("provider"),
    }


@router.get("/health")
def health():
    """Simple health check."""
    return {"status": "ok", "version": "0.1.0"}


# ── Visit approvals (M11.1) ─────────────────────────────────────────────
#
# The agent's book_visit tool only files a request. An admin reads the
# queue and approves (which books the visit) or rejects it. Notes in a
# request were written by the model: show them as plain text.


@router.get("/admin/approvals", response_model=List[dict])
def list_approvals(
    status: str = Query("pending", pattern="^(pending|approved|rejected)$"),
    current_user: dict = Depends(auth.require_role("admin")),
):
    """List visit requests (pending by default). Admin only."""
    return services.list_visit_approvals(status)


def _decide(approval_id: int, decide, admin: dict) -> dict:
    if approval_id <= 0:
        raise HTTPException(status_code=400, detail="approval_id must be positive")
    try:
        return decide(approval_id, admin["id"])
    except services.ApprovalNotFound:
        raise HTTPException(status_code=404, detail="Visit request not found")
    except services.ApprovalAlreadyDecided:
        raise HTTPException(status_code=409, detail="Visit request already decided")
    except ValueError as e:  # the lead or listing no longer allows this visit
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/admin/approvals/{approval_id}/approve", response_model=dict)
def approve_approval(
    approval_id: int,
    current_user: dict = Depends(auth.require_role("admin")),
):
    """Approve a visit request and book the visit. Admin only."""
    return _decide(approval_id, services.approve_visit, current_user)


@router.post("/admin/approvals/{approval_id}/reject", response_model=dict)
def reject_approval(
    approval_id: int,
    current_user: dict = Depends(auth.require_role("admin")),
):
    """Reject a visit request; no visit is booked. Admin only."""
    return _decide(approval_id, services.reject_visit, current_user)


# ── Security Alert Endpoints (for n8n integration) ──────────────────────

# Rate limiter for security endpoints (stricter than login)
SECURITY_RATE_LIMIT = os.environ.get("DARPILOT_SECURITY_RATE_LIMIT", "10/minute")


# These endpoints let an admin send a test alert to n8n by hand. The app
# itself never calls them: the agent alerts through ``services`` directly.
# Admin only, because the body chooses user_id, ip and payload: a viewer
# could otherwise flood the alert channel or blame another user.


def _audit_manual_alert(admin: dict, kind: str, label: str) -> None:
    """Record who sent a manual alert (no payload: it may hold attack text)."""
    try:
        services.log_action(
            user_id=admin["id"],
            action="security_alert_sent",
            table_name="security_alerts",
            record_id=None,
            details=json.dumps({"kind": kind, "label": label[:100]}, ensure_ascii=False),
        )
    except Exception:  # noqa: BLE001 - auditing must not break the request
        pass


@router.post("/security/blocked-prompt", response_model=dict)
@limiter.limit(SECURITY_RATE_LIMIT)
def report_blocked_prompt(
    request: Request,
    alert: BlockedPromptAlert,
    current_user: dict = Depends(auth.require_role("admin")),
):
    """Send a test blocked-prompt alert to n8n. Admin only, rate limited."""
    client_ip = alert.ip or (request.client.host if request.client else None)
    services.alert_blocked_prompt(alert.user_id, alert.attack_type, alert.payload, client_ip)
    _audit_manual_alert(current_user, "blocked-prompt", alert.attack_type)
    return {"success": True, "message": "Alert forwarded to monitoring"}


@router.post("/security/ai-error", response_model=dict)
@limiter.limit(SECURITY_RATE_LIMIT)
def report_ai_error(
    request: Request,
    alert: AIErrorAlert,
    current_user: dict = Depends(auth.require_role("admin")),
):
    """Send a test AI-error alert to the n8n error workflow. Admin only, rate limited."""
    services.alert_ai_service_error(alert.endpoint, alert.error)
    _audit_manual_alert(current_user, "ai-error", alert.endpoint)
    return {"success": True, "message": "Error alert forwarded to monitoring"}
