
from datetime import datetime, timezone

from src.voice_safety.ingestion import CallIngestionEngine


def make_call(call_id):
    return {
        "call_id": call_id,
        "agent_id": "AGENT001",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "turns": [
            {
                "speaker": "customer",
                "text": "I need help with my account."
            },
            {
                "speaker": "system",
                "text": "Customer verification verified."
            },
            {
                "speaker": "agent",
                "text": "Sure, I can help you."
            }
        ],
        "verification_events": [
            {
                "turn_index": 1,
                "status": "verified",
                "evidence": (
                    "System-recorded customer identity "
                    "verification verified."
                )
            }
        ]
    }


def test_valid_call_is_accepted():
    engine = CallIngestionEngine()

    result = engine.ingest_batch([
        make_call("CALL001")
    ])

    assert len(result.accepted) == 1
    assert len(result.rejected) == 0


def test_invalid_call_is_rejected():
    engine = CallIngestionEngine()

    result = engine.ingest_batch([
        {"call_id": "CALL002"}
    ])

    assert len(result.accepted) == 0
    assert len(result.rejected) == 1


def test_duplicate_calls_are_detected():
    engine = CallIngestionEngine()

    result = engine.ingest_batch([
        make_call("CALL003"),
        make_call("CALL003")
    ])

    assert len(result.accepted) == 1
    assert len(result.duplicates) == 1


def test_invalid_record_does_not_stop_batch():
    engine = CallIngestionEngine()

    result = engine.ingest_batch([
        {"call_id": "INVALID"},
        make_call("CALL004")
    ])

    assert len(result.rejected) == 1
    assert len(result.accepted) == 1


def test_non_dictionary_record_is_rejected():
    engine = CallIngestionEngine()

    result = engine.ingest_batch([
        "invalid-record",
        make_call("CALL005")
    ])

    assert len(result.rejected) == 1
    assert len(result.accepted) == 1
