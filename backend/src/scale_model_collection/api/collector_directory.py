"""Authenticated, explicit opt-in Collector Directory projection."""

from __future__ import annotations

import base64
import binascii
import json
import re
import unicodedata
from typing import Annotated, Any

from fastapi import APIRouter, Query, status
from pydantic import BaseModel
from sqlalchemy import and_, exists, func, literal_column, or_, select

from scale_model_collection.api.closed_alpha_auth import ParticipantAuth
from scale_model_collection.auth import DBSession, auth_error
from scale_model_collection.models import (
    PublicProfile,
    PublicProfileStatus,
    User,
    UserBlock,
    UserStatus,
)
from scale_model_collection.public_profile_consent import (
    current_public_profile_consent_predicate,
)
from scale_model_collection.public_profiles import (
    PublicProfileValidationError,
    normalize_public_handle,
)

router = APIRouter(prefix="/api/v1/collectors", tags=["collector-directory"])

DIRECTORY_QUERY_MIN_LENGTH = 2
DIRECTORY_QUERY_MAX_LENGTH = 80
DIRECTORY_DEFAULT_PAGE_SIZE = 12
DIRECTORY_MAX_PAGE_SIZE = 24
DIRECTORY_MAX_CURSOR_LENGTH = 512
_CURSOR_VERSION = 1
_WHITESPACE = re.compile(r"\s+", flags=re.UNICODE)


class CollectorDirectoryEntry(BaseModel):
    handle: str
    display_name: str
    profile_path: str


class CollectorDirectoryPage(BaseModel):
    query: str
    items: list[CollectorDirectoryEntry]
    next_cursor: str | None


def normalize_directory_query(value: str) -> str:
    """Normalize search identity while keeping wildcard characters literal."""

    normalized = unicodedata.normalize("NFKC", value)
    # The automation/runtime PostgreSQL database uses the libc provider, where
    # casefold() follows lower() rather than Python's full Unicode casefold.
    # Use lowercase on both sides, then make the two provider-sensitive forms
    # needed by the Directory contract explicit: dotted I loses U+0307 and
    # Greek final sigma shares one search identity with ordinary sigma.
    normalized = (
        _WHITESPACE.sub(" ", normalized.strip())
        .lower()
        .replace("\u0307", "")
        .replace("\u03c2", "\u03c3")
    )
    if not DIRECTORY_QUERY_MIN_LENGTH <= len(normalized) <= DIRECTORY_QUERY_MAX_LENGTH or any(
        unicodedata.category(character).startswith("C") for character in normalized
    ):
        raise auth_error("COLLECTOR_DIRECTORY_QUERY_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)
    return normalized


def _cursor_error() -> Exception:
    return auth_error("COLLECTOR_DIRECTORY_CURSOR_INVALID", status.HTTP_422_UNPROCESSABLE_CONTENT)


def _encode_cursor(*, query: str, after_handle: str) -> str:
    payload = json.dumps(
        {"v": _CURSOR_VERSION, "q": query, "after": after_handle},
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _reject_constant(value: str) -> Any:
    raise ValueError(value)


def _decode_cursor(value: str, *, query: str) -> str:
    if not value or len(value) > DIRECTORY_MAX_CURSOR_LENGTH:
        raise _cursor_error()
    try:
        padding = "=" * (-len(value) % 4)
        raw = base64.b64decode(value + padding, altchars=b"-_", validate=True)
        payload = json.loads(raw.decode("utf-8"), parse_constant=_reject_constant)
    except (
        binascii.Error,
        UnicodeDecodeError,
        ValueError,
        TypeError,
        json.JSONDecodeError,
    ) as error:
        raise _cursor_error() from error
    if (
        not isinstance(payload, dict)
        or set(payload) != {"v", "q", "after"}
        or type(payload.get("v")) is not int
        or payload.get("v") != _CURSOR_VERSION
        or not isinstance(payload.get("q"), str)
        or payload.get("q") != query
    ):
        raise _cursor_error()
    after_handle = payload["after"]
    if not isinstance(after_handle, str) or not after_handle or len(after_handle) > 32:
        raise _cursor_error()
    try:
        _, normalized_after_handle = normalize_public_handle(after_handle)
    except PublicProfileValidationError as error:
        raise _cursor_error() from error
    if normalized_after_handle != after_handle:
        raise _cursor_error()
    return after_handle


def _literal_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@router.get("", response_model=CollectorDirectoryPage)
async def search_collectors(
    auth: ParticipantAuth,
    session: DBSession,
    q: Annotated[str, Query(min_length=1, max_length=256)],
    cursor: Annotated[str | None, Query(max_length=DIRECTORY_MAX_CURSOR_LENGTH)] = None,
    page_size: Annotated[
        int, Query(ge=1, le=DIRECTORY_MAX_PAGE_SIZE)
    ] = DIRECTORY_DEFAULT_PAGE_SIZE,
) -> CollectorDirectoryPage:
    query = normalize_directory_query(q)
    after_handle = _decode_cursor(cursor, query=query) if cursor is not None else None
    handle_query = query[1:] if query.startswith("@") else query
    normalized_display_name = func.regexp_replace(
        func.replace(
            func.replace(
                func.lower(func.normalize(PublicProfile.display_name, literal_column("NFKC"))),
                "\u0307",
                "",
            ),
            "\u03c2",
            "\u03c3",
        ),
        "[[:space:]]+",
        " ",
        "g",
    )
    blocked_pair = exists(
        select(UserBlock.id).where(
            or_(
                and_(
                    UserBlock.blocker_user_id == auth.user.id,
                    UserBlock.blocked_user_id == PublicProfile.owner_user_id,
                ),
                and_(
                    UserBlock.blocker_user_id == PublicProfile.owner_user_id,
                    UserBlock.blocked_user_id == auth.user.id,
                ),
            )
        )
    )
    predicates = [
        PublicProfile.directory_discoverable.is_(True),
        PublicProfile.status == PublicProfileStatus.ACTIVE,
        User.status == UserStatus.ACTIVE,
        User.deleted_at.is_(None),
        current_public_profile_consent_predicate(PublicProfile),
        ~blocked_pair,
        or_(
            PublicProfile.normalized_handle.like(f"{_literal_like(handle_query)}%", escape="\\"),
            normalized_display_name.like(f"%{_literal_like(query)}%", escape="\\"),
        ),
    ]
    if after_handle is not None:
        predicates.append(PublicProfile.normalized_handle > after_handle)

    rows = list(
        (
            await session.scalars(
                select(PublicProfile)
                .join(User, User.id == PublicProfile.owner_user_id)
                .where(*predicates)
                .order_by(PublicProfile.normalized_handle.asc())
                .limit(page_size + 1)
            )
        ).all()
    )
    has_more = len(rows) > page_size
    page_rows = rows[:page_size]
    return CollectorDirectoryPage(
        query=query,
        items=[
            CollectorDirectoryEntry(
                handle=row.handle,
                display_name=row.display_name,
                profile_path=f"/u/{row.handle}",
            )
            for row in page_rows
        ],
        next_cursor=(
            _encode_cursor(query=query, after_handle=page_rows[-1].normalized_handle)
            if has_more and page_rows
            else None
        ),
    )
