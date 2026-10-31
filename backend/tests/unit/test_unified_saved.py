import base64
import json
from datetime import UTC, datetime
from uuid import UUID

import pytest

from scale_model_collection.unified_saved import (
    UnifiedSavedCursorError,
    UnifiedSavedRelationship,
    decode_cursor,
    encode_cursor,
)


def test_unified_saved_cursor_round_trips_exact_filter_and_ordering_tuple() -> None:
    row = UnifiedSavedRelationship(
        source="post",
        saved_id=UUID("00000000-0000-4000-8000-000000000003"),
        saved_at=datetime(2026, 10, 31, 6, 30, tzinfo=UTC),
        target_kind="community_post",
        target_rank=2,
        target_id=UUID("00000000-0000-4000-8000-000000000004"),
    )

    cursor = encode_cursor(row, kind="posts")

    decoded = decode_cursor(cursor, kind="posts")
    assert decoded is not None
    assert (decoded.saved_at, decoded.target_rank, decoded.saved_id) == (
        row.saved_at,
        row.target_rank,
        row.saved_id,
    )
    with pytest.raises(UnifiedSavedCursorError):
        decode_cursor(cursor, kind="all")


@pytest.mark.parametrize(
    "value",
    [
        "",
        "not-base64!",
        "e30",
        "e" * 769,
        "eyJpIjoiTmFOIiwia2luZCI6ImFsbCJ9",
    ],
)
def test_unified_saved_cursor_rejects_malformed_or_oversized_values(value: str) -> None:
    with pytest.raises(UnifiedSavedCursorError):
        decode_cursor(value, kind="all")


@pytest.mark.parametrize(
    "payload",
    [
        {"v": 1.0, "k": "all", "t": "2026-10-31T06:30:00+00:00", "r": 0, "i": str(UUID(int=1))},
        {"v": 1, "k": "all", "t": "2026-10-31T06:30:00", "r": 0, "i": str(UUID(int=1))},
        {"v": 1, "k": "all", "t": "not-a-date", "r": 0, "i": str(UUID(int=1))},
        {"v": 1, "k": "all", "t": "2026-10-31T06:30:00+00:00", "r": True, "i": str(UUID(int=1))},
        {"v": 1, "k": "items", "t": "2026-10-31T06:30:00+00:00", "r": 2, "i": str(UUID(int=1))},
        {"v": 1, "k": "all", "t": "2026-10-31T06:30:00+00:00", "r": 99, "i": str(UUID(int=1))},
        {"v": 1, "k": "all", "t": "2026-10-31T06:30:00+00:00", "r": 0, "i": "not-a-uuid"},
        {
            "v": 1,
            "k": "all",
            "t": "2026-10-31T06:30:00+00:00",
            "r": float("inf"),
            "i": str(UUID(int=1)),
        },
    ],
)
def test_unified_saved_cursor_rejects_invalid_field_types_and_bounds(
    payload: dict[str, object],
) -> None:
    raw = json.dumps(payload, separators=(",", ":")).encode()
    cursor = base64.urlsafe_b64encode(raw).decode().rstrip("=")

    with pytest.raises(UnifiedSavedCursorError):
        decode_cursor(cursor, kind="items" if payload["k"] == "items" else "all")
