"""Pure M2 validation and messaging-abuse policy coverage."""

from datetime import timedelta

import pytest

from scale_model_collection.direct_message_reports import (
    DirectMessageReportValidationError,
    clean_direct_message_report_details,
    clean_retention_hold_reason,
)
from scale_model_collection.messaging_abuse import (
    MESSAGING_RATE_WINDOWS,
    MessagingAbusePolicyError,
    persistence_events_for_send,
)
from scale_model_collection.models import CommunityAbuseEventType, DiscussionReportReason


def test_report_details_and_hold_reason_are_bounded_normalized_plaintext() -> None:
    assert (
        clean_direct_message_report_details(
            "  context\r\nline  ",
            reason=DiscussionReportReason.SPAM,
        )
        == "context\nline"
    )
    assert clean_retention_hold_reason("  safety\rhold  ") == "safety\nhold"
    with pytest.raises(DirectMessageReportValidationError):
        clean_direct_message_report_details(None, reason=DiscussionReportReason.OTHER)
    for invalid in ("", "x" * 1001, "unsafe\ttext"):
        with pytest.raises(DirectMessageReportValidationError):
            clean_retention_hold_reason(invalid)


def test_send_persistence_outcome_maps_only_new_work_to_rate_events() -> None:
    assert (
        persistence_events_for_send(
            message_created=False,
            conversation_created=False,
        )
        == ()
    )
    assert persistence_events_for_send(
        message_created=True,
        conversation_created=False,
    ) == (CommunityAbuseEventType.DIRECT_MESSAGE_SENT,)
    assert persistence_events_for_send(
        message_created=True,
        conversation_created=True,
    ) == (
        CommunityAbuseEventType.DIRECT_MESSAGE_SENT,
        CommunityAbuseEventType.NEW_DIRECT_CONVERSATION,
    )
    with pytest.raises(MessagingAbusePolicyError):
        persistence_events_for_send(message_created=False, conversation_created=True)


def test_exact_messaging_rate_policy_is_declared() -> None:
    assert set(MESSAGING_RATE_WINDOWS) == {
        CommunityAbuseEventType.DIRECT_MESSAGE_SENT,
        CommunityAbuseEventType.NEW_DIRECT_CONVERSATION,
        CommunityAbuseEventType.DIRECT_MESSAGE_REPORT_CREATED,
    }
    assert [
        (window.limit, window.duration)
        for window in MESSAGING_RATE_WINDOWS[CommunityAbuseEventType.DIRECT_MESSAGE_SENT]
    ] == [(30, timedelta(minutes=10)), (200, timedelta(hours=24))]
    assert [
        (window.limit, window.duration)
        for window in MESSAGING_RATE_WINDOWS[CommunityAbuseEventType.NEW_DIRECT_CONVERSATION]
    ] == [(5, timedelta(minutes=10)), (20, timedelta(hours=24))]
    assert [
        (window.limit, window.duration)
        for window in MESSAGING_RATE_WINDOWS[CommunityAbuseEventType.DIRECT_MESSAGE_REPORT_CREATED]
    ] == [(10, timedelta(minutes=10)), (50, timedelta(hours=24))]
