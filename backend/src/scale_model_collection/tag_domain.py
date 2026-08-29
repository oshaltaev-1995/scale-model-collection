"""Private personal-Tag normalization and shared query predicates."""

import re
import unicodedata
from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.models import CollectionItemTag

TAG_NAME_MAX_LENGTH = 100
TAG_NORMALIZED_NAME_MAX_LENGTH = 400
TAG_ASSIGNMENT_MAX_COUNT = 50
TAG_FILTER_MAX_COUNT = 20

_WHITESPACE = re.compile(r"\s+")


def normalize_tag_name(value: str) -> tuple[str, str]:
    """Return the cleaned display name and deterministic private identity key."""

    if any(unicodedata.category(character) == "Cc" for character in value):
        raise ValueError("tag names cannot contain control characters")
    display_name = _WHITESPACE.sub(" ", unicodedata.normalize("NFC", value).strip())
    if not display_name:
        raise ValueError("tag name must not be blank")
    if len(display_name) > TAG_NAME_MAX_LENGTH:
        raise ValueError(f"tag name must not exceed {TAG_NAME_MAX_LENGTH} characters")
    normalized_name = _WHITESPACE.sub(
        " ", unicodedata.normalize("NFKC", display_name).casefold().strip()
    )
    if not normalized_name:
        raise ValueError("tag name must have a normalized identity")
    if len(normalized_name) > TAG_NORMALIZED_NAME_MAX_LENGTH:
        raise ValueError("normalized tag name is too long")
    return display_name, normalized_name


def item_tag_filter_predicates(
    item_id_column: Any, owner_user_id: UUID, tag_ids: Sequence[UUID]
) -> list[ColumnElement[bool]]:
    """Build AND predicates without joining or duplicating CollectionItem rows."""

    return [
        select(CollectionItemTag.tag_id)
        .where(
            CollectionItemTag.collection_item_id == item_id_column,
            CollectionItemTag.owner_user_id == owner_user_id,
            CollectionItemTag.tag_id == tag_id,
        )
        .exists()
        for tag_id in dict.fromkeys(tag_ids)
    ]
