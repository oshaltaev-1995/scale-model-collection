"""Security boundary checks for the local public catalogue preview (no live network)."""

import copy
import hashlib
import http.client
import json
import struct
import sys
import tempfile
import threading
import time
import unittest
import zlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
from catalogue_preview import (
    API_PREFIX,
    EDITORIAL_SCHEMA,
    LOCAL_LOGO_ROUTE,
    LOCAL_LOGO_SCHEMA,
    MEDIA_ROUTE,
    NAVIGATION_SCHEMA,
    LocalLogoOverrides,
    NavigationPresentation,
    NoRedirect,
    PreviewBridge,
    PreviewError,
    PreviewHandler,
    ThreadingHTTPServer,
    anonymous_request,
    checked_media_url,
    checked_public_path,
    load_editorial_descriptions,
)

ITEM = "c645c092-e88c-4b85-b02b-2e1f4a5238a2"
MEDIA = (
    "https://storage.yandexcloud.net/omaverstas-production-media/catalogue-media/derivatives/"
    + ITEM
    + "/v1/detail.webp"
)


class FakeSource:
    def __init__(self):
        self.calls = []
        self.media_calls = []

    def get_json(self, path, locale):
        self.calls.append((path, locale))
        return {
            "id": ITEM,
            "name": "Public item",
            "primary_image": {"url": MEDIA + "?fresh=" + str(len(self.calls))},
        }

    def get_media(self, url, locale):
        self.media_calls.append((url, locale))
        return b"RIFF-public-test-image", "image/webp"


class PreviewSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), PreviewHandler)
        cls.source = FakeSource()
        cls.server.bridge = PreviewBridge(cls.source)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def request(self, method, path, headers=None):
        client = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_port, timeout=3
        )
        client.request(method, path, headers=headers or {})
        response = client.getresponse()
        result = response.status, response.read(), dict(response.getheaders())
        client.close()
        return result

    def test_write_methods_never_reach_production(self):
        before = len(self.source.calls)
        for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE", "CONNECT"):
            with self.subTest(method=method):
                self.assertEqual(self.request(method, API_PREFIX + "items")[0], 405)
        self.assertEqual(len(self.source.calls), before)

    def test_private_and_manipulated_paths_are_blocked(self):
        before = len(self.source.calls)
        for path in (
            "/api/v1/items",
            "/api/v1/catalogue/authoring/items",
            "/api/v1/auth/logout",
            "/api/v1/catalogue/items/../review",
            "/api/v1/catalogue/%69tems",
            "https://evil.example/api/v1/catalogue/items",
            "/api/v1/catalogue/items?redirect=https%3A%2F%2Fevil.example",
            "/api/v1/catalogue/items?ownership=owned",
            "/api/v1/catalogue/items?page=1&page=2",
        ):
            with self.subTest(path=path):
                self.assertIn(self.request("GET", path)[0], (400, 404))
        self.assertEqual(len(self.source.calls), before)

    def test_cookie_and_authorization_are_not_forwarded(self):
        status, body, headers = self.request(
            "GET",
            API_PREFIX + "items/" + ITEM,
            {
                "Cookie": "private-account=never-forward",
                "Authorization": "Bearer never-forward",
                "X-OMA-Locale": "ru",
                "X-Forwarded-Host": "evil.example",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(self.source.calls[-1], (API_PREFIX + "items/" + ITEM, "ru"))
        self.assertTrue(
            json.loads(body)["primary_image"]["url"].startswith(MEDIA_ROUTE)
        )
        self.assertNotIn("Set-Cookie", headers)
        request = anonymous_request(
            "https://omaverstas.com" + API_PREFIX + "items", "ru"
        )
        names = {name.lower() for name, _ in request.header_items()}
        self.assertNotIn("cookie", names)
        self.assertNotIn("authorization", names)
        self.assertEqual(request.get_method(), "GET")

    def test_both_locales_use_the_frontend_and_public_api_header(self):
        for locale in ("ru", "en"):
            with self.subTest(locale=locale):
                status, _, _ = self.request(
                    "GET", API_PREFIX + "items/" + ITEM, {"X-OMA-Locale": locale}
                )
                self.assertEqual(status, 200)
                self.assertEqual(self.source.calls[-1][1], locale)
                request = anonymous_request(
                    "https://omaverstas.com" + API_PREFIX + "items", locale
                )
                headers = {
                    name.lower(): value for name, value in request.header_items()
                }
                self.assertEqual(headers["x-oma-locale"], locale)
                self.assertNotIn("x-app-locale", headers)

    def test_locale_validation_matches_public_api_fallback(self):
        for supplied, expected in ((" RU ", "ru"), ("de", "en")):
            with self.subTest(supplied=supplied):
                self.assertEqual(
                    self.request(
                        "GET", API_PREFIX + "items", {"X-OMA-Locale": supplied}
                    )[0],
                    200,
                )
                self.assertEqual(self.source.calls[-1][1], expected)
        self.request(
            "GET", API_PREFIX + "items", {"X-App-Locale": "ru", "Accept-Language": "ru"}
        )
        self.assertEqual(self.source.calls[-1][1], "en")

    def test_upstream_media_allowlist_and_redirect_boundary(self):
        self.assertEqual(
            checked_media_url(MEDIA + "?signature=memory-only"),
            MEDIA + "?signature=memory-only",
        )
        for url in (
            "http://storage.yandexcloud.net" + MEDIA.split(".net", 1)[1],
            "https://storage.yandexcloud.net.evil.example/a.webp",
            "http://127.0.0.1/a.webp",
            "https://storage.yandexcloud.net/another-private-bucket/a.webp",
            "https://storage.yandexcloud.net/omaverstas-production-media/other/a.webp",
            "https://user:pass@storage.yandexcloud.net" + MEDIA.split(".net", 1)[1],
            "https://storage.yandexcloud.net:443" + MEDIA.split(".net", 1)[1],
            MEDIA.replace("/v1/", "/../"),
        ):
            with self.subTest(url=url), self.assertRaises(PreviewError):
                checked_media_url(url)
        with self.assertRaises(PreviewError):
            NoRedirect().redirect_request(
                None, None, 302, "Found", {}, "http://127.0.0.1/"
            )

    def test_anonymous_account_and_disabled_private_features(self):
        before = len(self.source.calls)
        self.assertEqual(self.request("GET", "/api/v1/auth/me")[0], 401)
        status, body, _ = self.request("GET", "/api/v1/runtime-capabilities")
        self.assertEqual(status, 200)
        self.assertFalse(json.loads(body)["messaging_exchange_enabled"])
        self.assertEqual(len(self.source.calls), before)

    def test_media_refreshes_expired_url_without_exposing_remote_url(self):
        source = FakeSource()
        bridge = PreviewBridge(source)
        document = bridge.public_json(API_PREFIX + "items/" + ITEM, "en")
        token = document["primary_image"]["url"].removeprefix(MEDIA_ROUTE)
        bridge.grants[token].updated = time.monotonic() - 70
        self.assertEqual(bridge.media(token)[1], "image/webp")
        self.assertEqual(len(source.calls), 2)
        self.assertTrue(source.media_calls[-1][0].endswith("fresh=2"))
        self.assertNotIn("storage.yandexcloud", json.dumps(document))

    def test_remote_origin_and_dns_rebinding_host_are_rejected(self):
        before = len(self.source.calls)
        self.assertEqual(
            self.request("GET", API_PREFIX + "items", {"Host": "attacker.example"})[0],
            400,
        )
        self.assertEqual(
            self.request(
                "GET", API_PREFIX + "items", {"Origin": "https://attacker.example"}
            )[0],
            403,
        )
        self.assertEqual(len(self.source.calls), before)


class LocalLogoTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name) / "assets"
        self.directory.mkdir()
        self.manifest = Path(self.temporary.name) / "manifest.json"

        def chunk(kind, payload):
            return (
                struct.pack(">I", len(payload))
                + kind
                + payload
                + struct.pack(">I", zlib.crc32(kind + payload))
            )

        self.png = b"\x89PNG\r\n\x1a\n" + chunk(
            b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
        )
        self.png += chunk(b"IDAT", zlib.compress(b"\x00\xff\xff\xff\x00")) + chunk(
            b"IEND", b""
        )
        (self.directory / "logo.png").write_bytes(self.png)
        self.row = {
            "target_kind": "manufacturer",
            "target_key": ITEM,
            "locale_scope": "en",
            "filename": "logo.png",
            "sha256": hashlib.sha256(self.png).hexdigest(),
        }

    def load(self, rows=None):
        # Portable metadata deliberately has no asset_directory field.
        self.manifest.write_text(
            json.dumps({"schema": LOCAL_LOGO_SCHEMA, "items": rows or [self.row]})
        )
        return LocalLogoOverrides.load(self.manifest, self.directory)

    def test_hash_and_png_header_must_match_reviewed_assets(self):
        for contents, digest in [
            (self.png, "0" * 64),
            (b"GIF89a", hashlib.sha256(b"GIF89a").hexdigest()),
        ]:
            with self.subTest(digest=digest), self.assertRaises(PreviewError):
                (self.directory / "logo.png").write_bytes(contents)
                self.load([{**self.row, "sha256": digest}])
        oversized = self.png[:16] + struct.pack(">I", 50000) + self.png[20:]
        (self.directory / "logo.png").write_bytes(oversized)
        with self.assertRaises(PreviewError):
            self.load([{**self.row, "sha256": hashlib.sha256(oversized).hexdigest()}])

    def test_relative_paths_and_resolved_symlinks_cannot_escape_directory(self):
        outside = Path(self.temporary.name) / "outside.png"
        outside.write_bytes(self.png)
        (self.directory / "escape.png").symlink_to(outside)
        for filename in (
            "../outside.png",
            str(outside),
            "escape.png",
            "https://example.test/a.png",
            "..\\outside.png",
        ):
            with self.subTest(filename=filename), self.assertRaises(PreviewError):
                self.load([{**self.row, "filename": filename}])

    def test_scope_and_duplicate_targets_are_rejected(self):
        for rows in (
            [{**self.row, "locale_scope": "ru"}],
            [self.row, self.row],
            [
                {
                    **self.row,
                    "target_kind": "manufacturer_group",
                    "target_key": "unknown",
                }
            ],
        ):
            with self.subTest(rows=rows), self.assertRaises(PreviewError):
                self.load(rows)

    def test_only_exact_en_targets_are_overridden_and_nested_entities_keep_their_kind(
        self,
    ):
        series_id = "9247bf3c-4983-4377-9e6b-b305c685d627"
        logos = self.load(
            [
                self.row,
                {**self.row, "target_kind": "series", "target_key": series_id},
                {
                    **self.row,
                    "target_kind": "manufacturer_group",
                    "target_key": "deagostini",
                },
            ]
        )
        maker = {"id": ITEM, "name": "Maker", "logo_url": MEDIA}
        series = {
            "id": series_id,
            "manufacturer_id": ITEM,
            "name": "Series",
            "logo_url": MEDIA,
        }
        payload = {
            "id": ITEM,
            "logo_url": MEDIA,
            "manufacturer": maker,
            "series": series,
        }
        source = SimpleNamespace(get_json=lambda _path, _locale: copy.deepcopy(payload))
        bridge = PreviewBridge(source, logo_overrides=logos)
        en = bridge.public_json(API_PREFIX + "items/" + ITEM, "en")
        ru = bridge.public_json(API_PREFIX + "items/" + ITEM, "ru")
        self.assertTrue(en["manufacturer"]["logo_url"].startswith(LOCAL_LOGO_ROUTE))
        self.assertTrue(en["series"]["logo_url"].startswith(LOCAL_LOGO_ROUTE))
        self.assertNotEqual(en["manufacturer"]["logo_url"], en["series"]["logo_url"])
        self.assertTrue(en["logo_url"].startswith(MEDIA_ROUTE))
        self.assertTrue(ru["manufacturer"]["logo_url"].startswith(MEDIA_ROUTE))
        for endpoint, row in [
            ("manufacturers", maker),
            ("series", series),
            ("manufacturer-groups", {"key": "deagostini", "logo_url": None}),
        ]:
            source.get_json = lambda _path, _locale, row=row: {
                "items": [copy.deepcopy(row)]
            }
            self.assertTrue(
                bridge.public_json(API_PREFIX + endpoint, "en")["items"][0][
                    "logo_url"
                ].startswith(LOCAL_LOGO_ROUTE)
            )
        source.get_json = lambda _path, _locale: {"items": [{**series, "id": ITEM}]}
        self.assertTrue(
            bridge.public_json(API_PREFIX + "series", "en")["items"][0][
                "logo_url"
            ].startswith(MEDIA_ROUTE)
        )
        source.get_json = lambda _path, _locale: {
            "items": [{"key": "nash-avtoprom", "logo_url": MEDIA}]
        }
        self.assertTrue(
            bridge.public_json(API_PREFIX + "manufacturer-groups", "en")["items"][0][
                "logo_url"
            ].startswith(MEDIA_ROUTE)
        )
        source.get_json = lambda _path, _locale: {
            "manufacturer": maker,
            "series": [series],
        }
        detail = bridge.public_json(API_PREFIX + "manufacturers/" + ITEM, "en")
        self.assertTrue(detail["series"][0]["logo_url"].startswith(LOCAL_LOGO_ROUTE))

    def test_local_png_is_frozen_and_only_served_by_opaque_token(self):
        logos = self.load()
        logo = logos.for_target("manufacturer", ITEM, "en")
        (self.directory / "logo.png").write_bytes(b"changed after verification")
        self.assertEqual(logos.image(logo.token), self.png)
        self.assertIsNone(logos.for_target("manufacturer", ITEM, "default"))
        with self.assertRaises(PreviewError):
            logos.image("logo.png")
        server = ThreadingHTTPServer(("127.0.0.1", 0), PreviewHandler)
        server.bridge = PreviewBridge(FakeSource(), logo_overrides=logos)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            client = http.client.HTTPConnection(
                "127.0.0.1", server.server_port, timeout=3
            )
            client.request("GET", LOCAL_LOGO_ROUTE + logo.token)
            response = client.getresponse()
            self.assertEqual(response.status, 200)
            self.assertEqual(response.getheader("Content-Type"), "image/png")
            self.assertEqual(response.read(), self.png)
            client.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_discovery_uses_the_same_en_override_mapping(self):
        logos = self.load()
        maker = {"id": ITEM, "name": "Maker", "logo_url": MEDIA}

        def get_json(path, _locale):
            if path.startswith(API_PREFIX + "manufacturers"):
                return {"items": [maker], "total": 1}
            if path == API_PREFIX + "manufacturer-groups":
                return {"items": []}
            return {"id": ITEM, "manufacturer": maker}

        bridge = PreviewBridge(
            SimpleNamespace(get_json=get_json), curated_ids=[ITEM], logo_overrides=logos
        )
        en = bridge.discovery("en")
        ru = bridge.discovery("ru")
        self.assertTrue(en["manufacturers"][0]["logo_url"].startswith(LOCAL_LOGO_ROUTE))
        self.assertEqual(
            en["manufacturers"][0]["logo_url"],
            en["popular_models"][0]["manufacturer"]["logo_url"],
        )
        self.assertTrue(ru["manufacturers"][0]["logo_url"].startswith(MEDIA_ROUTE))


class EditorialDescriptionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.manifest = Path(self.temporary.name) / "editorial.json"
        self.row = {
            "target_kind": "manufacturer",
            "target_key": ITEM,
            "ru": "Модели советской автомобильной техники.",
            "en": "Models of Soviet road vehicles.",
        }

    def load(self, rows):
        self.manifest.write_text(
            json.dumps({"schema": EDITORIAL_SCHEMA, "items": rows})
        )
        return load_editorial_descriptions(self.manifest)

    def test_exact_target_and_locale_project_to_the_existing_description_field(self):
        editorial = self.load(
            [
                self.row,
                {
                    **self.row,
                    "target_kind": "manufacturer_group",
                    "target_key": "saratov-lineage",
                },
            ]
        )
        payload = {
            "id": ITEM,
            "description": "Item-specific facts stay intact.",
            "manufacturer": {
                "id": ITEM,
                "description": "Old manufacturer description.",
            },
        }
        source = SimpleNamespace(get_json=lambda _path, _locale: copy.deepcopy(payload))
        bridge = PreviewBridge(source, editorial_descriptions=editorial)
        for locale in ("ru", "en"):
            document = bridge.public_json(API_PREFIX + "items/" + ITEM, locale)
            self.assertEqual(document["manufacturer"]["description"], self.row[locale])
            self.assertEqual(document["description"], payload["description"])
        source.get_json = lambda _path, _locale: {
            "items": [{"id": ITEM, "description": "Unmapped series."}]
        }
        self.assertEqual(
            bridge.public_json(API_PREFIX + "series", "en")["items"][0]["description"],
            "Unmapped series.",
        )
        source.get_json = lambda _path, _locale: {
            "items": [
                {"key": "saratov-lineage"},
                {"key": "nash-avtoprom", "description": "NAP upstream."},
            ]
        }
        groups = bridge.public_json(API_PREFIX + "manufacturer-groups", "ru")["items"]
        self.assertEqual(groups[0]["description"], self.row["ru"])
        self.assertEqual(groups[1]["description"], "NAP upstream.")

    def test_editorial_manifest_rejects_duplicate_targets_and_missing_bilingual_copy(
        self,
    ):
        for rows in (
            [self.row, self.row],
            [{**self.row, "en": "  "}],
            [{**self.row, "target_key": "not-a-uuid"}],
            [{**self.row, "ru": "x" * 1001}],
        ):
            with self.subTest(rows=rows), self.assertRaises(PreviewError):
                self.load(rows)


class NavigationSource:
    """The old production contract: no dynamic group route or multi-maker listings."""

    maker = "11111111-1111-4111-8111-111111111111"
    kyiv = "22222222-2222-4222-8222-222222222222"
    empty = "33333333-3333-4333-8333-333333333333"
    outside = "44444444-4444-4444-8444-444444444444"
    other = "55555555-5555-4555-8555-555555555555"
    series = "66666666-6666-4666-8666-666666666666"
    brand = "77777777-7777-4777-8777-777777777777"
    scale = "88888888-8888-4888-8888-888888888888"
    remade = "99999999-9999-4999-8999-999999999999"
    kyiv_item = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"

    def __init__(self):
        self.calls, self.media_calls = [], []
        self.makers = {
            key: {
                "id": key,
                "name": name,
                "series_count": int(key == self.maker),
                "item_count": 0,
                "logo_url": MEDIA,
            }
            for key, name in [
                (self.maker, "Remakes"),
                (self.kyiv, "Kyiv full"),
                (self.empty, "UAZ"),
                (self.outside, "Tantal"),
                (self.other, "Other"),
            ]
        }
        self.series_row = {
            "id": self.series,
            "manufacturer_id": self.maker,
            "name": "Remakes",
            "item_count": 1,
        }
        self.items = [
            self.item(self.remade, "Remake", self.maker, self.series_row),
            self.item(self.kyiv_item, "Kyiv model", self.kyiv),
            self.item(ITEM, "UAZ source", self.outside),
        ]

    def item(self, item_id, name, maker, series=None):
        return {
            "id": item_id,
            "name": name,
            "manufacturer": {"id": maker, "name": self.makers[maker]["name"]},
            "series": copy.deepcopy(series),
            "brand": {"id": self.brand},
            "scale": {"id": self.scale},
            "primary_image": {"media_id": item_id, "url": MEDIA.replace(ITEM, item_id)},
            "created_at": "2026-01-01T00:00:00Z",
        }

    def get_json(self, path, locale):
        from urllib.parse import parse_qsl, urlsplit

        checked_public_path(path)  # A local synthetic route must NEVER reach upstream.
        self.calls.append((path, locale))
        parts = urlsplit(path)
        query = dict(parse_qsl(parts.query))
        endpoint = parts.path[len(API_PREFIX) :]
        if endpoint.startswith("items/"):
            data = next(
                (r for r in self.items if r["id"] == endpoint.split("/")[1]), None
            )
            if data is None:
                raise PreviewError(404, "NOT_FOUND")
        elif endpoint.startswith("manufacturers/"):
            maker = self.makers[endpoint.split("/")[1]]
            data = {
                "manufacturer": maker,
                "series": [self.series_row] if maker["id"] == self.maker else [],
                "item_count": sum(
                    x["manufacturer"]["id"] == maker["id"] for x in self.items
                ),
            }
        elif endpoint == "manufacturer-groups":
            data = {"items": [{"key": "legacy-group", "item_count": 1}]}
        elif endpoint == "overview":
            data = {
                "manufacturer_count": 4,
                "series_count": 1,
                "item_count": len(self.items),
                "presentation_groups": [],
            }
        else:
            if endpoint == "manufacturers":
                rows = [r for key, r in self.makers.items() if key != self.empty]
            elif endpoint == "series":
                rows = [self.series_row]
            elif endpoint == "items":
                rows = self.items
                for key in ["manufacturer_id", "brand_id", "scale_id", "series_id"]:
                    if query.get(key):
                        field = key.removesuffix("_id")
                        rows = [
                            r
                            for r in rows
                            if isinstance(r.get(field), dict)
                            and r[field]["id"] == query[key]
                        ]
                if query.get("q"):
                    rows = [
                        r for r in rows if query["q"].casefold() in r["name"].casefold()
                    ]
            else:
                raise PreviewError(404, "NOT_FOUND")
            page, size = int(query.get("page", 1)), int(query.get("page_size", 50))
            data = {
                "items": rows[(page - 1) * size : page * size],
                "total": len(rows),
                "page": page,
                "page_size": size,
            }
        data = copy.deepcopy(data)

        def signed(value):
            if isinstance(value, dict):
                return {
                    k: (
                        v + "?fresh=" + str(len(self.calls))
                        if k in {"url", "logo_url"} and isinstance(v, str)
                        else signed(v)
                    )
                    for k, v in value.items()
                }
            if isinstance(value, list):
                return [signed(v) for v in value]
            return value

        return signed(data)

    def get_media(self, url, locale):
        self.media_calls.append((url, locale))
        return b"RIFF-fixture", "image/webp"


class NavigationPresentationTests(unittest.TestCase):
    def setUp(self):
        self.source = NavigationSource()
        self.payload = {
            "schema": NAVIGATION_SCHEMA,
            "key": "soviet-factory-models",
            "id": NavigationSource.other,
            "name_en": "Factory models",
            "name_ru": "Заводские модели",
            "description_en": "Factories.",
            "description_ru": "Заводы.",
            "navigation_kind": "manufacturer_children",
            "manufacturer_ids": [
                self.source.maker,
                self.source.kyiv,
                self.source.empty,
            ],
            "manufacturer_navigation_labels": {
                self.source.kyiv: {"en": "Kyiv", "ru": "Киев"}
            },
            "manufacturer_headlines": {
                self.source.kyiv: {
                    "en": "Kyiv named after Vatutin",
                    "ru": "Киев имени Ватутина",
                }
            },
            "navigation_container_series": [
                {"id": self.source.series, "manufacturer_id": self.source.maker}
            ],
            "staged_production_listings": [
                {
                    "catalogue_item_id": ITEM,
                    "manufacturer_id": self.source.empty,
                    "role": "produced_by",
                    "source_kind": "curated_registry",
                    "statement_sha256": "a" * 64,
                    "evidence_ref": "reference/catalogue/saratov-curated-v2.json#A34",
                }
            ],
        }

    def load(self, payload=None):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "navigation.json"
            path.write_text(json.dumps(self.payload if payload is None else payload))
            return NavigationPresentation.load(path)

    def bridge(self, payload=None):
        return PreviewBridge(
            self.source, curated_ids=[ITEM], navigation=self.load(payload)
        )

    def test_opt_in_leaves_the_old_contract_unchanged_by_default(self):
        bridge = PreviewBridge(self.source)
        data = bridge.public_json(API_PREFIX + "items/" + self.source.remade, "en")
        self.assertEqual(data["series"]["id"], self.source.series)
        self.assertEqual(
            bridge.public_json(API_PREFIX + "manufacturers", "en")["total"], 4
        )

    def test_root_manufacturers_filter_before_paginating_and_children_include_real_empty_maker(
        self,
    ):
        bridge = self.bridge()
        root = bridge.public_json(API_PREFIX + "manufacturers?page=2&page_size=1", "en")
        self.assertEqual(root["total"], 2)
        self.assertEqual(len(root["items"]), 1)
        children = bridge.public_json(bridge.navigation.children_path, "en")
        self.assertEqual(children["total"], 3)
        self.assertEqual(
            {x["id"] for x in children["items"]}, set(self.payload["manufacturer_ids"])
        )
        empty = next(x for x in children["items"] if x["id"] == self.source.empty)
        self.assertEqual(empty["item_count"], 1)
        payload = copy.deepcopy(self.payload)
        payload["staged_production_listings"] = []
        empty = next(
            x
            for x in self.bridge(payload).public_json(
                bridge.navigation.children_path, "en"
            )["items"]
            if x["id"] == self.source.empty
        )
        self.assertEqual(empty["item_count"], 0)

    def test_group_overview_counts_deduplicate_without_changing_global_total(self):
        bridge = self.bridge()
        groups = bridge.public_json(API_PREFIX + "manufacturer-groups", "ru")["items"]
        group = groups[-1]
        self.assertEqual(
            (
                group["navigation_kind"],
                group["manufacturer_count"],
                group["series_count"],
                group["item_count"],
            ),
            ("manufacturer_children", 3, 0, 3),
        )
        self.assertEqual(groups[0]["key"], "legacy-group")
        overview = bridge.public_json(API_PREFIX + "overview", "en")
        self.assertEqual(
            (
                overview["manufacturer_count"],
                overview["series_count"],
                overview["item_count"],
            ),
            (2, 0, 3),
        )
        self.assertEqual(overview["presentation_groups"][0]["key"], self.payload["key"])

    def test_missing_legacy_series_counts_use_real_cached_upstream_total(self):
        underlying = self.source.get_json
        series_reads = []

        def legacy_source(path, locale):
            from urllib.parse import parse_qsl, urlsplit

            endpoint = urlsplit(path).path
            query = dict(parse_qsl(urlsplit(path).query))
            groups = [
                {"key": "deagostini"},
                {"key": "nash-avtoprom"},
                {"key": "saratov-lineage", "series_count": 0},
            ]
            if endpoint == API_PREFIX + "manufacturer-groups":
                return {"items": groups}
            if endpoint == API_PREFIX + "overview":
                return {
                    "manufacturer_count": 4,
                    "series_count": 1,
                    "item_count": 3,
                    "presentation_groups": groups,
                }
            if endpoint == API_PREFIX + "series" and query.get("manufacturer_group"):
                series_reads.append((path, locale))
                self.assertEqual((query["page"], query["page_size"]), ("1", "1"))
                return {
                    "items": [],
                    "total": 10 if query["manufacturer_group"] == "deagostini" else 0,
                }
            return underlying(path, locale)

        self.source.get_json = legacy_source
        bridge = self.bridge()
        groups = bridge.public_json(API_PREFIX + "manufacturer-groups", "en")["items"]
        counts = {x["key"]: x["series_count"] for x in groups}
        self.assertEqual(
            [counts[k] for k in ("deagostini", "nash-avtoprom", "saratov-lineage")],
            [10, 0, 0],
        )
        overview = bridge.public_json(API_PREFIX + "overview", "en")
        counts = {x["key"]: x["series_count"] for x in overview["presentation_groups"]}
        self.assertEqual(
            [counts[k] for k in ("deagostini", "nash-avtoprom", "saratov-lineage")],
            [10, 0, 0],
        )
        self.assertEqual(len(series_reads), 2)
        explicit = [{"key": "deagostini", "series_count": 4}]
        self.assertEqual(
            bridge._legacy_series_metadata(explicit, "en")[0]["series_count"], 4
        )
        self.assertEqual(len(series_reads), 2)

    def test_container_hidden_in_all_projections_but_media_identity_and_raw_data_preserved(
        self,
    ):
        bridge = self.bridge()
        self.assertEqual(bridge.public_json(API_PREFIX + "series", "en")["total"], 0)
        maker = bridge.public_json(
            API_PREFIX + "manufacturers/" + self.source.maker, "en"
        )
        self.assertEqual(maker["series"], [])
        self.assertEqual(maker["manufacturer"]["series_count"], 0)
        with self.assertRaises(PreviewError):
            bridge.public_json(API_PREFIX + "series/" + self.source.series, "en")
        row = bridge.public_json(API_PREFIX + "items/" + self.source.remade, "en")
        self.assertIsNone(row["series"])
        self.assertEqual(row["primary_image"]["media_id"], self.source.remade)
        self.assertEqual(self.source.items[0]["series"]["id"], self.source.series)
        kyiv = bridge.public_json(
            API_PREFIX + "manufacturers/" + self.source.kyiv, "en"
        )["manufacturer"]
        self.assertEqual(
            (kyiv["navigation_label"], kyiv["display_name"]),
            ("Kyiv", "Kyiv named after Vatutin"),
        )

    def test_staged_listing_preserves_primary_identity_and_filters_using_upstream(self):
        bridge = self.bridge()
        row = bridge.public_json(
            API_PREFIX + "items?manufacturer_id=" + self.source.empty, "en"
        )["items"][0]
        self.assertEqual(row["id"], ITEM)
        self.assertEqual(row["manufacturer"]["id"], self.source.outside)
        filtered = bridge.public_json(
            API_PREFIX
            + "items?manufacturer_group=soviet-factory-models&q=UAZ&brand_id="
            + self.source.brand
            + "&scale_id="
            + self.source.scale,
            "en",
        )
        self.assertEqual([x["id"] for x in filtered["items"]], [ITEM])
        self.assertTrue(
            any(
                "manufacturer_id=" + self.source.outside in p and "q=UAZ" in p
                for p, _ in self.source.calls
            )
        )
        result = bridge.public_json(
            API_PREFIX
            + "items?manufacturer_group=soviet-factory-models&page=2&page_size=2",
            "en",
        )
        self.assertEqual((result["total"], len(result["items"])), (3, 1))
        global_rows = bridge.public_json(API_PREFIX + "items", "en")
        self.assertEqual(global_rows["total"], 3)

    def test_aggregated_media_grants_refresh_only_from_real_upstream_paths_and_pointers(
        self,
    ):
        bridge = self.bridge()
        result = bridge.public_json(
            API_PREFIX + "items?manufacturer_group=soviet-factory-models", "en"
        )
        token = next(x for x in result["items"] if x["id"] == ITEM)["primary_image"][
            "url"
        ].removeprefix(MEDIA_ROUTE)
        grant = bridge.grants[token]
        self.assertNotIn("soviet-factory-models", grant.source_path)
        checked_public_path(grant.source_path)
        grant.updated = 0
        before = len(self.source.calls)
        self.assertEqual(bridge.media(token)[0], b"RIFF-fixture")
        self.assertEqual(self.source.calls[before][0], grant.source_path)
        self.assertIn(
            "fresh=" + str(len(self.source.calls)), self.source.media_calls[-1][0]
        )
        child = bridge.public_json(bridge.navigation.children_path, "en")["items"][0]
        token = child["logo_url"].removeprefix(MEDIA_ROUTE)
        grant = bridge.grants[token]
        self.assertTrue(grant.source_path.startswith(API_PREFIX + "manufacturers/"))
        self.assertEqual(grant.pointer, ("manufacturer", "logo_url"))
        grant.updated = 0
        self.assertEqual(bridge.media(token)[0], b"RIFF-fixture")

    def test_manifest_rejects_urls_invalid_uuids_duplicates_traversal_and_oversize(
        self,
    ):
        invalid = []
        for key, value in [
            ("key", "../private"),
            ("id", "not-uuid"),
            ("manufacturer_ids", [self.source.maker] * 2),
            ("name_en", "https://evil.example/"),
            ("navigation_kind", "unknown"),
        ]:
            invalid.append({**self.payload, key: value})
        for field, value in [
            ("catalogue_item_id", "../../private"),
            ("evidence_ref", "../secrets"),
            ("evidence_ref", "https://evil.example/"),
            ("role", "designed_by"),
            ("statement_sha256", "not-sha"),
        ]:
            entry = {**self.payload["staged_production_listings"][0], field: value}
            invalid.append({**self.payload, "staged_production_listings": [entry]})
        for payload in invalid:
            with self.subTest(payload=payload), self.assertRaises(PreviewError):
                self.load(payload)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "large.json"
            for raw in [" " * (256 * 1024 + 1), '{"schema":"a","schema":"b"}']:
                path.write_text(raw)
                with self.assertRaises(PreviewError):
                    NavigationPresentation.load(path)

    def test_new_route_does_not_open_private_routes_or_arbitrary_group_paths(self):
        bridge = self.bridge()
        before = len(self.source.calls)
        for path in [
            API_PREFIX + "manufacturer-groups/other/manufacturers",
            bridge.navigation.children_path + "/../authoring",
            bridge.navigation.children_path + "?ownership=owned",
            bridge.navigation.children_path + "?redirect=https://evil.example",
            "https://evil.example" + bridge.navigation.children_path,
        ]:
            with self.subTest(path=path), self.assertRaises(PreviewError):
                bridge.public_json(path, "en")
        self.assertEqual(len(self.source.calls), before)

    def test_group_logos_accept_only_exact_localized_static_paths(self):
        payload = copy.deepcopy(self.payload)
        payload["group_logo_paths"] = {
            locale: f"/{locale}/assets/catalogue-groups/soviet-factory-models-{locale}.png"
            for locale in ("ru", "en")
        }
        bridge = self.bridge(payload)
        for locale in ("ru", "en"):
            group = bridge.public_json(API_PREFIX + "manufacturer-groups", locale)[
                "items"
            ][-1]
            self.assertEqual(group["logo_url"], payload["group_logo_paths"][locale])
        for value in [
            "/assets/catalogue-groups/soviet-factory-models-ru.png",
            "//evil.example/x.png",
            "/ru/assets/catalogue-groups/../private.png",
            "/en/assets/catalogue-groups/soviet-factory-models-ru.png",
        ]:
            payload["group_logo_paths"]["ru"] = value
            with self.subTest(value=value), self.assertRaises(PreviewError):
                self.load(payload)

    def test_navigation_cache_reuses_epoch_and_refreshes_after_ttl(self):
        bridge = self.bridge()
        path = API_PREFIX + "manufacturer-groups"
        bridge.public_json(path, "en")
        before = len(self.source.calls)
        bridge.public_json(path, "en")
        self.assertEqual(len(self.source.calls), before)
        for key, entry in list(bridge.navigation_cache.items()):
            bridge.navigation_cache[key] = (0, entry[1], entry[2])
        bridge.public_json(path, "en")
        self.assertGreater(len(self.source.calls), before)
        before = len(self.source.calls)
        bridge.public_json(path, "ru")
        self.assertGreater(len(self.source.calls), before)

    def test_navigation_single_flight_and_bounds_do_not_cache_failures(self):
        import concurrent.futures

        bridge = self.bridge()
        underlying = self.source.get_json
        lock = threading.Lock()
        reads = []

        def delayed(path, locale):
            with lock:
                reads.append(path)
            time.sleep(0.02)
            return underlying(path, locale)

        self.source.get_json = delayed
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(
                pool.map(
                    lambda _: bridge._navigation_json(API_PREFIX + "overview", "en"),
                    range(8),
                )
            )
        self.assertEqual(len(reads), 1)
        results[0]["item_count"] = 999
        self.assertEqual(
            bridge._navigation_json(API_PREFIX + "overview", "en")["item_count"], 3
        )
        with patch("catalogue_preview.MAX_NAVIGATION_CACHE_ENTRIES", 2):
            for value in ("a", "b", "c"):
                bridge._navigation_json(API_PREFIX + "items?q=" + value, "en")
            self.assertLessEqual(len(bridge.navigation_cache), 2)
        with patch("catalogue_preview.MAX_NAVIGATION_CACHE_BYTES", 1):
            path = API_PREFIX + "items?q=uncacheable"
            bridge._navigation_json(path, "en")
            self.assertNotIn(("en", path), bridge.navigation_cache)

        def failed(_path, _locale):
            raise PreviewError(502, "UNAVAILABLE")

        self.source.get_json = failed
        with self.assertRaises(PreviewError):
            bridge._navigation_json(API_PREFIX + "items?q=retry", "en")
        self.assertFalse(bridge.navigation_inflight)
        self.source.get_json = underlying
        self.assertEqual(
            bridge._navigation_json(API_PREFIX + "items?q=retry", "en")["total"], 0
        )

    def test_repository_member_manifest_projects_uaz_two_and_gaz_four_without_duplicates(
        self,
    ):
        manifest = (
            Path(__file__).resolve().parents[2]
            / "reference/catalogue/catalogue-navigation-presentation-v1.json"
        )
        navigation = NavigationPresentation.load(manifest)
        meta = navigation.metadata
        member_count = len(meta["manufacturer_ids"])
        self.assertGreaterEqual(member_count, 10)
        self.assertEqual(len(meta["staged_production_listings"]), 5)
        source = NavigationSource()
        source.empty = "94dbeed7-1eb1-4b4e-9f52-69535dace5a8"
        source.maker = "03b4e264-e382-4da3-88c6-d8c62f3ba9e9"
        source.series = meta["navigation_container_series"][0]["id"]
        source.series_row = {
            "id": source.series,
            "manufacturer_id": source.maker,
            "name": "Remakes",
            "item_count": 1,
        }
        ids = meta["manufacturer_ids"] + [source.outside]
        source.makers = {
            key: {
                "id": key,
                "name": "Maker " + str(i),
                "series_count": int(key == source.maker),
                "item_count": 0,
                "logo_url": MEDIA,
            }
            for i, key in enumerate(ids)
        }
        source.items = []
        for i, maker_id in enumerate(meta["manufacturer_ids"]):
            if maker_id == source.empty:
                continue
            item_id = f"bbbbbbbb-bbbb-4bbb-8bbb-{i:012x}"
            source.items.append(
                source.item(
                    item_id,
                    "Primary " + str(i),
                    maker_id,
                    source.series_row if maker_id == source.maker else None,
                )
            )
        for i, entry in enumerate(meta["staged_production_listings"]):
            source.items.append(
                source.item(
                    entry["catalogue_item_id"], "Staged " + str(i), source.outside
                )
            )
        bridge = PreviewBridge(source, navigation=navigation)
        children = bridge.public_json(navigation.children_path, "en")
        self.assertEqual(children["total"], member_count)
        counts = {x["id"]: x["item_count"] for x in children["items"]}
        self.assertEqual(counts[source.empty], 2)
        self.assertEqual(counts["77b11b5e-db2b-4a6f-9a8e-73cd880700ee"], 4)
        group = bridge.public_json(
            API_PREFIX + "items?manufacturer_group=" + meta["key"], "en"
        )
        expected_items = member_count - 1 + len(meta["staged_production_listings"])
        self.assertEqual(group["total"], expected_items)
        self.assertEqual(len({x["id"] for x in group["items"]}), expected_items)
        global_rows = bridge.public_json(API_PREFIX + "items", "en")
        self.assertEqual(global_rows["total"], expected_items)


if __name__ == "__main__":
    unittest.main()
