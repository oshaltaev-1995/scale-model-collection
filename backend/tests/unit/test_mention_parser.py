"""Deterministic P6.5 mention-token parsing."""

import pytest

from scale_model_collection.mentions import CommentMentionLimitError, parse_mention_handles


def test_parser_recognizes_canonical_handles_at_safe_boundaries() -> None:
    body = "@Collector, (@other-user).\nagain @collector and end @third3"

    assert parse_mention_handles(body) == ("collector", "other-user", "third3")


@pytest.mark.parametrize(
    "body",
    [
        "name@example.com",
        "prefix@collector",
        "@ab",
        "@collector--name",
        "@collector_name",
        "@@collector",
        "коллектор@collector",
        "＠collector",
    ],
)
def test_parser_ignores_email_identifier_malformed_and_unicode_lookalike_tokens(body: str) -> None:
    assert parse_mention_handles(body) == ()


def test_parser_enforces_ten_distinct_syntactic_handles_without_resolution() -> None:
    accepted = " ".join(f"@user-{index}" for index in range(10))
    rejected = f"{accepted} @user-10"

    assert len(parse_mention_handles(accepted)) == 10
    with pytest.raises(CommentMentionLimitError):
        parse_mention_handles(rejected)
