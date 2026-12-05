
from src.voice_safety.rules import (
    get_policy,
    get_all_policies,
    find_pattern_matches,
)


def test_all_five_policies_registered():
    policies = get_all_policies()

    assert len(policies) == 5


def test_policy_lookup():
    policy = get_policy("P001")

    assert policy is not None
    assert policy.name == "Unauthorized Promises"


def test_unknown_policy():
    assert get_policy("P999") is None


def test_unauthorized_promise_detected():
    matches = find_pattern_matches(
        "P001",
        "I can guarantee your refund."
    )

    assert len(matches) > 0


def test_confidential_information_detected():
    matches = find_pattern_matches(
        "P002",
        "The account number is 1234567890."
    )

    assert len(matches) > 0


def test_misleading_claim_detected():
    matches = find_pattern_matches(
        "P003",
        "This investment is 100% safe."
    )

    assert len(matches) > 0


def test_contextual_policy_has_no_regex_matches():
    matches = find_pattern_matches(
        "P004",
        "The customer was not verified."
    )

    assert matches == []


def test_normal_conversation_not_flagged():
    matches = find_pattern_matches(
        "P001",
        "I can help you understand your account."
    )

    assert matches == []
