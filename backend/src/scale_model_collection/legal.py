"""Versioned public legal-document and dissemination-consent contracts."""

from collections.abc import Iterable
from typing import Final, Literal

type CurrentTermsVersion = Literal["2026-11-17"]
type CurrentPrivacyPolicyVersion = Literal["2026-11-17"]

TERMS_VERSION: Final[CurrentTermsVersion] = "2026-11-17"
PRIVACY_POLICY_VERSION: Final[CurrentPrivacyPolicyVersion] = "2026-11-17"
PUBLIC_PROFILE_CONSENT_VERSION = "2026-10-17"

PUBLIC_PROFILE_REQUIRED_FIELDS = frozenset({"handle", "display_name"})
PUBLIC_PROFILE_OPTIONAL_FIELDS = frozenset({"bio", "location", "interests", "links"})
PUBLIC_PROFILE_ALLOWED_FIELDS = PUBLIC_PROFILE_REQUIRED_FIELDS | PUBLIC_PROFILE_OPTIONAL_FIELDS


def public_profile_fields(
    *,
    bio: str | None,
    location: str | None,
    interests: Iterable[str],
    links: Iterable[object],
) -> set[str]:
    """Return the categories that a public profile will actually disseminate."""

    fields = set(PUBLIC_PROFILE_REQUIRED_FIELDS)
    if bio:
        fields.add("bio")
    if location:
        fields.add("location")
    if any(interests):
        fields.add("interests")
    if any(links):
        fields.add("links")
    return fields
