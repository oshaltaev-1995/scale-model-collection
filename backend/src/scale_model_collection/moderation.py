"""Narrow community-moderation capability policy."""

from scale_model_collection.models import User, UserStatus


def can_moderate_community(user: User) -> bool:
    """Return the live, account-scoped community moderation capability."""

    return bool(
        (user.is_community_moderator or user.is_owner_admin)
        and user.status == UserStatus.ACTIVE
        and user.deleted_at is None
    )
