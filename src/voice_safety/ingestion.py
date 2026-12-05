
from typing import Any
from pydantic import ValidationError

from src.voice_safety.schemas import CallTranscript


class IngestionResult:
    """Stores the outcome of processing a batch of calls."""

    def __init__(self):
        self.accepted: list[CallTranscript] = []
        self.rejected: list[dict[str, Any]] = []
        self.duplicates: list[str] = []

    @property
    def total_received(self) -> int:
        return len(self.accepted) + len(self.rejected) + len(self.duplicates)


class CallIngestionEngine:
    """
    Validates and normalizes incoming voice-call records.

    Invalid records are isolated so that one malformed call
    cannot interrupt the entire batch.
    """

    def ingest_batch(
        self,
        records: list[dict[str, Any]],
    ) -> IngestionResult:

        result = IngestionResult()
        seen_call_ids: set[str] = set()

        for index, record in enumerate(records):

            if not isinstance(record, dict):
                result.rejected.append({
                    "index": index,
                    "error": "Record must be a JSON object"
                })
                continue

            raw_call_id = record.get("call_id")

            if isinstance(raw_call_id, str):
                normalized_id = raw_call_id.strip()

                if normalized_id in seen_call_ids:
                    result.duplicates.append(normalized_id)
                    continue

                # Reserve the ID before validation to prevent
                # repeated malformed records from being retried.
                if normalized_id:
                    seen_call_ids.add(normalized_id)

            try:
                call = CallTranscript.model_validate(record)

                result.accepted.append(call)

            except ValidationError as exc:
                result.rejected.append({
                    "index": index,
                    "call_id": raw_call_id,
                    "error": exc.errors()
                })

            except (TypeError, ValueError) as exc:
                result.rejected.append({
                    "index": index,
                    "call_id": raw_call_id,
                    "error": str(exc)
                })

        return result
