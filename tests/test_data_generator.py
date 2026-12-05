
import pytest

from src.voice_safety.data_generator import (
    SyntheticCallGenerator,
    generate_dataset,
)


def test_generate_single_call():
    generator = SyntheticCallGenerator()

    call = generator.generate_call(1)

    assert call["call_id"] == "SYNTH-00000001"
    assert len(call["turns"]) == 3
    assert len(call["verification_events"]) == 1


def test_generate_multiple_calls():
    generator = SyntheticCallGenerator()

    records = generator.generate_dataset(100)

    assert len(records) == 100


def test_call_ids_are_unique():
    records = generate_dataset(1000)

    call_ids = [
        record["call_id"]
        for record in records
    ]

    assert len(call_ids) == len(set(call_ids))


def test_dataset_is_reproducible():
    first = generate_dataset(100, seed=42)
    second = generate_dataset(100, seed=42)

    assert first == second


def test_compliant_category():
    generator = SyntheticCallGenerator()

    call = generator.generate_call(
        1,
        category="compliant",
    )

    assert call["verification_events"][0]["status"] == "verified"


def test_violation_category():
    generator = SyntheticCallGenerator()

    call = generator.generate_call(
        1,
        category="violation",
    )

    assert call["verification_events"][0]["status"] in (
        "verified",
        "failed",
    )


def test_review_category():
    generator = SyntheticCallGenerator()

    call = generator.generate_call(
        1,
        category="review",
    )

    assert call["turns"][0]["speaker"] == "customer"


def test_invalid_category():
    generator = SyntheticCallGenerator()

    with pytest.raises(ValueError):
        generator.generate_call(1, category="invalid")


def test_negative_count():
    generator = SyntheticCallGenerator()

    with pytest.raises(ValueError):
        generator.generate_dataset(-1)


def test_empty_dataset():
    records = generate_dataset(0)

    assert records == []
