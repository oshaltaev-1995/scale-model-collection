"""Focused scope-label completeness regressions for Analytics."""

from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.api import analytics


class _Rows:
    def __init__(self, rows: list[SimpleNamespace]) -> None:
        self._rows = rows

    def all(self) -> list[SimpleNamespace]:
        return self._rows


@pytest.mark.asyncio
async def test_resolve_scope_rejects_an_incomplete_second_name_lookup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner_id = UUID("00000000-0000-4000-8000-000000000001")
    first_id = UUID("00000000-0000-4000-8000-000000000002")
    disappeared_id = UUID("00000000-0000-4000-8000-000000000003")
    monkeypatch.setattr(
        analytics,
        "resolve_collection_scope",
        AsyncMock(return_value=(first_id, disappeared_id)),
    )
    execute = AsyncMock(return_value=_Rows([SimpleNamespace(id=first_id, name="Shelf A")]))
    session = cast(AsyncSession, SimpleNamespace(execute=execute))

    with pytest.raises(HTTPException) as raised:
        await analytics._resolve_scope(
            session,
            owner_id,
            "selected",
            [str(first_id), str(disappeared_id)],
        )

    assert raised.value.status_code == 404
    assert raised.value.detail == {"code": "RESOURCE_NOT_FOUND"}


@pytest.mark.asyncio
async def test_resolve_scope_returns_every_name_when_the_second_lookup_is_complete(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner_id = UUID("00000000-0000-4000-8000-000000000001")
    first_id = UUID("00000000-0000-4000-8000-000000000002")
    second_id = UUID("00000000-0000-4000-8000-000000000003")
    monkeypatch.setattr(
        analytics,
        "resolve_collection_scope",
        AsyncMock(return_value=(first_id, second_id)),
    )
    execute = AsyncMock(
        return_value=_Rows(
            [
                SimpleNamespace(id=first_id, name="Shelf A"),
                SimpleNamespace(id=second_id, name="Shelf B"),
            ]
        )
    )
    session = cast(AsyncSession, SimpleNamespace(execute=execute))

    scope = await analytics._resolve_scope(
        session,
        owner_id,
        "selected",
        [str(first_id), str(second_id)],
    )

    assert scope.model_dump(mode="json") == {
        "kind": "selected",
        "collection_id": None,
        "collection_name": None,
        "collections": [
            {"id": str(first_id), "name": "Shelf A"},
            {"id": str(second_id), "name": "Shelf B"},
        ],
    }
