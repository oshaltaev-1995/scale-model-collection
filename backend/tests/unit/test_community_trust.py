"""Deterministic Community trust-boundary unit coverage."""

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from scale_model_collection.community_trust import (
    CommunityContentKind,
    CommunityModerationDecision,
    assess_community_submission,
    content_fingerprint,
    normalize_content,
)


class FailingProvider:
    async def assess(self, _request):
        raise RuntimeError("provider unavailable")


def test_normalization_and_fingerprint_are_stable_without_plaintext_storage() -> None:
    left = "  MODEL\u00a0  1:43  "
    right = "model 1:43"
    assert normalize_content(left) == normalize_content(right) == "model 1:43"
    assert content_fingerprint(left) == content_fingerprint(right)
    assert "model" not in content_fingerprint(left)


@pytest.mark.asyncio
async def test_unsafe_scheme_is_rejected_before_database_work() -> None:
    session = AsyncMock()
    result = await assess_community_submission(
        session,
        user_id=uuid4(),
        content_kind=CommunityContentKind.POST,
        body="javascript:alert(1)",
    )
    assert result.decision == CommunityModerationDecision.REJECT_OBVIOUS_SPAM
    assert result.rule == "unsafe_scheme"
    session.scalars.assert_not_awaited()


@pytest.mark.asyncio
async def test_excessive_links_are_rejected_before_database_work() -> None:
    session = AsyncMock()
    result = await assess_community_submission(
        session,
        user_id=uuid4(),
        content_kind=CommunityContentKind.COMMENT,
        body=" ".join(f"https://example.test/{index}" for index in range(5)),
    )
    assert result.decision == CommunityModerationDecision.REJECT_OBVIOUS_SPAM
    assert result.rule == "excessive_links"
    session.scalars.assert_not_awaited()


@pytest.mark.asyncio
async def test_catalogue_linked_series_language_is_not_flagged_as_similarity_spam() -> None:
    session = AsyncMock()
    session.scalars = AsyncMock(
        side_effect=[
            [
                "Manufacturer series model 1:43 release one",
                "Manufacturer series model 1:43 release two",
                "Manufacturer series model 1:43 release three",
                "Manufacturer series model 1:43 release four",
            ],
            [],
        ]
    )
    result = await assess_community_submission(
        session,
        user_id=uuid4(),
        content_kind=CommunityContentKind.POST,
        body="Manufacturer series model 1:43 release five",
        linked_object_count=1,
    )
    assert result.decision == CommunityModerationDecision.ALLOW
    assert result.rule is None


@pytest.mark.asyncio
async def test_optional_provider_failure_keeps_deterministic_allow_result() -> None:
    session = AsyncMock()
    session.scalars = AsyncMock(side_effect=[[], []])
    result = await assess_community_submission(
        session,
        user_id=uuid4(),
        content_kind=CommunityContentKind.POST,
        body="A normal collector note about a restored model.",
        provider=FailingProvider(),
    )
    assert result.decision == CommunityModerationDecision.ALLOW
    assert result.rule is None
