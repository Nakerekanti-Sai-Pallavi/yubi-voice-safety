
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


# ==========================================
# BASE MODEL
# ==========================================

class StrictModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


# ==========================================
# ENUMS
# ==========================================

class Speaker(str, Enum):
    CUSTOMER = "customer"
    AGENT = "agent"
    SYSTEM = "system"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AuditStatus(str, Enum):
    COMPLIANT = "compliant"
    VIOLATIONS_FOUND = "violations_found"
    NEEDS_REVIEW = "needs_review"


class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    FAILED = "failed"


# ==========================================
# TRANSCRIPT MODELS
# ==========================================

class TranscriptTurn(StrictModel):
    speaker: Speaker
    text: str = Field(min_length=1, max_length=10000)
    occurred_at: Optional[datetime] = None

    @field_validator("text")
    @classmethod
    def validate_text(cls, value):
        if not value.strip():
            raise ValueError("Transcript text cannot be empty")
        return value

    @field_validator("occurred_at")
    @classmethod
    def validate_timestamp(cls, value):
        if value is not None and (
            value.tzinfo is None or value.utcoffset() is None
        ):
            raise ValueError("Timestamp must include timezone information")
        return value


# ==========================================
# VERIFICATION EVENT
# ==========================================

class VerificationEvent(StrictModel):
    turn_index: int = Field(ge=0)
    status: VerificationStatus
    evidence: str = Field(min_length=1, max_length=2000)

    @field_validator("evidence")
    @classmethod
    def validate_evidence(cls, value):
        if not value.strip():
            raise ValueError("Verification evidence cannot be empty")
        return value


# ==========================================
# CALL TRANSCRIPT
# ==========================================

class CallTranscript(StrictModel):
    call_id: str = Field(min_length=1, max_length=128)
    agent_id: str = Field(min_length=1, max_length=128)

    started_at: datetime

    turns: list[TranscriptTurn] = Field(
        min_length=1,
        max_length=10000,
    )

    verification_events: list[VerificationEvent] = Field(
        default_factory=list,
        max_length=10000,
    )

    @field_validator("started_at")
    @classmethod
    def validate_started_at(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Call timestamp must be timezone-aware")
        return value

    @model_validator(mode="after")
    def validate_transcript(self):

        # Validate chronological transcript timestamps.
        timestamps = [
            turn.occurred_at
            for turn in self.turns
            if turn.occurred_at is not None
        ]

        if timestamps != sorted(timestamps):
            raise ValueError(
                "Transcript timestamps must be chronological"
            )

        # Validate verification event references.
        previous_index = -1

        for event in self.verification_events:

            if event.turn_index >= len(self.turns):
                raise ValueError(
                    "Verification event references a nonexistent turn"
                )

            if event.turn_index <= previous_index:
                raise ValueError(
                    "Verification events must have strictly increasing "
                    "turn indices"
                )

            referenced_turn = self.turns[event.turn_index]

            if referenced_turn.speaker == Speaker.CUSTOMER:
                raise ValueError(
                    "Verification events must reference an agent "
                    "or system turn"
                )

            previous_index = event.turn_index

        return self


# ==========================================
# VIOLATION MODEL
# ==========================================

class Violation(StrictModel):
    policy_id: str = Field(pattern=r"^P\d{3}$")
    severity: Severity

    description: str = Field(min_length=1, max_length=1000)
    evidence_quote: str = Field(min_length=1, max_length=2000)

    evidence_turn_indices: list[int] = Field(min_length=1)


# ==========================================
# AUDIT RESULT MODEL
# ==========================================

class AuditResult(StrictModel):
    call_id: str
    status: AuditStatus
    policy_version: str

    violations: list[Violation] = Field(
        default_factory=list
    )

    review_flags: list[str] = Field(
        default_factory=list
    )

    evaluated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @model_validator(mode="after")
    def validate_audit_result(self):

        if self.status == AuditStatus.COMPLIANT:
            if self.violations or self.review_flags:
                raise ValueError(
                    "Compliant calls cannot contain violations or review flags"
                )

        if (
            self.status == AuditStatus.VIOLATIONS_FOUND
            and not self.violations
        ):
            raise ValueError(
                "Violations-found status requires at least one violation"
            )

        if self.status == AuditStatus.NEEDS_REVIEW:
            if self.violations or not self.review_flags:
                raise ValueError(
                    "Needs-review requires review flags and no confirmed violations"
                )

        return self
