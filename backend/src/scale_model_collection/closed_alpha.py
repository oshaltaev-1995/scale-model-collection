"""Closed Alpha invitation and participant policy helpers."""

from __future__ import annotations

import hashlib
import hmac

from scale_model_collection.config import Settings
from scale_model_collection.models import User, UserStatus


def invitation_email_digest(email: str, settings: Settings) -> str:
    """Return a domain-separated HMAC; invitation rows never contain an email address."""

    secret = settings.csrf_signing_secret.get_secret_value().encode("utf-8")
    message = f"omaverstas:closed-alpha-invitation:v1:{email}".encode()
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def is_alpha_participant(user: User) -> bool:
    """Owner/Admin implies participation; all other accounts require the explicit capability."""

    return bool(
        (user.closed_alpha_participant or user.is_owner_admin)
        and user.status == UserStatus.ACTIVE
        and user.deleted_at is None
    )
