
"""
Central audit orchestration module.

Connects ingestion, validation, policy evaluation,
and batch-level reporting.
"""

import time
from dataclasses import dataclass, field
from typing import Any

from src.voice_safety.ingestion import CallIngestionEngine
from src.voice_safety.policy_engine import PolicyEvaluationEngine
from src.voice_safety.schemas import AuditResult, AuditStatus


@dataclass
class AuditBatchResult:
    """Aggregated outcome of auditing a batch of calls."""

    total_received: int
    accepted_count: int
    rejected: list[dict[str, Any]] = field(default_factory=list)
    duplicates: list[str] = field(default_factory=list)
    results: list[AuditResult] = field(default_factory=list)
    processing_errors: list[dict[str, Any]] = field(default_factory=list)
    duration_seconds: float = 0.0

    @property
    def audited_count(self) -> int:
        return len(self.results)

    @property
    def failed_count(self) -> int:
        return len(self.processing_errors)

    @property
    def rejected_count(self) -> int:
        return len(self.rejected)

    @property
    def compliant_count(self) -> int:
        return sum(
            result.status == AuditStatus.COMPLIANT
            for result in self.results
        )

    @property
    def violations_count(self) -> int:
        return sum(
            result.status == AuditStatus.VIOLATIONS_FOUND
            for result in self.results
        )

    @property
    def review_count(self) -> int:
        return sum(
            result.status == AuditStatus.NEEDS_REVIEW
            for result in self.results
        )

    @property
    def records_per_second(self) -> float:
        if self.duration_seconds <= 0:
            return 0.0

        return (
            self.audited_count + self.failed_count
        ) / self.duration_seconds

    def to_dict(self) -> dict[str, Any]:
        """Convert the complete batch result into JSON-ready data."""

        return {
            "summary": {
                "total_received": self.total_received,
                "accepted": self.accepted_count,
                "audited": self.audited_count,
                "rejected": self.rejected_count,
                "duplicates": len(self.duplicates),
                "processing_errors": self.failed_count,
            },
            "audit_statistics": {
                "compliant": self.compliant_count,
                "violations_found": self.violations_count,
                "needs_review": self.review_count,
            },
            "performance": {
                "duration_seconds": round(
                    self.duration_seconds, 6
                ),
                "records_per_second": round(
                    self.records_per_second, 2
                ),
            },
            "results": [
                result.model_dump(mode="json")
                for result in self.results
            ],
            "rejected": self.rejected,
            "duplicates": self.duplicates,
            "processing_errors": self.processing_errors,
        }


class VoiceSafetyAuditor:
    """
    Coordinates the complete voice-call safety audit pipeline.
    """

    def __init__(
        self,
        ingestion_engine=None,
        policy_engine=None,
    ):
        self.ingestion_engine = (
            ingestion_engine or CallIngestionEngine()
        )

        self.policy_engine = (
            policy_engine or PolicyEvaluationEngine()
        )

    def audit_batch(
        self,
        records: list[dict[str, Any]],
    ) -> AuditBatchResult:
        """
        Ingest and audit multiple calls independently.

        A failure in one call does not stop the remaining calls.
        """

        start_time = time.perf_counter()

        # Stage 1: Validate and ingest the incoming records.
        ingestion_result = self.ingestion_engine.ingest_batch(
            records
        )

        # Stage 2: Evaluate each accepted call independently.
        audit_results = []
        processing_errors = []

        for index, call in enumerate(ingestion_result.accepted):

            try:
                result = self.policy_engine.evaluate(call)

                audit_results.append(result)

            except Exception as exc:
                # Isolate individual evaluation failures.
                processing_errors.append({
                    "accepted_index": index,
                    "call_id": call.call_id,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                })

        duration = time.perf_counter() - start_time

        # Stage 3: Aggregate all processing outcomes.
        return AuditBatchResult(
            total_received=ingestion_result.total_received,
            accepted_count=len(ingestion_result.accepted),
            rejected=ingestion_result.rejected,
            duplicates=ingestion_result.duplicates,
            results=audit_results,
            processing_errors=processing_errors,
            duration_seconds=duration,
        )

    def audit_call(
        self,
        record: dict[str, Any],
    ) -> AuditBatchResult:
        """Convenience method for auditing a single raw call."""

        return self.audit_batch([record])
