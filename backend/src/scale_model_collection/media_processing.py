"""Untrusted still-image validation and deterministic private derivatives."""

import warnings
from dataclasses import dataclass
from io import BytesIO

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


def process_image(data: bytes, declared_media_type: str, settings: Settings) -> ProcessedImage:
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
    for kind, bounds in DERIVATIVE_SPECS.items():
        rendered = image.copy()
        rendered.thumbnail(bounds, Image.Resampling.LANCZOS)
        output = BytesIO()
        rendered.save(
            output,
            format="WEBP",
            quality=DERIVATIVE_QUALITY,
            method=6,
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
