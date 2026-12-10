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

sys.path.insert(0, str(Path(__file__).parent))
from catalogue_preview import (
    API_PREFIX,
    EDITORIAL_SCHEMA,
    LOCAL_LOGO_ROUTE,
    LOCAL_LOGO_SCHEMA,
    MEDIA_ROUTE,
    LocalLogoOverrides,
    NoRedirect,
    PreviewBridge,
    PreviewError,
    PreviewHandler,
    ThreadingHTTPServer,
    anonymous_request,
    checked_media_url,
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


if __name__ == "__main__":
    unittest.main()
