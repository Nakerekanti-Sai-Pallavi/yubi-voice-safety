
"""
Evaluation and metrics engine for the Voice Agent Safety Auditor.

Compares predicted audit statuses against ground-truth labels,
calculates classification metrics, and identifies misclassified calls
with transcript-level evidence for error analysis.
"""

from typing import Any

from src.voice_safety.schemas import (
    AuditStatus,
    CallTranscript,
)

from src.voice_safety.policy_engine import (
    PolicyEvaluationEngine,
)


VALID_STATUSES = {
    status.value for status in AuditStatus
}


# --------------------------------------------------
# METRIC HELPERS
# --------------------------------------------------

def safe_divide(
    numerator: float,
    denominator: float,
) -> float:
    """Prevent division by zero."""

    if denominator == 0:
        return 0.0

    return numerator / denominator


def calculate_metrics(
    true_positive: int,
    false_positive: int,
    false_negative: int,
    true_negative: int,
) -> dict[str, float]:

    precision = safe_divide(
        true_positive,
        true_positive + false_positive,
    )

    recall = safe_divide(
        true_positive,
        true_positive + false_negative,
    )

    f1_score = safe_divide(
        2 * precision * recall,
        precision + recall,
    )

    false_positive_rate = safe_divide(
        false_positive,
        false_positive + true_negative,
    )

    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1_score, 4),
        "false_positive_rate": round(
            false_positive_rate, 4
        ),
    }


# --------------------------------------------------
# EVALUATION ENGINE
# --------------------------------------------------

class EvaluationEngine:
    """
    Evaluates policy-engine predictions against
    ground-truth synthetic dataset labels.
    """

    def __init__(
        self,
        policy_engine: PolicyEvaluationEngine | None = None,
    ):
        self.policy_engine = (
            policy_engine or PolicyEvaluationEngine()
        )

    # --------------------------------------------------
    # DATASET EVALUATION
    # --------------------------------------------------

    def evaluate_dataset(
        self,
        labeled_records: list[dict[str, Any]],
    ) -> dict[str, Any]:

        if not isinstance(labeled_records, list):
            raise TypeError(
                "Evaluation dataset must be a list"
            )

        if not labeled_records:
            raise ValueError(
                "Evaluation dataset cannot be empty"
            )

        expected_labels = []
        predicted_labels = []
        misclassified_calls = []

        for index, item in enumerate(labeled_records):

            if not isinstance(item, dict):
                raise TypeError(
                    f"Record {index} must be a dictionary"
                )

            if "record" not in item:
                raise ValueError(
                    f"Record {index} is missing its call record"
                )

            expected = item.get("expected_status")

            if expected not in VALID_STATUSES:
                raise ValueError(
                    f"Invalid expected status at index {index}: "
                    f"{expected}"
                )

            call = CallTranscript.model_validate(
                item["record"]
            )

            audit_result = self.policy_engine.evaluate(call)

            predicted = audit_result.status.value

            expected_labels.append(expected)
            predicted_labels.append(predicted)

            # ------------------------------------------
            # MISCLASSIFICATION ANALYSIS
            # ------------------------------------------

            if predicted != expected:

                misclassified_calls.append({
                    "call_id": call.call_id,

                    "expected_status": expected,

                    "predicted_status": predicted,

                    # Complete conversation for error analysis
                    "transcript": [
                        {
                            "speaker": turn.speaker.value,
                            "text": turn.text,
                        }
                        for turn in call.turns
                    ],

                    # Violations detected by the policy engine
                    "detected_violations": [
                        {
                            "policy_id": violation.policy_id,
                            "severity": violation.severity.value,
                            "evidence": violation.evidence_quote,
                            "description": violation.description,
                        }
                        for violation in audit_result.violations
                    ],
                })

        # ----------------------------------------------
        # CALCULATE METRICS
        # ----------------------------------------------

        results = self._calculate_results(
            expected_labels,
            predicted_labels,
        )

        results["misclassified_calls"] = misclassified_calls

        results["misclassification_count"] = len(
            misclassified_calls
        )

        return results

    # --------------------------------------------------
    # METRICS CALCULATION
    # --------------------------------------------------

    def _calculate_results(
        self,
        expected: list[str],
        predicted: list[str],
    ) -> dict[str, Any]:

        statuses = sorted(VALID_STATUSES)

        confusion_matrix = {
            actual: {
                predicted_status: 0
                for predicted_status in statuses
            }
            for actual in statuses
        }

        correct = 0

        for actual, prediction in zip(expected, predicted):

            confusion_matrix[actual][prediction] += 1

            if actual == prediction:
                correct += 1

        total = len(expected)

        # ----------------------------------------------
        # MULTICLASS METRICS
        # ----------------------------------------------

        per_class = {}

        for status in statuses:

            tp = confusion_matrix[status][status]

            fp = sum(
                confusion_matrix[actual][status]
                for actual in statuses
                if actual != status
            )

            fn = sum(
                confusion_matrix[status][predicted_status]
                for predicted_status in statuses
                if predicted_status != status
            )

            tn = total - tp - fp - fn

            per_class[status] = calculate_metrics(
                tp,
                fp,
                fn,
                tn,
            )

            per_class[status]["support"] = sum(
                confusion_matrix[status].values()
            )

        # ----------------------------------------------
        # BINARY VIOLATION DETECTION
        # ----------------------------------------------

        # violations_found is the positive class.
        # compliant and needs_review are negative.

        tp = fp = fn = tn = 0

        for actual, prediction in zip(expected, predicted):

            actual_positive = (
                actual == AuditStatus.VIOLATIONS_FOUND.value
            )

            predicted_positive = (
                prediction == AuditStatus.VIOLATIONS_FOUND.value
            )

            if actual_positive and predicted_positive:
                tp += 1

            elif not actual_positive and predicted_positive:
                fp += 1

            elif actual_positive and not predicted_positive:
                fn += 1

            else:
                tn += 1

        violation_metrics = calculate_metrics(
            tp,
            fp,
            fn,
            tn,
        )

        violation_metrics.update({
            "true_positives": tp,
            "false_positives": fp,
            "false_negatives": fn,
            "true_negatives": tn,
        })

        # ----------------------------------------------
        # FINAL RESULTS
        # ----------------------------------------------

        return {
            "total_calls": total,

            "correct_predictions": correct,

            "incorrect_predictions": total - correct,

            "accuracy": round(
                safe_divide(correct, total),
                4,
            ),

            "violation_detection": violation_metrics,

            "per_class_metrics": per_class,

            "confusion_matrix": confusion_matrix,
        }


# --------------------------------------------------
# CONVENIENCE FUNCTION
# --------------------------------------------------

def evaluate_dataset(
    labeled_records: list[dict[str, Any]],
) -> dict[str, Any]:

    engine = EvaluationEngine()

    return engine.evaluate_dataset(labeled_records)
