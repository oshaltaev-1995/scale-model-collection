"""Loopback-only, anonymous, read-only view of the public production catalogue.

This development adapter owns no database, account session, or production credentials.
It is not the application backend. See docs/development/CATALOGUE_PREVIEW.md.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import secrets
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

PRODUCTION_ORIGIN = "https://omaverstas.com"
MEDIA_HOST = "storage.yandexcloud.net"
MEDIA_PREFIXES = (
    "/omaverstas-production-media/catalogue-media/derivatives/",
    "/omaverstas-production-media/catalogue-logos/",
)
API_PREFIX = "/api/v1/catalogue/"
UUID_PATTERN = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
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
MAX_JSON_BYTES = 8 * 1024 * 1024
MAX_MEDIA_BYTES = 16 * 1024 * 1024
MAX_MEDIA_ENTRIES = 6000
MAX_MEDIA_CACHE_BYTES = 128 * 1024 * 1024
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
)


class PreviewError(Exception):
    def __init__(self, status: int, code: str):
        super().__init__(code)
        self.status, self.code = status, code


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise PreviewError(502, "UPSTREAM_REDIRECT_BLOCKED")


def checked_public_path(target: str) -> str:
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
    valid = suffix in PUBLIC_LISTS or re.fullmatch(
        rf"(?:items|manufacturers|series)/{UUID_PATTERN}", suffix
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


def checked_media_url(url: str) -> str:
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

    def _read(self, url: str, locale: str, limit: int, image: bool = False):
        try:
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
        data, content_type = self._read(
            checked_media_url(url), locale, MAX_MEDIA_BYTES, image=True
        )
        if content_type not in {"image/webp", "image/png", "image/jpeg"}:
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
    def __init__(self, source=None, curated_ids=DEFAULT_CURATED):
        self.source = source or PublicSource()
        self.curated_ids = tuple(curated_ids)
        self.grants: dict[str, MediaGrant] = {}
        self.keys: dict[tuple, str] = {}
        self.lock = threading.RLock()

    def _media_token(self, url, path, pointer, locale):
        checked_media_url(url)
        key = (locale, path, pointer)
        with self.lock:
            token = self.keys.get(key)
            if token is None:
                if len(self.grants) >= MAX_MEDIA_ENTRIES:
                    raise PreviewError(503, "PREVIEW_MEDIA_CAPACITY_REACHED")
                token = secrets.token_urlsafe(24)
                self.keys[key] = token
            prior = self.grants.get(token)
            same_object = prior and urlsplit(prior.url).path == urlsplit(url).path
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
            result = {}
            for key, value in data.items():
                field = pointer + (key,)
                is_image = key == "logo_url" or (
                    key == "url" and pointer and pointer[-1] == "primary_image"
                )
                if is_image and isinstance(value, str) and value:
                    result[key] = self._media_token(value, path, field, locale)
                else:
                    result[key] = self._rewrite(value, path, locale, field)
            return result
        if isinstance(data, list):
            return [
                self._rewrite(v, path, locale, pointer + (j,))
                for j, v in enumerate(data)
            ]
        return data

    def public_json(self, target, locale):
        path = checked_public_path(target)
        return self._rewrite(self.source.get_json(path, locale), path, locale)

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
            if time.monotonic() - grant.updated >= 45 or attempt:
                fresh = self.source.get_json(grant.source_path, grant.locale)
                try:
                    for component in grant.pointer:
                        fresh = fresh[component]
                    checked_media_url(fresh)
                except (KeyError, IndexError, TypeError):
                    raise PreviewError(404, "PREVIEW_MEDIA_NO_LONGER_PRESENT") from None
                grant.url, grant.updated = fresh, time.monotonic()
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
    server = ThreadingHTTPServer(("127.0.0.1", args.port), PreviewHandler)
    server.bridge = PreviewBridge(curated_ids=ids)
    print(
        f"Read-only catalogue preview: http://127.0.0.1:{args.port}; no account or write routes",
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
