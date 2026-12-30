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


@pytest.mark.asyncio
async def test_repeated_outbound_pitch_goes_to_review_even_with_catalogue_links() -> None:
    session = AsyncMock()
    text = "Скидка только сегодня. Закажите доставку по ссылке прямо сейчас! "
    session.scalars = AsyncMock(
        side_effect=[
            [
                text + "https://shop.example/first",
                text + "https://www.shop.example/second?campaign=45",
            ],
            [],
        ]
    )
    assessment = await assess_community_submission(
        session,
        user_id=uuid4(),
        content_kind=CommunityContentKind.POST,
        body=text + "https://shop.example/third",
        linked_object_count=1,
    )
    assert assessment.decision == CommunityModerationDecision.REVIEW
    assert assessment.rule == "repeated_link_campaign"


@pytest.mark.asyncio
async def test_shared_reference_host_is_not_enough_for_review() -> None:
    session = AsyncMock()
    session.scalars = AsyncMock(
        side_effect=[
            [
                "Как отличить ранний выпуск по рисунку коробки https://museum.example/1",
                "Нашёл на выставке редкую модель, вот ссылка на фото https://museum.example/2",
            ],
            [],
        ]
    )
    result = await assess_community_submission(
        session,
        user_id=uuid4(),
        content_kind=CommunityContentKind.POST,
        body="У этой модели были разные варианты задних фонарей https://museum.example/3",
    )
    assert result.decision == CommunityModerationDecision.ALLOW


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("text", "urls"),
    [
        ("Спасибо за фото!", ["www.club.example/1", "www.club.example/2", "www.club.example/3"]),
        (
            "Нашёл ещё один снимок днища в архиве",
            ["https://a.example/1", "https://b.example/2", "https://a.example/3"],
        ),
        (
            "Нашёл ещё один снимок днища в архиве",
            ["https://[bad", "www....", "https://..."],
        ),
    ],
)
async def test_campaign_requires_repeated_wording_and_one_common_site(
    text: str, urls: list[str]
) -> None:
    session = AsyncMock()
    session.scalars = AsyncMock(side_effect=[[f"{text} {url}" for url in urls[:2]], []])
    assessment = await assess_community_submission(
        session,
        user_id=uuid4(),
        content_kind=CommunityContentKind.COMMENT,
        target_post_id=uuid4(),
        body=f"{text} {urls[2]}",
    )
    assert assessment.decision == CommunityModerationDecision.ALLOW
