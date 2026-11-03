"""Provider-neutral private object-storage boundary backed by the S3 API."""

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol, cast

import boto3  # type: ignore[import-untyped]
from botocore.client import Config  # type: ignore[import-untyped]
from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

from scale_model_collection.config import Settings


class StorageError(Exception):
    """A private-storage operation could not be completed safely."""


class StorageNotFound(StorageError):
    """The exact object key does not exist."""


class StorageVersionMismatch(StorageError):
    """The exact object changed after it was inspected."""


@dataclass(frozen=True)
class ObjectMetadata:
    byte_size: int
    content_type: str | None


@dataclass(frozen=True)
class VersionedObject:
    body: bytes
    etag: str
    version_id: str | None


@dataclass(frozen=True)
class UploadGrant:
    url: str
    fields: dict[str, str]
    expires_at: datetime


@dataclass(frozen=True)
class ReadGrant:
    url: str
    expires_at: datetime


class ObjectStorage(Protocol):
    async def ensure_bucket(self, *, allowed_origin: str) -> None: ...

    async def check_readiness(self, *, timeout_seconds: float) -> None: ...

    async def create_upload_grant(
        self, *, key: str, max_bytes: int, expires_seconds: int
    ) -> UploadGrant: ...

    async def create_read_grant(self, *, key: str, expires_seconds: int) -> ReadGrant: ...

    async def head(self, *, key: str) -> ObjectMetadata: ...

    async def get(self, *, key: str) -> bytes: ...

    async def get_versioned(self, *, key: str) -> VersionedObject: ...

    async def download_to_path(self, *, key: str, path: Path) -> None: ...

    async def put(self, *, key: str, body: bytes, content_type: str) -> None: ...

    async def put_path(self, *, key: str, path: Path, content_type: str) -> None: ...

    async def copy(self, *, source_key: str, destination_key: str) -> None: ...

    async def delete(self, *, key: str) -> None: ...

    async def delete_if_version(self, *, key: str, etag: str, version_id: str | None) -> None: ...


class UnavailableStorage:
    """Explicit boundary for tests that do not configure private storage."""

    @staticmethod
    def _unavailable() -> StorageError:
        return StorageError("private object storage is not configured")

    async def ensure_bucket(self, *, allowed_origin: str) -> None:
        raise self._unavailable()

    async def check_readiness(self, *, timeout_seconds: float) -> None:
        del timeout_seconds
        raise self._unavailable()

    async def create_upload_grant(
        self, *, key: str, max_bytes: int, expires_seconds: int
    ) -> UploadGrant:
        raise self._unavailable()

    async def create_read_grant(self, *, key: str, expires_seconds: int) -> ReadGrant:
        raise self._unavailable()

    async def head(self, *, key: str) -> ObjectMetadata:
        raise self._unavailable()

    async def get(self, *, key: str) -> bytes:
        raise self._unavailable()

    async def get_versioned(self, *, key: str) -> VersionedObject:
        raise self._unavailable()

    async def download_to_path(self, *, key: str, path: Path) -> None:
        raise self._unavailable()

    async def put(self, *, key: str, body: bytes, content_type: str) -> None:
        raise self._unavailable()

    async def put_path(self, *, key: str, path: Path, content_type: str) -> None:
        raise self._unavailable()

    async def copy(self, *, source_key: str, destination_key: str) -> None:
        raise self._unavailable()

    async def delete(self, *, key: str) -> None:
        raise self._unavailable()

    async def delete_if_version(self, *, key: str, etag: str, version_id: str | None) -> None:
        raise self._unavailable()


class S3ObjectStorage:
    """Small portable S3 subset; canonical data remains internal object keys."""

    def __init__(self, settings: Settings) -> None:
        if not settings.storage_configured:
            raise ValueError("private object storage is not configured")
        access_key = settings.s3_access_key
        secret_key = settings.s3_secret_key
        endpoint_url = settings.s3_endpoint_url
        public_endpoint_url = settings.s3_public_endpoint_url
        region = settings.s3_region
        bucket = settings.s3_bucket
        if (
            access_key is None
            or secret_key is None
            or endpoint_url is None
            or public_endpoint_url is None
            or region is None
            or bucket is None
        ):
            raise ValueError("private object storage settings are incomplete")
        common: dict[str, Any] = {
            "service_name": "s3",
            "region_name": region,
            "aws_access_key_id": access_key.get_secret_value(),
            "aws_secret_access_key": secret_key.get_secret_value(),
            "config": Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                response_checksum_validation="when_required",
            ),
        }
        self._client: Any = boto3.client(endpoint_url=str(endpoint_url).rstrip("/"), **common)
        self._signing_client: Any = boto3.client(
            endpoint_url=str(public_endpoint_url).rstrip("/"), **common
        )
        self._bucket = bucket
        self._manage_bucket = settings.s3_manage_bucket

    @staticmethod
    def _translate(error: Exception) -> StorageError:
        if isinstance(error, ClientError):
            code = str(error.response.get("Error", {}).get("Code", ""))
            status = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if code in {"NoSuchBucket", "NoSuchKey", "NotFound", "404"} or status == 404:
                return StorageNotFound("object does not exist")
            if code in {"PreconditionFailed", "412"} or status == 412:
                return StorageVersionMismatch("object changed before conditional delete")
        return StorageError("private object storage operation failed")

    async def _call(self, method: str, **kwargs: object) -> Any:
        try:
            function = cast(Any, getattr(self._client, method))
            return await asyncio.to_thread(function, **kwargs)
        except (BotoCoreError, ClientError, OSError) as exc:
            raise self._translate(exc) from exc

    async def ensure_bucket(self, *, allowed_origin: str) -> None:
        try:
            await self._call("head_bucket", Bucket=self._bucket)
        except StorageNotFound:
            if not self._manage_bucket:
                raise StorageError("configured private bucket does not exist") from None
            await self._call("create_bucket", Bucket=self._bucket)
        if not self._manage_bucket:
            return
        await self._call(
            "put_bucket_cors",
            Bucket=self._bucket,
            CORSConfiguration={
                "CORSRules": [
                    {
                        "AllowedHeaders": ["Content-Type"],
                        "AllowedMethods": ["POST", "GET", "HEAD"],
                        "AllowedOrigins": [allowed_origin],
                        "ExposeHeaders": ["ETag"],
                        "MaxAgeSeconds": 300,
                    }
                ]
            },
        )

    async def check_readiness(self, *, timeout_seconds: float) -> None:
        """Perform an exact, read-only bucket metadata request; never enumerate objects."""

        async with asyncio.timeout(timeout_seconds):
            await self._call("head_bucket", Bucket=self._bucket)

    async def create_upload_grant(
        self, *, key: str, max_bytes: int, expires_seconds: int
    ) -> UploadGrant:
        try:
            value = cast(
                dict[str, object],
                self._signing_client.generate_presigned_post(
                    Bucket=self._bucket,
                    Key=key,
                    Fields={"success_action_status": "204"},
                    Conditions=[
                        {"success_action_status": "204"},
                        ["content-length-range", 1, max_bytes],
                    ],
                    ExpiresIn=expires_seconds,
                ),
            )
        except (BotoCoreError, ClientError, OSError) as exc:
            raise self._translate(exc) from exc
        return UploadGrant(
            url=str(value["url"]),
            fields={
                str(key): str(item)
                for key, item in cast(dict[object, object], value["fields"]).items()
            },
            expires_at=datetime.now(UTC) + timedelta(seconds=expires_seconds),
        )

    async def create_read_grant(self, *, key: str, expires_seconds: int) -> ReadGrant:
        try:
            url = self._signing_client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=expires_seconds,
                HttpMethod="GET",
            )
        except (BotoCoreError, ClientError, OSError) as exc:
            raise self._translate(exc) from exc
        return ReadGrant(
            url=str(url), expires_at=datetime.now(UTC) + timedelta(seconds=expires_seconds)
        )

    async def head(self, *, key: str) -> ObjectMetadata:
        response = cast(
            dict[str, object], await self._call("head_object", Bucket=self._bucket, Key=key)
        )
        return ObjectMetadata(
            byte_size=int(cast(int, response["ContentLength"])),
            content_type=str(response["ContentType"]) if response.get("ContentType") else None,
        )

    async def get(self, *, key: str) -> bytes:
        response = cast(
            dict[str, Any], await self._call("get_object", Bucket=self._bucket, Key=key)
        )
        try:
            return cast(bytes, await asyncio.to_thread(response["Body"].read))
        except (BotoCoreError, ClientError, OSError) as exc:
            raise self._translate(exc) from exc

    async def get_versioned(self, *, key: str) -> VersionedObject:
        response = cast(
            dict[str, Any], await self._call("get_object", Bucket=self._bucket, Key=key)
        )
        try:
            body = cast(bytes, await asyncio.to_thread(response["Body"].read))
        except (BotoCoreError, ClientError, OSError) as exc:
            raise self._translate(exc) from exc
        etag = str(response.get("ETag", "")).strip()
        if not etag:
            raise StorageError("private object storage omitted the object version token")
        version_id = str(response["VersionId"]) if response.get("VersionId") else None
        return VersionedObject(body=body, etag=etag, version_id=version_id)

    async def download_to_path(self, *, key: str, path: Path) -> None:
        def download() -> None:
            try:
                with path.open("wb") as destination:
                    self._client.download_fileobj(self._bucket, key, destination)
            except (BotoCoreError, ClientError, OSError) as exc:
                raise self._translate(exc) from exc

        await asyncio.to_thread(download)

    async def put(self, *, key: str, body: bytes, content_type: str) -> None:
        await self._call(
            "put_object", Bucket=self._bucket, Key=key, Body=body, ContentType=content_type
        )

    async def put_path(self, *, key: str, path: Path, content_type: str) -> None:
        def upload() -> None:
            try:
                with path.open("rb") as source:
                    self._client.upload_fileobj(
                        source,
                        self._bucket,
                        key,
                        ExtraArgs={"ContentType": content_type},
                    )
            except (BotoCoreError, ClientError, OSError) as exc:
                raise self._translate(exc) from exc

        await asyncio.to_thread(upload)

    async def copy(self, *, source_key: str, destination_key: str) -> None:
        await self._call(
            "copy_object",
            Bucket=self._bucket,
            Key=destination_key,
            CopySource={"Bucket": self._bucket, "Key": source_key},
        )

    async def delete(self, *, key: str) -> None:
        await self._call("delete_object", Bucket=self._bucket, Key=key)

    async def delete_if_version(self, *, key: str, etag: str, version_id: str | None) -> None:
        """Compare-and-seal the current object before an exclusively owned delete.

        Garage 2.3 does not expose object versioning and ignores ``If-Match`` on
        DeleteObject.  It does, however, enforce ``CopySourceIfMatch``.  A
        conditional self-copy therefore provides the storage-side linearization
        point without creating an untracked temporary object.  The caller must
        hold the database ownership locks that exclude every legitimate writer
        from the successful seal until DeleteObject completes.

        A version identifier is deliberately not used as a copy source: copying
        an older version over a newer current object would destroy the exact
        replacement that this fence exists to retain.
        """

        del version_id
        response = cast(
            dict[str, object],
            await self._call(
                "copy_object",
                Bucket=self._bucket,
                Key=key,
                CopySource={"Bucket": self._bucket, "Key": key},
                CopySourceIfMatch=etag,
                MetadataDirective="COPY",
            ),
        )
        result = cast(dict[str, object], response.get("CopyObjectResult", {}))
        sealed_etag = str(result.get("ETag", "")).strip()
        if not sealed_etag or sealed_etag != etag:
            raise StorageVersionMismatch("object changed before conditional delete")
        await self._call("delete_object", Bucket=self._bucket, Key=key)


def build_object_storage(settings: Settings) -> ObjectStorage:
    if not settings.storage_configured:
        return UnavailableStorage()
    return S3ObjectStorage(settings)
