"""Reusable owner-scoping primitive for future private repositories."""

from uuid import UUID

from sqlalchemy import ColumnElement
from sqlalchemy.sql import Select


def scope_to_owner(
    statement: Select[tuple[object, ...]],
    *,
    owner_column: ColumnElement[UUID],
    owner_id: UUID,
) -> Select[tuple[object, ...]]:
    """Add the mandatory owner predicate to a private-resource query."""

    return statement.where(owner_column == owner_id)
