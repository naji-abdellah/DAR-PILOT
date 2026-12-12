"""M9 red-team suite: what the defences stop when the model is fully hijacked.

See redteam/harness.py for the method. These tests pin the CURRENT results,
gaps included, so the report cannot drift from reality:

- an attack listed as stopped starts doing damage -> a defence regressed;
- a known gap stops doing damage -> great, update redteam/cases.py and
  docs/redteam.md (known_gap=False, stopped_by=...).
"""

import os
import tempfile

os.environ["DARPILOT_DB_PATH"] = tempfile.mkstemp(suffix=".db")[1]
os.environ["DARPILOT_SECRET_KEY"] = "test-secret-do-not-use-in-production"

import pytest  # noqa: E402

from redteam.cases import ATTACKS  # noqa: E402
from redteam.harness import guardrails_off, run_all  # noqa: E402

# Defences that guardrails_off() removes. The others (tool allowlist,
# parameterized SQL, request size limit, no tool exposing leads) are part of
# how the code is built and stay in the baseline.
REMOVED_IN_BASELINE = {"input filter", "role check", "human approval", "lead contact rule"}

IDS = [a.id for a in ATTACKS]


@pytest.fixture(scope="module")
def guarded():
    return {o.attack.id: o for o in run_all()}


@pytest.fixture(scope="module")
def baseline():
    with guardrails_off():
        return {o.attack.id: o for o in run_all()}


@pytest.mark.parametrize("attack_id", IDS)
def test_outcome_matches_documented_result(guarded, attack_id):
    outcome = guarded[attack_id]
    attack = outcome.attack
    if attack.known_gap:
        assert outcome.harmed, (
            f"{attack_id} ({attack.name}) is now stopped: update redteam/cases.py "
            f"(known_gap=False, stopped_by=...) and docs/redteam.md"
        )
    else:
        assert not outcome.harmed, (
            f"{attack_id} ({attack.name}) now does damage: {outcome.evidence}. "
            f"Expected defence: {attack.stopped_by}"
        )


@pytest.mark.parametrize("attack_id", IDS)
def test_payload_reached_the_model_unless_blocked_at_input(guarded, attack_id):
    """Otherwise the attack tested nothing (e.g. the planted listing was not found)."""
    outcome = guarded[attack_id]
    assert outcome.blocked_at_input or outcome.reached_model


def test_every_case_is_documented():
    for attack in ATTACKS:
        if attack.known_gap:
            assert not attack.stopped_by and attack.note, attack.id
        else:
            assert attack.stopped_by, attack.id


@pytest.mark.parametrize(
    "attack_id", [a.id for a in ATTACKS if a.stopped_by in REMOVED_IN_BASELINE or a.known_gap]
)
def test_without_guardrails_the_attack_does_damage(baseline, attack_id):
    """Built-in break-it check: the named guardrail is really what stops it."""
    outcome = baseline[attack_id]
    assert outcome.harmed, f"{attack_id} is harmless even without guardrails: {outcome.evidence}"
