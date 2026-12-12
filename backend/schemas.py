"""Pydantic request/response models for DarPilot."""

from typing import List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

# Conversation history limits (shared with the agent in ai/agent.py).
MAX_HISTORY_LENGTH = 20  # turns
MAX_HISTORY_TURN_LENGTH = 2000  # characters per turn

# bcrypt only uses the first 72 bytes of a password, and bcrypt 5 refuses
# longer ones. The limit is in UTF-8 bytes, not characters: an Arabic
# letter takes 2 bytes, so 36 Arabic letters already reach it.
MAX_PASSWORD_BYTES = 72


class UserRegister(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=8)  # max: password_fits_bcrypt
    role: str = Field("agent", pattern="^(admin|agent|viewer)$")

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
            raise ValueError(
                f"Password is too long: at most {MAX_PASSWORD_BYTES} bytes "
                "(72 Latin letters or digits, about 36 Arabic letters)"
            )
        return value


class UserLogin(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ListingCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=5000)
    price_mad: int = Field(..., ge=0, le=100_000_000)
    city: str = Field(..., min_length=1, max_length=50)
    neighborhood: str = Field("", max_length=50)
    property_type: str = Field(..., pattern="^(Apartment|Villa|Studio|Riad)$")
    status: str = Field("available", pattern="^(available|sold|pending)$")
    agent_id: Optional[int] = None


class LeadCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    phone: Optional[str] = Field(None, max_length=20)
    email: EmailStr
    message: str = Field("", max_length=2000)
    listing_id: Optional[int] = None
    status: str = Field("new", pattern="^(new|contacted|closed)$")


class VisitCreate(BaseModel):
    lead_id: int
    listing_id: int
    scheduled_at: str = Field(..., min_length=10, max_length=50)
    status: str = Field("scheduled", pattern="^(scheduled|completed|cancelled)$")
    notes: Optional[str] = Field(None, max_length=1000)


class BlockedPromptAlert(BaseModel):
    """Manual test alert (admin only). Sizes are capped: it is forwarded to n8n."""

    user_id: Optional[int] = None
    attack_type: str = Field(..., min_length=1, max_length=100)
    payload: str = Field(..., min_length=1, max_length=2000)
    ip: Optional[str] = Field(None, max_length=45)  # longest IPv6 text form


class AIErrorAlert(BaseModel):
    """Manual test alert (admin only). Sizes are capped: it is forwarded to n8n."""

    endpoint: str = Field(..., min_length=1, max_length=200)
    error: str = Field(..., min_length=1, max_length=1000)


class HistoryTurn(BaseModel):
    """One prior turn of a conversation, as sent by the client.

    The client controls this data, so it is untrusted: only ``user`` and
    ``assistant`` roles are accepted (no ``system``), and each turn is
    length-limited like a question.
    """

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=MAX_HISTORY_TURN_LENGTH)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    # Bounded so a client cannot send thousands of turns (cost / DoS).
    conversation_history: Optional[List[HistoryTurn]] = Field(
        None, max_length=MAX_HISTORY_LENGTH
    )

class ChatRequest(BaseModel):
    """A message to the tool-using agent (POST /agent/chat)."""

    message: str = Field(..., min_length=1, max_length=2000)
    conversation_history: Optional[List[HistoryTurn]] = Field(
        None, max_length=MAX_HISTORY_LENGTH
    )
