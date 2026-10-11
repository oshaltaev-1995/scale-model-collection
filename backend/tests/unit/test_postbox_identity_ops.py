"""Postbox identity provisioning exposes only exact safe Easy DKIM records."""

from __future__ import annotations

from typing import Any

import pytest
from botocore.exceptions import ClientError

from scale_model_collection.postbox_identity_ops import (
    create_easy_dkim,
    verify_identity,
)


def _state(*, verified: bool = False, status: str = "PENDING") -> dict[str, object]:
    return {
        "IdentityType": "DOMAIN",
        "VerifiedForSendingStatus": verified,
        "DkimAttributes": {
            "SigningEnabled": True,
            "Status": status,
            "SigningAttributesOrigin": "AWS_SES",
            "Tokens": ["selectorOne123", "selectorTwo456"],
        },
    }


class IdentityClient:
    def __init__(self, *, existing: dict[str, object] | None = None) -> None:
        self.existing = existing
        self.get_requests: list[dict[str, object]] = []
        self.create_requests: list[dict[str, object]] = []

    def get_email_identity(self, **kwargs: object) -> dict[str, object]:
        self.get_requests.append(kwargs)
        if self.existing is not None:
            return self.existing
        raise ClientError(
            {
                "Error": {"Code": "NotFoundException", "Message": "private provider detail"},
                "ResponseMetadata": {"HTTPStatusCode": 404},
            },
            "GetEmailIdentity",
        )

    def create_email_identity(self, **kwargs: object) -> dict[str, object]:
        self.create_requests.append(kwargs)
        return _state()


def test_create_uses_default_easy_dkim_and_printable_cloudflare_records() -> None:
    client = IdentityClient()

    result = create_easy_dkim(client)

    assert client.get_requests == [{"EmailIdentity": "omaverstas.com"}]
    assert client.create_requests == [{"EmailIdentity": "omaverstas.com"}]
    assert result == {
        "action": "created",
        "cname_records": [
            {
                "cloudflare_name": "selectorOne123._domainkey",
                "fqdn": "selectorOne123._domainkey.omaverstas.com",
                "proxied": False,
                "target": "selectorOne123.dkim.pstbx.ru",
                "ttl": "auto",
                "type": "CNAME",
            },
            {
                "cloudflare_name": "selectorTwo456._domainkey",
                "fqdn": "selectorTwo456._domainkey.omaverstas.com",
                "proxied": False,
                "target": "selectorTwo456.dkim.pstbx.ru",
                "ttl": "auto",
                "type": "CNAME",
            },
        ],
        "dkim_signing_enabled": True,
        "dkim_status": "PENDING",
        "domain": "omaverstas.com",
        "ready_for_sending": False,
        "verified_for_sending": False,
    }


def test_create_is_idempotent_for_existing_easy_dkim_identity() -> None:
    client = IdentityClient(existing=_state())
    result = create_easy_dkim(client)
    assert result["action"] == "existing"
    assert client.create_requests == []


@pytest.mark.parametrize(
    "dkim",
    [
        {"SigningAttributesOrigin": "EXTERNAL", "Tokens": ["one", "two"]},
        {"SigningAttributesOrigin": "AWS_SES", "Tokens": ["only-one"]},
        {"SigningAttributesOrigin": "AWS_SES", "Tokens": ["bad.value", "two"]},
    ],
)
def test_create_rejects_non_easy_or_invalid_dkim_shape(dkim: dict[str, Any]) -> None:
    state = _state()
    state["DkimAttributes"] = dkim
    with pytest.raises(ValueError):
        create_easy_dkim(IdentityClient(existing=state))


def test_verify_exit_state_is_authoritative_and_contains_no_credentials() -> None:
    result, exit_code = verify_identity(
        IdentityClient(existing=_state(verified=True, status="SUCCESS"))
    )
    assert exit_code == 0
    assert result["ready_for_sending"] is True
    rendered = str(result).casefold()
    assert "secret" not in rendered
    assert "access_key" not in rendered


def test_verify_pending_is_not_success() -> None:
    result, exit_code = verify_identity(IdentityClient(existing=_state()))
    assert exit_code == 2
    assert result["ready_for_sending"] is False
