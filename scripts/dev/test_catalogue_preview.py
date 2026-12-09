"""Security boundary checks for the local public catalogue preview (no live network)."""

import http.client
import json
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from catalogue_preview import (
    API_PREFIX,
    MEDIA_ROUTE,
    NoRedirect,
    PreviewBridge,
    PreviewError,
    PreviewHandler,
    ThreadingHTTPServer,
    anonymous_request,
    checked_media_url,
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


if __name__ == "__main__":
    unittest.main()
