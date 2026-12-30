"""Both languages across all manual interventions, with no external mail."""

import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from tests.unit.test_mailganer_email import _production_settings, _transport

from scale_model_collection.email import (
    MailganerEmailService,
    ModerationEmailCommand,
    ModerationNotice,
    PermanentEmailError,
    render_account_email,
)


@pytest.mark.parametrize("locale", ["en", "ru"])
@pytest.mark.parametrize("kind", list(ModerationNotice))
async def test_moderation_transactional_copy(kind, locale):
    seen = []

    def accept(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"status": "OK", "message_id": "test-notice"})

    service = MailganerEmailService(_production_settings(), transport=_transport(accept))
    command = ModerationEmailCommand(
        intent_id=uuid4(),
        recipient="synthetic@example.invalid",
        locale=locale,
        link=f'https://test.invalid/{locale}/privacy?q=1&x="<tag>',
        expires_at=datetime(2026, 12, 31, 20, 7, tzinfo=UTC),
    )
    assert await service.send_account_email(kind, command) == "test-notice"
    assert len(seen) == 1
    sent = seen[0]
    assert sent["email_to"] == command.recipient
    assert sent["track_open"] is sent["track_click"] is False
    assert sent["x_track_id"] == str(command.intent_id)
    assert ("а" in sent["message_text_plain"]) == (locale == "ru")
    assert ("20:07 UTC" in sent["message_text_plain"]) == (kind == ModerationNotice.RESTRICTED)
    assert command.link in sent["message_text_plain"]
    assert "&amp;x=&quot;&lt;tag&gt;" in sent["message_text"]
    assert command.recipient not in sent["message_text"]
    assert sent["subject"].startswith("OMA VERSTAS · ")


@pytest.mark.parametrize(
    "kind,locale", [("posting_restricted", "ru"), ("other", "en"), ("account_disabled", "de")]
)
def test_moderation_notice_fails_closed_for_unknown_copy_or_missing_expiry(kind, locale):
    with pytest.raises(PermanentEmailError):
        render_account_email(
            kind,
            ModerationEmailCommand(
                uuid4(), "synthetic@example.invalid", locale, "https://test.invalid"
            ),
        )
