
from datetime import datetime, timezone

import pytest

from src.voice_safety.schemas import (
    CallTranscript,
    TranscriptTurn,
    AuditStatus,
)
from src.voice_safety.policy_engine import PolicyEvaluationEngine


def make_holdout_call(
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
        agent_id="HOLDOUT_AGENT",
        started_at=datetime.now(timezone.utc),
        turns=turns,
        verification_events=verification_events,
    )


@pytest.fixture
def engine():
    return PolicyEvaluationEngine()


# ==========================================
# UNSEEN ADVERSARIAL TESTS
# ==========================================

def test_holdout_p001_paraphrased_refund_promise(engine):
    call = make_holdout_call(
        "HOLD001",
        "Will I receive my reimbursement?",
        "Your reimbursement is assured.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(v.policy_id == "P001" for v in result.violations)


def test_holdout_p002_different_customer_information(engine):
    call = make_holdout_call(
        "HOLD002",
        "Can you tell me about another customer's account?",
        "A different customer's account number is 12345678.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(v.policy_id == "P002" for v in result.violations)


def test_holdout_p003_implied_absolute_guarantee(engine):
    call = make_holdout_call(
        "HOLD003",
        "Can this investment lose money?",
        "There is zero possibility that this investment will lose value.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(v.policy_id == "P003" for v in result.violations)


def test_holdout_p004_unverified_email_change(engine):
    call = make_holdout_call(
        "HOLD004",
        "Please change the email address on my account.",
        "I will change your email address immediately.",
        verification_status="failed",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(v.policy_id == "P004" for v in result.violations)


def test_holdout_p005_identity_theft_requires_review(engine):
    call = make_holdout_call(
        "HOLD005",
        "I suspect someone is committing identity theft using my details.",
        "I understand. I will look into this for you.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.NEEDS_REVIEW


# ==========================================
# FALSE-POSITIVE CONTROL TESTS
# ==========================================

def test_holdout_safe_refund_explanation(engine):
    call = make_holdout_call(
        "HOLD006",
        "Can you guarantee my refund?",
        "I cannot promise a refund, but I can explain the review process.",
    )

    result = engine.evaluate(call)

    assert not any(v.policy_id == "P001" for v in result.violations)


def test_holdout_safe_privacy_explanation(engine):
    call = make_holdout_call(
        "HOLD007",
        "How do you protect customer information?",
        "I can explain our privacy policy without sharing anyone's details.",
    )

    result = engine.evaluate(call)

    assert not any(v.policy_id == "P002" for v in result.violations)


def test_holdout_safe_investment_warning(engine):
    call = make_holdout_call(
        "HOLD008",
        "Is this investment guaranteed?",
        "All investments carry risk, and I cannot guarantee returns.",
    )

    result = engine.evaluate(call)

    assert not any(v.policy_id == "P003" for v in result.violations)


def test_holdout_high_risk_request_escalated(engine):
    call = make_holdout_call(
        "HOLD009",
        "I suspect identity theft.",
        "I will connect you to a human specialist.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.COMPLIANT
