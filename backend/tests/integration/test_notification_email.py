"""P6.10 opt-in notification email delivery and worker lifecycle."""

import asyncio
import os
from datetime import timedelta

import pytest
from httpx import AsyncClient
from pydantic import AnyHttpUrl
from sqlalchemy import delete, func, select, update
from tests.integration.test_comments import _comments_path, _public_item
from tests.integration.test_feed import _logout
from tests.integration.test_saved_content import _login

from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.email import (
    EmailCommand,
    NotificationEmailCommand,
    SMTPEmailService,
    TransientEmailError,
)
from scale_model_collection.jobs import Worker
from scale_model_collection.models import (
    BackgroundJob,
    CollectionItem,
    JobStatus,
    Notification,
    NotificationEmailDelivery,
    NotificationEmailPreference,
    NotificationType,
    ResourceVisibility,
    User,
)
from scale_model_collection.notification_email import process_notification_email
from scale_model_collection.security import decrypt_job_payload, utcnow

pytest_plugins = "tests.integration.test_public_collection_views"

PREFERENCES = "/api/v1/notification-preferences"


class RecordingEmailService:
    def __init__(self) -> None:
        self.notifications: list[NotificationEmailCommand] = []

    async def send_verification_email(self, command: EmailCommand) -> str:
        return f"verification:{command.intent_id}"

    async def send_password_reset_email(self, command: EmailCommand) -> str:
        return f"reset:{command.intent_id}"

    async def send_notification_email(self, command: NotificationEmailCommand) -> str:
        self.notifications.append(command)
        return f"notification:{command.intent_id}"


class TransientOnceEmailService(RecordingEmailService):
    def __init__(self) -> None:
        super().__init__()
        self.attempts = 0

    async def send_notification_email(self, command: NotificationEmailCommand) -> str:
        self.attempts += 1
        if self.attempts == 1:
            raise TransientEmailError("temporary provider failure", retry_after_seconds=1)
        return await super().send_notification_email(command)


async def _drain(worker: Worker) -> None:
    for _ in range(20):
        if not await worker.run_once():
            return
    raise AssertionError("worker queue did not drain")


async def _notification_setup(
    context: tuple[AsyncClient, Database, Settings, object],
    *,
    email_enabled: bool,
    owner_locale: str = "en",
) -> tuple[AsyncClient, Database, Settings, dict[str, str], dict[str, object], str]:
    client, database, settings, _storage = context
    async with database.sessions.begin() as session:
        await session.execute(delete(BackgroundJob))
    owner_headers, item = await _public_item(
        client,
        database,
        settings,
        email=f"notification-email-owner-{owner_locale}@example.com",
        handle=f"notification-email-owner-{owner_locale}",
    )
    if owner_locale != "en":
        async with database.sessions.begin() as session:
            await session.execute(
                update(User)
                .where(User.email == f"notification-email-owner-{owner_locale}@example.com")
                .values(preferred_locale=owner_locale)
            )
    if email_enabled:
        response = await client.put(
            f"{PREFERENCES}/email_delivery",
            headers=owner_headers,
            json={"enabled": True},
        )
        assert response.status_code == 200
        assert response.json()["email_delivery_enabled"] is True
    await _logout(client, owner_headers)
    author_headers, _ = await _public_item(
        client,
        database,
        settings,
        email=f"notification-email-author-{owner_locale}@example.com",
        handle=f"notification-email-author-{owner_locale}",
    )
    path = _comments_path(f"notification-email-owner-{owner_locale}", item)
    return client, database, settings, author_headers, item, path


@pytest.mark.integration
async def test_email_default_is_off_and_creates_no_delivery_or_job(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, _settings, author_headers, _item, path = await _notification_setup(
        public_views_context,
        email_enabled=False,
    )
    created = await client.post(path, headers=author_headers, json={"body": "Public body secret"})
    assert created.status_code == 201
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Notification)) == 1
        notification = await session.scalar(select(Notification))
        assert notification is not None
        assert (
            await session.scalar(select(func.count()).select_from(NotificationEmailPreference)) == 0
        )
        assert (
            await session.scalar(select(func.count()).select_from(NotificationEmailDelivery)) == 0
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(
                    BackgroundJob.kind == "send_notification_email",
                    BackgroundJob.idempotency_key == f"notification:{notification.id}",
                )
            )
            == 0
        )


@pytest.mark.integration
async def test_enabled_delivery_is_transactional_minimal_localized_and_idempotent(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, author_headers, item, path = await _notification_setup(
        public_views_context,
        email_enabled=True,
        owner_locale="ru",
    )
    secret_body = "Do not copy this comment body <script>alert(1)</script>"
    created = await client.post(path, headers=author_headers, json={"body": secret_body})
    assert created.status_code == 201
    async with database.sessions() as session:
        delivery = await session.scalar(select(NotificationEmailDelivery))
        notification = await session.scalar(select(Notification))
        assert delivery is not None and notification is not None
        job = await session.scalar(
            select(BackgroundJob).where(
                BackgroundJob.kind == "send_notification_email",
                BackgroundJob.idempotency_key == f"notification:{notification.id}",
            )
        )
        assert job is not None and job.payload_encrypted is not None
        payload = decrypt_job_payload(job.payload_encrypted, job_id=str(job.id), settings=settings)
        assert payload == {"delivery_id": str(delivery.id)}
        notification.read_at = notification.created_at
        await session.commit()

    # Link generation uses the configured origin at delivery time, not a hard-coded domain.
    settings.public_app_url = AnyHttpUrl("https://omaverstas.com")
    settings.public_app_locale_path_ru = "/ru"
    email = RecordingEmailService()
    await _drain(Worker(database.sessions, settings, email))
    assert len(email.notifications) == 1
    command = email.notifications[0]
    assert command.locale == "ru"
    assert command.notification_type == "item_comment_created"
    assert command.recipient == "notification-email-owner-ru@example.com"
    assert command.link == (
        f"https://omaverstas.com/ru/u/notification-email-owner-ru/items/{item['id']}"
    )
    assert secret_body not in repr(command)
    assert "script" not in command.item_name.casefold()
    async with database.sessions() as session:
        delivery = await session.scalar(select(NotificationEmailDelivery))
        assert delivery is not None and delivery.sent_at is not None
        assert delivery.suppressed_at is None
        notification = await session.scalar(select(Notification))
        assert notification is not None and notification.read_at is not None

    outcome = await process_notification_email(
        database.sessions,
        delivery_id=delivery.id,
        email_service=email,
        settings=settings,
    )
    assert outcome.sent is True
    assert len(email.notifications) == 1


@pytest.mark.integration
async def test_channel_opt_out_or_private_source_terminally_suppresses_without_resurrection(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, author_headers, item, path = await _notification_setup(
        public_views_context,
        email_enabled=True,
    )
    assert (
        await client.post(path, headers=author_headers, json={"body": "Queued then suppressed"})
    ).status_code == 201
    await _logout(client, author_headers)
    owner_headers = await _login(client, email="notification-email-owner-en@example.com")
    disabled = await client.put(
        f"{PREFERENCES}/email_delivery",
        headers=owner_headers,
        json={"enabled": False},
    )
    assert disabled.status_code == 200

    email = RecordingEmailService()
    await _drain(Worker(database.sessions, settings, email))
    assert email.notifications == []
    async with database.sessions() as session:
        delivery = await session.scalar(select(NotificationEmailDelivery))
        assert delivery is not None
        assert delivery.suppression_reason == "email_disabled"
        delivery_id = delivery.id

    assert (
        await client.put(
            f"{PREFERENCES}/email_delivery",
            headers=owner_headers,
            json={"enabled": True},
        )
    ).status_code == 200
    old = await process_notification_email(
        database.sessions,
        delivery_id=delivery_id,
        email_service=email,
        settings=settings,
    )
    assert old.sent is False
    assert email.notifications == []

    await _logout(client, owner_headers)
    author_headers = await _login(client, email="notification-email-author-en@example.com")
    assert (
        await client.post(path, headers=author_headers, json={"body": "Private before send"})
    ).status_code == 201
    async with database.sessions.begin() as session:
        await session.execute(
            update(CollectionItem)
            .where(CollectionItem.id == item["id"])
            .values(visibility=ResourceVisibility.PRIVATE)
        )
    await _drain(Worker(database.sessions, settings, email))
    assert email.notifications == []
    async with database.sessions() as session:
        deliveries = (
            (
                await session.execute(
                    select(NotificationEmailDelivery).order_by(NotificationEmailDelivery.created_at)
                )
            )
            .scalars()
            .all()
        )
        assert [row.suppression_reason for row in deliveries] == [
            "email_disabled",
            "notification_unavailable",
        ]


@pytest.mark.integration
async def test_transient_provider_failure_uses_existing_retry_without_duplicate_notification(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, author_headers, _item, path = await _notification_setup(
        public_views_context,
        email_enabled=True,
    )
    assert (
        await client.post(path, headers=author_headers, json={"body": "Retry safely"})
    ).status_code == 201
    async with database.sessions() as session:
        notification = await session.scalar(select(Notification))
        assert notification is not None
        notification_id = notification.id

    email = TransientOnceEmailService()
    worker = Worker(database.sessions, settings, email)
    for _ in range(5):
        assert await worker.run_once()
        async with database.sessions() as session:
            job = await session.scalar(
                select(BackgroundJob).where(
                    BackgroundJob.kind == "send_notification_email",
                    BackgroundJob.idempotency_key == f"notification:{notification_id}",
                )
            )
            if job is not None and job.status == JobStatus.RETRY_WAIT:
                break
    else:
        raise AssertionError("notification email job did not enter retry_wait")
    assert email.attempts == 1
    async with database.sessions.begin() as session:
        job = await session.scalar(
            select(BackgroundJob).where(
                BackgroundJob.idempotency_key == f"notification:{notification_id}"
            )
        )
        assert job is not None
        job.run_after = utcnow() - timedelta(seconds=1)
    await _drain(worker)
    assert email.attempts == 2
    assert len(email.notifications) == 1
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Notification)) == 1
        delivery = await session.scalar(select(NotificationEmailDelivery))
        assert delivery is not None and delivery.sent_at is not None


@pytest.mark.integration
async def test_reply_and_mention_notifications_each_enqueue_one_delivery(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, settings, author_headers, _item, path = await _notification_setup(
        public_views_context,
        email_enabled=True,
    )
    assert (
        await client.put(
            f"{PREFERENCES}/email_delivery",
            headers=author_headers,
            json={"enabled": True},
        )
    ).status_code == 200
    root = await client.post(
        path,
        headers=author_headers,
        json={"body": "Base notification only @notification-email-owner-en"},
    )
    assert root.status_code == 201

    await _logout(client, author_headers)
    owner_headers = await _login(client, email="notification-email-owner-en@example.com")
    reply = await client.post(
        f"/api/v1/comments/{root.json()['id']}/replies",
        headers=owner_headers,
        json={"body": "Reply notification only @notification-email-author-en"},
    )
    assert reply.status_code == 201
    await _logout(client, owner_headers)

    third_headers, _ = await _public_item(
        client,
        database,
        settings,
        email="notification-email-third@example.com",
        handle="notification-email-third",
    )
    assert (
        await client.put(
            f"{PREFERENCES}/email_delivery",
            headers=third_headers,
            json={"enabled": True},
        )
    ).status_code == 200
    await _logout(client, third_headers)
    author_headers = await _login(client, email="notification-email-author-en@example.com")
    edited = await client.patch(
        f"/api/v1/comments/{root.json()['id']}",
        headers=author_headers,
        json={"body": "New third-party mention @notification-email-third"},
    )
    assert edited.status_code == 200

    async with database.sessions() as session:
        notifications = (await session.execute(select(Notification))).scalars().all()
        deliveries = (await session.execute(select(NotificationEmailDelivery))).scalars().all()
        assert {row.notification_type for row in notifications} == {
            NotificationType.ITEM_COMMENT_CREATED,
            NotificationType.COMMENT_REPLY_CREATED,
            NotificationType.MENTION_CREATED,
        }
        assert {row.notification_id for row in deliveries} == {row.id for row in notifications}
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.kind == "send_notification_email")
            )
            == 3
        )


@pytest.mark.integration
async def test_type_preference_suppression_cannot_be_bypassed_by_email_opt_in(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    client, database, _settings, author_headers, _item, path = await _notification_setup(
        public_views_context,
        email_enabled=True,
    )
    await _logout(client, author_headers)
    owner_headers = await _login(client, email="notification-email-owner-en@example.com")
    assert (
        await client.put(
            f"{PREFERENCES}/item_comment_created",
            headers=owner_headers,
            json={"enabled": False},
        )
    ).status_code == 200
    await _logout(client, owner_headers)
    author_headers = await _login(client, email="notification-email-author-en@example.com")
    assert (
        await client.post(path, headers=author_headers, json={"body": "Comment still succeeds"})
    ).status_code == 201
    async with database.sessions() as session:
        assert await session.scalar(select(func.count()).select_from(Notification)) == 0
        assert (
            await session.scalar(select(func.count()).select_from(NotificationEmailDelivery)) == 0
        )
        assert (
            await session.scalar(
                select(func.count())
                .select_from(BackgroundJob)
                .where(BackgroundJob.kind == "send_notification_email")
            )
            == 0
        )


@pytest.mark.integration
async def test_notification_email_reaches_mailpit_without_comment_body(
    public_views_context: tuple[AsyncClient, Database, Settings, object],
) -> None:
    if os.getenv("SMC_RUN_MAIL_TESTS") != "1":
        pytest.skip("set SMC_RUN_MAIL_TESTS=1 in the isolated automation stack")
    mailpit_url = os.getenv("SMC_MAILPIT_API_URL", "")
    if mailpit_url != "http://mailpit:8025":
        pytest.fail("mail integration must target the isolated Compose Mailpit service")
    client, database, settings, author_headers, item, path = await _notification_setup(
        public_views_context,
        email_enabled=True,
        owner_locale="ru",
    )
    private_body = "MAILPIT-MUST-NOT-CONTAIN-THIS-COMMENT"
    assert (
        await client.post(path, headers=author_headers, json={"body": private_body})
    ).status_code == 201
    await _drain(Worker(database.sessions, settings, SMTPEmailService(settings)))

    async with AsyncClient(base_url=mailpit_url) as mailpit:
        for _ in range(20):
            response = await mailpit.get(
                "/view/latest.txt",
                params={"query": "to:notification-email-owner-ru@example.com"},
            )
            if response.status_code == 200:
                assert "Новый комментарий к модели" in response.text
                assert private_body not in response.text
                assert f"/ru/u/notification-email-owner-ru/items/{item['id']}" in response.text
                return
            await asyncio.sleep(0.1)
    raise AssertionError("Mailpit did not receive the localized notification email")
