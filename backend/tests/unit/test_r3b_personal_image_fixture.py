"""Safety regressions for the isolated R3B browser fixture."""

from __future__ import annotations

import asyncio
from typing import Any, cast

import pytest
from scripts import r3b_personal_image_fixture as fixture

from scale_model_collection.database import Database
from scale_model_collection.storage import ObjectStorage, StorageError, StorageNotFound


class _Transaction:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *_args: object) -> None:
        return None


class _Session:
    async def __aenter__(self) -> _Session:
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    def begin(self) -> _Transaction:
        return _Transaction()

    async def scalars(self, _statement: object) -> list[Any]:
        return []

    async def execute(self, _statement: object) -> None:
        return None


class _Database:
    def sessions(self) -> _Session:
        return _Session()


class _Storage:
    def __init__(self, failing_key: str | None = None, absent_key: str | None = None) -> None:
        self.failing_key = failing_key
        self.absent_key = absent_key
        self.deleted: list[str] = []

    async def delete(self, *, key: str) -> None:
        self.deleted.append(key)
        if key == self.failing_key:
            raise StorageError("synthetic exact-key delete failure")
        if key == self.absent_key:
            raise StorageNotFound("synthetic exact-key object already absent")


@pytest.mark.asyncio
async def test_cleanup_attempts_every_exact_key_and_fails_when_one_delete_fails() -> None:
    expected_keys = sorted(
        (*fixture.CATALOGUE_KEYS.values(), *fixture.CREDIT_CATALOGUE_KEYS.values())
    )
    storage = _Storage(failing_key=expected_keys[2])

    with pytest.raises(StorageError, match="cleanup incomplete"):
        await fixture._cleanup(cast(Database, _Database()), cast(ObjectStorage, storage))

    assert storage.deleted == expected_keys


@pytest.mark.asyncio
async def test_cleanup_reports_complete_exact_key_deletion() -> None:
    expected_keys = sorted(
        (*fixture.CATALOGUE_KEYS.values(), *fixture.CREDIT_CATALOGUE_KEYS.values())
    )
    storage = _Storage(absent_key=expected_keys[-1])

    result = await fixture._cleanup(cast(Database, _Database()), cast(ObjectStorage, storage))

    assert result["targeted_object_keys"] == len(storage.deleted)
    assert result["delete_calls_completed"] == len(storage.deleted)


def test_cleanup_command_returns_failure_status_and_precise_retry_targets(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    retry_key = "catalogue/r3b/detail.webp"

    def fail_run(coroutine: Any) -> None:
        coroutine.close()
        raise fixture.FixtureCleanupIncomplete(
            {
                "private_media_rows": 0,
                "targeted_object_keys": 6,
                "delete_calls_completed": 5,
            },
            (retry_key,),
        )

    monkeypatch.setattr(asyncio, "run", fail_run)

    assert fixture.main(["cleanup"]) == 1
    error = capsys.readouterr().err
    assert '"error": "fixture_cleanup_incomplete"' in error
    assert retry_key in error
