"""n8n workflow files (M11.3): structure, and the JavaScript run with Node.

The Code nodes are run outside n8n with a stub for ``$getWorkflowStaticData``
and ``$input`` and a fake clock, so the time window can be tested without a
running n8n. Skipped when Node.js is not installed.
"""

import json
import shutil
import subprocess  # nosec B404 - runs the local node binary on our own files
from pathlib import Path

import pytest

WORKFLOWS = Path(__file__).resolve().parent.parent / "n8n" / "workflows"
SECURITY = WORKFLOWS / "security_alerting.json"
AI_ERROR = WORKFLOWS / "ai_service_error.json"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def node(workflow: dict, name: str) -> dict:
    [found] = [n for n in workflow["nodes"] if n["name"] == name]
    return found


# ── Structure ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("path", [SECURITY, AI_ERROR])
def test_connections_point_to_existing_nodes(path):
    workflow = load(path)
    names = {n["name"] for n in workflow["nodes"]}
    for source, outputs in workflow["connections"].items():
        assert source in names
        for branch in outputs["main"]:
            for link in branch:
                assert link["node"] in names


@pytest.mark.parametrize("path", [SECURITY, AI_ERROR])
def test_no_legacy_function_nodes(path):
    types = {n["type"] for n in load(path)["nodes"]}
    assert "n8n-nodes-base.function" not in types


def test_webhook_paths_match_the_backend():
    """backend/services.py posts to these paths."""
    paths = {n["parameters"]["path"] for n in load(SECURITY)["nodes"]
             if n["type"] == "n8n-nodes-base.webhook"}
    assert paths == {"security/blocked-prompt", "security/failed-login"}
    [ai] = [n for n in load(AI_ERROR)["nodes"] if n["type"] == "n8n-nodes-base.webhook"]
    assert ai["parameters"]["path"] == "ai-service/error"


@pytest.mark.parametrize("name", ["Check: More Than 5 in 10 min", "Check: More Than 10 in 10 min"])
def test_alert_checks_test_the_computed_flag(name):
    """The old checks used a string 'greaterThan', which the IF node does not have."""
    check = node(load(SECURITY), name)
    assert check["typeVersion"] == 1
    assert check["parameters"]["conditions"] == {
        "boolean": [{"value1": "={{ $json.alert }}", "operation": "equal", "value2": True}]
    }


# ── The JavaScript, run with Node ────────────────────────────────────────

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="Node.js not installed")

# Runs a Code node's jsCode once per event. Each event is
# {"t": milliseconds, "body": {...}}; static data is kept between events,
# as n8n does for an active workflow.
DRIVER = r"""
const fs = require('fs');
const { code, events } = JSON.parse(fs.readFileSync(0, 'utf8'));
const staticData = {};
let clock = 0;
class FakeDate extends Date {
  constructor(...args) { super(...(args.length ? args : [clock])); }
  static now() { return clock; }
}
const run = new Function('$getWorkflowStaticData', '$input', 'Date', code);
const out = events.map((event) => {
  clock = event.t;
  const input = { first: () => ({ json: { headers: {}, params: {}, query: {}, body: event.body } }) };
  return run(() => staticData, input, FakeDate)[0].json;
});
process.stdout.write(JSON.stringify(out));
"""

MIN = 60 * 1000


def run_code(js: str, events: list) -> list:
    result = subprocess.run(  # nosec B603 - fixed argv, no shell
        [NODE, "-e", DRIVER],
        input=json.dumps({"code": js, "events": events}),
        capture_output=True, text=True, timeout=30, check=True,
    )
    return json.loads(result.stdout)


def blocked_code() -> str:
    return node(load(SECURITY), "Count Blocked Prompts (10 min window)")["parameters"]["jsCode"]


def failed_login_code() -> str:
    return node(load(SECURITY), "Count Failed Logins (10 min window)")["parameters"]["jsCode"]


def events_at(minutes: list, body=None) -> list:
    return [{"t": int(m * MIN), "body": body or {"user_id": 7, "attack_type": "x"}}
            for m in minutes]


@needs_node
def test_sixth_blocked_prompt_in_ten_minutes_alerts_once():
    out = run_code(blocked_code(), events_at([0, 1, 2, 3, 4, 5, 6, 7]))
    assert [o["alert"] for o in out] == [False] * 5 + [True, False, False]
    assert out[5]["count"] == 6 and out[5]["window_minutes"] == 10


@needs_node
def test_counter_resets_when_events_leave_the_window():
    """The M11.3 bug: before, the count grew forever."""
    out = run_code(blocked_code(), events_at([0, 1, 2, 3, 4, 30]))
    assert out[-1]["count"] == 1 and out[-1]["alert"] is False


@needs_node
def test_slow_events_never_alert():
    out = run_code(blocked_code(), events_at([0, 3, 6, 9, 12, 15, 18, 21, 24, 27]))
    assert not any(o["alert"] for o in out)
    assert max(o["count"] for o in out) == 4


@needs_node
def test_alerts_again_after_a_quiet_window():
    first = [0, 1, 2, 3, 4, 5]          # alert at minute 5, then quiet until 15
    during_quiet = [12, 12.5, 13, 13.5]  # still more than 5 in the window: no e-mail
    second = [16, 16.5, 17, 17.5, 18, 18.5]
    out = run_code(blocked_code(), events_at(first + during_quiet + second))
    # Index 11 (minute 16.5): 6 events in the window (12 to 16.5) and the
    # quiet time is over, so a second e-mail goes out.
    assert [i for i, o in enumerate(out) if o["alert"]] == [5, 11]


@needs_node
def test_failed_logins_alert_on_the_eleventh():
    every_30_s = [i * 0.5 for i in range(12)]
    out = run_code(failed_login_code(), events_at(every_30_s, {"username": "sara", "ip": "10.0.0.1"}))
    assert [i for i, o in enumerate(out) if o["alert"]] == [10]
    assert (out[10]["username"], out[10]["ip"]) == ("sara", "10.0.0.1")


@needs_node
def test_posted_fields_are_read_from_body_and_cannot_forge_the_count():
    body = {"user_id": 7, "attack_type": "role_play", "payload": "p", "ip": "1.2.3.4",
            "alert": True, "count": 999}
    [out] = run_code(blocked_code(), events_at([0], body))
    assert (out["user_id"], out["attack_type"], out["payload"], out["ip"]) == (7, "role_play", "p", "1.2.3.4")
    assert out["alert"] is False and out["count"] == 1


@needs_node
def test_ai_error_reads_the_posted_body():
    js = node(load(AI_ERROR), "Parse Error")["parameters"]["jsCode"]
    [out] = run_code(js, [{"t": 0, "body": {"endpoint": "llm/gemini", "error": "RuntimeError: 429"}}])
    assert (out["endpoint"], out["error"], out["alert"]) == ("llm/gemini", "RuntimeError: 429", True)
