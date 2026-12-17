"""Loopback-only, anonymous, read-only view of the public production catalogue.

This development adapter owns no database, account session, or production credentials.
It is not the application backend. See docs/development/CATALOGUE_PREVIEW.md.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import copy
import hashlib
import json
import re
import secrets
import struct
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

PRODUCTION_ORIGIN = "https://omaverstas.com"
MEDIA_HOST = "storage.yandexcloud.net"
LOGO_STORAGE_PREFIX = "/omaverstas-production-media/catalogue-logos/"
MEDIA_PREFIXES = (
    "/omaverstas-production-media/catalogue-media/derivatives/",
    LOGO_STORAGE_PREFIX,
)
API_PREFIX = "/api/v1/catalogue/"
UUID_PATTERN = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
PUBLIC_LOGO_PATH = re.compile(
    rf"{API_PREFIX}logos/display/(?:default|ru|en)/"
    rf"(?:(?:manufacturer|series)/{UUID_PATTERN}|manufacturer_group/[a-z0-9][a-z0-9-]{{0,199}})"
)
LOGO_DISPLAY_STORAGE_PATH = re.compile(
    rf"{LOGO_STORAGE_PREFIX}(?:operations/)?{UUID_PATTERN}/display\.webp"
)
PUBLIC_LISTS = {
    "manufacturers",
    "manufacturer-groups",
    "series",
    "items",
    "brands",
    "scales",
    "overview",
}
PUBLIC_QUERY = {
    "q",
    "manufacturer_id",
    "brand_id",
    "series_id",
    "scale_id",
    "presentation_group",
    "manufacturer_group",
    "sort",
    "ownership",
    "page",
    "page_size",
}
MEDIA_ROUTE = "/api/v1/preview/media/"
LOCAL_LOGO_ROUTE = "/api/v1/preview/logos/"
LOCAL_LOGO_SCHEMA = "OMA_LOCAL_EN_LOGO_OVERRIDES_V1"
LOCAL_LOGO_SCHEMA_V2 = "OMA_LOCAL_LOGO_OVERRIDES_V2"
EDITORIAL_SCHEMA = "OMA_CATALOGUE_EDITORIAL_DESCRIPTIONS_V1"
NAVIGATION_SCHEMA = "OMA_CATALOGUE_NAVIGATION_PRESENTATION_V1"
LOCAL_LOGO_GROUPS = {
    "deagostini",
    "nash-avtoprom",
    "saratov-lineage",
    "soviet-factory-models",
}
MAX_LOCAL_LOGO_BYTES = 8 * 1024 * 1024
MAX_LOCAL_LOGO_TOTAL_BYTES = 128 * 1024 * 1024
MAX_JSON_BYTES = 8 * 1024 * 1024
MAX_MEDIA_BYTES = 16 * 1024 * 1024
MAX_MEDIA_ENTRIES = 6000
MAX_MEDIA_CACHE_BYTES = 128 * 1024 * 1024
NAVIGATION_CACHE_SECONDS = 30
MAX_NAVIGATION_CACHE_ENTRIES = 256
MAX_NAVIGATION_CACHE_BYTES = 32 * 1024 * 1024
DEFAULT_CURATED = (
    "c645c092-e88c-4b85-b02b-2e1f4a5238a2",
    "8bda3b30-b1ad-44dd-8489-fb0968468ffa",
    "aaedbab6-7533-4d26-827d-7312c9e98d43",
    "e0043d18-c72a-4bcb-a22f-f926ba51afbd",
    "b5cab3c2-412e-460e-accf-e8378aa629f2",
    "3a09931a-9b95-44d8-8494-bedf32a4c0e4",
    "e231f01b-7312-4ccd-b19f-1d64d4ba7dcd",
    "af8059dd-09e5-4e61-aef5-2faccf8fb832",
    "87cea6c6-9eeb-46b1-bd4f-2905dd95555e",
    "cef586aa-4564-41b8-8b01-53b0b5be0c35",
    "d5544ac2-1961-4a01-8d63-915c6985122a",
    "53010bc0-d792-4509-9cb5-cfb573c6225a",
    "2dd9e245-cdac-420d-b6db-0eda53389c2e",
    "bf2aadde-3dc0-43de-85a2-aeaaf2bb0172",
    "8567cd68-604a-4f0e-8f15-e35e86fa0058",
    "94290d2f-32f8-4909-ac6f-b8fde1440b97",
    "e13281ab-d7a9-4f3f-ba6d-64e7b50fde58",
    "31c2db81-b778-562e-8c42-10ec33d631de",
    "48f43ed7-4b06-4011-be9f-71e705b08202",
    "49e115bc-d7d0-40bb-a93a-f87d42317db3",
    "8f600563-af03-5915-9f30-6c1df847a1bd",
    "9b31b4ce-e5fa-4d9a-a99a-358b1abb8d91",
)


class PreviewError(Exception):
    def __init__(self, status: int, code: str):
        super().__init__(code)
        self.status, self.code = status, code


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise PreviewError(502, "UPSTREAM_REDIRECT_BLOCKED")

    def http_error_307(self, req, fp, code, msg, headers):
        # Return the original response only for the pinned public logo route.
        # Nothing follows its Location until the caller validates it.
        if req.full_url.startswith(PRODUCTION_ORIGIN) and PUBLIC_LOGO_PATH.fullmatch(
            req.full_url.removeprefix(PRODUCTION_ORIGIN)
        ):
            return fp
        return super().http_error_307(req, fp, code, msg, headers)


def checked_logo_png(data: bytes) -> tuple[int, int]:
    """Check the header of checksum-pinned, separately reviewed local PNG assets."""
    invalid = PreviewError(400, "LOCAL_LOGO_PNG_INVALID")
    if (
        len(data) < 33
        or len(data) > MAX_LOCAL_LOGO_BYTES
        or data[:8] != b"\x89PNG\r\n\x1a\n"
        or data[8:16] != b"\x00\x00\x00\x0dIHDR"
    ):
        raise invalid
    width, height, depth, colour, compression, filtering, interlace = struct.unpack(
        ">IIBBBBB", data[16:29]
    )
    if (
        not 1 <= width <= 4096
        or not 1 <= height <= 4096
        or width * height > 8 * 1024 * 1024
        or depth != 8
        or colour not in {2, 6}
        or compression != 0
        or filtering != 0
        or interlace != 0
    ):
        raise invalid
    return width, height


@dataclass(frozen=True)
class LocalLogo:
    token: str
    data: bytes
    sha256: str


class LocalLogoOverrides:
    """Explicit locale/target assets, verified once and served from memory."""

    def __init__(self):
        self.targets: dict[tuple[str, str, str], LocalLogo] = {}
        self.tokens: dict[str, LocalLogo] = {}

    @classmethod
    def load(cls, manifest: Path, directory: Path) -> LocalLogoOverrides:
        invalid = PreviewError(400, "LOCAL_LOGO_MANIFEST_INVALID")
        try:
            root = directory.resolve(strict=True)
            if not root.is_dir():
                raise invalid
            with manifest.open("rb") as handle:
                raw = handle.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise invalid
            payload = json.loads(raw)
            schema = payload.get("schema")
            if schema not in {LOCAL_LOGO_SCHEMA, LOCAL_LOGO_SCHEMA_V2}:
                raise invalid
            scopes = {"en"} if schema == LOCAL_LOGO_SCHEMA else {"ru", "en"}
            items = payload.get("items")
            if not isinstance(items, list) or len(items) > 512:
                raise invalid
            result = cls()
            files: dict[Path, tuple[bytes, str, tuple[int, int]]] = {}
            total = 0
            for item in items:
                kind, key = item.get("target_kind"), item.get("target_key")
                locale = item.get("locale_scope")
                if (
                    locale not in scopes
                    or not isinstance(key, str)
                    or kind not in {"manufacturer", "series", "manufacturer_group"}
                    or (kind == "manufacturer_group" and key not in LOCAL_LOGO_GROUPS)
                    or (
                        kind != "manufacturer_group"
                        and not re.fullmatch(UUID_PATTERN, key)
                    )
                    or (kind, key, locale) in result.targets
                ):
                    raise invalid
                filename, expected = item.get("filename"), item.get("sha256")
                if not isinstance(filename, str) or not isinstance(expected, str):
                    raise invalid
                relative = PurePosixPath(filename)
                if (
                    not filename
                    or relative.is_absolute()
                    or any(part in {".", ".."} for part in filename.split("/"))
                    or any(character in filename for character in ("\\", ":", "\x00"))
                    or relative.suffix.lower() != ".png"
                    or not re.fullmatch(r"[0-9a-f]{64}", expected)
                ):
                    raise invalid
                path = (root / filename).resolve(strict=True)
                if not path.is_relative_to(root) or not path.is_file():
                    raise invalid
                if path not in files:
                    with path.open("rb") as handle:
                        data = handle.read(MAX_LOCAL_LOGO_BYTES + 1)
                    if len(data) > MAX_LOCAL_LOGO_BYTES:
                        raise invalid
                    digest = hashlib.sha256(data).hexdigest()
                    dimensions = checked_logo_png(data)
                    files[path] = data, digest, dimensions
                    total += len(data)
                    if total > MAX_LOCAL_LOGO_TOTAL_BYTES:
                        raise invalid
                data, digest, dimensions = files[path]
                if (
                    digest != expected
                    or item.get("size_bytes", len(data)) != len(data)
                    or item.get("width", dimensions[0]) != dimensions[0]
                    or item.get("height", dimensions[1]) != dimensions[1]
                ):
                    raise invalid
                logo = LocalLogo(secrets.token_urlsafe(24), data, digest)
                result.targets[(kind, key, locale)] = logo
                result.tokens[logo.token] = logo
            return result
        except (OSError, ValueError, TypeError, AttributeError, RuntimeError):
            raise invalid from None

    def for_target(
        self, kind: str | None, key: str | None, locale: str
    ) -> LocalLogo | None:
        return self.targets.get((kind, key, locale))

    def image(self, token: str) -> bytes:
        logo = self.tokens.get(token)
        if logo is None:
            raise PreviewError(404, "PREVIEW_LOGO_NOT_FOUND")
        return logo.data


def load_editorial_descriptions(
    manifest: Path,
) -> dict[tuple[str, str], dict[str, str]]:
    """Project reviewed bilingual editorial content into existing public description fields."""
    invalid = PreviewError(400, "LOCAL_EDITORIAL_MANIFEST_INVALID")
    try:
        with manifest.open("rb") as handle:
            raw = handle.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise invalid
        payload = json.loads(raw)
        items = payload.get("items")
        if (
            payload.get("schema") != EDITORIAL_SCHEMA
            or not isinstance(items, list)
            or len(items) > 512
        ):
            raise invalid
        result = {}
        for item in items:
            kind, key = item.get("target_kind"), item.get("target_key")
            if (
                not isinstance(key, str)
                or kind not in {"manufacturer", "series", "manufacturer_group"}
                or (kind == "manufacturer_group" and key not in LOCAL_LOGO_GROUPS)
                or (
                    kind != "manufacturer_group" and not re.fullmatch(UUID_PATTERN, key)
                )
                or (kind, key) in result
            ):
                raise invalid
            texts = {locale: item.get(locale) for locale in ("ru", "en")}
            if any(
                not isinstance(text, str) or not 1 <= len(text.strip()) <= 1000
                for text in texts.values()
            ):
                raise invalid
            result[(kind, key)] = {
                locale: text.strip() for locale, text in texts.items()
            }
        return result
    except (OSError, ValueError, TypeError, AttributeError):
        raise invalid from None


@dataclass(frozen=True)
class NavigationPresentation:
    """Explicit local presentation facts; never a source of remote URLs or DB writes."""

    metadata: dict

    @classmethod
    def load(cls, manifest: Path) -> NavigationPresentation:
        invalid = PreviewError(400, "LOCAL_NAVIGATION_MANIFEST_INVALID")

        def unique_object(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate key")
                result[key] = value
            return result

        def uuid(value):
            return isinstance(value, str) and re.fullmatch(UUID_PATTERN, value)

        def texts(value, maximum=1000):
            return (
                isinstance(value, dict)
                and set(value) == {"ru", "en"}
                and all(
                    isinstance(text, str) and 1 <= len(text.strip()) <= maximum
                    for text in value.values()
                )
            )

        def no_urls(value):
            if isinstance(value, str):
                return "://" not in value and not value.startswith("//")
            if isinstance(value, dict):
                return all(no_urls(v) for v in value.values())
            if isinstance(value, list):
                return all(no_urls(v) for v in value)
            return True

        try:
            with manifest.open("rb") as handle:
                raw = handle.read(256 * 1024 + 1)
            if len(raw) > 256 * 1024:
                raise invalid
            data = json.loads(raw, object_pairs_hook=unique_object)
            if (
                not isinstance(data, dict)
                or data.get("schema") != NAVIGATION_SCHEMA
                or not no_urls(data)
                or not isinstance(data.get("key"), str)
                or not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", data["key"])
                or not uuid(data.get("id"))
                or data.get("navigation_kind") != "manufacturer_children"
                or not texts({x: data.get("name_" + x) for x in ("ru", "en")}, 240)
                or not texts({x: data.get("description_" + x) for x in ("ru", "en")})
            ):
                raise invalid
            ids = data.get("manufacturer_ids")
            if (
                not isinstance(ids, list)
                or not 1 <= len(ids) <= 64
                or any(not uuid(value) for value in ids)
                or len(set(ids)) != len(ids)
            ):
                raise invalid
            for key in ("manufacturer_navigation_labels", "manufacturer_headlines"):
                mapping = data.get(key, {})
                if not isinstance(mapping, dict) or any(
                    target not in ids or not texts(value, 240)
                    for target, value in mapping.items()
                ):
                    raise invalid
            logos = data.get("group_logo_paths", {})
            if logos and (
                not isinstance(logos, dict)
                or set(logos) != {"ru", "en"}
                or any(
                    logos[locale]
                    != f"/{locale}/assets/catalogue-groups/{data['key']}-{locale}.png"
                    for locale in ("ru", "en")
                )
            ):
                raise invalid
            containers = data.get("navigation_container_series", [])
            if not isinstance(containers, list) or len(containers) > 64:
                raise invalid
            seen = set()
            for row in containers:
                if (
                    not isinstance(row, dict)
                    or not uuid(row.get("id"))
                    or row.get("manufacturer_id") not in ids
                    or row["id"] in seen
                ):
                    raise invalid
                seen.add(row["id"])
            listings = data.get("staged_production_listings", [])
            if not isinstance(listings, list) or len(listings) > 256:
                raise invalid
            seen = set()
            for row in listings:
                if (
                    not isinstance(row, dict)
                    or not uuid(row.get("catalogue_item_id"))
                    or row.get("manufacturer_id") not in ids
                    or row.get("role") not in {"produced_by", "assembled_by"}
                    or not isinstance(row.get("source_kind"), str)
                    or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", row["source_kind"])
                    or not isinstance(row.get("statement_sha256"), str)
                    or not re.fullmatch(r"[0-9a-f]{64}", row["statement_sha256"])
                    or not isinstance(row.get("evidence_ref"), str)
                    or not re.fullmatch(
                        r"[A-Za-z0-9][A-Za-z0-9_./:#-]{0,499}", row["evidence_ref"]
                    )
                    or ".." in row["evidence_ref"]
                    or (row["manufacturer_id"], row["catalogue_item_id"]) in seen
                ):
                    raise invalid
                seen.add((row["manufacturer_id"], row["catalogue_item_id"]))
            return cls(data)
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            raise invalid from None

    @property
    def children_path(self):
        return (
            API_PREFIX
            + "manufacturer-groups/"
            + self.metadata["key"]
            + "/manufacturers"
        )

    def hidden_series(self, row):
        return isinstance(row, dict) and any(
            row.get("id") == x["id"]
            and row.get("manufacturer_id") == x["manufacturer_id"]
            for x in self.metadata.get("navigation_container_series", [])
        )


def checked_public_path(target: str, *, local_lists=()) -> str:
    """Reject URL/path tricks and all routes except exact anonymous catalogue reads."""
    if len(target) > 2000 or any(c in target for c in ("\\", "\r", "\n", "\x00")):
        raise PreviewError(400, "PREVIEW_PATH_INVALID")
    parts = urlsplit(target)
    if (
        parts.scheme
        or parts.netloc
        or parts.fragment
        or "%" in parts.path
        or ".." in parts.path
    ):
        raise PreviewError(400, "PREVIEW_PATH_INVALID")
    if not parts.path.startswith(API_PREFIX):
        raise PreviewError(404, "PREVIEW_ROUTE_NOT_ALLOWED")
    suffix = parts.path[len(API_PREFIX) :]
    valid = (
        parts.path in local_lists
        or suffix in PUBLIC_LISTS
        or re.fullmatch(rf"(?:items|manufacturers|series)/{UUID_PATTERN}", suffix)
    )
    if not valid:
        raise PreviewError(404, "PREVIEW_ROUTE_NOT_ALLOWED")
    try:
        query = parse_qsl(
            parts.query, keep_blank_values=True, max_num_fields=16, strict_parsing=True
        )
    except ValueError:
        raise PreviewError(400, "PREVIEW_QUERY_INVALID") from None
    keys = [k for k, _ in query]
    if len(set(keys)) != len(keys) or any(
        k not in PUBLIC_QUERY or len(v) > 300 for k, v in query
    ):
        raise PreviewError(400, "PREVIEW_QUERY_INVALID")
    for key, value in query:
        if key == "ownership" and value != "all":
            raise PreviewError(400, "PREVIEW_ANONYMOUS_ONLY")
        if key in {"page", "page_size"} and (
            not value.isdecimal()
            or not 1 <= int(value) <= (100 if key == "page_size" else 10000)
        ):
            raise PreviewError(400, "PREVIEW_QUERY_INVALID")
        if key.endswith("_id") and not re.fullmatch(UUID_PATTERN, value):
            raise PreviewError(400, "PREVIEW_QUERY_INVALID")
    return parts.path + ("?" + urlencode(query) if query else "")


def checked_media_url(url: str, *, allow_stable_logo: bool = False) -> str:
    if allow_stable_logo and PUBLIC_LOGO_PATH.fullmatch(url):
        return url
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.hostname != MEDIA_HOST
        or parts.port is not None
        or parts.username is not None
        or parts.password is not None
        or parts.fragment
        or not any(parts.path.startswith(p) for p in MEDIA_PREFIXES)
        or "%" in parts.path
        or ".." in parts.path
        or "\\" in parts.path
        or not parts.path.endswith((".webp", ".png", ".jpg", ".jpeg"))
    ):
        raise PreviewError(502, "UPSTREAM_MEDIA_URL_REJECTED")
    return url


def anonymous_request(url: str, locale: str, image: bool = False) -> Request:
    """Construct afresh; never accept or copy any incoming request headers."""
    return Request(
        url,
        method="GET",
        headers={
            "Accept": "image/webp,image/png,image/jpeg"
            if image
            else "application/json",
            "X-OMA-Locale": locale if locale in {"ru", "en"} else "en",
            "User-Agent": "OMA-Verstas-local-readonly-preview/1",
        },
    )


class PublicSource:
    def __init__(self):
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def _read(
        self,
        url: str,
        locale: str,
        limit: int,
        image: bool = False,
        *,
        stable_logo: bool = False,
    ):
        try:
            if stable_logo:
                with self.opener.open(
                    anonymous_request(url, locale, image=True), timeout=30
                ) as response:
                    locations = response.headers.get_all("Location", [])
                    if response.status != 307 or len(locations) != 1:
                        raise PreviewError(502, "UPSTREAM_LOGO_REDIRECT_REJECTED")
                    url = locations[0]
                    if any(ord(char) <= 32 or ord(char) == 127 for char in url):
                        raise PreviewError(502, "UPSTREAM_LOGO_REDIRECT_REJECTED")
                    checked_media_url(url)
                    if not LOGO_DISPLAY_STORAGE_PATH.fullmatch(urlsplit(url).path):
                        raise PreviewError(502, "UPSTREAM_LOGO_REDIRECT_REJECTED")
            with self.opener.open(
                anonymous_request(url, locale, image), timeout=30
            ) as response:
                data = response.read(limit + 1)
                content_type = response.headers.get_content_type()
        except HTTPError as exc:
            # Never include upstream bodies/headers or signed URLs in local error/log output.
            raise PreviewError(
                exc.code if exc.code in {400, 401, 403, 404, 422, 429} else 502,
                "UPSTREAM_READ_FAILED",
            ) from None
        except PreviewError:
            raise
        except (OSError, URLError, ValueError):
            raise PreviewError(502, "UPSTREAM_UNAVAILABLE") from None
        if len(data) > limit:
            raise PreviewError(502, "UPSTREAM_RESPONSE_TOO_LARGE")
        return data, content_type

    def get_json(self, path: str, locale: str):
        path = checked_public_path(path)
        data, content_type = self._read(
            PRODUCTION_ORIGIN + path, locale, MAX_JSON_BYTES
        )
        if content_type != "application/json":
            raise PreviewError(502, "UPSTREAM_RESPONSE_NOT_JSON")
        try:
            return json.loads(data)
        except (ValueError, UnicodeError):
            raise PreviewError(502, "UPSTREAM_RESPONSE_NOT_JSON") from None

    def get_media(self, url: str, locale: str):
        stable_logo = PUBLIC_LOGO_PATH.fullmatch(url) is not None
        data, content_type = self._read(
            PRODUCTION_ORIGIN + url if stable_logo else checked_media_url(url),
            locale,
            MAX_MEDIA_BYTES,
            image=True,
            stable_logo=stable_logo,
        )
        allowed_types = (
            {"image/webp"} if stable_logo else {"image/webp", "image/png", "image/jpeg"}
        )
        if content_type not in allowed_types:
            raise PreviewError(502, "UPSTREAM_RESPONSE_NOT_IMAGE")
        return data, content_type


@dataclass
class MediaGrant:
    url: str
    source_path: str
    pointer: tuple
    locale: str
    updated: float
    data: bytes | None = None
    content_type: str = "image/webp"


class PreviewBridge:
    def __init__(
        self,
        source=None,
        curated_ids=DEFAULT_CURATED,
        logo_overrides=None,
        editorial_descriptions=None,
        navigation=None,
    ):
        self.source = source or PublicSource()
        self.curated_ids = tuple(curated_ids)
        self.logo_overrides = logo_overrides or LocalLogoOverrides()
        self.editorial_descriptions = editorial_descriptions or {}
        self.navigation = navigation
        self.grants: dict[str, MediaGrant] = {}
        self.keys: dict[tuple, str] = {}
        self.lock = threading.RLock()
        self.navigation_cache = {}
        self.navigation_inflight = set()
        self.navigation_ready = threading.Condition(self.lock)
        self.navigation_fetch_slots = threading.BoundedSemaphore(4)

    def _media_token(self, url, path, pointer, locale):
        checked_media_url(url, allow_stable_logo=pointer[-1] == "logo_url")
        key = (locale, path, pointer)
        with self.lock:
            token = self.keys.get(key)
            if token is None:
                if len(self.grants) >= MAX_MEDIA_ENTRIES:
                    raise PreviewError(503, "PREVIEW_MEDIA_CAPACITY_REACHED")
                token = secrets.token_urlsafe(24)
                self.keys[key] = token
            prior = self.grants.get(token)
            same_object = (
                prior
                and not PUBLIC_LOGO_PATH.fullmatch(url)
                and urlsplit(prior.url).path == urlsplit(url).path
            )
            self.grants[token] = MediaGrant(
                url,
                path,
                pointer,
                locale,
                time.monotonic(),
                prior.data if same_object else None,
                prior.content_type if prior else "image/webp",
            )
        return MEDIA_ROUTE + token

    def _rewrite(self, data, path, locale, pointer=()):
        if isinstance(data, dict):
            kind = self._catalogue_target_kind(path, pointer)
            key = data.get("key") if kind == "manufacturer_group" else data.get("id")
            local_logo = self.logo_overrides.for_target(kind, key, locale)
            description = self.editorial_descriptions.get((kind, key), {}).get(locale)
            result = {}
            for key, value in data.items():
                field = pointer + (key,)
                is_image = key == "logo_url" or (
                    key == "url" and pointer and pointer[-1] == "primary_image"
                )
                if key == "logo_url" and local_logo:
                    result[key] = LOCAL_LOGO_ROUTE + local_logo.token
                elif is_image and isinstance(value, str) and value:
                    result[key] = self._media_token(value, path, field, locale)
                else:
                    result[key] = self._rewrite(value, path, locale, field)
            if local_logo:
                result["logo_url"] = LOCAL_LOGO_ROUTE + local_logo.token
                # The upstream attribution describes another asset, not this local preview.
                result["logo_source_url"] = None
                result["logo_attribution"] = None
            if description is not None:
                result["description"] = description
            if self.navigation:
                meta = self.navigation.metadata
                if kind == "manufacturer":
                    labels = meta.get("manufacturer_navigation_labels", {}).get(
                        data.get("id")
                    )
                    headline = meta.get("manufacturer_headlines", {}).get(
                        data.get("id")
                    )
                    if labels:
                        result["navigation_label"] = labels[locale]
                    if headline:
                        result["display_name"] = headline[locale]
                    if "series_count" in data:
                        hidden = sum(
                            x["manufacturer_id"] == data.get("id")
                            for x in meta.get("navigation_container_series", [])
                        )
                        result["series_count"] = max(
                            0, int(data["series_count"]) - hidden
                        )
                maker = data.get("manufacturer")
                series = data.get("series")
                if (
                    isinstance(maker, dict)
                    and isinstance(series, dict)
                    and any(
                        series.get("id") == x["id"]
                        and maker.get("id") == x["manufacturer_id"]
                        for x in meta.get("navigation_container_series", [])
                    )
                ):
                    result["series"] = None
            return result
        if isinstance(data, list):
            return [
                self._rewrite(v, path, locale, pointer + (j,))
                for j, v in enumerate(data)
            ]
        return data

    @staticmethod
    def _catalogue_target_kind(path, pointer):
        if pointer and pointer[-1] == "manufacturer":
            return "manufacturer"
        if pointer and pointer[-1] == "series":
            return "series"
        if pointer and pointer[-1] == "manufacturer_group":
            return "manufacturer_group"
        if (
            len(pointer) >= 2
            and pointer[-2] in {"manufacturer_groups", "presentation_groups"}
            and isinstance(pointer[-1], int)
        ):
            return "manufacturer_group"
        if (
            len(pointer) >= 2
            and pointer[-2] == "series"
            and isinstance(pointer[-1], int)
        ):
            return "series"
        if len(pointer) == 2 and pointer[0] == "items" and isinstance(pointer[1], int):
            return {
                API_PREFIX + "manufacturers": "manufacturer",
                API_PREFIX + "series": "series",
                API_PREFIX + "manufacturer-groups": "manufacturer_group",
            }.get(urlsplit(path).path)
        return None

    def _navigation_json(self, path, locale):
        """30s bounded anonymous JSON cache with single-flight; media refresh bypasses it."""
        checked_public_path(path)
        key = (locale, path)
        with self.navigation_ready:
            while True:
                cached = self.navigation_cache.get(key)
                if cached and time.monotonic() - cached[0] < NAVIGATION_CACHE_SECONDS:
                    return copy.deepcopy(cached[1])
                if key not in self.navigation_inflight:
                    self.navigation_inflight.add(key)
                    break
                self.navigation_ready.wait(timeout=31)
        try:
            with self.navigation_fetch_slots:
                data = self.source.get_json(path, locale)
            size = len(json.dumps(data).encode())
            with self.navigation_ready:
                if size <= min(MAX_JSON_BYTES, MAX_NAVIGATION_CACHE_BYTES):
                    if (
                        len(self.navigation_cache) >= MAX_NAVIGATION_CACHE_ENTRIES
                        or sum(x[2] for x in self.navigation_cache.values()) + size
                        > MAX_NAVIGATION_CACHE_BYTES
                    ):
                        self.navigation_cache.clear()
                    self.navigation_cache[key] = (
                        time.monotonic(),
                        copy.deepcopy(data),
                        size,
                    )
            return data
        finally:
            with self.navigation_ready:
                self.navigation_inflight.discard(key)
                self.navigation_ready.notify_all()

    def _all_rows(self, endpoint, query, locale):
        """Rewrite each row with its REAL upstream page/index before aggregation."""
        values = {k: v for k, v in query.items() if k not in {"page", "page_size"}}
        result = []
        for page in range(1, 101):
            path = (
                API_PREFIX
                + endpoint
                + "?"
                + urlencode({**values, "page": page, "page_size": 100})
            )
            data = self._navigation_json(path, locale)
            rows = data.get("items", [])
            total = int(data.get("total", len(rows)))
            if not isinstance(rows, list) or not 0 <= total <= 10000:
                raise PreviewError(502, "PREVIEW_NAVIGATION_SOURCE_INVALID")
            result.extend(
                self._rewrite(row, path, locale, ("items", i))
                for i, row in enumerate(rows)
            )
            if page * 100 >= total:
                return result
            if not rows:
                raise PreviewError(502, "PREVIEW_NAVIGATION_SOURCE_INVALID")
        raise PreviewError(502, "PREVIEW_NAVIGATION_SOURCE_TOO_LARGE")

    @staticmethod
    def _page(rows, query):
        page, size = int(query.get("page", 1)), int(query.get("page_size", 50))
        return {
            "items": rows[(page - 1) * size : page * size],
            "page": page,
            "page_size": size,
            "total": len(rows),
        }

    @staticmethod
    def _order_items(rows, sort):
        if sort not in {"catalogue", "title", "article", "newest"}:
            raise PreviewError(400, "PREVIEW_QUERY_INVALID")
        if sort == "article":
            return sorted(
                rows,
                key=lambda x: (
                    not bool(x.get("article_number")),
                    str(x.get("article_number") or "").casefold(),
                    x["id"],
                ),
            )
        if sort == "newest":
            return sorted(
                rows, key=lambda x: (x.get("created_at") or "", x["id"]), reverse=True
            )
        return sorted(
            rows, key=lambda x: (str(x.get("name") or "").casefold(), x["id"])
        )

    def _member_items(self, maker_ids, query, locale):
        filters = {
            k: v
            for k, v in query.items()
            if k not in {"manufacturer_group", "manufacturer_id", "page", "page_size"}
        }
        listings = [
            r
            for r in self.navigation.metadata.get("staged_production_listings", [])
            if r["manufacturer_id"] in maker_ids
        ]
        source_makers = set(maker_ids)
        staged = {}
        for item_id in dict.fromkeys(r["catalogue_item_id"] for r in listings):
            path = API_PREFIX + "items/" + item_id
            try:
                row = self._navigation_json(path, locale)
            except PreviewError as exc:
                if exc.status == 404:
                    continue
                raise
            primary_id = row.get("manufacturer", {}).get("id")
            if not isinstance(primary_id, str) or not re.fullmatch(
                UUID_PATTERN, primary_id
            ):
                raise PreviewError(502, "PREVIEW_NAVIGATION_SOURCE_INVALID")
            source_makers.add(primary_id)
            staged[item_id] = primary_id

        def fetch(maker_id):
            return maker_id, self._all_rows(
                "items", {**filters, "manufacturer_id": maker_id}, locale
            )

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            sources = dict(executor.map(fetch, sorted(source_makers)))
        result = {}
        for maker_id, rows in sources.items():
            for row in rows:
                if maker_id in maker_ids or staged.get(row["id"]) == maker_id:
                    result[row["id"]] = row
        return self._order_items(list(result.values()), query.get("sort", "catalogue"))

    def _member_details(self, locale):
        def fetch(maker_id):
            path = API_PREFIX + "manufacturers/" + maker_id
            try:
                data = self._rewrite(self._navigation_json(path, locale), path, locale)
            except PreviewError as exc:
                if exc.status == 404:
                    return None
                raise
            data["series"] = [
                x
                for x in data.get("series", [])
                if not self.navigation.hidden_series(x)
            ]
            maker = data["manufacturer"]
            maker["series_count"] = len(data["series"])
            if any(
                x["manufacturer_id"] == maker_id
                for x in self.navigation.metadata.get("staged_production_listings", [])
            ):
                maker["item_count"] = len(self._member_items({maker_id}, {}, locale))
            else:
                maker["item_count"] = data.get("item_count", maker.get("item_count", 0))
            return maker

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            rows = [
                r
                for r in executor.map(
                    fetch, self.navigation.metadata["manufacturer_ids"]
                )
                if r is not None
            ]
        return sorted(
            rows,
            key=lambda x: (
                (
                    x.get("navigation_label")
                    or x.get("display_name")
                    or x.get("name")
                    or ""
                ).casefold(),
                x["id"],
            ),
        )

    def _navigation_group(self, locale, *, with_count=True):
        meta = self.navigation.metadata
        local_logo = self.logo_overrides.for_target(
            "manufacturer_group", meta["key"], locale
        )
        return {
            "id": meta["id"],
            "key": meta["key"],
            "display_name": meta["name_" + locale],
            "description": meta["description_" + locale],
            "navigation_kind": "manufacturer_children",
            "manufacturer_count": len(self._member_details(locale)),
            "series_count": 0,
            "item_count": len(
                self._member_items(set(meta["manufacturer_ids"]), {}, locale)
            )
            if with_count
            else 0,
            "landing_manufacturer_id": None,
            "logo_url": LOCAL_LOGO_ROUTE + local_logo.token
            if local_logo
            else meta.get("group_logo_paths", {}).get(locale),
            "logo_source_url": None,
            "logo_attribution": None,
        }

    def _legacy_series_metadata(self, rows, locale):
        """Older public group DTOs omit counts; the real public series total supplies them."""
        for row in rows:
            key = row.get("key")
            if (
                key not in {"deagostini", "nash-avtoprom", "saratov-lineage"}
                or "series_count" in row
            ):
                continue
            path = (
                API_PREFIX
                + "series?"
                + urlencode({"manufacturer_group": key, "page": 1, "page_size": 1})
            )
            total = self._navigation_json(path, locale).get("total")
            if type(total) is not int or not 0 <= total <= 10000:
                raise PreviewError(502, "PREVIEW_NAVIGATION_SOURCE_INVALID")
            row["series_count"] = total
        return rows

    def public_json(self, target, locale):
        local = (self.navigation.children_path,) if self.navigation else ()
        path = checked_public_path(target, local_lists=local)
        parts = urlsplit(path)
        query = dict(parse_qsl(parts.query))
        if self.navigation:
            meta = self.navigation.metadata
            members = set(meta["manufacturer_ids"])
            if parts.path == self.navigation.children_path:
                return self._page(self._member_details(locale), query)
            if parts.path == API_PREFIX + "manufacturers":
                rows = [
                    x
                    for x in self._all_rows("manufacturers", query, locale)
                    if x["id"] not in members
                ]
                return self._page(rows, query)
            if parts.path == API_PREFIX + "series":
                rows = [
                    x
                    for x in self._all_rows("series", query, locale)
                    if not self.navigation.hidden_series(x)
                ]
                return self._page(rows, query)
            if any(
                parts.path == API_PREFIX + "series/" + x["id"]
                for x in meta.get("navigation_container_series", [])
            ):
                raise PreviewError(404, "CATALOGUE_SERIES_NOT_FOUND")
            if parts.path == API_PREFIX + "items" and (
                query.get("manufacturer_group") == meta["key"]
                or any(
                    x["manufacturer_id"] == query.get("manufacturer_id")
                    for x in meta.get("staged_production_listings", [])
                )
            ):
                if query.get("manufacturer_group") not in {None, meta["key"]}:
                    # Preserve the upstream semantics of other real catalogue groups.
                    return self._rewrite(
                        self.source.get_json(path, locale), path, locale
                    )
                selected = (
                    {query["manufacturer_id"]}
                    if query.get("manufacturer_id")
                    else members
                )
                return self._page(
                    self._member_items(selected & members, query, locale), query
                )
        nav_summary = self.navigation and (
            parts.path in {API_PREFIX + "manufacturer-groups", API_PREFIX + "overview"}
            or parts.path.startswith(API_PREFIX + "manufacturers/")
        )
        raw = (
            self._navigation_json(path, locale)
            if nav_summary
            else self.source.get_json(path, locale)
        )
        data = self._rewrite(raw, path, locale)
        if self.navigation:
            meta = self.navigation.metadata
            if parts.path == API_PREFIX + "manufacturer-groups":
                group = self._navigation_group(locale)
                data["items"] = self._legacy_series_metadata(
                    [x for x in data.get("items", []) if x.get("key") != meta["key"]],
                    locale,
                ) + [group]
                if "total" in data:
                    data["total"] = len(data["items"])
            elif parts.path == API_PREFIX + "overview":
                all_makers = self._all_rows("manufacturers", {}, locale)
                data["manufacturer_count"] = sum(
                    x["id"] not in set(meta["manufacturer_ids"]) for x in all_makers
                )
                all_series = self._all_rows("series", {}, locale)
                data["series_count"] = sum(
                    not self.navigation.hidden_series(x) for x in all_series
                )
                group = self._navigation_group(locale)
                data["presentation_groups"] = self._legacy_series_metadata(
                    [
                        x
                        for x in data.get("presentation_groups", [])
                        if x.get("key") != meta["key"]
                    ],
                    locale,
                ) + [group]
            elif parts.path.startswith(API_PREFIX + "manufacturers/"):
                data["series"] = [
                    x
                    for x in data.get("series", [])
                    if not self.navigation.hidden_series(x)
                ]
                data["manufacturer"]["series_count"] = len(data["series"])
                maker_id = data["manufacturer"]["id"]
                if any(
                    x["manufacturer_id"] == maker_id
                    for x in meta.get("staged_production_listings", [])
                ):
                    data["item_count"] = len(self._member_items({maker_id}, {}, locale))
                    data["manufacturer"]["item_count"] = data["item_count"]
        return data

    def discovery(self, locale):
        # Production does not yet expose the new local discovery/favourites ranking endpoint.
        makers = self.public_json(
            API_PREFIX + "manufacturers?page=1&page_size=100", locale
        )
        manufacturers = list(makers.get("items", []))
        total = min(int(makers.get("total", len(manufacturers))), 1000)
        for page in range(2, (total + 99) // 100 + 1):
            manufacturers.extend(
                self.public_json(
                    API_PREFIX + f"manufacturers?page={page}&page_size=100", locale
                ).get("items", [])
            )
        groups = self.public_json(API_PREFIX + "manufacturer-groups", locale).get(
            "items", []
        )

        def item(item_id):
            try:
                return self.public_json(API_PREFIX + "items/" + item_id, locale)
            except PreviewError as exc:
                if exc.status == 404:
                    return None
                raise

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            models = [
                value
                for value in executor.map(item, self.curated_ids)
                if value is not None
            ]
        return {
            "manufacturers": manufacturers,
            "manufacturer_groups": groups,
            "popular_models": models,
            "selection": "curated",
            "preview_mode": "anonymous_public_catalogue",
            "selection_note": "Editorial preview only; not production favourites ranking.",
        }

    def media(self, token):
        with self.lock:
            grant = self.grants.get(token)
        if grant is None:
            raise PreviewError(404, "PREVIEW_MEDIA_NOT_FOUND")
        if grant.data is not None:
            return grant.data, grant.content_type
        for attempt in range(2):
            if PUBLIC_LOGO_PATH.fullmatch(grant.url):
                return self.source.get_media(grant.url, grant.locale)
            if time.monotonic() - grant.updated >= 45 or attempt:
                fresh = self.source.get_json(grant.source_path, grant.locale)
                try:
                    for component in grant.pointer:
                        fresh = fresh[component]
                except (KeyError, IndexError, TypeError):
                    raise PreviewError(404, "PREVIEW_MEDIA_NO_LONGER_PRESENT") from None
                if not isinstance(fresh, str) or not fresh:
                    raise PreviewError(404, "PREVIEW_MEDIA_NO_LONGER_PRESENT")
                checked_media_url(
                    fresh, allow_stable_logo=grant.pointer[-1] == "logo_url"
                )
                grant.url, grant.updated = fresh, time.monotonic()
                if PUBLIC_LOGO_PATH.fullmatch(fresh):
                    return self.source.get_media(fresh, grant.locale)
            try:
                data, content_type = self.source.get_media(grant.url, grant.locale)
                with self.lock:
                    cached = sum(len(v.data) for v in self.grants.values() if v.data)
                    if cached + len(data) > MAX_MEDIA_CACHE_BYTES:
                        for value in self.grants.values():
                            value.data = None
                    grant.data, grant.content_type = data, content_type
                return data, content_type
            except PreviewError as exc:
                if attempt or exc.status not in {401, 403, 404}:
                    raise
        raise PreviewError(502, "PREVIEW_MEDIA_UNAVAILABLE")


class PreviewHandler(BaseHTTPRequestHandler):
    server_version = "CatalogueReadOnlyPreview/1"

    def log_message(self, fmt, *args):
        # Access paths may contain query text; never log requests, cookies or signed URLs.
        pass

    def _send(self, status, body, content_type="application/json; charset=utf-8"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-OMA-Preview", "read-only-public-catalogue")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _blocked(self):
        self._send(405, {"error": {"code": "PREVIEW_READ_ONLY"}})
        self.close_connection = True

    do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = do_HEAD = do_TRACE = (
        do_CONNECT
    ) = _blocked

    def do_GET(self):
        try:
            host = self.headers.get("Host", "").split(":", 1)[0].lower()
            if host not in {"127.0.0.1", "localhost"}:
                raise PreviewError(400, "PREVIEW_LOOPBACK_HOST_REQUIRED")
            origin = self.headers.get("Origin")
            if origin and origin not in {
                "http://127.0.0.1:24300",
                "http://localhost:24300",
                "http://127.0.0.1:28100",
                "http://localhost:28100",
            }:
                raise PreviewError(403, "PREVIEW_ORIGIN_REJECTED")
            locale = self.headers.get("X-OMA-Locale", "en").strip().lower()
            locale = locale if locale in {"ru", "en"} else "en"
            if self.path in {"/health", "/health/live", "/health/ready"}:
                self._send(200, {"status": "ok", "read_only": True})
            elif self.path == "/api/v1/auth/me":
                raise PreviewError(401, "AUTHENTICATION_REQUIRED")
            elif self.path in {
                "/api/v1/runtime-capabilities",
                "/api/v1/runtime-config",
            }:
                self._send(
                    200,
                    {
                        "messaging_exchange_enabled": False,
                        "community_network_enabled": False,
                        "preview_read_only": True,
                    },
                )
            elif self.path == API_PREFIX + "discovery":
                self._send(200, self.server.bridge.discovery(locale))
            elif re.fullmatch(
                re.escape(LOCAL_LOGO_ROUTE) + r"[A-Za-z0-9_-]{32}", self.path
            ):
                data = self.server.bridge.logo_overrides.image(
                    self.path[len(LOCAL_LOGO_ROUTE) :]
                )
                self._send(200, data, "image/png")
            elif re.fullmatch(re.escape(MEDIA_ROUTE) + r"[A-Za-z0-9_-]{32}", self.path):
                data, content_type = self.server.bridge.media(
                    self.path[len(MEDIA_ROUTE) :]
                )
                self._send(200, data, content_type)
            else:
                self._send(200, self.server.bridge.public_json(self.path, locale))
        except PreviewError as exc:
            self._send(exc.status, {"error": {"code": exc.code}})
        except (OSError, ValueError, KeyError, TypeError):
            self._send(502, {"error": {"code": "PREVIEW_UPSTREAM_UNAVAILABLE"}})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=28100)
    parser.add_argument("--curated-research", type=Path)
    parser.add_argument("--logo-manifest", type=Path)
    parser.add_argument("--logo-directory", type=Path)
    parser.add_argument("--editorial-manifest", type=Path)
    parser.add_argument("--navigation-manifest", type=Path)
    args = parser.parse_args()
    ids = DEFAULT_CURATED
    if args.curated_research:
        data = json.loads(args.curated_research.read_text())
        ids = tuple(row["item_id"] for row in data["items"])
        if (
            not ids
            or len(ids) > 24
            or any(not re.fullmatch(UUID_PATTERN, value) for value in ids)
        ):
            parser.error("Curated research must contain 1–24 UUIDs")
    if bool(args.logo_manifest) != bool(args.logo_directory):
        parser.error("--logo-manifest and --logo-directory must be supplied together")
    logos = LocalLogoOverrides()
    if args.logo_manifest:
        try:
            logos = LocalLogoOverrides.load(args.logo_manifest, args.logo_directory)
        except PreviewError as exc:
            parser.error(exc.code)
    editorial = {}
    if args.editorial_manifest:
        try:
            editorial = load_editorial_descriptions(args.editorial_manifest)
        except PreviewError as exc:
            parser.error(exc.code)
    navigation = None
    if args.navigation_manifest:
        try:
            navigation = NavigationPresentation.load(args.navigation_manifest)
        except PreviewError as exc:
            parser.error(exc.code)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), PreviewHandler)
    server.bridge = PreviewBridge(
        curated_ids=ids,
        logo_overrides=logos,
        editorial_descriptions=editorial,
        navigation=navigation,
    )
    print(
        f"Read-only catalogue preview: http://127.0.0.1:{args.port}; "
        f"{len(logos.targets)} local logo bindings, {len(editorial)} editorial descriptions; "
        f"navigation projection {'enabled' if navigation else 'disabled'}; "
        "no account or write routes",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
