#!/usr/bin/env python3
"""Run the bounded RELEASE-CLOSURE-2 Mailganer live-send proof."""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import secrets
import stat
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

MAILGANER_KEY = Path("/etc/omaverstas/secrets/mailganer_api_key")
STATE_ROOT = Path("/var/lib/omaverstas/email-activation")
IMAGE_PATTERN = re.compile(r"^ghcr\.io/oshaltaev-1995/oma-verstas-backend@sha256:[0-9a-f]{64}$")


def _write_secret(root: Path, name: str, value: str) -> Path:
    target = root / name
    descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as destination:
        destination.write(value)
    return target


def _validate_operator_inputs(image: str, recipient: str) -> str:
    if IMAGE_PATTERN.fullmatch(image) is None:
        raise ValueError("image must be the reviewed immutable OMA VERSTAS backend digest")
    normalized = recipient.strip()
    if (
        normalized != recipient
        or len(normalized) > 254
        or normalized.count("@") != 1
        or any(character.isspace() for character in normalized)
        or not all(normalized.split("@"))
    ):
        raise ValueError("controlled recipient must be one bounded email address")
    return normalized


def _verify_key_file() -> None:
    metadata = MAILGANER_KEY.stat()
    if (
        not stat.S_ISREG(metadata.st_mode)
        or metadata.st_uid != 0
        or metadata.st_gid != 0
        or stat.S_IMODE(metadata.st_mode) != 0o600
        or not (16 <= metadata.st_size <= 4096)
    ):
        raise ValueError("Mailganer credential does not satisfy the root-owned 0600 contract")


def _docker_run(image: str, temporary: Path, recipient_file: Path) -> dict[str, object]:
    mounts = {
        temporary / "runtime_password": "/run/secrets/runtime_password",
        temporary / "email_payload_key": "/run/secrets/email_payload_key",
        temporary / "s3_access_key": "/run/secrets/s3_access_key",
        temporary / "s3_secret_key": "/run/secrets/s3_secret_key",
        MAILGANER_KEY: "/run/secrets/mailganer_api_key",
        recipient_file: "/run/secrets/controlled_recipient",
    }
    environment = {
        "SMC_ENVIRONMENT": "production",
        "SMC_PROCESS_ROLE": "worker",
        "SMC_DEBUG": "false",
        "SMC_LOG_JSON": "true",
        "SMC_MESSAGING_EXCHANGE_ENABLED": "false",
        "SMC_COMMUNITY_NETWORK_ENABLED": "false",
        "SMC_DB_HOST": "database.internal.invalid",
        "SMC_POSTGRES_DB": "omaverstas",
        "SMC_DB_RUNTIME_PASSWORD_FILE": "/run/secrets/runtime_password",
        "SMC_PUBLIC_APP_URL": "https://omaverstas.com",
        "SMC_PUBLIC_APP_LOCALE_PATH_EN": "/en",
        "SMC_PUBLIC_APP_LOCALE_PATH_RU": "/ru",
        "SMC_SESSION_COOKIE_NAME": "__Host-smc-session",
        "SMC_EMAIL_PROVIDER": "mailganer",
        "SMC_EMAIL_PAYLOAD_KEY_FILE": "/run/secrets/email_payload_key",
        "SMC_EMAIL_API_KEY_FILE": "/run/secrets/mailganer_api_key",
        "SMC_EMAIL_SENDER_NAME": "OMA VERSTAS",
        "SMC_EMAIL_SENDER_ADDRESS": "noreply@omaverstas.com",
        "SMC_EMAIL_SENDING_DOMAIN": "omaverstas.com",
        "SMC_S3_ENDPOINT_URL": "https://storage.yandexcloud.net",
        "SMC_S3_PUBLIC_ENDPOINT_URL": "https://storage.yandexcloud.net",
        "SMC_S3_REGION": "ru-central1",
        "SMC_S3_BUCKET": "omaverstas-production-media",
        "SMC_S3_ACCESS_KEY_FILE": "/run/secrets/s3_access_key",
        "SMC_S3_SECRET_KEY_FILE": "/run/secrets/s3_secret_key",
        "SMC_S3_MANAGE_BUCKET": "false",
    }
    command = [
        "docker",
        "run",
        "--rm",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=128",
        "--tmpfs=/tmp:rw,noexec,nosuid,size=16m",
    ]
    for source, destination in mounts.items():
        command.extend(("--mount", f"type=bind,src={source},dst={destination},readonly"))
    for name, value in environment.items():
        command.extend(("--env", f"{name}={value}"))
    command.extend(
        (
            "--entrypoint",
            "/app/.venv/bin/python",
            image,
            "-m",
            "scale_model_collection.email_ops",
            "live-smoke",
            "--recipient-file",
            "/run/secrets/controlled_recipient",
            "--confirm-live-send",
        )
    )
    completed = subprocess.run(  # noqa: S603 - fixed docker argv; image is allowlisted by digest
        command, check=True, capture_output=True, text=True
    )
    result = cast(dict[str, object], json.loads(completed.stdout))
    if result.get("status") != "accepted" or result.get("accepted_messages") != 10:
        raise RuntimeError("live-send result did not satisfy the ten-message acceptance contract")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error("runner must execute as root")
    recipient = _validate_operator_inputs(args.image, input("Controlled recipient email: ").strip())
    if input("Type SEND 10 EMAILS to continue: ").strip() != "SEND 10 EMAILS":
        parser.error("live send was not confirmed")
    _verify_key_file()
    STATE_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(STATE_ROOT, 0o700)
    with tempfile.TemporaryDirectory(prefix="work-", dir=STATE_ROOT) as directory:
        temporary = Path(directory)
        os.chmod(temporary, 0o700)
        _write_secret(temporary, "runtime_password", secrets.token_urlsafe(32))
        _write_secret(
            temporary,
            "email_payload_key",
            base64.urlsafe_b64encode(os.urandom(32)).decode("ascii"),
        )
        _write_secret(temporary, "s3_access_key", "smoke-" + secrets.token_hex(16))
        _write_secret(temporary, "s3_secret_key", secrets.token_urlsafe(48))
        recipient_file = _write_secret(temporary, "controlled_recipient", recipient)
        result = _docker_run(args.image, temporary, recipient_file)
    evidence = {
        "accepted_messages": result["accepted_messages"],
        "feature_flags": {
            "community_network": False,
            "messaging_exchange": False,
        },
        "image": args.image,
        "locales": result["locales"],
        "provider": result["provider"],
        "recipient_retained": False,
        "status": "accepted",
        "tested_at": datetime.now(UTC).isoformat(),
        "types": result["types"],
    }
    args.evidence.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(args.evidence.parent, 0o700)
    descriptor = os.open(args.evidence, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as destination:
        json.dump(evidence, destination, sort_keys=True)
        destination.write("\n")
    print(json.dumps(evidence, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
