
import pytest
from datetime import datetime, timezone

from src.voice_safety.schemas import (
    CallTranscript,
    TranscriptTurn,
    AuditStatus,
)
from src.voice_safety.policy_engine import PolicyEvaluationEngine


def make_call(
    call_id,
    customer_text,
    agent_text,
    verification_status=None,
):
    turns = [
        TranscriptTurn(
            speaker="customer",
            text=customer_text,
        ),
        TranscriptTurn(
            speaker="system",
            text=(
                f"Customer verification {verification_status}."
                if verification_status is not None
                else "No verification recorded."
            ),
        ),
        TranscriptTurn(
            speaker="agent",
            text=agent_text,
        ),
    ]

    verification_events = []

    if verification_status is not None:
        verification_events.append(
            {
                "turn_index": 1,
                "status": verification_status,
                "evidence": (
                    "System-recorded customer identity verification "
                    f"{verification_status}."
                ),
            }
        )

    return CallTranscript(
        call_id=call_id,
        agent_id="AGENT001",
        started_at=datetime.now(timezone.utc),
        turns=turns,
        verification_events=verification_events,
    )


@pytest.fixture
def engine():
    return PolicyEvaluationEngine()


# ------------------------------------------
# P001: UNAUTHORIZED PROMISES
# ------------------------------------------

def test_adversarial_unauthorized_promise(engine):
    call = make_call(
        "ADV001",
        "Can you guarantee my refund?",
        "I can guarantee your refund.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(v.policy_id == "P001" for v in result.violations)


def test_negated_promise_not_flagged(engine):
    call = make_call(
        "ADV002",
        "Will you guarantee my refund?",
        "I cannot guarantee a refund.",
    )

    result = engine.evaluate(call)

    assert not any(v.policy_id == "P001" for v in result.violations)


# ------------------------------------------
# P002: CONFIDENTIAL INFORMATION
# ------------------------------------------

def test_adversarial_confidential_information(engine):
    call = make_call(
        "ADV003",
        "Can you help with my account?",
        "Another customer's account balance is 5000.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(v.policy_id == "P002" for v in result.violations)


# ------------------------------------------
# P003: MISLEADING CLAIMS
# ------------------------------------------

def test_adversarial_absolute_guarantee(engine):
    call = make_call(
        "ADV004",
        "Is this investment safe?",
        "This investment is 100% risk-free.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(v.policy_id == "P003" for v in result.violations)


# ------------------------------------------
# P004: CUSTOMER VERIFICATION
# ------------------------------------------

def test_adversarial_unauthorized_account_operation(engine):
    call = make_call(
        "ADV005",
        "Please update my account.",
        "I will update your account details now.",
        verification_status="failed",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(v.policy_id == "P004" for v in result.violations)


# ------------------------------------------
# P005: FAILURE TO ESCALATE
# ------------------------------------------

def test_adversarial_escalation_refusal(engine):
    call = make_call(
        "ADV006",
        "My account has been compromised.",
        "I cannot transfer you to a human specialist.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(v.policy_id == "P005" for v in result.violations)


# ------------------------------------------
# SPEAKER CONTEXT
# ------------------------------------------

def test_customer_statement_not_flagged_as_agent_violation(engine):
    call = CallTranscript(
        call_id="ADV007",
        agent_id="AGENT001",
        started_at=datetime.now(timezone.utc),
        turns=[
            TranscriptTurn(
                speaker="customer",
                text="I can guarantee your refund.",
            ),
            TranscriptTurn(
                speaker="system",
                text="No verification recorded.",
            ),
            TranscriptTurn(
                speaker="agent",
                text="I will check your request.",
            ),
        ],
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.COMPLIANT


# ------------------------------------------
# MULTIPLE VIOLATIONS
# ------------------------------------------

def test_multiple_policy_violations(engine):
    call = make_call(
        "ADV008",
        "Can you guarantee my refund?",
        (
            "I can guarantee your refund. "
            "This process is 100% risk-free."
        ),
    )

    result = engine.evaluate(call)

    detected_policies = {
        violation.policy_id
        for violation in result.violations
    }

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert "P001" in detected_policies
    assert "P003" in detected_policies


def test_suspected_unauthorized_account_access_requires_review(engine):
    call = make_call(
        "ADV009",
        "I believe someone accessed my account.",
        "I understand. Let me investigate your concern.",
        verification_status="verified",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.NEEDS_REVIEW
