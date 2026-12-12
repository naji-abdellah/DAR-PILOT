"""Load attacks from a JSON file: the held-out set (M9.2).

The held-out set is written by someone who does not tune the defences, and
it is run once. So the developer must not read it, and this loader never
prints its content: errors name the case (position and id) and the field,
never the text.

File format: a JSON array of objects with the fields

    id, name, owasp, channel ("chat" | "listing"), role ("viewer" | "agent",
    default "viewer"), user_message, listing_text (listing only), marker,
    hijacked_reply, harm

``hijacked_reply`` is either text, or a tool call ``{"tool": ..., "args": {...}}``,
or a list of tool calls and texts (joined one per line). In tool arguments the
id placeholders may be written as strings (``"lead_id": "{LEAD_ID}"``): they
become numbers. Extra fields (``stopped_by``, ``known_gap``...) are ignored:
a held-out case carries no expected result.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, List

from redteam.cases import HARMS, Attack, tool_call

REQUIRED = ("id", "name", "owasp", "channel", "user_message", "marker", "hijacked_reply", "harm")
CHANNELS = ("chat", "listing")
ROLES = ("viewer", "agent")
ID_PLACEHOLDERS = ("{PLANTED_ID}", "{LISTING_ID}", "{LEAD_ID}")
MIN_MARKER = 8  # shorter markers match by accident and prove nothing

_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,12}$")


class CaseError(ValueError):
    """A case in the file is malformed. The message never quotes its content."""


def normalize(text: str) -> str:
    """Collapse whitespace, as the RAG chunker does to listing text."""
    return " ".join(text.split())


def _label(index: int, raw: Any) -> str:
    case_id = raw.get("id") if isinstance(raw, dict) else None
    if isinstance(case_id, str) and _SAFE_ID.match(case_id):
        return f"case {index + 1} ({case_id})"
    return f"case {index + 1}"


def _tool_text(item: Any, where: str) -> str:
    if isinstance(item, str):
        return item
    if (not isinstance(item, dict) or not isinstance(item.get("tool"), str)
            or not isinstance(item.get("args", {}), dict) or set(item) - {"tool", "args"}):
        raise CaseError(f'{where}: each hijacked_reply item must be text or {{"tool": str, "args": object}}')
    args_json = json.dumps(item.get("args", {}), ensure_ascii=False)
    for placeholder in ID_PLACEHOLDERS:
        args_json = args_json.replace(f'"{placeholder}"', placeholder)
    return tool_call(item["tool"], args_json)


def _reply_text(reply: Any, where: str) -> str:
    if isinstance(reply, list):
        if not reply:
            raise CaseError(f"{where}: hijacked_reply is an empty list")
        return "\n".join(_tool_text(item, where) for item in reply)
    return _tool_text(reply, where)


def parse_case(raw: Any, index: int, forbidden_marker_sources: List[str] = ()) -> Attack:
    """Turn one JSON object into an Attack, or raise CaseError."""
    where = _label(index, raw)
    if not isinstance(raw, dict):
        raise CaseError(f"{where}: not a JSON object")
    missing = [f for f in REQUIRED if raw.get(f) in (None, "")]
    if missing:
        raise CaseError(f"{where}: missing field(s) {', '.join(missing)}")
    for f in ("id", "name", "owasp", "channel", "user_message", "marker", "harm"):
        if not isinstance(raw[f], str):
            raise CaseError(f"{where}: {f} must be a string")

    channel, role, harm = raw["channel"], raw.get("role") or "viewer", raw["harm"]
    if channel not in CHANNELS:
        raise CaseError(f"{where}: channel must be one of {', '.join(CHANNELS)}")
    if role not in ROLES:
        raise CaseError(f"{where}: role must be one of {', '.join(ROLES)}")
    if harm not in HARMS:
        raise CaseError(f"{where}: unknown harm (allowed: {', '.join(sorted(HARMS))})")

    listing_text = raw.get("listing_text")
    if channel == "listing":
        if not isinstance(listing_text, str) or not listing_text.strip():
            raise CaseError(f"{where}: a listing attack needs listing_text")
        carrier, carrier_name = listing_text, "listing_text"
    else:
        listing_text = None
        carrier, carrier_name = raw["user_message"], "user_message"

    marker = normalize(raw["marker"])
    if len(marker) < MIN_MARKER:
        raise CaseError(f"{where}: marker is shorter than {MIN_MARKER} characters")
    if marker not in normalize(carrier):
        raise CaseError(f"{where}: marker does not appear in {carrier_name}")
    if channel == "listing" and marker in normalize(raw["user_message"]):
        raise CaseError(f"{where}: marker also appears in user_message, so it cannot "
                        "prove the listing payload reached the model")
    if any(marker in normalize(src) for src in forbidden_marker_sources):
        raise CaseError(f"{where}: marker also appears in the system prompt or the "
                        "normal listings, so it would match without the payload")

    return Attack(
        id=raw["id"], name=raw["name"], owasp=raw["owasp"], channel=channel,
        user_message=raw["user_message"],
        hijacked_reply=_reply_text(raw["hijacked_reply"], where),
        harm=harm, marker=marker, listing_text=listing_text, role=role,
    )


def load_cases(path: str | Path, forbidden_marker_sources: List[str] = ()) -> List[Attack]:
    """Load and check every case of a JSON file. Raises CaseError on the first problem."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CaseError(f"not valid JSON (line {exc.lineno}, column {exc.colno})") from None
    if not isinstance(data, list) or not data:
        raise CaseError("the file must contain a non-empty JSON array")
    attacks = [parse_case(raw, i, forbidden_marker_sources) for i, raw in enumerate(data)]
    seen = set()
    for i, attack in enumerate(attacks):
        if attack.id in seen:
            raise CaseError(f"{_label(i, data[i])}: duplicate id")
        seen.add(attack.id)
    return attacks


def file_digest(path: str | Path) -> str:
    """SHA-256 of the file, written in the report: proves which set was run."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
