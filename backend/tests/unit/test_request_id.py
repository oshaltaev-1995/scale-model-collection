"""Request correlation behavior tests."""

import logging
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient

from scale_model_collection.request_id import _validated_request_id


async def test_request_id_is_generated(client: AsyncClient) -> None:
    response = await client.get("/health/live")

    assert UUID(response.headers["X-Request-ID"])


async def test_valid_request_id_is_preserved(client: AsyncClient) -> None:
    request_id = str(uuid4())

    response = await client.get("/health/live", headers={"X-Request-ID": request_id})

    assert response.headers["X-Request-ID"] == request_id


async def test_untrusted_request_id_is_replaced(client: AsyncClient) -> None:
    response = await client.get(
        "/health/live",
        headers={"X-Request-ID": "not-a-valid-correlation-id"},
    )

    assert response.headers["X-Request-ID"] != "not-a-valid-correlation-id"
    assert UUID(response.headers["X-Request-ID"])


async def test_request_event_uses_route_template_and_correlation_id(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    request_id = str(uuid4())
    root = logging.getLogger()
    root.addHandler(caplog.handler)
    try:
        response = await client.get(
            "/openapi.json",
            headers={"X-Request-ID": request_id},
        )
    finally:
        root.removeHandler(caplog.handler)

    events = [record for record in caplog.records if getattr(record, "event", None)]
    assert response.status_code == 200
    assert len(events) == 1
    assert events[0].event == "http.request.completed"  # type: ignore[attr-defined]
    assert events[0].route == "/openapi.json"  # type: ignore[attr-defined]
    assert events[0].request_id == request_id  # type: ignore[attr-defined]
    assert isinstance(events[0].duration_ms, float)  # type: ignore[attr-defined]


async def test_health_probe_completion_is_suppressed(
    client: AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    root = logging.getLogger()
    root.addHandler(caplog.handler)
    try:
        assert (await client.get("/health/live")).status_code == 200
        assert (await client.get("/health/ready")).status_code in {200, 503}
    finally:
        root.removeHandler(caplog.handler)

    assert not [record for record in caplog.records if getattr(record, "event", None)]


@pytest.mark.parametrize(
    "candidate",
    ["x" * 10_000, "00000000-0000-4000-8000-000000000001\nforged", "not-a-uuid"],
)
def test_malformed_request_id_cannot_inject_or_expand_logs(candidate: str) -> None:
    generated = _validated_request_id(candidate)

    assert generated != candidate
    assert UUID(generated)
