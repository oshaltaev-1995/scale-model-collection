"""One-time, non-destructive Postbox Easy DKIM provisioning and verification."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Protocol, cast

import boto3  # type: ignore[import-untyped]
from botocore.config import Config as BotoConfig  # type: ignore[import-untyped]
from botocore.exceptions import (  # type: ignore[import-untyped]
    BotoCoreError,
    ClientError,
    NoCredentialsError,
    ParamValidationError,
    PartialCredentialsError,
)

from scale_model_collection.secret_files import read_secret_file

DOMAIN = "omaverstas.com"
ENDPOINT = "https://postbox.cloud.yandex.net"
REGION = "ru-central1"
DKIM_TARGET_SUFFIX = "dkim.pstbx.ru"
DEFAULT_ACCESS_KEY_FILE = Path("/run/secrets/yandex_postbox_access_key_id")
DEFAULT_SECRET_KEY_FILE = Path("/run/secrets/yandex_postbox_secret_access_key")
_TOKEN = re.compile(r"[a-zA-Z0-9_-]{1,63}")


class PostboxIdentityClient(Protocol):
    def create_email_identity(self, **kwargs: object) -> dict[str, object]: ...

    def get_email_identity(self, **kwargs: object) -> dict[str, object]: ...


def _client(access_key_file: Path, secret_key_file: Path) -> PostboxIdentityClient:
    access_key = read_secret_file(str(access_key_file), name="POSTBOX_ACCESS_KEY_FILE")
    secret_key = read_secret_file(str(secret_key_file), name="POSTBOX_SECRET_KEY_FILE")
    if (
        re.fullmatch(r"YC[a-zA-Z0-9_-]{23}", access_key) is None
        or re.fullmatch(r"YC[a-zA-Z0-9_-]{38}", secret_key) is None
    ):
        raise ValueError("Postbox static-key pair has an unsupported format")
    return cast(
        PostboxIdentityClient,
        boto3.client(
            "sesv2",
            region_name=REGION,
            endpoint_url=ENDPOINT,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            config=BotoConfig(
                connect_timeout=5,
                read_timeout=15,
                retries={"max_attempts": 0},
                user_agent_extra="oma-verstas-postbox-provisioning/1",
            ),
        ),
    )


def _error_code(error: ClientError) -> str:
    details = error.response.get("Error", {})
    return str(details.get("Code", "")) if isinstance(details, dict) else ""


def _identity_missing(error: ClientError) -> bool:
    metadata = error.response.get("ResponseMetadata", {})
    status = metadata.get("HTTPStatusCode", 0) if isinstance(metadata, dict) else 0
    return status == 404 or _error_code(error) == "NotFoundException"


def _dkim_records(state: dict[str, object]) -> list[dict[str, object]]:
    dkim = state.get("DkimAttributes")
    if not isinstance(dkim, dict):
        raise ValueError("Postbox response did not contain DKIM attributes")
    if dkim.get("SigningAttributesOrigin") != "AWS_SES":
        raise ValueError("Postbox identity is not configured for Easy DKIM")
    raw_tokens = dkim.get("Tokens")
    if not isinstance(raw_tokens, list):
        raise ValueError("Postbox response did not contain Easy DKIM selectors")
    tokens = [token for token in raw_tokens if isinstance(token, str) and _TOKEN.fullmatch(token)]
    if len(tokens) != 2 or len(set(tokens)) != 2 or len(tokens) != len(raw_tokens):
        raise ValueError("Postbox did not return exactly two valid Easy DKIM selectors")
    return [
        {
            "cloudflare_name": f"{token}._domainkey",
            "fqdn": f"{token}._domainkey.{DOMAIN}",
            "proxied": False,
            "target": f"{token}.{DKIM_TARGET_SUFFIX}",
            "ttl": "auto",
            "type": "CNAME",
        }
        for token in tokens
    ]


def _safe_result(state: dict[str, object], *, action: str) -> dict[str, object]:
    dkim = state.get("DkimAttributes")
    if not isinstance(dkim, dict):
        raise ValueError("Postbox response did not contain DKIM attributes")
    verified = state.get("VerifiedForSendingStatus") is True
    dkim_status = dkim.get("Status")
    if not isinstance(dkim_status, str):
        raise ValueError("Postbox response did not contain a DKIM status")
    signing_enabled = dkim.get("SigningEnabled") is True
    return {
        "action": action,
        "cname_records": _dkim_records(state),
        "dkim_signing_enabled": signing_enabled,
        "dkim_status": dkim_status,
        "domain": DOMAIN,
        "ready_for_sending": verified and signing_enabled and dkim_status == "SUCCESS",
        "verified_for_sending": verified,
    }


def create_easy_dkim(client: PostboxIdentityClient) -> dict[str, object]:
    """Create exactly one Easy DKIM identity, or inspect the existing identity."""

    try:
        state = client.get_email_identity(EmailIdentity=DOMAIN)
        return _safe_result(state, action="existing")
    except ClientError as error:
        if not _identity_missing(error):
            raise
    # Omitting DkimSigningAttributes is the documented Easy DKIM RSA-2048 request.
    state = client.create_email_identity(EmailIdentity=DOMAIN)
    return _safe_result(state, action="created")


def verify_identity(client: PostboxIdentityClient) -> tuple[dict[str, object], int]:
    result = _safe_result(client.get_email_identity(EmailIdentity=DOMAIN), action="verified")
    return result, 0 if result["ready_for_sending"] is True else 2


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="OMA VERSTAS Postbox Easy DKIM operator tool")
    parser.add_argument("action", choices=("create-easy-dkim", "verify"))
    parser.add_argument("--access-key-file", type=Path, default=DEFAULT_ACCESS_KEY_FILE)
    parser.add_argument("--secret-key-file", type=Path, default=DEFAULT_SECRET_KEY_FILE)
    args = parser.parse_args(argv)
    try:
        client = _client(args.access_key_file, args.secret_key_file)
        if args.action == "create-easy-dkim":
            result, exit_code = create_easy_dkim(client), 0
        else:
            result, exit_code = verify_identity(client)
    except (
        BotoCoreError,
        ClientError,
        NoCredentialsError,
        ParamValidationError,
        PartialCredentialsError,
        ValueError,
    ):
        print("Postbox identity operation failed", file=sys.stderr)
        raise SystemExit(1) from None
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
