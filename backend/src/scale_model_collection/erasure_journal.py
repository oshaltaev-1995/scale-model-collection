"""Independent immutable erasure-mandate journal and integrity verification."""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol, cast
from uuid import UUID

import boto3  # type: ignore[import-untyped]
from botocore import UNSIGNED  # type: ignore[import-untyped]
from botocore.client import Config  # type: ignore[import-untyped]
from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

from scale_model_collection.secret_files import read_secret_file

JOURNAL_FORMAT = "omaverstas-erasure-mandate"
JOURNAL_VERSION = 1
JOURNAL_PREFIX = "mandates/v1/"
MIN_RETENTION_DAYS = 730
MAX_ENTRY_BYTES = 4096


class ErasureJournalError(RuntimeError):
    """A journal operation or verification failed closed."""


@dataclass(frozen=True)
class JournalConfiguration:
    endpoint_url: str
    region: str
    bucket: str
    access_key: str
    secret_key: str
    integrity_key: bytes
    integrity_key_id: str
    retention_days: int = MIN_RETENTION_DAYS

    @classmethod
    def from_environment(cls) -> JournalConfiguration:
        required = {
            name: os.environ.get(name, "")
            for name in (
                "SMC_ERASURE_JOURNAL_ENDPOINT_URL",
                "SMC_ERASURE_JOURNAL_REGION",
                "SMC_ERASURE_JOURNAL_BUCKET",
                "SMC_ERASURE_JOURNAL_ACCESS_KEY_FILE",
                "SMC_ERASURE_JOURNAL_SECRET_KEY_FILE",
                "SMC_ERASURE_JOURNAL_INTEGRITY_KEY_FILE",
            )
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise ErasureJournalError(
                "erasure journal configuration is incomplete: " + ", ".join(sorted(missing))
            )
        try:
            retention_days = int(os.environ.get("SMC_ERASURE_JOURNAL_RETENTION_DAYS", "730"))
        except ValueError as exc:
            raise ErasureJournalError("erasure journal retention is invalid") from exc
        if retention_days < MIN_RETENTION_DAYS:
            raise ErasureJournalError("erasure journal retention is shorter than 730 days")
        access_key = read_secret_file(
            required["SMC_ERASURE_JOURNAL_ACCESS_KEY_FILE"],
            name="SMC_ERASURE_JOURNAL_ACCESS_KEY_FILE",
        )
        secret_key = read_secret_file(
            required["SMC_ERASURE_JOURNAL_SECRET_KEY_FILE"],
            name="SMC_ERASURE_JOURNAL_SECRET_KEY_FILE",
        )
        encoded_integrity_key = read_secret_file(
            required["SMC_ERASURE_JOURNAL_INTEGRITY_KEY_FILE"],
            name="SMC_ERASURE_JOURNAL_INTEGRITY_KEY_FILE",
        )
        try:
            integrity_key = base64.urlsafe_b64decode(encoded_integrity_key + "===")
        except (ValueError, binascii.Error) as exc:
            raise ErasureJournalError("erasure journal integrity key is invalid") from exc
        if len(integrity_key) != 32:
            raise ErasureJournalError("erasure journal integrity key must decode to 32 bytes")
        endpoint = required["SMC_ERASURE_JOURNAL_ENDPOINT_URL"].rstrip("/")
        if endpoint != "https://s3.cloud.ru":
            raise ErasureJournalError(
                "erasure journal endpoint is not the approved Cloud.ru endpoint"
            )
        bucket = required["SMC_ERASURE_JOURNAL_BUCKET"]
        if bucket != "omaverstas-production-erasure-journal":
            raise ErasureJournalError("erasure journal bucket is not the approved dedicated bucket")
        return cls(
            endpoint_url=endpoint,
            region=required["SMC_ERASURE_JOURNAL_REGION"],
            bucket=bucket,
            access_key=access_key,
            secret_key=secret_key,
            integrity_key=integrity_key,
            integrity_key_id=os.environ.get("SMC_ERASURE_JOURNAL_INTEGRITY_KEY_ID", "v1"),
            retention_days=retention_days,
        )


@dataclass(frozen=True)
class ErasureMandate:
    operation_id: UUID
    user_id: UUID
    mandated_at: datetime
    integrity_key_id: str
    signature: str

    @property
    def object_key(self) -> str:
        return f"{JOURNAL_PREFIX}{self.operation_id}.json"


@dataclass(frozen=True)
class JournalInventory:
    mandates: tuple[ErasureMandate, ...]
    sha256: str


class ErasureJournal(Protocol):
    async def append(
        self, *, operation_id: UUID, user_id: UUID, mandated_at: datetime
    ) -> ErasureMandate: ...

    async def get(self, *, operation_id: UUID) -> ErasureMandate | None: ...

    async def inventory(self) -> JournalInventory: ...


def _timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        raise ErasureJournalError("mandate timestamp must be timezone-aware")
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _payload(*, operation_id: UUID, user_id: UUID, mandated_at: datetime) -> dict[str, object]:
    return {
        "format": JOURNAL_FORMAT,
        "version": JOURNAL_VERSION,
        "operation_id": str(operation_id),
        "user_id": str(user_id),
        "mandated_at": _timestamp(mandated_at),
    }


def _canonical(value: dict[str, object]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def build_mandate(
    *,
    operation_id: UUID,
    user_id: UUID,
    mandated_at: datetime,
    integrity_key: bytes,
    integrity_key_id: str,
) -> tuple[ErasureMandate, bytes]:
    if len(integrity_key) != 32 or not integrity_key_id or len(integrity_key_id) > 32:
        raise ErasureJournalError("journal integrity configuration is invalid")
    payload = _payload(operation_id=operation_id, user_id=user_id, mandated_at=mandated_at)
    signed_document = {
        **payload,
        "integrity": {
            "algorithm": "HMAC-SHA256",
            "key_id": integrity_key_id,
        },
    }
    signature = hmac.new(integrity_key, _canonical(signed_document), hashlib.sha256).hexdigest()
    document = {
        **payload,
        "integrity": {
            "algorithm": "HMAC-SHA256",
            "key_id": integrity_key_id,
            "signature": signature,
        },
    }
    body = _canonical(document) + b"\n"
    return (
        ErasureMandate(
            operation_id=operation_id,
            user_id=user_id,
            mandated_at=mandated_at.astimezone(UTC),
            integrity_key_id=integrity_key_id,
            signature=signature,
        ),
        body,
    )


def verify_mandate(
    body: bytes,
    *,
    integrity_key: bytes,
    expected_key: str | None = None,
) -> ErasureMandate:
    if not body or len(body) > MAX_ENTRY_BYTES:
        raise ErasureJournalError("journal entry size is invalid")
    try:
        value = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ErasureJournalError("journal entry is not valid JSON") from exc
    if not isinstance(value, dict) or set(value) != {
        "format",
        "version",
        "operation_id",
        "user_id",
        "mandated_at",
        "integrity",
    }:
        raise ErasureJournalError("journal entry shape is invalid")
    integrity = value.get("integrity")
    if not isinstance(integrity, dict) or set(integrity) != {"algorithm", "key_id", "signature"}:
        raise ErasureJournalError("journal entry integrity metadata is invalid")
    if value["format"] != JOURNAL_FORMAT or value["version"] != JOURNAL_VERSION:
        raise ErasureJournalError("journal entry version is unsupported")
    if integrity.get("algorithm") != "HMAC-SHA256":
        raise ErasureJournalError("journal entry integrity algorithm is unsupported")
    try:
        operation_id = UUID(str(value["operation_id"]))
        user_id = UUID(str(value["user_id"]))
        mandated_at = datetime.fromisoformat(str(value["mandated_at"]).replace("Z", "+00:00"))
    except (ValueError, TypeError) as exc:
        raise ErasureJournalError("journal entry identifiers or timestamp are invalid") from exc
    if mandated_at.tzinfo is None or _timestamp(mandated_at) != value["mandated_at"]:
        raise ErasureJournalError("journal entry timestamp is not canonical UTC")
    key_id = integrity.get("key_id")
    signature = integrity.get("signature")
    if (
        not isinstance(key_id, str)
        or not key_id
        or len(key_id) > 32
        or not isinstance(signature, str)
    ):
        raise ErasureJournalError("journal entry integrity fields are invalid")
    payload = _payload(operation_id=operation_id, user_id=user_id, mandated_at=mandated_at)
    signed_document = {
        **payload,
        "integrity": {"algorithm": "HMAC-SHA256", "key_id": key_id},
    }
    expected_signature = hmac.new(
        integrity_key, _canonical(signed_document), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(signature, expected_signature):
        raise ErasureJournalError("journal entry integrity verification failed")
    mandate = ErasureMandate(
        operation_id=operation_id,
        user_id=user_id,
        mandated_at=mandated_at.astimezone(UTC),
        integrity_key_id=key_id,
        signature=signature,
    )
    if expected_key is not None and mandate.object_key != expected_key:
        raise ErasureJournalError("journal entry object key does not match its operation")
    return mandate


class S3ErasureJournal:
    """Cloud.ru S3 journal with WORM retention, version-aware reads and no delete path."""

    def __init__(self, configuration: JournalConfiguration) -> None:
        self.configuration = configuration
        self._client: Any = boto3.client(
            "s3",
            endpoint_url=configuration.endpoint_url,
            region_name=configuration.region,
            aws_access_key_id=configuration.access_key,
            aws_secret_access_key=configuration.secret_key,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                response_checksum_validation="when_required",
                connect_timeout=10,
                read_timeout=60,
                retries={"max_attempts": 4, "mode": "standard"},
            ),
        )

    async def _call(self, method: str, **kwargs: object) -> dict[str, Any]:
        try:
            function = cast(Any, getattr(self._client, method))
            return cast(dict[str, Any], await asyncio.to_thread(function, **kwargs))
        except (BotoCoreError, ClientError, OSError) as exc:
            raise ErasureJournalError(f"journal storage operation failed: {method}") from exc

    async def verify_bucket_contract(self) -> None:
        await self._call("head_bucket", Bucket=self.configuration.bucket)
        versioning = await self._call("get_bucket_versioning", Bucket=self.configuration.bucket)
        if versioning.get("Status") != "Enabled":
            raise ErasureJournalError("journal bucket versioning is not enabled")
        lock = await self._call("get_object_lock_configuration", Bucket=self.configuration.bucket)
        configuration = lock.get("ObjectLockConfiguration", {})
        rule = configuration.get("Rule", {}).get("DefaultRetention", {})
        if (
            configuration.get("ObjectLockEnabled") != "Enabled"
            or rule.get("Mode") != "COMPLIANCE"
            or int(rule.get("Days", 0)) < self.configuration.retention_days
        ):
            raise ErasureJournalError("journal bucket immutable retention contract is invalid")

    async def append(
        self, *, operation_id: UUID, user_id: UUID, mandated_at: datetime
    ) -> ErasureMandate:
        mandate, body = build_mandate(
            operation_id=operation_id,
            user_id=user_id,
            mandated_at=mandated_at,
            integrity_key=self.configuration.integrity_key,
            integrity_key_id=self.configuration.integrity_key_id,
        )
        retain_until = mandated_at.astimezone(UTC) + timedelta(
            days=self.configuration.retention_days
        )
        try:
            response = await self._call(
                "put_object",
                Bucket=self.configuration.bucket,
                Key=mandate.object_key,
                Body=body,
                ContentType="application/json",
                IfNoneMatch="*",
                ObjectLockMode="COMPLIANCE",
                ObjectLockRetainUntilDate=retain_until,
                Metadata={"journal-format": "v1"},
            )
        except ErasureJournalError as exc:
            cause = exc.__cause__
            if not isinstance(cause, ClientError) or str(
                cause.response.get("Error", {}).get("Code", "")
            ) not in {"PreconditionFailed", "412"}:
                raise
            existing = await self.get(operation_id=operation_id)
            if existing != mandate:
                raise ErasureJournalError(
                    "journal operation identity already has another mandate"
                ) from exc
            return existing
        version_id = response.get("VersionId")
        readback = await self._get_body(mandate.object_key, version_id=version_id)
        verified = verify_mandate(
            readback,
            integrity_key=self.configuration.integrity_key,
            expected_key=mandate.object_key,
        )
        if verified != mandate:
            raise ErasureJournalError("journal read-back does not match durable mandate")
        head_arguments: dict[str, object] = {
            "Bucket": self.configuration.bucket,
            "Key": mandate.object_key,
        }
        if isinstance(version_id, str):
            head_arguments["VersionId"] = version_id
        head = await self._call("head_object", **head_arguments)
        retained_until = head.get("ObjectLockRetainUntilDate")
        if (
            head.get("ObjectLockMode") != "COMPLIANCE"
            or not isinstance(retained_until, datetime)
            or retained_until.astimezone(UTC) < retain_until - timedelta(seconds=1)
        ):
            raise ErasureJournalError("journal object does not report required immutable retention")
        return verified

    async def _get_body(self, key: str, *, version_id: object = None) -> bytes:
        arguments: dict[str, object] = {"Bucket": self.configuration.bucket, "Key": key}
        if isinstance(version_id, str):
            arguments["VersionId"] = version_id
        response = await self._call("get_object", **arguments)
        try:
            body = cast(bytes, await asyncio.to_thread(response["Body"].read, MAX_ENTRY_BYTES + 1))
        except (BotoCoreError, ClientError, OSError, KeyError) as exc:
            raise ErasureJournalError("journal object body could not be read") from exc
        return body

    async def get(self, *, operation_id: UUID) -> ErasureMandate | None:
        key = f"{JOURNAL_PREFIX}{operation_id}.json"
        try:
            body = await self._get_body(key)
        except ErasureJournalError as exc:
            cause = exc.__cause__
            if isinstance(cause, ClientError) and (
                str(cause.response.get("Error", {}).get("Code", ""))
                in {"NoSuchKey", "NotFound", "404"}
                or cause.response.get("ResponseMetadata", {}).get("HTTPStatusCode") == 404
            ):
                return None
            raise
        return verify_mandate(
            body, integrity_key=self.configuration.integrity_key, expected_key=key
        )

    async def inventory(self) -> JournalInventory:
        versions: list[dict[str, Any]] = []
        markers: list[dict[str, Any]] = []
        key_marker: str | None = None
        version_marker: str | None = None
        while True:
            arguments: dict[str, object] = {
                "Bucket": self.configuration.bucket,
                "Prefix": JOURNAL_PREFIX,
            }
            if key_marker is not None:
                arguments["KeyMarker"] = key_marker
            if version_marker is not None:
                arguments["VersionIdMarker"] = version_marker
            page = await self._call("list_object_versions", **arguments)
            versions.extend(cast(list[dict[str, Any]], page.get("Versions", [])))
            markers.extend(cast(list[dict[str, Any]], page.get("DeleteMarkers", [])))
            if not page.get("IsTruncated"):
                break
            key_marker = cast(str | None, page.get("NextKeyMarker"))
            version_marker = cast(str | None, page.get("NextVersionIdMarker"))
            if key_marker is None:
                raise ErasureJournalError("journal version listing pagination is invalid")
        if markers:
            raise ErasureJournalError("journal contains a delete marker")
        by_key: dict[str, dict[str, Any]] = {}
        for item in versions:
            key = item.get("Key")
            if not isinstance(key, str) or not key.startswith(JOURNAL_PREFIX):
                raise ErasureJournalError("journal version listing contains an invalid key")
            if key in by_key:
                raise ErasureJournalError("journal object has multiple versions")
            by_key[key] = item
        mandates: list[ErasureMandate] = []
        inventory_digest = hashlib.sha256()
        for key in sorted(by_key):
            version_id = by_key[key].get("VersionId")
            if not isinstance(version_id, str):
                raise ErasureJournalError("journal object version identity is missing")
            body = await self._get_body(key, version_id=version_id)
            mandate = verify_mandate(
                body,
                integrity_key=self.configuration.integrity_key,
                expected_key=key,
            )
            mandates.append(mandate)
            inventory_digest.update(key.encode("utf-8") + b"\0" + version_id.encode("utf-8"))
            inventory_digest.update(b"\0" + hashlib.sha256(body).digest())
        return JournalInventory(
            mandates=tuple(mandates),
            sha256=inventory_digest.hexdigest(),
        )

    async def assert_delete_denied(self, *, mandate: ErasureMandate) -> None:
        """Provider smoke only: the journal credential must not be able to delete."""

        try:
            await self._call(
                "delete_object", Bucket=self.configuration.bucket, Key=mandate.object_key
            )
        except ErasureJournalError as exc:
            cause = exc.__cause__
            if isinstance(cause, ClientError) and (
                str(cause.response.get("Error", {}).get("Code", ""))
                in {"AccessDenied", "Forbidden", "403"}
                or cause.response.get("ResponseMetadata", {}).get("HTTPStatusCode") == 403
            ):
                return
            raise
        raise ErasureJournalError("journal credential unexpectedly deleted an immutable object")

    async def assert_anonymous_denied(self, *, mandate: ErasureMandate) -> None:
        client: Any = boto3.client(
            "s3",
            endpoint_url=self.configuration.endpoint_url,
            region_name=self.configuration.region,
            config=Config(
                signature_version=UNSIGNED,
                s3={"addressing_style": "path"},
                connect_timeout=10,
                read_timeout=30,
                retries={"max_attempts": 2, "mode": "standard"},
            ),
        )
        for method, arguments in (
            (
                "list_objects_v2",
                {"Bucket": self.configuration.bucket, "Prefix": JOURNAL_PREFIX, "MaxKeys": 1},
            ),
            (
                "get_object",
                {"Bucket": self.configuration.bucket, "Key": mandate.object_key},
            ),
        ):
            try:
                await asyncio.to_thread(getattr(client, method), **arguments)
            except ClientError as exc:
                status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
                if isinstance(status, int) and 400 <= status < 500:
                    continue
                raise ErasureJournalError(
                    "anonymous journal probe had an indeterminate result"
                ) from exc
            except (BotoCoreError, OSError) as exc:
                raise ErasureJournalError("anonymous journal probe failed") from exc
            raise ErasureJournalError("journal bucket permits anonymous access")
