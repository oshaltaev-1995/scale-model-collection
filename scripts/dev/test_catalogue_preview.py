"""Security boundary checks for the local public catalogue preview (no live network)."""

import copy
import hashlib
import http.client
import json
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zlib
from contextlib import nullcontext
from email.message import Message
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).parent))
from catalogue_preview import (
    API_PREFIX,
    EDITORIAL_SCHEMA,
    LOCAL_LOGO_ROUTE,
    LOCAL_LOGO_SCHEMA,
    LOCAL_LOGO_SCHEMA_V2,
    MEDIA_ROUTE,
    NAVIGATION_SCHEMA,
    PRODUCTION_ORIGIN,
    LocalLogoOverrides,
    NavigationPresentation,
    NoRedirect,
    PreviewBridge,
    PreviewError,
    PreviewHandler,
    PublicSource,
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
STABLE_LOGO = API_PREFIX + "logos/display/ru/manufacturer/" + ITEM
DISPLAY_LOGO = (
    "https://storage.yandexcloud.net/omaverstas-production-media/catalogue-logos/"
    + ITEM
    + "/display.webp?signature=memory-only"
)


def logo_png(pixel=b"\xff\xff\xff\x00"):
    def chunk(kind, payload):
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", zlib.crc32(kind + payload))
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"\x00" + pixel))
        + chunk(b"IEND", b"")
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
            STABLE_LOGO,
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


class PublicLogoDisplayTests(unittest.TestCase):
    @staticmethod
    def response(
        status, *, locations=(), content_type="image/webp", body=b"RIFF-fixture"
    ):
        headers = Message()
        headers["Content-Type"] = content_type
        for location in locations:
            headers["Location"] = location
        return nullcontext(
            SimpleNamespace(status=status, headers=headers, read=BytesIO(body).read)
        )

    def test_exact_stable_paths_are_allowed_only_for_logo_fields(self):
        other_paths = (
            API_PREFIX + "logos/display/default/series/" + ITEM,
            API_PREFIX + "logos/display/en/manufacturer_group/soviet-factory-models",
        )
        for path in (STABLE_LOGO, *other_paths):
            with self.subTest(path=path):
                self.assertEqual(checked_media_url(path, allow_stable_logo=True), path)
                with self.assertRaises(PreviewError):
                    checked_media_url(path)
        for path in (
            PRODUCTION_ORIGIN + STABLE_LOGO,
            "//evil.example" + STABLE_LOGO,
            STABLE_LOGO + "?redirect=https://evil.example/",
            STABLE_LOGO + "#fragment",
            STABLE_LOGO + "/extra",
            STABLE_LOGO.replace("/ru/", "/de/"),
            STABLE_LOGO.replace("/manufacturer/", "/item/"),
            STABLE_LOGO.replace(ITEM, "a-fake-id"),
            STABLE_LOGO.replace(ITEM, "%2e%2e"),
            other_paths[1].replace("soviet-factory-models", "../private"),
        ):
            with self.subTest(path=path), self.assertRaises(PreviewError):
                checked_media_url(path, allow_stable_logo=True)

    def test_stable_logo_is_opaque_and_mutable_without_refreshing_source_json(self):
        source = SimpleNamespace(
            get_json=Mock(
                return_value={"manufacturer": {"id": ITEM, "logo_url": STABLE_LOGO}}
            ),
            get_media=Mock(
                side_effect=[(b"first", "image/webp"), (b"replacement", "image/webp")]
            ),
        )
        bridge = PreviewBridge(source)
        catalogue = bridge.public_json(API_PREFIX + "manufacturers/" + ITEM, "ru")
        path = catalogue["manufacturer"]["logo_url"]
        self.assertTrue(path.startswith(MEDIA_ROUTE))
        self.assertNotIn(STABLE_LOGO, json.dumps(catalogue))
        token = path.removeprefix(MEDIA_ROUTE)
        self.assertEqual(bridge.media(token), (b"first", "image/webp"))
        bridge.grants[token].updated = 0
        self.assertEqual(bridge.media(token), (b"replacement", "image/webp"))
        self.assertEqual(source.get_media.call_count, 2)
        source.get_media.assert_called_with(STABLE_LOGO, "ru")
        source.get_json.assert_called_once()
        self.assertIsNone(bridge.grants[token].data)

    def test_refresh_accepts_a_legacy_logo_migrated_to_the_stable_route(self):
        source = SimpleNamespace(
            get_json=Mock(
                side_effect=[
                    {"manufacturer": {"id": ITEM, "logo_url": DISPLAY_LOGO}},
                    {"manufacturer": {"id": ITEM, "logo_url": STABLE_LOGO}},
                ]
            ),
            get_media=Mock(return_value=(b"replacement", "image/webp")),
        )
        bridge = PreviewBridge(source)
        catalogue = bridge.public_json(API_PREFIX + "manufacturers/" + ITEM, "ru")
        token = catalogue["manufacturer"]["logo_url"].removeprefix(MEDIA_ROUTE)
        bridge.grants[token].updated = 0
        self.assertEqual(bridge.media(token), (b"replacement", "image/webp"))
        source.get_media.assert_called_once_with(STABLE_LOGO, "ru")
        self.assertIsNone(bridge.grants[token].data)

    def test_validated_logo_location_gets_one_fresh_anonymous_request(self):
        for destination in (
            DISPLAY_LOGO,
            DISPLAY_LOGO.replace("catalogue-logos/", "catalogue-logos/operations/"),
        ):
            with self.subTest(destination=destination):
                source = PublicSource()
                source.opener = Mock()
                source.opener.open.side_effect = [
                    self.response(307, locations=[destination]),
                    self.response(200),
                ]
                self.assertEqual(
                    source.get_media(STABLE_LOGO, "ru"), (b"RIFF-fixture", "image/webp")
                )
                requests = [
                    entry.args[0] for entry in source.opener.open.call_args_list
                ]
                self.assertEqual(
                    [request.full_url for request in requests],
                    [PRODUCTION_ORIGIN + STABLE_LOGO, destination],
                )
                for request in requests:
                    self.assertEqual(request.get_method(), "GET")
                    names = {name.lower() for name, _ in request.header_items()}
                    self.assertNotIn("cookie", names)
                    self.assertNotIn("authorization", names)

    def test_wrong_redirect_destinations_or_status_never_get_a_second_request(self):
        for status, locations in (
            (302, [DISPLAY_LOGO]),
            (200, [DISPLAY_LOGO]),
            (307, []),
            (307, [DISPLAY_LOGO, DISPLAY_LOGO]),
            (307, ["https://evil.example/a.webp"]),
            (307, [PRODUCTION_ORIGIN + STABLE_LOGO]),
            (307, ["//storage.yandexcloud.net/other/a.webp"]),
            (307, [DISPLAY_LOGO.replace("/display.webp", "/original.webp")]),
            (307, [DISPLAY_LOGO.replace("/display.webp", "/invalid/display.webp")]),
            (307, [DISPLAY_LOGO.replace("/display.webp", "/display.png")]),
            (307, [DISPLAY_LOGO.replace("/display.webp", "/display.webp\n")]),
            (307, [MEDIA]),
        ):
            with self.subTest(status=status, locations=locations):
                source = PublicSource()
                source.opener = Mock()
                source.opener.open.return_value = self.response(
                    status, locations=locations
                )
                with self.assertRaises(PreviewError):
                    source.get_media(STABLE_LOGO, "ru")
                source.opener.open.assert_called_once()

    def test_only_the_initial_logo_request_can_expose_a_redirect_response(self):
        handler = NoRedirect()
        response = object()
        headers = Message()
        headers["Location"] = DISPLAY_LOGO
        self.assertIs(
            handler.http_error_307(
                anonymous_request(PRODUCTION_ORIGIN + STABLE_LOGO, "ru"),
                response,
                307,
                "Temporary Redirect",
                headers,
            ),
            response,
        )
        for url in (
            DISPLAY_LOGO,
            PRODUCTION_ORIGIN + API_PREFIX + "items",
            "https://evil.example" + STABLE_LOGO,
        ):
            with self.subTest(url=url), self.assertRaises(PreviewError):
                handler.http_error_307(
                    anonymous_request(url, "ru"),
                    response,
                    307,
                    "Temporary Redirect",
                    headers,
                )


class LocalLogoTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name) / "assets"
        self.directory.mkdir()
        self.manifest = Path(self.temporary.name) / "manifest.json"

        self.png = logo_png()
        (self.directory / "logo.png").write_bytes(self.png)
        self.row = {
            "target_kind": "manufacturer",
            "target_key": ITEM,
            "locale_scope": "en",
            "filename": "logo.png",
            "sha256": hashlib.sha256(self.png).hexdigest(),
        }

    def load(self, rows=None, schema=LOCAL_LOGO_SCHEMA):
        # Portable metadata deliberately has no asset_directory field.
        self.manifest.write_text(
            json.dumps(
                {"schema": schema, "items": rows if rows is not None else [self.row]}
            )
        )
        return LocalLogoOverrides.load(self.manifest, self.directory)

    def bilingual_rows(self):
        rows = []
        for locale, pixel in [("ru", b"\xff\x00\x00\xff"), ("en", b"\x00\xff\x00\xff")]:
            filename = "logo-" + locale + ".png"
            data = logo_png(pixel)
            (self.directory / filename).write_bytes(data)
            rows.append(
                {
                    **self.row,
                    "locale_scope": locale,
                    "filename": filename,
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            )
        return rows

    def test_v2_preserves_independent_locale_and_entity_kind_bindings(self):
        rows = self.bilingual_rows()
        logos = self.load(
            rows + [{**row, "target_kind": "series"} for row in rows],
            LOCAL_LOGO_SCHEMA_V2,
        )
        for locale in ("ru", "en"):
            maker = logos.for_target("manufacturer", ITEM, locale)
            series = logos.for_target("series", ITEM, locale)
            self.assertNotEqual(maker.token, series.token)
            self.assertEqual(maker.data, series.data)
            self.assertEqual(
                maker.sha256,
                next(row["sha256"] for row in rows if row["locale_scope"] == locale),
            )
        self.assertNotEqual(
            logos.for_target("manufacturer", ITEM, "ru").data,
            logos.for_target("manufacturer", ITEM, "en").data,
        )
        only_ru = self.load([rows[0]], LOCAL_LOGO_SCHEMA_V2)
        self.assertIsNone(only_ru.for_target("manufacturer", ITEM, "en"))
        self.assertIsNone(only_ru.for_target("manufacturer", ITEM, "default"))
        self.assertIsNone(only_ru.for_target("manufacturer", ITEM, "RU"))

    def test_v2_rejects_duplicate_locale_bindings_and_unsupported_scopes(self):
        rows = self.bilingual_rows()
        for items in (
            [rows[0], rows[0]],
            [{**rows[0], "locale_scope": "default"}],
            [{**rows[0], "locale_scope": "RU"}],
            [{**rows[0], "target_kind": "manufacturer_group", "target_key": "unknown"}],
        ):
            with self.subTest(items=items), self.assertRaises(PreviewError):
                self.load(items, LOCAL_LOGO_SCHEMA_V2)

    def test_v2_keeps_path_checksum_png_and_size_boundaries(self):
        for row in [
            {**self.row, "filename": "../logo.png"},
            {**self.row, "filename": "https://example.test/logo.png"},
            {**self.row, "sha256": "0" * 64},
            {**self.row, "size_bytes": len(self.png) + 1},
            {**self.row, "width": 2},
            {**self.row, "target_key": "not-a-uuid"},
        ]:
            with self.subTest(row=row), self.assertRaises(PreviewError):
                self.load([row], LOCAL_LOGO_SCHEMA_V2)
        (self.directory / "logo.png").write_bytes(b"not a PNG")
        with self.assertRaises(PreviewError):
            self.load(
                [{**self.row, "sha256": hashlib.sha256(b"not a PNG").hexdigest()}],
                LOCAL_LOGO_SCHEMA_V2,
            )

    def test_v2_rewrites_both_languages_on_nested_details_and_overview_groups(self):
        rows = self.bilingual_rows()
        logos = self.load(
            rows
            + [{**row, "target_kind": "series"} for row in rows]
            + [
                {**row, "target_kind": "manufacturer_group", "target_key": group}
                for row in rows
                for group in (
                    "deagostini",
                    "nash-avtoprom",
                    "saratov-lineage",
                    "soviet-factory-models",
                )
            ],
            LOCAL_LOGO_SCHEMA_V2,
        )
        maker = {"id": ITEM, "name": "Stable maker", "logo_url": MEDIA}
        series = {"id": ITEM, "name": "Stable series", "logo_url": MEDIA}
        groups = [
            {"key": key, "display_name": key, "logo_url": MEDIA}
            for key in (
                "deagostini",
                "nash-avtoprom",
                "saratov-lineage",
                "soviet-factory-models",
            )
        ]
        documents = {
            "manufacturers": ({"items": [maker]}, [("items", 0, "manufacturer", ITEM)]),
            "series": ({"items": [series]}, [("items", 0, "series", ITEM)]),
            "manufacturer-groups": (
                {"items": groups},
                [
                    ("items", i, "manufacturer_group", g["key"])
                    for i, g in enumerate(groups)
                ],
            ),
            "manufacturers/" + ITEM: (
                {"manufacturer": maker, "series": [series]},
                [
                    ("manufacturer", None, "manufacturer", ITEM),
                    ("series", 0, "series", ITEM),
                ],
            ),
            "items/" + ITEM: (
                {"id": ITEM, "manufacturer": maker, "series": series},
                [
                    ("manufacturer", None, "manufacturer", ITEM),
                    ("series", None, "series", ITEM),
                ],
            ),
            "overview": (
                {"item_count": 17, "presentation_groups": groups},
                [
                    ("presentation_groups", i, "manufacturer_group", g["key"])
                    for i, g in enumerate(groups)
                ],
            ),
        }
        for endpoint, (document, targets) in documents.items():
            source = SimpleNamespace(get_json=lambda _p, _l: copy.deepcopy(document))
            bridge = PreviewBridge(source, logo_overrides=logos)
            for locale in ("ru", "en"):
                result = bridge.public_json(API_PREFIX + endpoint, locale)
                for field, index, kind, key in targets:
                    node = result[field] if index is None else result[field][index]
                    self.assertEqual(
                        node["logo_url"],
                        LOCAL_LOGO_ROUTE + logos.for_target(kind, key, locale).token,
                    )
                    self.assertIsNone(node["logo_attribution"])
                if endpoint == "overview":
                    self.assertEqual(result["item_count"], 17)
                    self.assertEqual(
                        [x["display_name"] for x in result["presentation_groups"]],
                        [x["display_name"] for x in groups],
                    )

    def test_preparer_uses_real_pipeline_for_both_locales_and_preserves_originals(self):
        backend_python = (
            Path(__file__).resolve().parents[2] / "backend/.venv/bin/python"
        )
        if not backend_python.is_file():
            self.skipTest(
                "Install the backend environment for the optional image-pipeline check"
            )
        rows = self.bilingual_rows()
        self.load(
            rows
            + [
                {
                    **rows[0],
                    "target_kind": "manufacturer_group",
                    "target_key": "deagostini",
                }
            ],
            LOCAL_LOGO_SCHEMA_V2,
        )
        originals = {
            row["filename"]: (self.directory / row["filename"]).read_bytes()
            for row in rows
        }
        output = Path(self.temporary.name) / "display"
        result = subprocess.run(
            [
                str(backend_python),
                "-B",
                str(Path(__file__).with_name("prepare_catalogue_logo_preview.py")),
                "--manifest",
                str(self.manifest),
                "--logo-directory",
                str(self.directory),
                "--output-directory",
                str(output),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr[-1500:])
        manifest = json.loads((output / "preview-manifest.json").read_text())
        self.assertEqual(manifest["schema"], LOCAL_LOGO_SCHEMA_V2)
        self.assertEqual(len(manifest["items"]), 3)
        checked = LocalLogoOverrides.load(output / "preview-manifest.json", output)
        for row in rows:
            self.assertEqual(
                (self.directory / row["filename"]).read_bytes(),
                originals[row["filename"]],
            )
            derived = next(
                x
                for x in manifest["items"]
                if x["target_kind"] == "manufacturer"
                and x["locale_scope"] == row["locale_scope"]
            )
            self.assertEqual(derived["source_sha256"], row["sha256"])
            logo = checked.for_target("manufacturer", ITEM, row["locale_scope"])
            self.assertEqual(logo.sha256, derived["sha256"])
        self.assertNotEqual(
            checked.for_target("manufacturer", ITEM, "ru").data,
            checked.for_target("manufacturer", ITEM, "en").data,
        )
        self.assertEqual(
            checked.for_target("manufacturer_group", "deagostini", "ru").data,
            checked.for_target("manufacturer", ITEM, "ru").data,
        )

    def run_vector_program(self, program):
        backend_python = (
            Path(__file__).resolve().parents[2] / "backend/.venv/bin/python"
        )
        if not backend_python.is_file():
            self.skipTest(
                "Install the backend environment for the image-pipeline check"
            )
        imports = (
            "import hashlib,json,sys\nfrom pathlib import Path\n"
            "from PIL import Image,ImageDraw\n"
            "sys.path.insert(0,sys.argv[1])\n"
            "from catalogue_preview import LocalLogoOverrides\n"
            "from prepare_catalogue_logo_preview import prepare,main\n"
            "root=Path(sys.argv[2])\n"
        )
        result = subprocess.run(
            [
                str(backend_python),
                "-B",
                "-c",
                imports + program,
                str(Path(__file__).parent.resolve()),
                self.temporary.name,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr[-1500:])

    def test_lossless_vector_cli_preserves_palette_trim_padding_and_original_hashes(
        self,
    ):
        self.run_vector_program("""
source=root/'vectors'; source.mkdir()
rows=[]; originals={}; navy=(36,52,71,255); cream=(245,239,232,255)
for locale,colours in [('ru',(navy,cream)),('en',(cream,navy))]:
    image=Image.new('RGBA',(240,160),(0,0,0,0)); draw=ImageDraw.Draw(image)
    draw.rectangle((50,40,109,99),fill=colours[0])
    draw.rectangle((110,40,169,99),fill=colours[1])
    filename=locale+'.png'; image.save(source/filename)
    originals[locale]=(source/filename).read_bytes()
    rows.append({'target_kind':'manufacturer','target_key':'11111111-1111-4111-8111-111111111111',
                 'locale_scope':locale,'filename':filename,'sha256':hashlib.sha256(originals[locale]).hexdigest()})
manifest=root/'vector.json'; manifest.write_text(json.dumps({'schema':'OMA_LOCAL_LOGO_OVERRIDES_V2','items':rows}))
before=manifest.read_bytes(); output=root/'vector-display'
sys.argv=['prepare','--manifest',str(manifest),'--logo-directory',str(source),
          '--output-directory',str(output),'--lossless-vector']
main()
assert manifest.read_bytes()==before
metadata=json.loads((output/'preview-manifest.json').read_text())
assert metadata['preview_preparation_mode']=='lossless_vector'
assert metadata['source_manifest_sha256']==hashlib.sha256(before).hexdigest()
assert 'no WebP intermediate' in metadata['preview_processing']
checked=LocalLogoOverrides.load(output/'preview-manifest.json',output)
for row in rows:
    locale=row['locale_scope']; assert (source/row['filename']).read_bytes()==originals[locale]
    entry=next(x for x in metadata['items'] if x['locale_scope']==locale)
    assert entry['source_sha256']==row['sha256']
    data=(output/row['filename']).read_bytes()
    assert entry['sha256']==hashlib.sha256(data).hexdigest()
    assert checked.for_target('manufacturer',row['target_key'],locale).data==data
    with Image.open(output/row['filename']) as image:
        assert image.mode=='RGBA' and image.size==(136,76)
        assert image.getchannel('A').getbbox()==(8,8,128,68)
        assert image.getpixel((0,0))[3]==0
        assert image.getpixel((20,20))==(navy if locale=='ru' else cream)
        assert image.getpixel((80,20))==(cream if locale=='ru' else navy)
""")

    def test_lossless_vector_caps_resize_and_rejects_nontransparent_empty_or_animated_input(
        self,
    ):
        self.run_vector_program("""
source=root/'large-vectors'; source.mkdir(); manifest=root/'large-vector.json'
navy=(36,52,71,255); cream=(245,239,232,255)
def store(image):
    image.save(source/'logo.png')
    data=(source/'logo.png').read_bytes()
    manifest.write_text(json.dumps({'schema':'OMA_LOCAL_LOGO_OVERRIDES_V2','items':[
        {'target_kind':'manufacturer','target_key':'11111111-1111-4111-8111-111111111111',
         'locale_scope':'ru','filename':'logo.png','sha256':hashlib.sha256(data).hexdigest()}]}))
large=Image.new('RGBA',(1536,1024),(0,0,0,0)); draw=ImageDraw.Draw(large)
draw.rectangle((120,100,769,899),fill=navy); draw.rectangle((770,100,1419,899),fill=cream)
store(large); output=root/'large-display'
prepare(manifest,source,output,lossless_vector=True)
with Image.open(output/'logo.png') as image:
    assert image.size==(960,618) and image.width<=960 and image.height<=640
    assert image.getpixel((240,300))==navy and image.getpixel((720,300))==cream
    assert image.getchannel('A').getextrema()==(0,255)
for i,image in enumerate([Image.new('RGB',(16,16),'white'),
                          Image.new('RGBA',(16,16),navy),
                          Image.new('RGBA',(16,16),(0,0,0,0))]):
    store(image); target=root/('invalid-'+str(i))
    try: prepare(manifest,source,target,lossless_vector=True)
    except ValueError: pass
    else: raise AssertionError('Invalid vector source accepted')
    assert not target.exists()
frames=[Image.new('RGBA',(16,16),(0,0,0,0)),Image.new('RGBA',(16,16),navy)]
frames[0].save(source/'logo.png',save_all=True,append_images=frames[1:],duration=100,loop=0)
payload=json.loads(manifest.read_text()); payload['items'][0]['sha256']=hashlib.sha256((source/'logo.png').read_bytes()).hexdigest()
manifest.write_text(json.dumps(payload))
try: prepare(manifest,source,root/'animated-display',lossless_vector=True)
except ValueError: pass
else: raise AssertionError('Animated vector source accepted')
""")

    def test_shared_frame_preserves_uniform_glyph_scale_without_acronym_upscaling(self):
        self.run_vector_program("""
source=root/'shared-masters'; source.mkdir(); rows=[]; originals={}
navy=(36,52,71,255); cream=(245,239,232,255)
for locale,box,colour in [('ru',(168,392,1367,631),navy),('en',(618,392,917,631),cream)]:
    image=Image.new('RGBA',(1536,1024),(0,0,0,0)); ImageDraw.Draw(image).rectangle(box,fill=colour)
    filename=locale+'.png'; image.save(source/filename); originals[locale]=(source/filename).read_bytes()
    rows.append({'target_kind':'manufacturer','target_key':'11111111-1111-4111-8111-111111111111',
                 'locale_scope':locale,'filename':filename,'sha256':hashlib.sha256(originals[locale]).hexdigest()})
manifest=root/'shared.json'; manifest.write_text(json.dumps({'schema':'OMA_LOCAL_LOGO_OVERRIDES_V2','items':rows}))
before=manifest.read_bytes(); output=root/'shared-display'
sys.argv=['prepare','--manifest',str(manifest),'--logo-directory',str(source),
          '--output-directory',str(output),'--lossless-vector','--shared-frame']; main()
metadata=json.loads((output/'preview-manifest.json').read_text())
assert metadata['preview_preparation_mode']=='lossless_vector_shared_frame'
assert metadata['preview_shared_frame']=={'master_size':[1536,1024],'crop':[108,132,1428,892],'display_size':[960,553]}
assert manifest.read_bytes()==before
checked=LocalLogoOverrides.load(output/'preview-manifest.json',output); bounds=[]
for row,colour in zip(rows,[navy,cream]):
    assert (source/row['filename']).read_bytes()==originals[row['locale_scope']]
    derived=next(x for x in metadata['items'] if x['locale_scope']==row['locale_scope'])
    assert derived['source_sha256']==row['sha256']
    assert checked.for_target('manufacturer',row['target_key'],row['locale_scope']).sha256==derived['sha256']
    with Image.open(output/row['filename']) as image:
        assert image.size==(960,553) and image.mode=='RGBA'
        assert image.getpixel((480,276))==colour
        bounds.append(image.getchannel('A').point(lambda value:255 if value>=128 else 0).getbbox())
assert abs((bounds[0][3]-bounds[0][1])-(bounds[1][3]-bounds[1][1]))<=1
assert 173<=bounds[0][3]-bounds[0][1]<=177
assert abs((bounds[0][2]-bounds[0][0])/(bounds[1][2]-bounds[1][0])-4)<0.05
""")

    def test_shared_frame_rejects_clipping_wrong_master_size_and_incompatible_mode(
        self,
    ):
        self.run_vector_program("""
source=root/'invalid-shared'; source.mkdir(); manifest=root/'invalid-shared.json'
try: prepare(manifest,source,root/'wrong-mode',shared_frame=True)
except ValueError: pass
else: raise AssertionError('Shared frame accepted without lossless vector mode')
sys.argv=['prepare','--manifest',str(manifest),'--logo-directory',str(source),
          '--output-directory',str(root/'wrong-cli'),'--shared-frame']
try: main()
except SystemExit as error: assert error.code==2
else: raise AssertionError('CLI shared frame accepted without lossless vector mode')
for index,(size,point) in enumerate([((1536,1024),(107,200)),((1536,1024),(1428,200)),
                                   ((1536,1024),(200,131)),((1536,1024),(200,892)),
                                   ((1500,1024),(200,200))]):
    image=Image.new('RGBA',size,(0,0,0,0)); image.putpixel(point,(36,52,71,1)); image.save(source/'logo.png')
    data=(source/'logo.png').read_bytes()
    manifest.write_text(json.dumps({'schema':'OMA_LOCAL_LOGO_OVERRIDES_V2','items':[
        {'target_kind':'manufacturer','target_key':'11111111-1111-4111-8111-111111111111',
         'locale_scope':'ru','filename':'logo.png','sha256':hashlib.sha256(data).hexdigest()}]}))
    target=root/('clipped-'+str(index))
    try: prepare(manifest,source,target,lossless_vector=True,shared_frame=True)
    except ValueError: pass
    else: raise AssertionError('Visible alpha was cropped or wrong master size accepted')
    assert not target.exists() and (source/'logo.png').read_bytes()==data
""")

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

    def test_v2_factory_group_and_children_prefer_local_assets_in_both_languages(self):
        payload = copy.deepcopy(self.payload)
        payload["group_logo_paths"] = {
            "ru": "/ru/assets/catalogue-groups/soviet-factory-models-ru.png",
            "en": "/en/assets/catalogue-groups/soviet-factory-models-en.png",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows = []
            for locale, pixel in [
                ("ru", b"\xff\x00\x00\xff"),
                ("en", b"\x00\xff\x00\xff"),
            ]:
                data = logo_png(pixel)
                filename = locale + ".png"
                (root / filename).write_bytes(data)
                for kind, key in [
                    ("manufacturer_group", payload["key"]),
                    ("manufacturer", self.source.maker),
                ]:
                    rows.append(
                        {
                            "target_kind": kind,
                            "target_key": key,
                            "locale_scope": locale,
                            "filename": filename,
                            "sha256": hashlib.sha256(data).hexdigest(),
                        }
                    )
            manifest = root / "logos.json"
            manifest.write_text(
                json.dumps({"schema": LOCAL_LOGO_SCHEMA_V2, "items": rows})
            )
            logos = LocalLogoOverrides.load(manifest, root)
        bridge = PreviewBridge(
            self.source,
            curated_ids=[ITEM],
            navigation=self.load(payload),
            logo_overrides=logos,
        )
        for locale in ("ru", "en"):
            group_logo = (
                LOCAL_LOGO_ROUTE
                + logos.for_target("manufacturer_group", payload["key"], locale).token
            )
            maker_logo = (
                LOCAL_LOGO_ROUTE
                + logos.for_target("manufacturer", self.source.maker, locale).token
            )
            groups = bridge.public_json(API_PREFIX + "manufacturer-groups", locale)[
                "items"
            ]
            group = next(x for x in groups if x["key"] == payload["key"])
            self.assertEqual(group["logo_url"], group_logo)
            self.assertEqual(
                (group["id"], group["item_count"], group["manufacturer_count"]),
                (payload["id"], 3, 3),
            )
            overview = bridge.public_json(API_PREFIX + "overview", locale)
            self.assertEqual(
                overview["presentation_groups"][-1]["logo_url"], group_logo
            )
            child = next(
                x
                for x in bridge.public_json(bridge.navigation.children_path, locale)[
                    "items"
                ]
                if x["id"] == self.source.maker
            )
            self.assertEqual(child["logo_url"], maker_logo)
            detail = bridge.public_json(
                API_PREFIX + "manufacturers/" + self.source.maker, locale
            )
            self.assertEqual(detail["manufacturer"]["logo_url"], maker_logo)
            home = bridge.discovery(locale)
            self.assertEqual(home["manufacturer_groups"][-1]["logo_url"], group_logo)
            self.assertEqual(
                bridge.public_json(API_PREFIX + "items", locale)["total"], 3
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
