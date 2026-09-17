"""P6.7 community-moderation capability policy tests."""

from datetime import datetime
from uuid import uuid4

import pytest
from fastapi import HTTPException

from scale_model_collection.api.moderation_auth import enforce_community_moderator
from scale_model_collection.auth import AuthenticatedContext
from scale_model_collection.models import Session, User, UserStatus
from scale_model_collection.moderation import can_moderate_community


def _user(*, reviewer: bool = False, moderator: bool = False) -> User:
    return User(
        id=uuid4(),
        default_collection_id=uuid4(),
        email=f"{uuid4()}@example.test",
        password_hash="hash",
        preferred_locale="en",
        preferred_currency="EUR",
        status=UserStatus.ACTIVE,
        is_catalogue_reviewer=reviewer,
        is_community_moderator=moderator,
    )


@pytest.mark.parametrize(
    ("reviewer", "moderator", "expected"),
    [
        (False, False, False),
        (True, False, False),
        (False, True, True),
        (True, True, True),
    ],
)
def test_catalogue_reviewer_and_community_moderator_are_independent(
    reviewer: bool, moderator: bool, expected: bool
) -> None:
    user = _user(reviewer=reviewer, moderator=moderator)
    assert can_moderate_community(user) is expected
    assert user.is_catalogue_reviewer is reviewer


def test_effective_capability_requires_live_account_and_dependency_is_forbidden() -> None:
    user = _user(moderator=True)
    context = AuthenticatedContext(user=user, session=Session(), raw_session_token="session")
    assert enforce_community_moderator(context) is context

    user.status = UserStatus.DISABLED
    assert can_moderate_community(user) is False
    with pytest.raises(HTTPException) as error:
        enforce_community_moderator(context)
    assert error.value.status_code == 403
    assert error.value.detail == {"code": "COMMUNITY_MODERATION_FORBIDDEN"}

    user.status = UserStatus.ACTIVE
    user.deleted_at = datetime.now().astimezone()
    assert can_moderate_community(user) is False
