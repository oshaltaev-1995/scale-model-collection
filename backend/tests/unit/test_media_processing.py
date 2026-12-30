"""Adversarial and fidelity checks for the Phase 4 image boundary."""

from io import BytesIO

import pytest
from PIL import Image
from pydantic import SecretStr

from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.media_processing import (
    ImageRejected,
    normalize_logo_derivative,
    process_image,
)


def _settings(**overrides: object) -> Settings:
    return Settings(
        environment=RuntimeEnvironment.TEST,
        database_url=SecretStr("postgresql+psycopg://test:test@localhost/test"),
        **overrides,
    )


def _encoded(
    image: Image.Image, format_name: str, *, exif: Image.Exif | None = None, **options: object
) -> bytes:
    output = BytesIO()
    if exif is None:
        image.save(output, format=format_name, **options)
    else:
        image.save(output, format=format_name, exif=exif, **options)
    return output.getvalue()


def test_jpeg_orientation_no_upscale_and_derivative_metadata_stripping() -> None:
    image = Image.new("RGB", (40, 20), "red")
    exif = Image.Exif()
    exif[274] = 6
    exif[270] = "private camera note"
    result = process_image(_encoded(image, "JPEG", exif=exif), "image/jpeg", _settings())

    assert (result.width, result.height) == (20, 40)
    assert {row.kind for row in result.derivatives} == {"thumbnail", "gallery", "detail"}
    for derivative in result.derivatives:
        assert (derivative.width, derivative.height) == (20, 40)
        with Image.open(BytesIO(derivative.body)) as rendered:
            assert rendered.format == "WEBP"
            assert not rendered.getexif()
            assert "icc_profile" not in rendered.info


@pytest.mark.parametrize("mode", ["RGB", "RGBA"])
def test_only_generated_catalogue_detail_is_signed(mode: str) -> None:
    # Identical input may also be a collector's own upload. Only the trusted
    # catalogue job can opt in, never a filename or image dimension.
    raw = _encoded(Image.new(mode, (1536, 1024), "white"), "PNG")
    settings = _settings()
    original = process_image(raw, "image/png", settings)
    catalogue = process_image(raw, "image/png", settings, catalogue_illustration=True)
    assert (catalogue.width, catalogue.height) == (1536, 1024)
    assert {d.kind: (d.width, d.height) for d in catalogue.derivatives} == {
        "thumbnail": (320, 213),
        "gallery": (900, 600),
        "detail": (1200, 800),
    }
    for item in (original, catalogue):
        for derivative in item.derivatives:
            with Image.open(BytesIO(derivative.body)) as image:
                lightness = image.convert("L")
                if item is catalogue and derivative.kind == "detail":
                    # Check real encoded pixels, including the 17% alpha blend.
                    low = lightness.crop((880, 710, 1160, 762)).getextrema()[0]
                    assert 200 < low < 234
                    assert lightness.crop((0, 0, 1200, 700)).getextrema()[0] >= 250
                    assert lightness.crop((1160, 0, 1200, 800)).getextrema()[0] >= 250
                else:
                    assert lightness.getextrema()[0] >= 250
    assert process_image(raw, "image/png", settings) == original


def test_heif_python_314_decoder_gate_round_trip() -> None:
    image = Image.new("RGB", (32, 18), "navy")
    exif = Image.Exif()
    exif[274] = 6
    encoded = _encoded(image, "HEIF", exif=exif)
    with Image.open(BytesIO(encoded)) as decoded:
        # pillow-heif consumes the HEIF orientation transform and presents normalised pixels.
        assert decoded.getexif().get(274) == 1
    result = process_image(encoded, "image/heic", _settings())
    assert result.detected_media_type == "image/heif"
    assert (result.width, result.height) == (32, 18)

    with pytest.raises(ImageRejected, match="MEDIA_HEIF_DISABLED"):
        process_image(
            _encoded(image, "HEIF"),
            "image/heif",
            _settings(media_heif_enabled=False),
        )

    with pytest.raises(ImageRejected, match="MEDIA_CORRUPT"):
        process_image(b"not heif", "image/heif", _settings())


@pytest.mark.parametrize(
    ("format_name", "media_type"), [("PNG", "image/png"), ("WEBP", "image/webp")]
)
def test_static_png_and_webp_are_accepted(format_name: str, media_type: str) -> None:
    result = process_image(
        _encoded(Image.new("RGBA", (24, 16), (10, 20, 30, 128)), format_name),
        media_type,
        _settings(),
    )
    assert (result.width, result.height) == (24, 16)
    assert len(result.derivatives) == 3


def test_logo_derivative_trims_only_transparent_margin_and_preserves_alpha() -> None:
    image = Image.new("RGBA", (600, 400), (0, 0, 0, 0))
    for x in range(200, 400):
        for y in range(150, 250):
            image.putpixel((x, y), (200, 20, 30, 255))
    processed = process_image(_encoded(image, "PNG"), "image/png", _settings())
    gallery = next(row for row in processed.derivatives if row.kind == "gallery")

    normalized = normalize_logo_derivative(gallery)

    assert normalized.width < gallery.width
    assert normalized.height < gallery.height
    assert normalized.width >= 200
    assert normalized.height >= 100
    with Image.open(BytesIO(normalized.body)) as rendered:
        assert rendered.mode == "RGBA"
        assert rendered.getchannel("A").getextrema() == (0, 255)


def test_logo_derivative_rejects_fully_transparent_artwork() -> None:
    processed = process_image(
        _encoded(Image.new("RGBA", (40, 40), (0, 0, 0, 0)), "PNG"),
        "image/png",
        _settings(),
    )
    gallery = next(row for row in processed.derivatives if row.kind == "gallery")
    with pytest.raises(ImageRejected, match="MEDIA_EMPTY_TRANSPARENCY"):
        normalize_logo_derivative(gallery)


def test_mime_mismatch_corruption_and_unapproved_format_fail_closed() -> None:
    png = _encoded(Image.new("RGB", (8, 8), "white"), "PNG")
    with pytest.raises(ImageRejected, match="MEDIA_TYPE_MISMATCH"):
        process_image(png, "image/jpeg", _settings())
    with pytest.raises(ImageRejected, match="MEDIA_CORRUPT"):
        process_image(b"not an image", "image/jpeg", _settings())
    with pytest.raises(ImageRejected, match="MEDIA_UNSUPPORTED_FORMAT"):
        process_image(png, "image/gif", _settings())


def test_animation_and_resource_limits_are_rejected_before_activation() -> None:
    first = Image.new("RGB", (8, 8), "red")
    second = Image.new("RGB", (8, 8), "blue")
    animated = BytesIO()
    first.save(animated, format="WEBP", save_all=True, append_images=[second], duration=50)
    with pytest.raises(ImageRejected, match="MEDIA_ANIMATED_NOT_SUPPORTED"):
        process_image(animated.getvalue(), "image/webp", _settings())

    png = _encoded(Image.new("RGB", (11, 10), "white"), "PNG")
    with pytest.raises(ImageRejected, match="MEDIA_DIMENSION_TOO_LARGE"):
        process_image(png, "image/png", _settings(media_max_dimension=10))
    with pytest.raises(ImageRejected, match="MEDIA_IMAGE_TOO_LARGE"):
        process_image(png, "image/png", _settings(media_max_pixels=100))
    with pytest.raises(ImageRejected, match="MEDIA_FILE_TOO_LARGE"):
        process_image(png, "image/png", _settings(media_max_input_bytes=len(png) - 1))
