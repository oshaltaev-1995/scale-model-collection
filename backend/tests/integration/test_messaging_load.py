"""Opt-in, local-only mixed reads through the real API and PostgreSQL."""

import asyncio
import json
import math
import os
from collections import defaultdict
from contextlib import AsyncExitStack
from datetime import timedelta
from itertools import combinations
from time import perf_counter
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, insert
from tests.destructive_safety import isolated_database_url
from tests.integration.test_direct_messaging_api import _register_profile

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.factory import create_app
from scale_model_collection.models import DirectConversation, DirectMessage
from scale_model_collection.security import utcnow

pytest_plugins = "tests.integration.test_public_collection_views"
ROOT = "/api/v1/direct-conversations"
USERS = 24
LENGTH = 150


@pytest.fixture(scope="module", autouse=True)
def require_local_automation_database() -> None:
    # Run before the shared fixture initializes its disposable data.
    target = urlsplit(isolated_database_url())
    if target.hostname not in {"127.0.0.1", "::1", "localhost"}:
        pytest.fail("The messaging benchmark requires a local test database")


async def _threads(database: Database, owners: list[UUID]) -> dict[UUID, set[str]]:
    threads: dict[UUID, set[str]] = defaultdict(set)
    last = utcnow() - timedelta(minutes=10)
    async with database.sessions.begin() as session:
        for index, (first, second) in enumerate(combinations(sorted(owners), 2)):
            thread = uuid4()
            last_at = last + timedelta(seconds=index)
            for person in (first, second):
                threads[person].add(str(thread))
            await session.execute(
                insert(DirectConversation).values(
                    id=thread,
                    participant_1_user_id=first,
                    participant_2_user_id=second,
                    last_sequence=LENGTH,
                    last_message_at=last_at,
                    participant_1_last_incoming_sequence=LENGTH,
                    participant_2_last_incoming_sequence=LENGTH - 1,
                    participant_1_last_read_sequence=0 if index % 2 else LENGTH,
                    participant_2_last_read_sequence=0 if index % 3 else LENGTH,
                )
            )
            await session.execute(
                insert(DirectMessage),
                [
                    {
                        "conversation_id": thread,
                        "sequence_no": n,
                        "sender_slot": 1 if n % 2 else 2,
                        "client_message_id": uuid4(),
                        "body": f"Model {index}, message {n}",
                        "created_at": last_at - timedelta(seconds=LENGTH - n),
                    }
                    for n in range(1, LENGTH + 1)
                ],
            )
    return threads


async def _measure(
    clients: list[AsyncClient], paths: list[dict[str, tuple[str, bytes]]], database: Database
) -> None:
    samples: dict[str, list[float]] = defaultdict(list)
    statements = 0

    def count(*_: object) -> None:
        nonlocal statements
        statements += 1

    async def read(index: int, step: int) -> None:
        endpoint = ("inbox", "history", "unread")[(step + index) % 3]
        path, expected = paths[index][endpoint]
        started = perf_counter()
        response = await clients[index].get(path)
        elapsed = perf_counter() - started
        assert response.status_code == 200
        # Each read must still match this participant’s own baseline response.
        assert response.content == expected
        data = response.json()
        if endpoint == "inbox":
            rows = data["conversations"]
            assert len(rows) == 20 and data["next_cursor"]
            assert all(
                row["last_sequence"] == row["latest_message"]["sequence"] == LENGTH for row in rows
            )
        elif endpoint == "history":
            assert [row["sequence"] for row in data["messages"]] == list(
                range(LENGTH, LENGTH - 50, -1)
            )
        else:
            assert 0 <= data["unread_conversation_count"] < USERS
        samples[endpoint].append(elapsed * 1000)

    async def reader(index: int) -> None:
        for step in range(15):
            await read(index, step)

    event.listen(database.engine.sync_engine, "before_cursor_execute", count)
    try:
        # Keep the low-concurrency sample large enough for meaningful percentiles.
        batches = max(1, 24 // len(clients))
        start = perf_counter()
        for _ in range(batches):
            await asyncio.gather(*(reader(i) for i in range(len(clients))))
        duration = perf_counter() - start
        total = sum(map(len, samples.values()))
        stats = {}
        for name, values in samples.items():
            ordered = sorted(values)
            stats[name] = {
                str(p): round(ordered[math.ceil(len(values) * p / 100) - 1], 1)
                for p in (50, 95, 99)
            }
        print(
            "DM_READS",
            json.dumps(
                dict(
                    clients=len(clients),
                    requests=total,
                    rps=round(total / duration, 1),
                    statements=statements,
                    ms=stats,
                )
            ),
        )
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", count)


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("SMC_RUN_MESSAGING_LOAD") != "1", reason="opt in to disposable messaging benchmark"
)
async def test_mixed_messaging_reads(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    _, database, settings, storage = public_views_context
    app = create_app(settings=settings, database=database, storage=storage)
    async with AsyncExitStack() as stack:
        clients = []
        owners = []
        for i in range(USERS):
            client = await stack.enter_async_context(
                AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver")
            )
            _, user = await _register_profile(
                client, database, settings, email=f"read-{i}@example.com", handle=f"load-{i:02}"
            )
            owners.append(user)
            clients.append(client)
        threads = await _threads(database, owners)
        paths = []
        for client, owner in zip(clients, owners, strict=True):
            inbox_response = await client.get(ROOT)
            page = inbox_response.json()
            second = (await client.get(ROOT, params={"cursor": page["next_cursor"]})).json()
            rows = page["conversations"] + second["conversations"]
            assert len(rows) == USERS - 1 and {r["id"] for r in rows} == threads[owner]
            assert second["next_cursor"] is None
            unread = ROOT + "/unread-count"
            unread_response = await client.get(unread)
            assert unread_response.json()["unread_conversation_count"] == sum(
                r["unread"] for r in rows
            )
            history = ROOT + "/" + rows[0]["id"] + "/messages"
            history_response = await client.get(history)
            assert history_response.status_code == 200
            paths.append(
                {
                    "inbox": (ROOT, inbox_response.content),
                    "history": (history, history_response.content),
                    "unread": (unread, unread_response.content),
                }
            )
        for concurrency in (1, 8, 24):
            await _measure(clients[:concurrency], paths, database)
