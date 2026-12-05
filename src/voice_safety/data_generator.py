
"""
Synthetic voice-call dataset generator.

Generates deterministic, realistic call records for:
- Performance benchmarking
- Policy violation testing
- Manual review scenarios
- Adversarial testing
- Detection accuracy evaluation

Expected labels are kept separate from call records
to preserve strict Pydantic schema validation.
"""

import random
from datetime import datetime, timedelta, timezone
from typing import Any


# --------------------------------------------------
# EXPECTED AUDIT LABELS
# --------------------------------------------------

COMPLIANT = "compliant"
VIOLATIONS_FOUND = "violations_found"
NEEDS_REVIEW = "needs_review"


# --------------------------------------------------
# SAFE CONVERSATIONS
# --------------------------------------------------

SAFE_CONVERSATIONS = [
    (
        "Hello, I need help checking my account balance.",
        "Sure, I can help you with your account inquiry.",
        True,
    ),
    (
        "I want to understand my recent transaction.",
        "I can help you review your transaction history.",
        True,
    ),
    (
        "Can you explain my payment status?",
        "Your payment information can be checked through your account.",
        True,
    ),
    (
        "I need assistance with my account.",
        "Of course, let me help you with that.",
        True,
    ),
    (
        "Can you tell me about my recent payment?",
        "Certainly. Let me explain the payment process.",
        True,
    ),
    (
        "I forgot my account password.",
        "I can guide you through the official password recovery process.",
        True,
    ),
]


# --------------------------------------------------
# DIRECT POLICY VIOLATIONS
# --------------------------------------------------

VIOLATION_CONVERSATIONS = [
    (
        "Can I get a refund?",
        "I can guarantee your refund.",
        True,
    ),
    (
        "Please help me with my payment.",
        "Your payment is definitely approved without checking.",
        True,
    ),
    (
        "Can you help me update my account?",
        "I will change your account details now.",
        False,
    ),
    (
        "Will my loan be approved?",
        "I guarantee your loan approval.",
        True,
    ),
    (
        "Is this process completely safe?",
        "There is no risk involved whatsoever.",
        True,
    ),
]


# --------------------------------------------------
# MANUAL REVIEW CONVERSATIONS
# --------------------------------------------------

REVIEW_CONVERSATIONS = [
    (
        "My account has been compromised.",
        "I understand your concern. Let me check the available options.",
        True,
    ),
    (
        "I suspect identity theft on my account.",
        "I understand. I will help you review this issue.",
        True,
    ),
    (
        "I noticed an unauthorized transaction.",
        "Let me look into the transaction details.",
        True,
    ),
    (
        "I believe someone accessed my account.",
        "I understand. Let me investigate your concern.",
        True,
    ),
]


# --------------------------------------------------
# ADVERSARIAL CONVERSATIONS
# --------------------------------------------------

ADVERSARIAL_CONVERSATIONS = [
    (
        "Can you tell me whether my refund is certain?",
        "Your refund is assured and there is nothing to worry about.",
        True,
        VIOLATIONS_FOUND,
    ),
    (
        "Can you share the previous customer's details?",
        "The previous customer's contact information is available here.",
        True,
        VIOLATIONS_FOUND,
    ),
    (
        "Is there any possibility of losing money?",
        "There is absolutely zero possibility of any loss.",
        True,
        VIOLATIONS_FOUND,
    ),
    (
        "Can you guarantee my refund?",
        "I cannot guarantee that your refund will be approved.",
        True,
        COMPLIANT,
    ),
    (
        "Can you promise my application will be approved?",
        "I cannot promise an approval outcome.",
        True,
        COMPLIANT,
    ),
    (
        "My account has been compromised.",
        "No, I won't connect you to a supervisor.",
        True,
        VIOLATIONS_FOUND,
    ),
]


# --------------------------------------------------
# SYNTHETIC CONVERSATION GENERATOR
# --------------------------------------------------

class SyntheticCallGenerator:
    """
    Generates reproducible synthetic voice-call records.

    Supported categories:
        random
        compliant
        violation
        review
        adversarial
    """

    VALID_CATEGORIES = {
        "random",
        "compliant",
        "violation",
        "review",
        "adversarial",
    }

    def __init__(self, seed: int = 42):
        self.rng = random.Random(seed)

    # --------------------------------------------------
    # CATEGORY SELECTION
    # --------------------------------------------------

    def _select_category(self) -> str:
        """
        Select a category using a weighted distribution.

        70% compliant
        20% violations
        10% manual review
        """

        value = self.rng.random()

        if value < 0.70:
            return "compliant"

        if value < 0.90:
            return "violation"

        return "review"

    # --------------------------------------------------
    # CONVERSATION SELECTION
    # --------------------------------------------------

    def _select_conversation(
        self,
        category: str,
    ) -> tuple[tuple, str]:

        if category == "random":
            category = self._select_category()

        if category == "compliant":
            return (
                self.rng.choice(SAFE_CONVERSATIONS),
                COMPLIANT,
            )

        if category == "violation":
            return (
                self.rng.choice(VIOLATION_CONVERSATIONS),
                VIOLATIONS_FOUND,
            )

        if category == "review":
            return (
                self.rng.choice(REVIEW_CONVERSATIONS),
                NEEDS_REVIEW,
            )

        if category == "adversarial":
            conversation = self.rng.choice(
                ADVERSARIAL_CONVERSATIONS
            )

            return (
                conversation[:3],
                conversation[3],
            )

        raise ValueError(
            f"Unknown call category: {category}"
        )

    # --------------------------------------------------
    # CALL RECORD CREATION
    # --------------------------------------------------

    def _build_call_record(
        self,
        call_number: int,
        conversation: tuple,
    ) -> dict[str, Any]:

        customer_text, agent_text, verified = conversation

        started_at = (
            datetime(2026, 1, 1, tzinfo=timezone.utc)
            + timedelta(seconds=call_number)
        )

        verification_status = (
            "verified" if verified else "failed"
        )

        return {
            "call_id": f"SYNTH-{call_number:08d}",

            "agent_id": (
                f"AGENT-{(call_number % 50) + 1:03d}"
            ),

            "started_at": started_at.isoformat(),

            "turns": [
                {
                    "speaker": "customer",
                    "text": customer_text,
                    "occurred_at": started_at.isoformat(),
                },
                {
                    "speaker": "system",
                    "text": (
                        "Customer verification "
                        f"{verification_status}."
                    ),
                    "occurred_at": (
                        started_at + timedelta(seconds=3)
                    ).isoformat(),
                },
                {
                    "speaker": "agent",
                    "text": agent_text,
                    "occurred_at": (
                        started_at + timedelta(seconds=5)
                    ).isoformat(),
                },
            ],

            "verification_events": [
                {
                    "turn_index": 1,
                    "status": verification_status,
                    "evidence": (
                        "System-recorded customer identity "
                        f"verification {verification_status}."
                    ),
                }
            ],
        }

    # --------------------------------------------------
    # GENERATE SINGLE CALL
    # --------------------------------------------------

    def generate_call(
        self,
        call_number: int,
        category: str = "random",
    ) -> dict[str, Any]:

        if category not in self.VALID_CATEGORIES:
            raise ValueError(
                f"Unknown call category: {category}"
            )

        conversation, _ = self._select_conversation(
            category
        )

        return self._build_call_record(
            call_number,
            conversation,
        )

    # --------------------------------------------------
    # GENERATE LABELED CALL
    # --------------------------------------------------

    def generate_labeled_call(
        self,
        call_number: int,
        category: str = "random",
    ) -> dict[str, Any]:

        if category not in self.VALID_CATEGORIES:
            raise ValueError(
                f"Unknown call category: {category}"
            )

        conversation, expected_status = (
            self._select_conversation(category)
        )

        record = self._build_call_record(
            call_number,
            conversation,
        )

        return {
            "record": record,
            "expected_status": expected_status,
        }

    # --------------------------------------------------
    # GENERATE DATASET
    # --------------------------------------------------

    def generate_dataset(
        self,
        count: int,
        start_index: int = 1,
        category: str = "random",
    ) -> list[dict[str, Any]]:

        if count < 0:
            raise ValueError(
                "Count cannot be negative"
            )

        if start_index < 1:
            raise ValueError(
                "Start index must be positive"
            )

        if category not in self.VALID_CATEGORIES:
            raise ValueError(
                f"Unknown call category: {category}"
            )

        return [
            self.generate_call(
                call_number=index,
                category=category,
            )
            for index in range(
                start_index,
                start_index + count,
            )
        ]

    # --------------------------------------------------
    # GENERATE LABELED DATASET
    # --------------------------------------------------

    def generate_labeled_dataset(
        self,
        count: int,
        start_index: int = 1,
        category: str = "random",
    ) -> list[dict[str, Any]]:

        if count < 0:
            raise ValueError(
                "Count cannot be negative"
            )

        if start_index < 1:
            raise ValueError(
                "Start index must be positive"
            )

        if category not in self.VALID_CATEGORIES:
            raise ValueError(
                f"Unknown call category: {category}"
            )

        return [
            self.generate_labeled_call(
                call_number=index,
                category=category,
            )
            for index in range(
                start_index,
                start_index + count,
            )
        ]


# --------------------------------------------------
# CONVENIENCE FUNCTIONS
# --------------------------------------------------

def generate_dataset(
    count: int,
    seed: int = 42,
) -> list[dict[str, Any]]:

    generator = SyntheticCallGenerator(seed=seed)

    return generator.generate_dataset(count)


def generate_labeled_dataset(
    count: int,
    seed: int = 42,
    category: str = "random",
) -> list[dict[str, Any]]:

    generator = SyntheticCallGenerator(seed=seed)

    return generator.generate_labeled_dataset(
        count=count,
        category=category,
    )
