"""Bounded typed relationship traversal for the Unified Saved workspace."""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import String, and_, func, literal, or_, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from scale_model_collection.models import SavedPost, SavedPublicContent

UnifiedSavedFilter = Literal["all", "items", "collections", "posts"]
UnifiedSavedSource = Literal["public_content", "post"]
UnifiedSavedTargetKind = Literal["collection", "physical_item", "community_post"]

TARGET_RANK: dict[UnifiedSavedTargetKind, int] = {
    "collection": 0,
    "physical_item": 1,
    "community_post": 2,
}
CURSOR_VERSION = 1


class UnifiedSavedCursorError(ValueError):
    """A cursor is malformed or belongs to a different applied filter."""


@dataclass(frozen=True)
class UnifiedSavedBoundary:
    saved_at: datetime
    target_rank: int
    saved_id: UUID


@dataclass(frozen=True)
class UnifiedSavedRelationship:
    source: UnifiedSavedSource
    saved_id: UUID
    saved_at: datetime
    target_kind: UnifiedSavedTargetKind
    target_rank: int
    target_id: UUID


@dataclass(frozen=True)
class UnifiedSavedPage:
    relationships: list[UnifiedSavedRelationship]
    total: int
    next_cursor: str | None


def encode_cursor(row: UnifiedSavedRelationship, *, kind: UnifiedSavedFilter) -> str:
    payload = {
        "v": CURSOR_VERSION,
        "k": kind,
        "t": row.saved_at.isoformat(),
        "r": row.target_rank,
        "i": str(row.saved_id),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(value: str | None, *, kind: UnifiedSavedFilter) -> UnifiedSavedBoundary | None:
    if value is None:
        return None
    if not value or len(value) > 768:
        raise UnifiedSavedCursorError
    try:
        decoded = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        payload = json.loads(
            decoded,
            parse_constant=lambda _value: (_ for _ in ()).throw(ValueError()),
        )
        if not isinstance(payload, dict) or set(payload) != {"v", "k", "t", "r", "i"}:
            raise ValueError
        if type(payload["v"]) is not int or payload["v"] != CURSOR_VERSION:
            raise ValueError
        if payload["k"] != kind:
            raise ValueError
        if type(payload["t"]) is not str or type(payload["r"]) is not int:
            raise ValueError
        allowed_ranks = {
            "all": set(TARGET_RANK.values()),
            "items": {TARGET_RANK["physical_item"]},
            "collections": {TARGET_RANK["collection"]},
            "posts": {TARGET_RANK["community_post"]},
        }
        if payload["r"] not in allowed_ranks[kind] or type(payload["i"]) is not str:
            raise ValueError
        saved_at = datetime.fromisoformat(payload["t"])
        if saved_at.tzinfo is None:
            raise ValueError
        return UnifiedSavedBoundary(
            saved_at=saved_at,
            target_rank=payload["r"],
            saved_id=UUID(payload["i"]),
        )
    except (
        ValueError,
        TypeError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        binascii.Error,
    ) as exc:
        raise UnifiedSavedCursorError from exc


def _branch(
    *,
    owner_id: UUID,
    source: UnifiedSavedSource,
    target_kind: UnifiedSavedTargetKind,
) -> Select[Any]:
    if target_kind == "collection":
        return select(
            SavedPublicContent.id.label("saved_id"),
            SavedPublicContent.created_at.label("saved_at"),
            literal(source, type_=String).label("source"),
            literal(target_kind, type_=String).label("target_kind"),
            literal(TARGET_RANK[target_kind]).label("target_rank"),
            SavedPublicContent.collection_id.label("target_id"),
        ).where(
            SavedPublicContent.user_id == owner_id,
            SavedPublicContent.collection_id.is_not(None),
        )
    if target_kind == "physical_item":
        return select(
            SavedPublicContent.id.label("saved_id"),
            SavedPublicContent.created_at.label("saved_at"),
            literal(source, type_=String).label("source"),
            literal(target_kind, type_=String).label("target_kind"),
            literal(TARGET_RANK[target_kind]).label("target_rank"),
            SavedPublicContent.collection_item_id.label("target_id"),
        ).where(
            SavedPublicContent.user_id == owner_id,
            SavedPublicContent.collection_item_id.is_not(None),
        )
    return select(
        SavedPost.id.label("saved_id"),
        SavedPost.created_at.label("saved_at"),
        literal(source, type_=String).label("source"),
        literal(target_kind, type_=String).label("target_kind"),
        literal(TARGET_RANK[target_kind]).label("target_rank"),
        SavedPost.post_id.label("target_id"),
    ).where(SavedPost.user_id == owner_id)


async def list_unified_saved(
    session: AsyncSession,
    *,
    user_id: UUID,
    kind: UnifiedSavedFilter,
    cursor: str | None,
    limit: int,
) -> UnifiedSavedPage:
    boundary = decode_cursor(cursor, kind=kind)
    target_kinds: tuple[UnifiedSavedTargetKind, ...]
    if kind == "items":
        target_kinds = ("physical_item",)
    elif kind == "collections":
        target_kinds = ("collection",)
    elif kind == "posts":
        target_kinds = ("community_post",)
    else:
        target_kinds = ("collection", "physical_item", "community_post")
    branches = [
        _branch(
            owner_id=user_id,
            source="post" if target_kind == "community_post" else "public_content",
            target_kind=target_kind,
        )
        for target_kind in target_kinds
    ]
    relationships = union_all(*branches).subquery("unified_saved_relationships")
    total = int((await session.scalar(select(func.count()).select_from(relationships))) or 0)
    predicates = []
    if boundary is not None:
        predicates.append(
            or_(
                relationships.c.saved_at < boundary.saved_at,
                and_(
                    relationships.c.saved_at == boundary.saved_at,
                    relationships.c.target_rank > boundary.target_rank,
                ),
                and_(
                    relationships.c.saved_at == boundary.saved_at,
                    relationships.c.target_rank == boundary.target_rank,
                    relationships.c.saved_id < boundary.saved_id,
                ),
            )
        )
    rows = (
        await session.execute(
            select(relationships)
            .where(*predicates)
            .order_by(
                relationships.c.saved_at.desc(),
                relationships.c.target_rank.asc(),
                relationships.c.saved_id.desc(),
            )
            .limit(limit + 1)
        )
    ).all()
    has_more = len(rows) > limit
    page_rows = rows[:limit]
    result = [
        UnifiedSavedRelationship(
            source=row.source,
            saved_id=row.saved_id,
            saved_at=row.saved_at,
            target_kind=row.target_kind,
            target_rank=row.target_rank,
            target_id=row.target_id,
        )
        for row in page_rows
    ]
    return UnifiedSavedPage(
        relationships=result,
        total=total,
        next_cursor=encode_cursor(result[-1], kind=kind) if has_more and result else None,
    )
