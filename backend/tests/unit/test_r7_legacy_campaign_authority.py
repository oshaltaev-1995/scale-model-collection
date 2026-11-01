"""Legacy illustration campaign authority must fail before replay or mutation."""

from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from scale_model_collection.catalogue_illustration_factory import (
    CAMPAIGN_REVIEW_ACTION,
    FactoryError,
    record_campaign_review,
)
from scale_model_collection.config import Settings


@pytest.mark.parametrize("decision", ["approved", "rejected", "retry", "deep_research_required"])
async def test_reviewer_apply_is_denied_before_replay_or_mutation(decision: str) -> None:
    reviewer_id = uuid4()
    session = AsyncMock()
    session.get.return_value = SimpleNamespace(
        id=reviewer_id,
        status="active",
        is_catalogue_reviewer=True,
        is_owner_admin=False,
    )
    session.add = MagicMock()

    with pytest.raises(FactoryError, match="apply requires an active Owner Admin"):
        await record_campaign_review(
            session,
            cast(Settings, object()),
            prototype_key="authority-probe",
            decision=decision,  # type: ignore[arg-type]
            reviewer_user_id=reviewer_id,
            campaign_id="authority-probe",
            confidence="high",
            evidence_fingerprint="a" * 64,
            reason="Reviewer apply must fail before a historical replay can be observed.",
            apply=True,
        )

    session.scalars.assert_not_awaited()
    session.scalar.assert_not_awaited()
    session.flush.assert_not_awaited()
    session.commit.assert_not_awaited()
    session.add.assert_not_called()


async def test_reviewer_preview_can_replay_existing_event_without_writes() -> None:
    reviewer_id, media_id = uuid4(), uuid4()
    session = AsyncMock()
    session.get.return_value = SimpleNamespace(
        id=reviewer_id,
        status="active",
        is_catalogue_reviewer=True,
        is_owner_admin=False,
    )
    session.scalars.return_value = [
        SimpleNamespace(
            action=CAMPAIGN_REVIEW_ACTION,
            actor_user_id=reviewer_id,
            resource_id=media_id,
            metadata_json={
                "campaign_id": "preview-probe",
                "prototype_key": "authority-probe",
                "attempt_number": 1,
                "coverage_gain": 1,
                "decision": "approved",
                "evidence_fingerprint": "a" * 64,
            },
        )
    ]
    session.add = MagicMock()

    result = await record_campaign_review(
        session,
        cast(Settings, object()),
        prototype_key="authority-probe",
        decision="approved",
        reviewer_user_id=reviewer_id,
        campaign_id="preview-probe",
        confidence="high",
        evidence_fingerprint="a" * 64,
        reason="Read-only replay preview.",
        apply=False,
    )

    assert result.already_recorded is True
    assert result.dry_run is True
    session.scalar.assert_not_awaited()
    session.flush.assert_not_awaited()
    session.commit.assert_not_awaited()
    session.add.assert_not_called()
