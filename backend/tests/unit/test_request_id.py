"""Request correlation behavior tests."""

from uuid import UUID, uuid4

from httpx import AsyncClient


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
