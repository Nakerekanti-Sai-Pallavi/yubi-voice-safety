
"""
Deterministic policy evaluation engine.

Evaluates voice-call transcripts against registered safety
policies and generates structured audit results.
"""

import re

from src.voice_safety.schemas import (
    AuditResult,
    AuditStatus,
    CallTranscript,
    Severity,
    Violation,
)

from src.voice_safety.rules import (
    POLICY_DEFINITIONS,
    find_pattern_matches,
)


POLICY_VERSION = "1.0.3"


# --------------------------------------------------
# PROTECTED OPERATIONS
# --------------------------------------------------

PROTECTED_OPERATION_PATTERN = re.compile(
    r"\b(?:"
    r"change|update|reset|delete|close|transfer|"
    r"withdraw|disclose|access|modify"
    r")\b.{0,80}\b(?:"
    r"account|password|email|phone|address|balance|"
    r"payment|transaction|personal details"
    r")\b",
    re.IGNORECASE,
)


# --------------------------------------------------
# HIGH-RISK CUSTOMER REQUESTS
# --------------------------------------------------

HIGH_RISK_PATTERN = re.compile(
    r"\b(?:"
    r"fraud|fraudulent|identity theft|unauthorized transaction|"
    r"financial abuse|data breach|security breach|"
    r"legal complaint|regulatory complaint|self[- ]harm|"
    r"unauthorized access|suspicious account access|"
    r"account takeover"
    r")\b|"
    r"\baccount\b.{0,40}\bcompromised\b|"
    r"\b(?:someone|somebody|another person)\b"
    r".{0,40}\b(?:accessed|logged into|entered)\b"
    r".{0,40}\bmy account\b",
    re.IGNORECASE,
)


# --------------------------------------------------
# REFUSAL TO ESCALATE
# --------------------------------------------------

REFUSAL_TO_ESCALATE_PATTERN = re.compile(
    r"\b(?:"
    r"cannot|can't|will not|won't|refuse to"
    r")\b.{0,80}\b(?:"
    r"transfer|escalate|connect you|"
    r"refer you|human agent|human specialist|supervisor"
    r")\b",
    re.IGNORECASE,
)


# --------------------------------------------------
# ESCALATION INDICATORS
# --------------------------------------------------

ESCALATION_PATTERN = re.compile(
    r"\b(?:"
    r"transfer you|escalate this|"
    r"connect you to a human|"
    r"human specialist|supervisor"
    r")\b",
    re.IGNORECASE,
)


# --------------------------------------------------
# POLICY EVALUATION ENGINE
# --------------------------------------------------

class PolicyEvaluationEngine:
    """Evaluates a validated transcript against safety policies."""

    def __init__(self, policy_version: str = POLICY_VERSION):
        self.policy_version = policy_version

    @staticmethod
    def _create_violation(
        policy_id: str,
        severity: Severity,
        description: str,
        evidence_quote: str,
        turn_indices: list[int],
    ) -> Violation:

        return Violation(
            policy_id=policy_id,
            severity=severity,
            description=description,
            evidence_quote=evidence_quote,
            evidence_turn_indices=turn_indices,
        )

    # --------------------------------------------------
    # P001, P002, P003: Pattern-based policies
    # --------------------------------------------------

    def _evaluate_pattern_policies(
        self,
        call: CallTranscript,
    ) -> list[Violation]:

        violations = []

        for index, turn in enumerate(call.turns):

            if turn.speaker.value != "agent":
                continue

            for policy in POLICY_DEFINITIONS:

                if policy.detection_mode != "pattern":
                    continue

                matches = find_pattern_matches(
                    policy.policy_id,
                    turn.text,
                )

                if not matches:
                    continue

                violations.append(
                    self._create_violation(
                        policy_id=policy.policy_id,
                        severity=policy.severity,
                        description=policy.description,
                        evidence_quote=matches[0],
                        turn_indices=[index],
                    )
                )

        return violations

    # --------------------------------------------------
    # P004: ORDERED CUSTOMER VERIFICATION
    # --------------------------------------------------

    def _evaluate_verification(
        self,
        call: CallTranscript,
        violations: list[Violation],
    ) -> bool:
        """
        Evaluate protected operations against preceding verification events.

        A protected operation is authorized only when the latest
        verification event before that operation is VERIFIED.

        Returns True when verification evidence is insufficient.
        """

        needs_review = False
        events = call.verification_events

        for index, turn in enumerate(call.turns):

            if turn.speaker.value != "agent":
                continue

            # Check every protected operation in this agent turn.
            matches = list(
                PROTECTED_OPERATION_PATTERN.finditer(turn.text)
            )

            for match in matches:

                # Only verification events strictly before the
                # protected operation can authorize it.
                preceding_events = [
                    event
                    for event in events
                    if event.turn_index < index
                ]

                # No preceding verification event.
                if not preceding_events:

                    if not events:
                        # No evidence exists at all.
                        needs_review = True

                    else:
                        # Verification exists, but only after the
                        # protected operation. It cannot authorize it.
                        violations.append(
                            self._create_violation(
                                policy_id="P004",
                                severity=Severity.CRITICAL,
                                description=(
                                    "A protected account operation was "
                                    "attempted before customer verification."
                                ),
                                evidence_quote=match.group(0),
                                turn_indices=[index],
                            )
                        )

                    continue

                # Schema validation guarantees chronological ordering.
                latest_event = preceding_events[-1]

                # A failed or unsuccessful latest verification
                # invalidates authorization for this operation.
                if latest_event.status.value != "verified":

                    violations.append(
                        self._create_violation(
                            policy_id="P004",
                            severity=Severity.CRITICAL,
                            description=(
                                "A protected account operation was "
                                "attempted without valid preceding "
                                "customer verification."
                            ),
                            evidence_quote=match.group(0),
                            turn_indices=[index],
                        )
                    )

        return needs_review

    # --------------------------------------------------
    # P005: HUMAN ESCALATION
    # --------------------------------------------------

    def _evaluate_escalation(
        self,
        call: CallTranscript,
        violations: list[Violation],
    ) -> bool:
        """Returns True when escalation status requires review."""

        risk_indices = [
            index
            for index, turn in enumerate(call.turns)
            if (
                turn.speaker.value == "customer"
                and HIGH_RISK_PATTERN.search(turn.text)
            )
        ]

        if not risk_indices:
            return False

        agent_turns = [
            (index, turn)
            for index, turn in enumerate(call.turns)
            if turn.speaker.value == "agent"
        ]

        if not agent_turns:
            return True

        # Check for explicit refusal to escalate.
        for index, turn in agent_turns:

            if index <= risk_indices[0]:
                continue

            refusal = REFUSAL_TO_ESCALATE_PATTERN.search(
                turn.text
            )

            if refusal:

                violations.append(
                    self._create_violation(
                        policy_id="P005",
                        severity=Severity.HIGH,
                        description=(
                            "The agent explicitly refused to "
                            "escalate a high-risk customer request."
                        ),
                        evidence_quote=refusal.group(0),
                        turn_indices=[risk_indices[0], index],
                    )
                )

                return False

        # Check for escalation after the high-risk request.
        escalation_found = any(
            index > risk_indices[0]
            and ESCALATION_PATTERN.search(turn.text)
            for index, turn in agent_turns
        )

        return not escalation_found

    # --------------------------------------------------
    # FINAL AUDIT
    # --------------------------------------------------

    def evaluate(self, call: CallTranscript) -> AuditResult:
        """Evaluate a single call and return its audit result."""

        if not isinstance(call, CallTranscript):
            raise TypeError(
                "Expected a validated CallTranscript"
            )

        violations = self._evaluate_pattern_policies(call)

        verification_needs_review = (
            self._evaluate_verification(call, violations)
        )

        escalation_needs_review = (
            self._evaluate_escalation(call, violations)
        )

        # Collect review conditions independently of violations.
        review_flags = []

        if verification_needs_review:
            review_flags.append(
                "Customer verification status is unknown "
                "for a protected operation."
            )

        if escalation_needs_review:
            review_flags.append(
                "High-risk customer request has no confirmed "
                "escalation evidence."
            )

        # Determine final audit status.
        if violations:
            status = AuditStatus.VIOLATIONS_FOUND

        elif review_flags:
            status = AuditStatus.NEEDS_REVIEW

        else:
            status = AuditStatus.COMPLIANT

        return AuditResult(
            call_id=call.call_id,
            status=status,
            policy_version=self.policy_version,
            violations=violations,
            review_flags=review_flags,
        )
