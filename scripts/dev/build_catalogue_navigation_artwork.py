"""Build project-owned navigation artwork from exact UI Russo One glyph outlines.

Offline developer tool: Python FontTools/Pillow, hb-shape and ImageMagick are required.
Use the pinned @fontsource/russo-one files from frontend/node_modules. Font subsets are
merged only in memory; no modified font is distributed. Source font copyright/OFL
remain in the installed package. Outputs are path-only SVG and transparent RGBA PNG,
not official manufacturer marks. No AI generation, raster tracing or old-logo editing.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
import shutil
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools.merge import Merger
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

DESIGN_SCHEMA = "OMA_NAVIGATION_ARTWORK_DESIGN_V1"
PREVIEW_SCHEMA = "OMA_LOCAL_LOGO_OVERRIDES_V2"
CANVAS = (1536, 1024)
PALETTE = {"letters": "#F5EFE8", "outline": "#243447", "rules": "#A63D40"}
KEY = re.compile(r"[a-z0-9][a-z0-9-]{0,79}\Z")
SUBSETS = ("latin", "cyrillic", "latin-ext")
LAYOUTS = {"stacked", "nap", "ist", "dip"}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def number(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".") or "0"


@dataclass(frozen=True)
class TextShape:
    glyphs: list[dict]
    bounds: tuple[float, float, float, float]


class RussoOutlines:
    def __init__(self, directory: Path) -> None:
        self.hb = shutil.which("hb-shape")
        if self.hb is None:
            raise ValueError("hb-shape is required for exact font shaping")
        files = [
            directory / f"russo-one-{subset}-400-normal.woff" for subset in SUBSETS
        ]
        self.sources = []
        for path in files:
            font = TTFont(path)
            if (
                font["name"].getDebugName(1) != "Russo One"
                or font["OS/2"].usWeightClass != 400
            ):
                raise ValueError("Use the exact Russo One regular UI font")
            self.sources.append(
                {"filename": path.name, "sha256": digest(path.read_bytes())}
            )
            font.close()
        self.font = Merger().merge([str(p) for p in files])
        self.font.flavor = None
        self.font.recalcTimestamp = False
        self.font["head"].modified = self.font["head"].created
        stream = io.BytesIO()
        self.font.save(stream)
        self.sfnt = stream.getvalue()
        self.cmap = self.font.getBestCmap()
        self.glyphs = self.font.getGlyphSet()
        self.order = self.font.getGlyphOrder()
        self.cap_height = self.font["OS/2"].sCapHeight

    def shape(self, text: str) -> TextShape:
        if not isinstance(text, str) or not text.strip() or len(text) > 160:
            raise ValueError("Each line needs 1–160 visible characters")
        text = unicodedata.normalize("NFC", text)
        if any(unicodedata.category(c).startswith("C") for c in text):
            raise ValueError("Control/format characters are not artwork text")
        if any(ord(c) not in self.cmap for c in text):
            raise ValueError("Text contains a glyph absent from the pinned UI font")
        # Fixed discovered binary, bounded validated glyph text in one --text argument;
        # font bytes go through stdin and no shell is invoked.
        completed = subprocess.run(  # noqa: S603
            [
                self.hb,
                "--output-format=json",
                "--no-glyph-names",
                "--text=" + text,
                "/dev/stdin",
            ],
            input=self.sfnt,
            capture_output=True,
            check=True,
            timeout=10,
        )
        glyphs = json.loads(completed.stdout)
        bounds = BoundsPen(self.glyphs)
        x = y = 0
        for glyph in glyphs:
            if not isinstance(glyph["g"], int) or glyph["g"] == 0:
                raise ValueError("Font shaping returned a missing glyph")
            transform = TransformPen(
                bounds, (1, 0, 0, 1, x + glyph["dx"], y + glyph["dy"])
            )
            self.glyphs[self.order[glyph["g"]]].draw(transform)
            x += glyph["ax"]
            y += glyph["ay"]
        if bounds.bounds is None:
            raise ValueError("The text has no visible outline")
        return TextShape(glyphs, bounds.bounds)

    def path(self, shape: TextShape, x: float, y: float, scale: float) -> str:
        pen = SVGPathPen(self.glyphs)
        advance_x = advance_y = 0
        for glyph in shape.glyphs:
            transform = TransformPen(
                pen,
                (
                    scale,
                    0,
                    0,
                    -scale,
                    x + (advance_x + glyph["dx"]) * scale,
                    y - (advance_y + glyph["dy"]) * scale,
                ),
            )
            self.glyphs[self.order[glyph["g"]]].draw(transform)
            advance_x += glyph["ax"]
            advance_y += glyph["ay"]
        return pen.getCommands()


class Artwork:
    def __init__(self, font: RussoOutlines) -> None:
        self.font = font
        self.parts: list[str] = []
        self.boxes: list[tuple[float, float, float, float]] = []
        self.text_boxes: list[tuple[float, float, float, float]] = []
        self.corner_boxes: list[tuple[float, float, float, float]] = []
        self.bracket_strokes: list[tuple[float, float, float, float]] = []
        self.rule_boxes: list[tuple[float, float, float, float]] = []
        self.text_cap_heights: list[float] = []
        self.typography: dict[str, bool] = {}

    def fit_text_scale(self, value: str, width: float, cap: float) -> float:
        shape = self.font.shape(value)
        return min(
            width / (shape.bounds[2] - shape.bounds[0] + 0.07 * self.font.cap_height),
            cap / self.font.cap_height,
        )

    def text(
        self,
        value: str,
        x: float,
        top: float,
        width: float,
        cap: float,
        align: str = "left",
        *,
        font_scale: float | None = None,
    ) -> tuple[float, float]:
        shaped = self.font.shape(value)
        left, bottom, right, upper = shaped.bounds
        # An outer border of 3.5% cap-height. Two explicit passes implement stroke→fill
        # even in renderers without SVG paint-order support.
        fitted_scale = self.fit_text_scale(value, width, cap)
        scale = fitted_scale if font_scale is None else font_scale
        if not math.isfinite(scale) or scale <= 0 or scale > fitted_scale + 1e-9:
            raise ValueError("Shared text scale must fit the line's width and cap")
        stroke = 0.07 * self.font.cap_height * scale
        actual_width = (right - left) * scale + stroke
        actual_height = (upper - bottom) * scale + stroke
        offset = (
            (width - actual_width) / 2
            if align == "center"
            else width - actual_width
            if align == "right"
            else 0
        )
        baseline_x = x + offset - left * scale + stroke / 2
        baseline_y = top + upper * scale + stroke / 2
        path = escape(
            self.font.path(shaped, baseline_x, baseline_y, scale), {'"': "&quot;"}
        )
        self.parts.append(
            f'<path d="{path}" fill="none" stroke="{PALETTE["outline"]}" stroke-width="{number(stroke)}" stroke-linejoin="round"/>'
        )
        self.parts.append(f'<path d="{path}" fill="{PALETTE["letters"]}"/>')
        self.boxes.append(
            (x + offset, top, x + offset + actual_width, top + actual_height)
        )
        self.text_boxes.append(self.boxes[-1])
        self.text_cap_heights.append(self.font.cap_height * scale)
        return actual_width, actual_height

    def rule(self, x: float, y: float, width: float, height: float = 24) -> None:
        if width <= 0:
            raise ValueError("Rule has no room")
        rim = 3
        self.parts.append(
            f'<rect x="{number(x - rim)}" y="{number(y - rim)}" width="{number(width + 2 * rim)}" height="{number(height + 2 * rim)}" fill="{PALETTE["outline"]}"/>'
        )
        self.parts.append(
            f'<rect x="{number(x)}" y="{number(y)}" width="{number(width)}" height="{number(height)}" fill="{PALETTE["rules"]}"/>'
        )
        self.boxes.append((x - rim, y - rim, x + width + rim, y + height + rim))
        self.rule_boxes.append(self.boxes[-1])

    def bracket(
        self,
        points: str,
        bounds: tuple[float, float, float, float],
        segments: list[tuple[float, float, float, float]],
    ) -> None:
        self.parts.append(
            f'<path d="{points}" fill="none" stroke="{PALETTE["outline"]}" stroke-width="30" stroke-linejoin="miter"/>'
        )
        self.parts.append(
            f'<path d="{points}" fill="none" stroke="{PALETTE["rules"]}" stroke-width="22" stroke-linejoin="miter"/>'
        )
        self.boxes.append(
            tuple(v + delta for v, delta in zip(bounds, (-15, -15, 15, 15)))
        )
        self.corner_boxes.append(self.boxes[-1])
        self.bracket_strokes.extend(segments)

    def layout(
        self, style: str, lines: list[dict], typography: dict | None = None
    ) -> None:
        self.typography = typography or {}
        if set(self.typography) - {"common_primary_size"} or any(
            not isinstance(value, bool) for value in self.typography.values()
        ):
            raise ValueError("Invalid typography settings")
        if not 1 <= len(lines) <= 4 or any(
            line.get("role") not in {"primary", "secondary"} for line in lines
        ):
            raise ValueError("Use 1–4 primary/secondary text lines")
        if style in {"nap", "ist", "dip"} and len(lines) != 2:
            raise ValueError("NAP, IST and DiP layouts require exactly two lines")
        if style == "nap":
            upper_top = 56
            upper_width, upper_height = self.text(
                lines[0]["text"], 70, upper_top, 650, 155
            )
            lower_top = upper_top + upper_height + 36
            _, lower_height = self.text(lines[1]["text"], 0, lower_top, 1140, 220)
            rule_left = 70 + upper_width + 42
            self.rule(rule_left, upper_top + upper_height - 32, 1140 - rule_left)
            self.bracket(
                "M 180 0 H 0 V 145",
                (0, 0, 180, 145),
                [(-15, -15, 195, 15), (-15, -15, 15, 160)],
            )
            end = lower_top + lower_height + 56
            self.bracket(
                f"M 1020 {number(end)} H 1200 V {number(end - 145)}",
                (1020, end - 145, 1200, end),
                [
                    (1005, end - 15, 1215, end + 15),
                    (1185, end - 160, 1215, end + 15),
                ],
            )
        elif style in {"ist", "dip"}:
            primary_width, primary_height = self.text(lines[0]["text"], 0, 0, 1200, 245)
            subtitle_top = primary_height + 32
            # The real Russo One MODELS line is wider than IST at cap 100. Reserve
            # the identifying bar before fitting the subtitle, rather than losing it.
            # The extra 3px accounts for its navy rim, leaving 36px visibly clear.
            subtitle_width = primary_width - 150 - 39
            if style == "ist":
                secondary_width, secondary_height = self.text(
                    lines[1]["text"],
                    0,
                    subtitle_top,
                    primary_width,
                    100,
                    "right",
                    font_scale=self.fit_text_scale(
                        lines[1]["text"], subtitle_width, 100
                    ),
                )
                self.rule(0, subtitle_top + secondary_height / 2 - 12, 150)
            else:
                secondary_width, secondary_height = self.text(
                    lines[1]["text"], 0, subtitle_top, subtitle_width, 100
                )
                self.rule(
                    secondary_width + 39,
                    subtitle_top + secondary_height / 2 - 12,
                    150,
                )
        else:
            top = 0
            widths = []
            common_scale = None
            if self.typography.get("common_primary_size"):
                primary_scales = [
                    self.fit_text_scale(line["text"], 1200, 210)
                    for line in lines
                    if line["role"] == "primary"
                ]
                common_scale = min(primary_scales) if primary_scales else None
            for line in lines:
                width, height = self.text(
                    line["text"],
                    0,
                    top,
                    1200,
                    210 if line["role"] == "primary" else 105,
                    "center",
                    font_scale=common_scale if line["role"] == "primary" else None,
                )
                widths.append(width)
                top += height + 35
            rule_width = max(widths)
            self.rule((1200 - rule_width) / 2, top + 8, rule_width)

    def svg(self, key: str, locale: str, lines: list[dict]) -> tuple[bytes, dict]:
        left = min(b[0] for b in self.boxes)
        top = min(b[1] for b in self.boxes)
        right = max(b[2] for b in self.boxes)
        bottom = max(b[3] for b in self.boxes)
        scale = min(1.0, 1200 / (right - left), 650 / (bottom - top))
        x = CANVAS[0] / 2 - (left + right) * scale / 2
        y = CANVAS[1] / 2 - (top + bottom) * scale / 2
        bounds = [
            x + left * scale,
            y + top * scale,
            x + right * scale,
            y + bottom * scale,
        ]
        if min(bounds[0], bounds[1], CANVAS[0] - bounds[2], CANVAS[1] - bounds[3]) < 96:
            raise ValueError("Outlined artwork violates the clipping guard")
        metadata = {
            "artwork_key": key,
            "locale": locale,
            "font_family": "Russo One",
            "font_weight": 400,
            "lines": lines,
            "typography": self.typography,
            "palette": PALETTE,
            "rights_basis": "own_work",
            "creation_method": "Codex-assisted project-created deterministic typographic artwork with licensed font; not an official mark",
            "fonts": self.font.sources,
        }
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1536" height="1024" viewBox="0 0 1536 1024"><title>{escape(key + " / " + locale + " — OMA VERSTAS navigation artwork")}</title><metadata>{escape(json.dumps(metadata, ensure_ascii=False, sort_keys=True))}</metadata><g transform="translate({number(x)} {number(y)}) scale({number(scale)})">'
            + "".join(self.parts)
            + "</g></svg>\n"
        )

        def transformed(box: tuple[float, float, float, float]) -> list[float]:
            return [
                x + box[0] * scale,
                y + box[1] * scale,
                x + box[2] * scale,
                y + box[3] * scale,
            ]

        return svg.encode(), {
            "vector_bounds": bounds,
            "uniform_layout_scale": scale,
            "text_regions": [transformed(box) for box in self.text_boxes],
            "corner_regions": [transformed(box) for box in self.corner_boxes],
            "bracket_stroke_regions": [
                transformed(box) for box in self.bracket_strokes
            ],
            "rule_regions": [transformed(box) for box in self.rule_boxes],
            "text_cap_heights": [height * scale for height in self.text_cap_heights],
            "typography": self.typography,
        }


def svg_to_mvg(svg: bytes) -> bytes:
    """Use exactly our path/rect geometry; native MSVG drops path strokes on this host."""
    if len(svg) > 2_000_000 or b"<!DOCTYPE" in svg or b"<!ENTITY" in svg:
        raise ValueError("Only bounded generated path SVG is accepted")
    # Only internally generated bounded SVG; declarations/entities are rejected above.
    root = ET.fromstring(svg)  # noqa: S314
    groups = root.findall("{http://www.w3.org/2000/svg}g")
    if len(groups) != 1:
        raise ValueError("Expected one generated artwork group")
    group = groups[0]
    match = re.fullmatch(
        r"translate\(([-.\d]+) ([-.\d]+)\) scale\(([-.\d]+)\)",
        group.get("transform", ""),
    )
    if match is None:
        raise ValueError("Unsupported artwork transform")
    x, y, scale = map(float, match.groups())
    if not all(math.isfinite(value) for value in (x, y, scale)) or scale <= 0:
        raise ValueError("Invalid artwork transform")
    drawing = ["push graphic-context", f"translate {x},{y}", f"scale {scale},{scale}"]
    for element in group:
        fill, stroke = element.get("fill", "none"), element.get("stroke", "none")
        if fill not in {"none", *PALETTE.values()} or stroke not in {
            "none",
            *PALETTE.values(),
        }:
            raise ValueError("Unexpected vector palette")
        drawing += ["push graphic-context", f"fill '{fill}'", f"stroke '{stroke}'"]
        if stroke != "none":
            width = float(element.get("stroke-width", "0"))
            join = element.get("stroke-linejoin", "miter")
            if (
                not math.isfinite(width)
                or not 0 < width < 100
                or join not in {"miter", "round"}
            ):
                raise ValueError("Invalid outline")
            drawing += [f"stroke-width {width}", f"stroke-linejoin {join}"]
        tag = element.tag.rsplit("}", 1)[-1]
        if tag == "path":
            path = element.get("d", "")
            if (
                not path
                or re.fullmatch(r"[MmLlHhVvCcSsQqTtAaZz0-9eE+., -]+", path) is None
            ):
                raise ValueError("Invalid bounded glyph path")
            drawing.append(f"path '{path}'")
        elif tag == "rect":
            values = [
                float(element.get(key, "nan")) for key in ("x", "y", "width", "height")
            ]
            if not all(math.isfinite(value) for value in values):
                raise ValueError("Invalid rule rectangle")
            left, top, width, height = values
            drawing.append(f"rectangle {left},{top} {left + width},{top + height}")
        else:
            raise ValueError("Only generated paths and rectangles are allowed")
        drawing.append("pop graphic-context")
    return ("\n".join(drawing + ["pop graphic-context"]) + "\n").encode()


def render_png(svg: bytes, metrics: dict) -> bytes:
    magick = shutil.which("magick")
    if magick is None:
        raise ValueError("ImageMagick is required to rasterize outlined SVG")
    # Fixed executable/arguments; stdin is bounded validated geometry, not shell code.
    rendered = subprocess.run(  # noqa: S603
        [
            magick,
            "-size",
            "1536x1024",
            "canvas:none",
            "-draw",
            "@-",
            "-depth",
            "8",
            "PNG32:-",
        ],
        input=svg_to_mvg(svg),
        capture_output=True,
        check=True,
        timeout=40,
    )
    with Image.open(io.BytesIO(rendered.stdout)) as source:
        source.load()
        if source.size != CANVAS:
            raise ValueError("SVG rasterizer changed canvas size")
        image = source.convert("RGBA")
    alpha = image.getchannel("A")
    bounds = alpha.getbbox()
    if (
        bounds is None
        or min(bounds[0], bounds[1], CANVAS[0] - bounds[2], CANVAS[1] - bounds[3]) < 94
    ):
        raise ValueError("Rasterized artwork clips or has no transparent safe margin")
    if any(
        alpha.getpixel(point) != 0
        for point in [(0, 0), (1535, 0), (0, 1023), (1535, 1023)]
    ):
        raise ValueError("Raster canvas must have transparent corners")
    # Navy rule rectangles alone cannot satisfy this guard: check the letter region.
    first_text = image.crop(tuple(round(v) for v in metrics["text_regions"][0]))
    counts = Counter(first_text.getdata())
    cream, navy = counts[(245, 239, 232, 255)], counts[(36, 52, 71, 255)]
    if cream == 0 or navy < max(10, cream * 0.02):
        raise ValueError("Rasterizer lost navy letter outlines")
    for box in metrics["corner_regions"]:
        counts = Counter(image.crop(tuple(round(v) for v in box)).getdata())
        if counts[(166, 61, 64, 255)] < 20:
            raise ValueError("Rasterizer lost a NAP corner bracket")
    data = io.BytesIO()
    image.save(data, format="PNG", compress_level=9)
    return data.getvalue()


def build(manifest: Path, font_directory: Path, output_directory: Path) -> dict:
    manifest_bytes = manifest.read_bytes()
    payload = json.loads(manifest_bytes)
    if (
        payload.get("schema") != DESIGN_SCHEMA
        or not isinstance(payload.get("artworks"), list)
        or not 1 <= len(payload["artworks"]) <= 200
    ):
        raise ValueError("Invalid bounded artwork design manifest")
    output = output_directory.resolve()
    font_root = font_directory.resolve(strict=True)
    if (
        output == font_root
        or output.is_relative_to(font_root)
        or font_root.is_relative_to(output)
    ):
        raise ValueError("Output must be separate from immutable font files")
    if manifest.resolve() == output / "preview-manifest.json":
        raise ValueError("Output must not replace the input design manifest")
    if payload.get(
        "palette", {"cream": "#F5EFE8", "navy": "#243447", "red": "#A63D40"}
    ) != {"cream": "#F5EFE8", "navy": "#243447", "red": "#A63D40"}:
        raise ValueError("Design palette must match the pinned approved colours")
    if (
        payload.get("font", {}).get("family", "Russo One") != "Russo One"
        or payload.get("font", {}).get("weight", 400) != 400
    ):
        raise ValueError("Design font must match the exact UI Russo One regular")
    font = RussoOutlines(font_root)
    rendered = {}
    keys = set()
    for artwork in payload["artworks"]:
        key = artwork["key"]
        if not isinstance(key, str) or not KEY.fullmatch(key) or key in keys:
            raise ValueError("Invalid or duplicate artwork key")
        keys.add(key)
        style = artwork["layout"]
        variants = artwork["variants"]
        if (
            style not in LAYOUTS
            or not isinstance(variants, dict)
            or not variants
            or not set(variants) <= {"ru", "en"}
        ):
            raise ValueError("Invalid layout or locale")
        for locale, variant in variants.items():
            canvas = Artwork(font)
            canvas.layout(style, variant["lines"], artwork.get("typography"))
            svg, metrics = canvas.svg(key, locale, variant["lines"])
            png = render_png(svg, metrics)
            with Image.open(io.BytesIO(png)) as image:
                bbox = image.getchannel("A").getbbox()
            stem = key + "." + locale
            rendered[(key, locale)] = {
                "filename": stem + ".png",
                "svg_filename": stem + ".svg",
                "sha256": digest(png),
                "source_svg_sha256": digest(svg),
                "width": CANVAS[0],
                "height": CANVAS[1],
                "size_bytes": len(png),
                "locale_scope": locale,
                "artwork_key": key,
                "raster_bounds": list(bbox),
                **metrics,
                "PNG": png,
                "SVG": svg,
            }
    bindings = payload.get("bindings", [])
    if not isinstance(bindings, list) or len(bindings) > 500:
        raise ValueError("Invalid bounded bindings")
    items = []
    seen = set()
    for binding in bindings:
        kind, key, locale = (
            binding["target_kind"],
            binding["target_key"],
            binding["locale_scope"],
        )
        target = (kind, key, locale)
        if (
            kind not in {"manufacturer", "series", "manufacturer_group"}
            or target in seen
        ):
            raise ValueError("Invalid/duplicate target binding")
        seen.add(target)
        generated = rendered[(binding["artwork_key"], locale)]
        items.append(
            {
                **binding,
                **{
                    k: v
                    for k, v in generated.items()
                    if k
                    not in {
                        "PNG",
                        "SVG",
                        "vector_bounds",
                        "raster_bounds",
                        "uniform_layout_scale",
                    }
                },
                "rights_basis": "own_work",
                "creation_method": "deterministic_vector_outlines",
            }
        )
    # No writes until all source glyphs, geometry, raster output and bindings validate.
    if manifest.read_bytes() != manifest_bytes:
        raise ValueError("Design changed during rendering; no output was written")
    for source in font.sources:
        if digest((font_root / source["filename"]).read_bytes()) != source["sha256"]:
            raise ValueError("UI font changed during rendering; no output was written")
    output.mkdir(parents=True, exist_ok=True)
    for generated in rendered.values():
        for ext, field in [(".png", "PNG"), (".svg", "SVG")]:
            destination = output / (
                generated["artwork_key"] + "." + generated["locale_scope"] + ext
            )
            if destination.is_symlink():
                raise ValueError("Output may not replace a symlink")
            destination.write_bytes(generated[field])
    result = {
        "schema": PREVIEW_SCHEMA,
        "items": items,
        "design_manifest_sha256": digest(manifest_bytes),
        "rights_basis": "own_work",
        "font_family": "Russo One",
        "font_sources": font.sources,
        "palette": PALETTE,
        "generation": "none; code-native vector typesetting",
        "artwork_variants": [
            {k: v for k, v in value.items() if k not in {"PNG", "SVG"}}
            for value in rendered.values()
        ],
    }
    target = output / "preview-manifest.json"
    if target.is_symlink():
        raise ValueError("Output manifest may not replace a symlink")
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return {
        "artwork_variants": len(rendered),
        "target_bindings": len(items),
        "output_manifest": str(target),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--font-directory", required=True, type=Path)
    parser.add_argument("--output-directory", required=True, type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            build(args.manifest, args.font_directory, args.output_directory), indent=2
        )
    )


if __name__ == "__main__":
    main()
