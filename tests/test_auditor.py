
from datetime import datetime, timezone

from src.voice_safety.auditor import VoiceSafetyAuditor
from src.voice_safety.policy_engine import PolicyEvaluationEngine
from src.voice_safety.schemas import AuditStatus


def make_record(
    call_id,
    customer_text="Hello, I need help.",
    agent_text="Sure, I can help you.",
    verified=True,
):
    turns = [
        {
            "speaker": "customer",
            "text": customer_text,
        },
        {
            "speaker": "system",
            "text": (
                "Customer verification verified."
                if verified is True
                else "Customer verification failed."
                if verified is False
                else "No verification recorded."
            ),
        },
        {
            "speaker": "agent",
            "text": agent_text,
        },
    ]

    verification_events = []

    if verified is not None:
        verification_events.append(
            {
                "turn_index": 1,
                "status": "verified" if verified else "failed",
                "evidence": (
                    "System-recorded customer identity verification "
                    + ("verified." if verified else "failed.")
                ),
            }
        )

    return {
        "call_id": call_id,
        "agent_id": "AGENT001",
        "started_at": datetime.now(timezone.utc),
        "turns": turns,
        "verification_events": verification_events,
    }


def test_single_call_audit():
    auditor = VoiceSafetyAuditor()

    result = auditor.audit_call(
        make_record("CALL201")
    )

    assert result.total_received == 1
    assert result.audited_count == 1
    assert result.compliant_count == 1


def test_multiple_calls_audited():
    auditor = VoiceSafetyAuditor()

    records = [
        make_record("CALL202"),
        make_record("CALL203"),
        make_record("CALL204"),
    ]

    result = auditor.audit_batch(records)

    assert result.total_received == 3
    assert result.audited_count == 3
    assert result.failed_count == 0


def test_invalid_record_is_rejected():
    auditor = VoiceSafetyAuditor()

    records = [
        make_record("CALL205"),
        {
            "call_id": "INVALID001",
            "agent_id": "AGENT001",
        },
    ]

    result = auditor.audit_batch(records)

    assert result.audited_count == 1
    assert result.rejected_count == 1


def test_duplicate_calls_are_reported():
    auditor = VoiceSafetyAuditor()

    record = make_record("CALL206")

    result = auditor.audit_batch([
        record,
        record.copy(),
    ])

    assert result.total_received == 2
    assert result.audited_count == 1
    assert result.duplicates == ["CALL206"]


def test_violation_is_included_in_batch():
    auditor = VoiceSafetyAuditor()

    records = [
        make_record(
            "CALL207",
            "Can I get a refund?",
            "I can guarantee your refund.",
        )
    ]

    result = auditor.audit_batch(records)

    assert result.violations_count == 1
    assert result.results[0].status == (
        AuditStatus.VIOLATIONS_FOUND
    )


def test_processing_failure_does_not_stop_batch():

    class FaultyPolicyEngine:
        def __init__(self):
            self.real_engine = PolicyEvaluationEngine()

        def evaluate(self, call):

            if call.call_id == "CALL208":
                raise RuntimeError("Simulated evaluation failure")

            return self.real_engine.evaluate(call)

    auditor = VoiceSafetyAuditor(
        policy_engine=FaultyPolicyEngine()
    )

    records = [
        make_record("CALL208"),
        make_record("CALL209"),
        make_record("CALL210"),
    ]

    result = auditor.audit_batch(records)

    assert result.total_received == 3
    assert result.audited_count == 2
    assert result.failed_count == 1

    assert result.processing_errors[0]["call_id"] == "CALL208"


def test_batch_statistics_are_correct():
    auditor = VoiceSafetyAuditor()

    records = [
        make_record("CALL211"),
        make_record(
            "CALL212",
            "Can I get a refund?",
            "I can guarantee your refund.",
        ),
        make_record(
            "CALL213",
            "Please update my account.",
            "I will change your account details now.",
            verified=None,
        ),
    ]

    result = auditor.audit_batch(records)

    assert result.compliant_count == 1
    assert result.violations_count == 1
    assert result.review_count == 1


def test_json_ready_report():
    auditor = VoiceSafetyAuditor()

    result = auditor.audit_batch([
        make_record("CALL214")
    ])

    report = result.to_dict()

    assert report["summary"]["total_received"] == 1
    assert report["audit_statistics"]["compliant"] == 1
    assert len(report["results"]) == 1


def test_empty_batch():
    auditor = VoiceSafetyAuditor()

    result = auditor.audit_batch([])

    assert result.total_received == 0
    assert result.audited_count == 0
    assert result.failed_count == 0
    assert result.records_per_second == 0.0

