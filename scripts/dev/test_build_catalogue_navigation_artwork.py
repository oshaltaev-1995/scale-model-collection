"""Offline renderer checks; run with the developer Python containing FontTools/Pillow."""

import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from build_catalogue_navigation_artwork import (
    CANVAS,
    DESIGN_SCHEMA,
    PALETTE,
    Artwork,
    RussoOutlines,
    build,
    render_png,
    svg_to_mvg,
)
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "frontend/node_modules/@fontsource/russo-one/files"


class NavigationArtworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.font = RussoOutlines(FONTS)

    def artwork(self, style, text):
        lines = [
            {"text": value, "role": "primary" if i == 0 else "secondary"}
            for i, value in enumerate(text)
        ]
        canvas = Artwork(self.font)
        canvas.layout(style, lines)
        return canvas.svg("sample", "ru", lines)

    def test_exact_font_shapes_both_alphabets_digits_and_yo_without_fallback(self):
        shape = self.font.shape("НАП / NAP · IST DiP · Ёж 1:43")
        self.assertTrue(shape.glyphs)
        self.assertTrue(all(glyph["g"] != 0 for glyph in shape.glyphs))
        self.assertGreater(shape.bounds[2], shape.bounds[0])
        with self.assertRaisesRegex(ValueError, "absent"):
            self.font.shape("UNSUPPORTED 🚗")
        with self.assertRaisesRegex(ValueError, "Control"):
            self.font.shape("FIRST\nSECOND")

    def test_svg_is_outlined_and_has_only_approved_flat_palette(self):
        svg, _ = self.artwork("stacked", ["АВТОЛЕГЕНДЫ", "СССР"])
        root = ET.fromstring(svg)  # noqa: S314 - generated test artifact
        self.assertFalse(root.findall(".//{*}text"))
        self.assertFalse(root.findall(".//{*}image"))
        self.assertFalse(root.findall(".//{*}filter"))
        colours = {
            value
            for element in root.iter()
            for key, value in element.attrib.items()
            if key in {"fill", "stroke"} and value != "none"
        }
        self.assertEqual(colours, set(PALETTE.values()))
        self.assertIn(b'"font_family": "Russo One"', svg)

    def test_real_raster_outlines_are_around_letters_and_nap_brackets_survive(self):
        for style, text in [
            ("stacked", ["CLASSICBUS"]),
            ("nap", ["НАШ", "АВТОПРОМ"]),
            ("ist", ["IST", "MODELS"]),
            ("dip", ["DIP", "MODELS"]),
        ]:
            with self.subTest(style=style):
                svg, metrics = self.artwork(style, text)
                data = render_png(svg, metrics)
                with Image.open(io.BytesIO(data)) as image:
                    self.assertEqual(image.size, CANVAS)
                    self.assertEqual(image.mode, "RGBA")
                    self.assertFalse(image.info)
                    bounds = image.getchannel("A").getbbox()
                    self.assertGreaterEqual(
                        min(bounds[0], bounds[1], 1536 - bounds[2], 1024 - bounds[3]),
                        94,
                    )
                    counts = Counter(
                        image.crop(
                            tuple(round(v) for v in metrics["text_regions"][0])
                        ).getdata()
                    )
                    self.assertGreater(
                        counts[(36, 52, 71, 255)], counts[(245, 239, 232, 255)] * 0.02
                    )
                    for box in metrics["corner_regions"]:
                        count = Counter(
                            image.crop(tuple(round(v) for v in box)).getdata()
                        )
                        self.assertGreater(count[(166, 61, 64, 255)], 20)

    def test_primary_lines_share_font_size_without_independent_width_stretch(self):
        for words in [
            ["САРАТОВСКАЯ", "ЛИНИЯ"],
            ["SARATOV", "LINE"],
            ["START SCALE", "MODELS (SSM)"],
        ]:
            with self.subTest(words=words):
                lines = [{"text": word, "role": "primary"} for word in words]
                artwork = Artwork(self.font)
                artwork.layout("stacked", lines, {"common_primary_size": True})
                svg, metrics = artwork.svg("same-size", "ru", lines)
                self.assertAlmostEqual(*metrics["text_cap_heights"])
                self.assertLessEqual(max(metrics["text_cap_heights"]), 210)
                self.assertTrue(
                    all(b[2] - b[0] <= 1200.001 for b in metrics["text_regions"])
                )
                render_png(svg, metrics)
        independent = Artwork(self.font)
        lines = [
            {"text": "САРАТОВСКАЯ", "role": "primary"},
            {"text": "ЛИНИЯ", "role": "primary"},
        ]
        independent.layout("stacked", lines)
        self.assertNotAlmostEqual(*independent.text_cap_heights)

    def test_nap_bracket_strokes_have_visible_clearance_from_every_text_line(self):
        def distance(first, second):
            dx = max(first[0] - second[2], second[0] - first[2], 0)
            dy = max(first[1] - second[3], second[1] - first[3], 0)
            return (dx * dx + dy * dy) ** 0.5

        for words in [["НАШ", "АВТОПРОМ"], ["NASH", "AVTOPROM"]]:
            with self.subTest(words=words):
                _, metrics = self.artwork("nap", words)
                self.assertEqual(len(metrics["bracket_stroke_regions"]), 4)
                for text in metrics["text_regions"]:
                    for stroke in metrics["bracket_stroke_regions"]:
                        self.assertGreaterEqual(distance(text, stroke), 36)

    def test_initials_have_moderate_cap_and_a_real_oppositely_placed_bar(self):
        for style, initial in [("ist", "IST"), ("dip", "DIP")]:
            with self.subTest(style=style):
                svg, metrics = self.artwork(style, [initial, "MODELS"])
                self.assertAlmostEqual(metrics["text_cap_heights"][0], 245)
                self.assertLessEqual(metrics["text_cap_heights"][1], 100)
                primary, subtitle = metrics["text_regions"]
                (bar,) = metrics["rule_regions"]
                self.assertGreaterEqual(bar[2] - bar[0], 150)
                if style == "ist":
                    self.assertGreaterEqual(subtitle[0] - bar[2], 36 - 1e-8)
                    self.assertAlmostEqual(subtitle[2], primary[2])
                else:
                    self.assertGreaterEqual(bar[0] - subtitle[2], 36 - 1e-8)
                    self.assertAlmostEqual(subtitle[0], primary[0])
                render_png(svg, metrics)
        _, metrics = self.artwork("stacked", ["ICV", "MODELS"])
        self.assertLessEqual(metrics["text_cap_heights"][0], 210)

    def test_typography_rejects_unknown_or_non_boolean_settings(self):
        for typography in [{"font_size": 500}, {"common_primary_size": "true"}]:
            with self.subTest(typography=typography):
                artwork = Artwork(self.font)
                with self.assertRaisesRegex(ValueError, "typography"):
                    artwork.layout(
                        "stacked", [{"text": "SSM", "role": "primary"}], typography
                    )

    def test_same_vectors_render_to_same_png_bytes(self):
        svg, metrics = self.artwork("ist", ["IST", "MODELS"])
        self.assertEqual(render_png(svg, metrics), render_png(svg, metrics))

    def test_long_cyrillic_four_lines_and_outline_stay_within_clipping_guard(self):
        svg, metrics = self.artwork(
            "stacked", ["АВТОЛЕГЕНДЫ СССР", "И СОЦСТРАН", "СПЕЦВЫПУСК", "СССР"]
        )
        left, top, right, bottom = metrics["vector_bounds"]
        self.assertGreaterEqual(min(left, top, 1536 - right, 1024 - bottom), 96)
        render_png(svg, metrics)

    def test_mvg_accepts_only_generated_path_shapes_not_external_svg_content(self):
        bad = b'<svg xmlns="http://www.w3.org/2000/svg"><g transform="translate(0 0) scale(1)"><image href="file:///private/example"/></g></svg>'
        with self.assertRaisesRegex(ValueError, "Only generated"):
            svg_to_mvg(bad)
        with self.assertRaisesRegex(ValueError, "bounded"):
            svg_to_mvg(b"<!DOCTYPE svg><svg/>")

    def test_wrong_editable_palette_or_font_fails_before_output(self):
        for key, value in [
            ("palette", {"cream": "#000000", "navy": "#243447", "red": "#A63D40"}),
            ("font", {"family": "Different Font", "weight": 400}),
        ]:
            with self.subTest(key=key), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                manifest = root / "design.json"
                output = root / "result"
                data = {
                    "schema": DESIGN_SCHEMA,
                    "artworks": [
                        {
                            "key": "test",
                            "layout": "stacked",
                            "variants": {
                                "ru": {"lines": [{"text": "ТЕСТ", "role": "primary"}]}
                            },
                        }
                    ],
                    key: value,
                }
                manifest.write_text(json.dumps(data))
                with self.assertRaisesRegex(ValueError, "palette|font"):
                    build(manifest, FONTS, output)
                self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
