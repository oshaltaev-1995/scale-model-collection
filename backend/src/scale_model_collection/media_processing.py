"""Untrusted still-image validation and deterministic private derivatives."""

import hashlib
import warnings
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener  # type: ignore[import-untyped]

from scale_model_collection.config import Settings

register_heif_opener(thumbnails=False)

ALLOWED_DECLARED_TYPES = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/webp": "WEBP",
    "image/heic": "HEIF",
    "image/heif": "HEIF",
}
ACTUAL_MEDIA_TYPES = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
    "HEIF": "image/heif",
}
DERIVATIVE_SPECS = {
    "thumbnail": (320, 320),
    "gallery": (960, 960),
    "detail": (1600, 1600),
}
DERIVATIVE_MEDIA_TYPE = "image/webp"
DERIVATIVE_QUALITY = 82
ILLUSTRATION_BOUNDS = {"thumbnail": (320, 320), "gallery": (900, 600), "detail": (1200, 800)}


# Keep the renderer and the recovery plan bound to the same catalogue settings.
ILLUSTRATION_QUALITY = 90
ILLUSTRATION_METHOD = 4
ILLUSTRATION_MARK = Path(__file__).with_name("oma_verstas.png")
ILLUSTRATION_MARK_SCALE = 4
ILLUSTRATION_MARK_ALPHA = 0.17
ILLUSTRATION_MARK_POSITION = (0.96, 0.948)


def illustration_processing_spec() -> dict[str, object]:
    """Record the exact catalogue renderer inputs before authorizing cleanup."""
    return {
        "version": 1,
        "bounds": ILLUSTRATION_BOUNDS,
        "quality": ILLUSTRATION_QUALITY,
        "method": ILLUSTRATION_METHOD,
        "mark_sha256": hashlib.sha256(ILLUSTRATION_MARK.read_bytes()).hexdigest(),
        "mark_scale": ILLUSTRATION_MARK_SCALE,
        "mark_alpha": ILLUSTRATION_MARK_ALPHA,
        "mark_position": ILLUSTRATION_MARK_POSITION,
    }


class ImageRejected(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class GeneratedDerivative:
    kind: str
    body: bytes
    media_type: str
    width: int
    height: int


@dataclass(frozen=True)
class ProcessedImage:
    detected_media_type: str
    byte_size: int
    width: int
    height: int
    derivatives: tuple[GeneratedDerivative, ...]


def _normalise_colour(image: Image.Image) -> Image.Image:
    target_mode = "RGBA" if "A" in image.getbands() else "RGB"
    profile = image.info.get("icc_profile")
    if isinstance(profile, bytes):
        try:
            converted = ImageCms.profileToProfile(
                image,
                ImageCms.ImageCmsProfile(BytesIO(profile)),
                ImageCms.createProfile("sRGB"),
                outputMode=target_mode,
            )
            if converted is not None:
                return converted
        except OSError, ValueError:
            pass
    return image.convert(target_mode)


def _sign_illustration(image: Image.Image) -> None:
    """Stamp the full frame only. The transparent wordmark is Russo One at 4x."""
    with Image.open(ILLUSTRATION_MARK, formats=["PNG"]) as art:
        width, height = ILLUSTRATION_BOUNDS["detail"]
        scale = min(image.width / width, image.height / height)
        size = (
            max(1, round(art.width * scale / ILLUSTRATION_MARK_SCALE)),
            max(1, round(art.height * scale / ILLUSTRATION_MARK_SCALE)),
        )
        mark = art.resize(size, Image.Resampling.LANCZOS)
    mark.putalpha(mark.getchannel("A").point(lambda a: round(a * ILLUSTRATION_MARK_ALPHA)))
    x, y = ILLUSTRATION_MARK_POSITION
    position = (round(image.width * x) - mark.width, round(image.height * y) - mark.height)
    if image.mode == "RGBA":
        image.alpha_composite(mark, position)
    else:
        image.paste(mark, position, mark)


def process_image(
    data: bytes,
    declared_media_type: str,
    settings: Settings,
    *,
    catalogue_illustration: bool = False,
) -> ProcessedImage:
    """Decode completely, enforce resource limits, orient, strip, and re-encode."""

    declared_format = ALLOWED_DECLARED_TYPES.get(declared_media_type.lower())
    if declared_format is None:
        raise ImageRejected("MEDIA_UNSUPPORTED_FORMAT")
    if len(data) > settings.media_max_input_bytes:
        raise ImageRejected("MEDIA_FILE_TOO_LARGE")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data), formats=list(ACTUAL_MEDIA_TYPES)) as opened:
                actual_format = str(opened.format or "").upper()
                if actual_format not in ACTUAL_MEDIA_TYPES:
                    raise ImageRejected("MEDIA_UNSUPPORTED_FORMAT")
                if actual_format == "HEIF" and not settings.media_heif_enabled:
                    raise ImageRejected("MEDIA_HEIF_DISABLED")
                if declared_format != actual_format:
                    raise ImageRejected("MEDIA_TYPE_MISMATCH")
                if int(getattr(opened, "n_frames", 1)) != 1:
                    raise ImageRejected("MEDIA_ANIMATED_NOT_SUPPORTED")
                width, height = opened.size
                if max(width, height) > settings.media_max_dimension:
                    raise ImageRejected("MEDIA_DIMENSION_TOO_LARGE")
                if width * height > settings.media_max_pixels:
                    raise ImageRejected("MEDIA_IMAGE_TOO_LARGE")
                opened.load()
                oriented = ImageOps.exif_transpose(opened)
                image = _normalise_colour(oriented)
    except ImageRejected:
        raise
    except Image.DecompressionBombError, Image.DecompressionBombWarning:
        raise ImageRejected("MEDIA_IMAGE_TOO_LARGE") from None
    except UnidentifiedImageError, OSError, SyntaxError, ValueError:
        raise ImageRejected("MEDIA_CORRUPT") from None

    derivatives: list[GeneratedDerivative] = []
    specs = ILLUSTRATION_BOUNDS if catalogue_illustration else DERIVATIVE_SPECS
    for kind, bounds in specs.items():
        rendered = image.copy()
        rendered.thumbnail(bounds, Image.Resampling.LANCZOS)
        if catalogue_illustration and kind == "detail":
            _sign_illustration(rendered)
        output = BytesIO()
        rendered.save(
            output,
            format="WEBP",
            quality=ILLUSTRATION_QUALITY if catalogue_illustration else DERIVATIVE_QUALITY,
            method=ILLUSTRATION_METHOD if catalogue_illustration else 6,
            exact=True,
        )
        derivatives.append(
            GeneratedDerivative(
                kind=kind,
                body=output.getvalue(),
                media_type=DERIVATIVE_MEDIA_TYPE,
                width=rendered.width,
                height=rendered.height,
            )
        )
    return ProcessedImage(
        detected_media_type=ACTUAL_MEDIA_TYPES[actual_format],
        byte_size=len(data),
        width=image.width,
        height=image.height,
        derivatives=tuple(derivatives),
    )


def normalize_logo_derivative(derivative: GeneratedDerivative) -> GeneratedDerivative:
    """Trim transparent outer canvas with a safe optical margin for navigation logos."""

    try:
        with Image.open(BytesIO(derivative.body), formats=["WEBP"]) as opened:
            image = opened.convert("RGBA")
            alpha = image.getchannel("A")
            bounds = alpha.getbbox()
            if bounds is None:
                raise ImageRejected("MEDIA_EMPTY_TRANSPARENCY")
            left, top, right, bottom = bounds
            content_width = right - left
            content_height = bottom - top
            padding = max(8, round(max(content_width, content_height) * 0.04))
            cropped = image.crop(
                (
                    max(0, left - padding),
                    max(0, top - padding),
                    min(image.width, right + padding),
                    min(image.height, bottom + padding),
                )
            )
            cropped.thumbnail((960, 640), Image.Resampling.LANCZOS)
            output = BytesIO()
            cropped.save(output, format="WEBP", quality=90, method=6, exact=True)
    except ImageRejected:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageRejected("MEDIA_CORRUPT") from exc
    return GeneratedDerivative(
        kind=derivative.kind,
        body=output.getvalue(),
        media_type=DERIVATIVE_MEDIA_TYPE,
        width=cropped.width,
        height=cropped.height,
    )
