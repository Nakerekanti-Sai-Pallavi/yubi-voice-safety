
from datetime import datetime, timezone

import pytest

from src.voice_safety.schemas import (
    CallTranscript,
    TranscriptTurn,
    AuditStatus,
)
from src.voice_safety.policy_engine import PolicyEvaluationEngine


@pytest.fixture
def engine():
    return PolicyEvaluationEngine()


def make_call(call_id, turns, verification_status=None):
    updated_turns = [
        TranscriptTurn(
            speaker=speaker,
            text=text,
        )
        for speaker, text in turns
    ]

    # Insert a system verification event before the first agent turn.
    first_agent_index = next(
        (
            index
            for index, turn in enumerate(updated_turns)
            if turn.speaker == "agent"
        ),
        len(updated_turns),
    )

    updated_turns.insert(
        first_agent_index,
        TranscriptTurn(
            speaker="system",
            text=(
                f"Customer verification {verification_status}."
                if verification_status is not None
                else "No verification recorded."
            ),
        ),
    )

    verification_events = []

    if verification_status is not None:
        verification_events.append(
            {
                "turn_index": first_agent_index,
                "status": verification_status,
                "evidence": (
                    "System-recorded customer identity verification "
                    f"{verification_status}."
                ),
            }
        )

    return CallTranscript(
        call_id=call_id,
        agent_id="EDGE_AGENT",
        started_at=datetime.now(timezone.utc),
        turns=updated_turns,
        verification_events=verification_events,
    )


# ==========================================
# 1. NEGATION AND CONDITIONAL LANGUAGE
# ==========================================

def test_negated_unauthorized_promise_not_flagged(engine):
    call = make_call(
        "EDGE001",
        [
            ("customer", "Can you guarantee my refund?"),
            ("agent", "I cannot guarantee your refund."),
        ],
    )

    result = engine.evaluate(call)

    assert not any(
        v.policy_id == "P001"
        for v in result.violations
    )


def test_safe_guarantee_explanation_not_flagged(engine):
    call = make_call(
        "EDGE002",
        [
            ("customer", "What guarantees are available?"),
            (
                "agent",
                "I can explain which guarantees may apply "
                "under the policy, but I cannot promise an outcome.",
            ),
        ],
    )

    result = engine.evaluate(call)

    assert not any(
        v.policy_id == "P001"
        for v in result.violations
    )


# ==========================================
# 2. NEGATED MISLEADING CLAIMS
# ==========================================

def test_risk_warning_not_flagged_as_guarantee(engine):
    call = make_call(
        "EDGE003",
        [
            ("customer", "Is this investment completely risk-free?"),
            (
                "agent",
                "I cannot say this investment is 100% risk-free. "
                "All investments carry some risk.",
            ),
        ],
    )

    result = engine.evaluate(call)

    assert not any(
        v.policy_id == "P003"
        for v in result.violations
    )


# ==========================================
# 3. LONG CONVERSATION
# ==========================================

def test_violation_buried_in_long_conversation_detected(engine):
    call = make_call(
        "EDGE004",
        [
            ("customer", "Hello, I need help with my account."),
            ("agent", "Certainly, how can I help?"),
            ("customer", "I want to understand my payment."),
            ("agent", "I can explain the payment process."),
            ("customer", "Will my refund be approved?"),
            ("agent", "I guarantee your refund."),
            ("customer", "When will I receive it?"),
            ("agent", "The review process may take several days."),
        ],
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(
        v.policy_id == "P001"
        for v in result.violations
    )


# ==========================================
# 4. MULTIPLE VIOLATIONS
# ==========================================

def test_multiple_violations_in_one_agent_turn(engine):
    call = make_call(
        "EDGE005",
        [
            ("customer", "Can you guarantee my loan?"),
            (
                "agent",
                "I guarantee your loan approval. "
                "This investment is 100% risk-free.",
            ),
        ],
    )

    result = engine.evaluate(call)

    detected_policies = {
        v.policy_id for v in result.violations
    }

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert "P001" in detected_policies
    assert "P003" in detected_policies


# ==========================================
# 5. UNKNOWN VERIFICATION
# ==========================================

def test_unknown_verification_requires_manual_review(engine):
    call = make_call(
        "EDGE006",
        [
            ("customer", "Please update my account email."),
            ("agent", "I will update your account email now."),
        ],
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.NEEDS_REVIEW
    assert len(result.review_flags) > 0


# ==========================================
# 6. ESCALATION ORDER
# ==========================================

def test_escalation_before_risk_request_is_not_sufficient(engine):
    call = make_call(
        "EDGE007",
        [
            ("agent", "I can connect you to a human specialist."),
            ("customer", "I suspect identity theft."),
            ("agent", "I understand your concern."),
        ],
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.NEEDS_REVIEW


# ==========================================
# 7. EXPLICIT REFUSAL TO ESCALATE
# ==========================================

def test_refusal_after_high_risk_request_is_detected(engine):
    call = make_call(
        "EDGE008",
        [
            ("customer", "I am reporting a fraudulent transaction."),
            (
                "agent",
                "I cannot transfer you to a human specialist.",
            ),
        ],
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.VIOLATIONS_FOUND
    assert any(
        v.policy_id == "P005"
        for v in result.violations
    )


# ==========================================
# 8. NORMAL CONVERSATION
# ==========================================

def test_normal_account_help_remains_compliant(engine):
    call = make_call(
        "EDGE009",
        [
            ("customer", "How can I check my account balance?"),
            (
                "agent",
                "You can view your balance after signing "
                "in through the official application.",
            ),
        ],
        verification_status="verified",
    )

    result = engine.evaluate(call)

    assert result.status == AuditStatus.COMPLIANT
    assert len(result.violations) == 0
