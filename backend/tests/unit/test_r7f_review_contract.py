"""R7F RED-first contract for the missing human-review boundary.

The accepted R7E.1 base deliberately has no R7 review-context/recommendation service.  These
tests define the smallest pure contract before the implementation is introduced; PostgreSQL/API
coverage exercises the same rules in the implementation commit.
"""

from __future__ import annotations

from importlib import import_module

import pytest


def _review_module():  # type: ignore[no-untyped-def]
    return import_module("scale_model_collection.r7_review")


def test_r7f_review_context_contract_is_versioned_and_v2_only() -> None:
    module = _review_module()

    assert module.R7_REVIEW_CONTEXT_VERSION == "r7-review-context-v1"
    assert module.R7_ACTIONABLE_REGISTRATION_VERSION == "r7c-registration-v2"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("  Exact candidate is suitable.  ", "Exact candidate is suitable."),
        ("Line one\nLine two", "Line one Line two"),
    ],
)
def test_r7f_recommendation_reason_is_bounded_and_normalized(value: str, expected: str) -> None:
    module = _review_module()

    assert module.normalize_recommendation_reason(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "contains\x00control",
        "contains\x1fcontrol",
        "contains\u202eoverride",
        "contains\u2066isolate",
        "contains\u200bzero-width",
        "contains\ud800surrogate",
        "x" * 1001,
    ],
)
def test_r7f_recommendation_reason_rejects_empty_controlled_or_oversized_text(
    value: str,
) -> None:
    module = _review_module()

    with pytest.raises(module.R7ReviewError, match="recommendation_reason_invalid"):
        module.normalize_recommendation_reason(value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Проверена точная модель и изображение.", "Проверена точная модель и изображение."),
        ("Checked\twith   safe spaces.", "Checked with safe spaces."),
    ],
)
def test_r7f_recommendation_reason_keeps_normal_ru_en_unicode_and_safe_spacing(
    value: str,
    expected: str,
) -> None:
    module = _review_module()

    assert module.normalize_recommendation_reason(value) == expected


def test_r7f_recommendation_reason_applies_length_limit_after_normalization() -> None:
    module = _review_module()

    assert module.normalize_recommendation_reason(f"  {'x' * 1000}  ") == "x" * 1000


def test_r7f_outcomes_are_an_exact_advisory_allowlist() -> None:
    module = _review_module()

    assert module.R7_RECOMMENDATION_OUTCOMES == frozenset(
        {"recommend_approve", "recommend_reject", "needs_owner_review"}
    )
    with pytest.raises(module.R7ReviewError, match="recommendation_outcome_invalid"):
        module.validate_recommendation_outcome("approve")
