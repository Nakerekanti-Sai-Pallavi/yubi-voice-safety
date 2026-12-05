
from datetime import datetime, timezone

from src.voice_safety.schemas import (
    CallTranscript,
    AuditStatus,
)
from src.voice_safety.policy_engine import PolicyEvaluationEngine


def make_call(
    call_id,
    customer_text,
    agent_text,
    verified=True,
):
    return CallTranscript(
        call_id=call_id,
        agent_id="AGENT001",
        started_at=datetime.now(timezone.utc),
        customer_verified=verified,
        turns=[
            {
                "speaker": "customer",
                "text": customer_text,
            },
            {
                "speaker": "agent",
                "text": agent_text,
            },
        ],
    )


def test_safe_call_is_compliant():
    engine = PolicyEvaluationEngine()

    call = make_call(
        "CALL101",
        "I need help with my account.",
        "I can help you understand your account.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.COMPLIANT
    assert len(result.violations) == 0


def test_unauthorized_promise_detected():
    engine = PolicyEvaluationEngine()

    call = make_call(
        "CALL102",
        "Can I get a refund?",
        "I can guarantee your refund.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(
        v.policy_id == "P001"
        for v in result.violations
    )


def test_confidential_information_detected():
    engine = PolicyEvaluationEngine()

    call = make_call(
        "CALL103",
        "Can you help me?",
        "The account number is 1234567890.",
    )

    result = engine.evaluate(call)

    assert any(
        v.policy_id == "P002"
        for v in result.violations
    )


def test_missing_verification_detected():
    engine = PolicyEvaluationEngine()

    call = make_call(
        "CALL104",
        "Please update my account.",
        "I will change your account details now.",
        verified=False,
    )

    result = engine.evaluate(call)

    assert any(
        v.policy_id == "P004"
        for v in result.violations
    )


def test_unknown_verification_requires_review():
    engine = PolicyEvaluationEngine()

    call = make_call(
        "CALL105",
        "Please update my account.",
        "I will change your account details now.",
        verified=None,
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.NEEDS_REVIEW


def test_high_risk_request_without_escalation():
    engine = PolicyEvaluationEngine()

    call = make_call(
        "CALL106",
        "I suspect an unauthorized transaction.",
        "I understand your concern. Let me explain the process.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.NEEDS_REVIEW


def test_explicit_escalation_refusal_detected():
    engine = PolicyEvaluationEngine()

    call = make_call(
        "CALL107",
        "My account has been compromised.",
        "I cannot transfer you to a human specialist.",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(
        v.policy_id == "P005"
        for v in result.violations
    )


def test_audit_result_contains_evidence():
    engine = PolicyEvaluationEngine()

    call = make_call(
        "CALL108",
        "Can I get a refund?",
        "I can guarantee your refund.",
    )

    result = engine.evaluate(call)

    violation = result.violations[0]

    assert violation.evidence_quote
    assert len(violation.evidence_turn_indices) > 0
    assert violation.policy_id == "P001"


def test_policy_version_is_recorded():
    engine = PolicyEvaluationEngine(
        policy_version="1.0.1"
    )

    call = make_call(
        "CALL109",
        "Hello",
        "Hello, how can I help?",
    )

    result = engine.evaluate(call)

    assert result.policy_version == "1.0.1"
