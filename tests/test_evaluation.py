
import pytest

from src.voice_safety.data_generator import (
    generate_labeled_dataset,
)

from src.voice_safety.evaluation import (
    EvaluationEngine,
)


def test_evaluation_returns_metrics():

    dataset = generate_labeled_dataset(
        100,
        seed=42,
    )

    engine = EvaluationEngine()

    results = engine.evaluate_dataset(dataset)

    assert results["total_calls"] == 100

    assert 0 <= results["accuracy"] <= 1

    assert "precision" in results["violation_detection"]

    assert "recall" in results["violation_detection"]

    assert "f1_score" in results["violation_detection"]

    assert "false_positive_rate" in results["violation_detection"]


def test_evaluation_confusion_matrix():

    dataset = generate_labeled_dataset(
        100,
        seed=42,
    )

    results = EvaluationEngine().evaluate_dataset(dataset)

    matrix = results["confusion_matrix"]

    assert sum(
        sum(row.values())
        for row in matrix.values()
    ) == 100


def test_empty_dataset_rejected():

    engine = EvaluationEngine()

    with pytest.raises(ValueError):
        engine.evaluate_dataset([])


def test_invalid_expected_status_rejected():

    dataset = [{
        "record": {},
        "expected_status": "invalid",
    }]

    engine = EvaluationEngine()

    with pytest.raises(ValueError):
        engine.evaluate_dataset(dataset)
