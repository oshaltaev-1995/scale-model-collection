"""P4.1 public-profile validation kept separate from private account identity."""

from __future__ import annotations

import re
import unicodedata

from scale_model_collection.catalogue_provenance import safe_external_url

PUBLIC_PROFILE_HANDLE_MIN_LENGTH = 3
PUBLIC_PROFILE_HANDLE_MAX_LENGTH = 32
PUBLIC_PROFILE_DISPLAY_NAME_MAX_LENGTH = 80
PUBLIC_PROFILE_BIO_MAX_LENGTH = 500
PUBLIC_PROFILE_LOCATION_MAX_LENGTH = 100
PUBLIC_PROFILE_INTEREST_MAX_COUNT = 10
PUBLIC_PROFILE_INTEREST_MAX_LENGTH = 40
PUBLIC_PROFILE_LINK_MAX_COUNT = 5
PUBLIC_PROFILE_LINK_LABEL_MAX_LENGTH = 40

RESERVED_PUBLIC_PROFILE_HANDLES = frozenset(
    {
        "account",
        "admin",
        "analytics",
        "api",
        "assets",
        "auth",
        "catalogue",
        "collections",
        "forgot-password",
        "home",
        "items",
        "login",
        "profile",
        "register",
        "reset-password",
        "settings",
        "static",
        "transfers",
        "verify-email",
        "wishlist",
    }
)

_HANDLE_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{1,30}[a-z0-9]$")


class PublicProfileValidationError(ValueError):
    """A stable-code validation failure safe for an API response."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def normalize_public_handle(value: str) -> tuple[str, str]:
    """Preserve a safe display handle and return its global identity key."""

    normalized = unicodedata.normalize("NFKC", value).strip().casefold()
    if (
        not PUBLIC_PROFILE_HANDLE_MIN_LENGTH <= len(normalized) <= PUBLIC_PROFILE_HANDLE_MAX_LENGTH
        or not _HANDLE_PATTERN.fullmatch(normalized)
        or "--" in normalized
    ):
        raise PublicProfileValidationError("PUBLIC_PROFILE_HANDLE_INVALID")
    if normalized in RESERVED_PUBLIC_PROFILE_HANDLES:
        raise PublicProfileValidationError("PUBLIC_PROFILE_HANDLE_RESERVED")
    return normalized, normalized


def _has_disallowed_control(value: str, *, allow_newlines: bool) -> bool:
    for character in value:
        if allow_newlines and character == "\n":
            continue
        if unicodedata.category(character).startswith("C"):
            return True
    return False


def clean_profile_text(
    value: str | None,
    *,
    maximum_length: int,
    required: bool = False,
    allow_newlines: bool = False,
    error_code: str = "PUBLIC_PROFILE_FIELD_INVALID",
) -> str | None:
    if value is None:
        if required:
            raise PublicProfileValidationError(error_code)
        return None
    normalized = unicodedata.normalize("NFC", value).replace("\r\n", "\n").replace("\r", "\n")
    cleaned = normalized.strip()
    if not cleaned:
        if required:
            raise PublicProfileValidationError(error_code)
        return None
    if len(cleaned) > maximum_length or _has_disallowed_control(
        cleaned, allow_newlines=allow_newlines
    ):
        raise PublicProfileValidationError(error_code)
    return cleaned


def clean_profile_interests(values: list[str]) -> list[str]:
    if len(values) > PUBLIC_PROFILE_INTEREST_MAX_COUNT:
        raise PublicProfileValidationError("PUBLIC_PROFILE_INTERESTS_INVALID")
    result: list[str] = []
    identities: set[str] = set()
    for value in values:
        cleaned = clean_profile_text(
            value,
            maximum_length=PUBLIC_PROFILE_INTEREST_MAX_LENGTH,
            required=True,
            error_code="PUBLIC_PROFILE_INTERESTS_INVALID",
        )
        if cleaned is None:
            raise PublicProfileValidationError("PUBLIC_PROFILE_INTERESTS_INVALID")
        identity = unicodedata.normalize("NFKC", cleaned).casefold()
        if identity in identities:
            raise PublicProfileValidationError("PUBLIC_PROFILE_INTERESTS_INVALID")
        identities.add(identity)
        result.append(cleaned)
    return result


def clean_profile_links(values: list[dict[str, str]]) -> list[dict[str, str]]:
    if len(values) > PUBLIC_PROFILE_LINK_MAX_COUNT:
        raise PublicProfileValidationError("PUBLIC_PROFILE_LINKS_INVALID")
    result: list[dict[str, str]] = []
    for value in values:
        label = clean_profile_text(
            value.get("label"),
            maximum_length=PUBLIC_PROFILE_LINK_LABEL_MAX_LENGTH,
            required=True,
            error_code="PUBLIC_PROFILE_LINKS_INVALID",
        )
        url = value.get("url", "").strip()
        if label is None or safe_external_url(url) is None:
            raise PublicProfileValidationError("PUBLIC_PROFILE_LINKS_INVALID")
        result.append({"label": label, "url": url})
    return result
