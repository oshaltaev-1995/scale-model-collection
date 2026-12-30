"""Functional moderation cases. Uses only synthetic isolated accounts."""

from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tests.integration.test_comments import _comments_path, _public_item
from tests.integration.test_community_trust_safety import _create_post
from tests.integration.test_community_trust_safety import trust_context as trust_context
from tests.integration.test_direct_messaging_api import _two_users

from scale_model_collection.models import (
    BackgroundJob,
    CommunityContentReport,
    DirectConversation,
    DirectMessage,
    DirectMessageReport,
)

pytestmark = pytest.mark.integration
pytest_plugins = "tests.integration.test_public_collection_views"


async def _mail_ids(db: AsyncSession) -> set[UUID]:
    return set(
        await db.scalars(
            select(BackgroundJob.id).where(BackgroundJob.kind == "send_moderation_email")
        )
    )


async def test_post_rephrase_review_and_recovery(trust_context: Any) -> None:
    a, b, _, database, _, ha, hb, _ = trust_context
    path = "/api/v1/community/posts"
    async with database.sessions() as db:
        before_mail = await _mail_ids(db)
    attack = "Ты полный идиот!"
    warning = "Women should be excluded from this hobby."
    bad = await a.post(path, json={"body": attack}, headers=ha)
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "COMMUNITY_WORDING_REJECTED"
    assert attack not in bad.text
    valid = await _create_post(a, ha, "У моей модели сломан бампер. Можно его заменить?")
    route = f"{path}/{valid['id']}"
    wrong = await a.patch(
        route, json={"body": attack, "expected_updated_at": valid["updated_at"]}, headers=ha
    )
    assert wrong.status_code == 422 and (await a.get(route)).json()["body"] == valid["body"]
    await _create_post(a, ha, warning)
    comment = {"body": "Я тебе сломаю руки!"}
    assert (await b.post(route + "/comments", json=comment, headers=hb)).status_code == 422
    ok = await b.post(
        route + "/comments", json={"body": "Отдельно бампер найти можно."}, headers=hb
    )
    assert ok.status_code == 201
    bad_edit = await b.patch(
        "/api/v1/community/comments/" + ok.json()["id"],
        headers=hb,
        json={**comment, "expected_updated_at": ok.json()["updated_at"]},
    )
    assert bad_edit.status_code == 422
    review = await b.post(
        route + "/comments", json={"body": "I will hurt you over this trade."}, headers=hb
    )
    assert review.status_code == 201
    async with database.sessions() as db:
        rows = (await db.scalars(select(CommunityContentReport))).all()
        assert {r.target_kind for r in rows} == {"post", "comment"}
        assert all(
            r.automated_rule == "provider_review"
            and r.reason == "harassment_or_abuse"
            and r.reporter_user_id is None
            for r in rows
        )
        assert await _mail_ids(db) == before_mail
    assert (
        await b.post(route + "/comments", headers=hb, json={"body": "Кстати, классное фото!"})
    ).status_code == 201


async def test_followers_do_not_enter_language_review_before_publication(
    trust_context: Any,
) -> None:
    a, _, _, database, _, ha, _, _ = trust_context
    path = "/api/v1/community/posts"
    resp = await a.post(
        path, json={"body": "I will hurt you over this trade.", "audience": "followers"}, headers=ha
    )
    assert resp.status_code == 201
    async with database.sessions() as db:
        assert not await db.scalar(select(CommunityContentReport))
    post = resp.json()
    promoted = await a.patch(
        path + "/" + post["id"],
        json={"audience": "public", "expected_updated_at": post["updated_at"]},
        headers=ha,
    )
    assert promoted.status_code == 200
    async with database.sessions() as db:
        assert (await db.scalar(select(CommunityContentReport))).automated_rule == "provider_review"


async def test_only_sender_sees_warning_and_confirmation_is_idempotent(
    public_views_context: Any,
) -> None:
    client, database, settings, _ = public_views_context
    _first, _second, headers = await _two_users(client, database, settings, prefix="wording")
    base = "/api/v1/direct-conversations"
    async with database.sessions() as db:
        before_mail = await _mail_ids(db)
    warned = "Ещё раз напишешь, я тебя побью."
    payload = {"body": warned, "client_message_id": str(uuid4()), "target_handle": "wording-first"}
    warning = await client.post(base, headers=headers, json=payload)
    assert (
        warning.status_code == 409 and warning.json()["detail"]["code"] == "MESSAGE_WORDING_WARNING"
    )
    assert warned not in warning.text
    async with database.sessions() as db:
        assert not await db.scalar(select(DirectConversation))
        assert not await db.scalar(select(DirectMessage))
    result = await client.post(base, headers=headers, json={**payload, "wording_confirmed": True})
    assert result.is_success
    assert result.json()["message_created"]
    again = await client.post(base, headers=headers, json=payload)
    assert again.is_success and not again.json()["message_created"]
    assert again.json()["message"]["id"] == result.json()["message"]["id"]
    thread = base + "/" + result.json()["conversation"]["id"]
    body = {
        "body": "I will hurt you over this trade.",
        "client_message_id": str(uuid4()),
    }
    res = await client.post(thread + "/messages", headers=headers, json=body)
    assert res.status_code == 409 and res.json()["detail"]["code"] == "MESSAGE_WORDING_WARNING"
    edited = {**body, "body": "Would you trade a blue one?"}
    sent = await client.post(thread + "/messages", headers=headers, json=edited)
    assert sent.is_success
    assert sent.json()["body"] == edited["body"]
    async with database.sessions() as db:
        assert len((await db.scalars(select(DirectMessage))).all()) == 2
        assert not await db.scalar(select(DirectMessageReport))
        assert not await db.scalar(select(CommunityContentReport))
        assert await _mail_ids(db) == before_mail


async def test_item_thread_rewrite_for_create_edit_reply(public_views_context: Any) -> None:
    client, db, settings, _ = public_views_context
    headers, item = await _public_item(
        client, db, settings, email="test-item-writing@example.com", handle="test-item-writing"
    )
    path = _comments_path("test-item-writing", item)
    payload = {"body": "I will hurt you."}
    bad = await client.post(path, json=payload, headers=headers)
    assert bad.status_code == 422 and bad.json()["detail"]["code"] == "COMMUNITY_WORDING_REJECTED"
    ok = await client.post(path, json={"body": "Could you take a photo?"}, headers=headers)
    assert ok.status_code == 201
    root = "/api/v1/comments/" + ok.json()["id"]
    assert (await client.post(root + "/replies", headers=headers, json=payload)).status_code == 422
    assert (await client.patch(root, headers=headers, json=payload)).status_code == 422
