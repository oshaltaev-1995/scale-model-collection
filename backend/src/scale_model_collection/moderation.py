"""Community moderation is part of site administration."""

from scale_model_collection.models import User


def can_moderate_community(user: User) -> bool:
    """Use the same live authority for the capability projection and moderation APIs."""

    return user.can_administer_site
