"""Canonical late-V2/R4 visual contract for Catalogue illustration candidates."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from PIL import Image, ImageChops, ImageFilter
from pydantic import BaseModel, ConfigDict, Field, model_validator

VISUAL_STANDARD_VERSION = "catalogue-illustration-visual-standard-v2"
CANVAS_WIDTH = 1536
CANVAS_HEIGHT = 1024
CANVAS_ASPECT_RATIO = 3 / 2
BACKGROUND_HEX = "#F3EAD8"
BACKGROUND_RGB = (243, 234, 216)
PASSENGER_CAR_WIDTH_TARGET = (0.65, 0.73)
PASSENGER_CAR_HEIGHT_TARGET = (0.51, 0.61)
CARD_WIDTH_CALIBRATION = 0.78
CARD_HEIGHT_CALIBRATION = 0.56

VISUAL_STANDARD_CONTRACT = {
    "background": BACKGROUND_HEX,
    "canvas": [CANVAS_WIDTH, CANVAS_HEIGHT],
    "card_calibration": {
        "height_ratio": CARD_HEIGHT_CALIBRATION,
        "width_ratio": CARD_WIDTH_CALIBRATION,
    },
    "master_format": "png",
    "orientation": "front_three_quarter_nose_left_driver_side_visible",
    "passenger_car_canvas_height_ratio": list(PASSENGER_CAR_HEIGHT_TARGET),
    "passenger_car_canvas_width_ratio": list(PASSENGER_CAR_WIDTH_TARGET),
    "publication_derivative_format": "webp",
    "version": VISUAL_STANDARD_VERSION,
}
VISUAL_STANDARD_CHECKSUM = hashlib.sha256(
    json.dumps(
        VISUAL_STANDARD_CONTRACT,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
).hexdigest()


class ManualVisualStandardAssessment(BaseModel):
    """Human/evidence checks that raster heuristics cannot establish safely."""

    model_config = ConfigDict(extra="forbid")

    orientation: Literal["compliant", "noncompliant", "uncertain", "exempt"]
    camera_at_headlamp_height: bool
    complete_vehicle_visible: bool
    balanced_framing: bool
    restrained_catalogue_lighting: bool
    uniform_studio_background: bool
    calibrated_against_late_v2_r4: bool
    exemption_reason: str | None = Field(default=None, max_length=500)
    notes: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def coherent_orientation(self) -> ManualVisualStandardAssessment:
        if self.orientation == "exempt" and not (self.exemption_reason or "").strip():
            raise ValueError("an orientation exemption requires a reason")
        if self.orientation != "exempt" and self.exemption_reason is not None:
            raise ValueError("exemption reason is valid only for an exempt candidate")
        return self


class RasterVisualStandardAssessment(BaseModel):
    """Deterministic checks limited to technically reliable raster properties."""

    model_config = ConfigDict(extra="forbid")

    standard_version: Literal["catalogue-illustration-visual-standard-v2"]
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    exact_canvas: bool
    opaque_canvas: bool
    border_mean_delta: float = Field(ge=0)
    border_p95_delta: int = Field(ge=0, le=255)
    corner_patch_spread: float = Field(ge=0)
    background_compliant: bool
    subject_bbox: tuple[int, int, int, int] | None
    subject_width_ratio: float | None
    subject_height_ratio: float | None
    margins: tuple[float, float, float, float] | None
    passenger_car_target: Literal["pass", "review", "fail"]
    clipping: Literal["pass", "review", "fail"]
    problems: list[str]


def canonical_style_anchor() -> dict[str, str]:
    """Return a fresh style mapping for every generation packet."""

    return {
        "viewpoint": (
            "front three-quarter at approximately headlamp height; vehicle nose on canvas left, "
            "rear on canvas right, driver's longitudinal side visible; never mirror a finished raster"
        ),
        "framing": (
            "one complete vehicle, visually centred; ordinary passenger-car target approximately "
            "69% canvas width and 56% canvas height (65–73% × 51–61% advisory band); never "
            "distort proportions to meet a numeric target; preserve all mirrors and service equipment"
        ),
        "background": (
            f"uniform warm museum ivory {BACKGROUND_HEX}; no gradient, vignette, horizon, floor "
            "texture, scenery, showroom, road or coloured variation"
        ),
        "lighting": (
            "neutral restrained archival studio illumination with one soft realistic contact shadow; "
            "no dramatic reflections, cinematic contrast or HDR"
        ),
        "rendering": (
            "precise premium museum-catalogue illustration, realistic full-size vehicle proportions, "
            "clean paint and consistent restrained detail; never toy-like"
        ),
        "palette": "historically verified factory or service colour; no invented decorative graphics",
    }


def canonical_output_specification() -> dict[str, str]:
    return {
        "master": "high-quality PNG",
        "derivative": "WebP, 960 px maximum edge",
        "canvas": f"{CANVAS_WIDTH}×{CANVAS_HEIGHT} pixels exactly; 3:2 landscape",
        "background": f"opaque uniform museum ivory {BACKGROUND_HEX}",
        "visual_standard": VISUAL_STANDARD_VERSION,
        "visual_standard_checksum": VISUAL_STANDARD_CHECKSUM,
    }


def generation_instruction_block() -> str:
    """Short reusable block applied to every active V2/R4 generation prompt."""

    anchor = canonical_style_anchor()
    return "\n".join(
        [
            f"Canonical visual standard: {VISUAL_STANDARD_VERSION}",
            f"Canonical visual standard checksum: {VISUAL_STANDARD_CHECKSUM}",
            f"Canvas: {CANVAS_WIDTH}×{CANVAS_HEIGHT} pixels exactly, 3:2 landscape; no crop",
            f"Viewpoint: {anchor['viewpoint']}",
            f"Framing: {anchor['framing']}",
            f"Background: {anchor['background']}",
            f"Lighting: {anchor['lighting']}",
            f"Rendering: {anchor['rendering']}",
        ]
    )


def apply_generation_instruction_block(prompt: str) -> str:
    """Append the canonical block once, preserving immutable historical packet text."""

    if VISUAL_STANDARD_VERSION in prompt:
        return prompt
    return f"{prompt.rstrip()}\n{generation_instruction_block()}"


def _percentile(values: list[int], percentile: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[round((len(ordered) - 1) * percentile)]


def _rgb_pixel(image: Image.Image, x: int, y: int) -> tuple[int, int, int]:
    value = image.getpixel((x, y))
    if not isinstance(value, tuple) or len(value) < 3:
        raise ValueError("RGB visual-standard sample returned a non-RGB pixel")
    return int(value[0]), int(value[1]), int(value[2])


def inspect_visual_standard_raster(path: Path) -> RasterVisualStandardAssessment:
    """Inspect exact canvas, canonical border/background and coarse subject framing.

    The subject mask is deliberately advisory. It is useful for clipping and extreme whitespace,
    but shadows, pale vehicles and roof equipment make exact segmentation a human-review concern.
    """

    with Image.open(path) as opened:
        opened.load()
        width, height = opened.size
        rgba = opened.convert("RGBA")
        alpha_extrema = rgba.getchannel("A").getextrema()
        opaque = alpha_extrema == (255, 255)
        rgb = rgba.convert("RGB")

    sample_width = 192
    sample_height = max(1, round(sample_width * height / width))
    sample = rgb.resize((sample_width, sample_height), Image.Resampling.BILINEAR)
    perimeter = [
        *(_rgb_pixel(sample, x, 0) for x in range(sample_width)),
        *(_rgb_pixel(sample, x, sample_height - 1) for x in range(sample_width)),
        *(_rgb_pixel(sample, 0, y) for y in range(sample_height)),
        *(_rgb_pixel(sample, sample_width - 1, y) for y in range(sample_height)),
    ]
    border_deltas = [
        max(abs(pixel[channel] - BACKGROUND_RGB[channel]) for channel in range(3))
        for pixel in perimeter
    ]
    border_mean_delta = sum(border_deltas) / len(border_deltas)
    border_p95_delta = _percentile(border_deltas, 0.95)

    patch_width = max(2, sample_width // 12)
    patch_height = max(2, sample_height // 12)
    patch_origins = (
        (0, 0),
        (sample_width - patch_width, 0),
        (0, sample_height - patch_height),
        (sample_width - patch_width, sample_height - patch_height),
    )
    patch_means: list[tuple[float, float, float]] = []
    for left, top in patch_origins:
        pixels = [
            _rgb_pixel(sample, x, y)
            for x in range(left, left + patch_width)
            for y in range(top, top + patch_height)
        ]
        patch_means.append(
            (
                sum(pixel[0] for pixel in pixels) / len(pixels),
                sum(pixel[1] for pixel in pixels) / len(pixels),
                sum(pixel[2] for pixel in pixels) / len(pixels),
            )
        )
    corner_patch_spread = max(
        max(values) - min(values) for values in zip(*patch_means, strict=True)
    )
    background_compliant = (
        opaque and border_mean_delta <= 15 and border_p95_delta <= 28 and corner_patch_spread <= 12
    )

    target = Image.new("RGB", sample.size, BACKGROUND_RGB)
    red, green, blue = ImageChops.difference(sample, target).split()
    difference = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    mask = difference.point(lambda value: 255 if value > 32 else 0)
    mask = mask.filter(ImageFilter.MedianFilter(3))
    bbox = mask.getbbox()
    subject_bbox: tuple[int, int, int, int] | None = None
    subject_width_ratio: float | None = None
    subject_height_ratio: float | None = None
    margins: tuple[float, float, float, float] | None = None
    passenger_car_target: Literal["pass", "review", "fail"] = "fail"
    clipping: Literal["pass", "review", "fail"] = "fail"
    problems: list[str] = []
    if bbox is None:
        problems.append("no foreground subject could be detected")
    else:
        left, top, right, bottom = bbox
        subject_bbox = (
            round(left * width / sample_width),
            round(top * height / sample_height),
            round(right * width / sample_width),
            round(bottom * height / sample_height),
        )
        subject_width_ratio = (right - left) / sample_width
        subject_height_ratio = (bottom - top) / sample_height
        margins = (
            left / sample_width,
            top / sample_height,
            (sample_width - right) / sample_width,
            (sample_height - bottom) / sample_height,
        )
        minimum_margin = min(margins)
        clipping = (
            "fail" if minimum_margin < 0.01 else "review" if minimum_margin < 0.02 else "pass"
        )
        if clipping != "pass":
            problems.append("subject may touch the canvas or lacks reliable breathing room")
        width_target = (
            PASSENGER_CAR_WIDTH_TARGET[0] <= subject_width_ratio <= PASSENGER_CAR_WIDTH_TARGET[1]
        )
        height_target = (
            PASSENGER_CAR_HEIGHT_TARGET[0] <= subject_height_ratio <= PASSENGER_CAR_HEIGHT_TARGET[1]
        )
        if width_target and height_target:
            passenger_car_target = "pass"
        elif 0.55 <= subject_width_ratio <= 0.98 and 0.40 <= subject_height_ratio <= 0.95:
            passenger_car_target = "review"
            problems.append(
                "subject framing is outside the ordinary passenger-car calibration band"
            )
        else:
            problems.append(
                "subject scale has excessive whitespace or exceeds the safe canvas area"
            )

    exact_canvas = (width, height) == (CANVAS_WIDTH, CANVAS_HEIGHT)
    if not exact_canvas:
        problems.append(
            f"canvas must be exactly {CANVAS_WIDTH}×{CANVAS_HEIGHT}, received {width}×{height}"
        )
    if not opaque:
        problems.append("canonical Catalogue canvas must be opaque")
    if not background_compliant:
        problems.append(f"border/background deviates from canonical {BACKGROUND_HEX}")

    return RasterVisualStandardAssessment(
        standard_version=VISUAL_STANDARD_VERSION,
        width=width,
        height=height,
        exact_canvas=exact_canvas,
        opaque_canvas=opaque,
        border_mean_delta=round(border_mean_delta, 2),
        border_p95_delta=border_p95_delta,
        corner_patch_spread=round(corner_patch_spread, 2),
        background_compliant=background_compliant,
        subject_bbox=subject_bbox,
        subject_width_ratio=(
            round(subject_width_ratio, 4) if subject_width_ratio is not None else None
        ),
        subject_height_ratio=(
            round(subject_height_ratio, 4) if subject_height_ratio is not None else None
        ),
        margins=(tuple(round(value, 4) for value in margins) if margins is not None else None),
        passenger_car_target=passenger_car_target,
        clipping=clipping,
        problems=problems,
    )
