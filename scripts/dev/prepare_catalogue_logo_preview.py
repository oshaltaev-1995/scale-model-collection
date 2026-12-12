"""Prepare local PNG previews with the legacy pipeline or lossless vector mode.

Run with backend/.venv/bin/python3.14. Source files and the canonical intake
manifest stay unchanged; the output directory contains generated display assets.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from io import BytesIO
from pathlib import Path

from catalogue_preview import LocalLogoOverrides
from PIL import Image


def lossless_vector_image(data: bytes) -> Image.Image:
    """Trim a reviewed transparent RGBA PNG without a lossy WebP intermediate."""
    with Image.open(BytesIO(data), formats=["PNG"]) as opened:
        if opened.mode != "RGBA" or getattr(opened, "n_frames", 1) != 1:
            raise ValueError("Lossless vector mode requires a single-frame RGBA PNG")
        opened.load()
        image = opened.convert("RGBA")
    alpha = image.getchannel("A")
    bounds = alpha.getbbox()
    if bounds is None or alpha.getextrema()[0] == 255:
        raise ValueError(
            "Lossless vector mode requires visible artwork and transparency"
        )
    left, top, right, bottom = bounds
    padding = max(8, round(max(right - left, bottom - top) * 0.04))
    image = image.crop(
        (
            max(0, left - padding),
            max(0, top - padding),
            min(image.width, right + padding),
            min(image.height, bottom + padding),
        )
    )
    image.thumbnail((960, 640), Image.Resampling.LANCZOS)
    return image


def prepare(
    manifest: Path,
    logo_directory: Path,
    output_directory: Path,
    *,
    lossless_vector: bool = False,
) -> dict:
    source_root = logo_directory.resolve(strict=True)
    output_root = output_directory.resolve()
    if (
        output_root == source_root
        or output_root.is_relative_to(source_root)
        or source_root.is_relative_to(output_root)
    ):
        raise ValueError("Output must be separate from the source logo directory")
    if manifest.resolve() == output_root / "preview-manifest.json":
        raise ValueError("Output must not replace the source manifest")

    # Reuse the loopback adapter's target, path, byte-limit, PNG and SHA checks.
    checked = LocalLogoOverrides.load(manifest, source_root)
    source_bytes = manifest.read_bytes()
    payload = json.loads(source_bytes)

    if not lossless_vector:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend" / "src"))
        from scale_model_collection.config import Settings
        from scale_model_collection.media_processing import (
            normalize_logo_derivative,
            process_image,
        )

        # Only image-validation defaults are used. Do not load application environment,
        # credentials or database configuration for an offline image conversion.
        settings = Settings.model_construct()
    derived: dict[str, dict] = {}
    bodies: dict[str, bytes] = {}
    items = []
    for item in payload["items"]:
        filename = item["filename"]
        if Path(filename).name != filename:
            raise ValueError("Preview preparation expects PNG basenames")
        if filename not in derived:
            source = checked.for_target(
                item["target_kind"], item["target_key"], item["locale_scope"]
            )
            if source is None:
                raise ValueError("Checked locale/target logo is missing")
            if lossless_vector:
                image = lossless_vector_image(source.data)
            else:
                processed = process_image(source.data, "image/png", settings)
                gallery = next(
                    value for value in processed.derivatives if value.kind == "gallery"
                )
                normalized = normalize_logo_derivative(gallery)
                with Image.open(BytesIO(normalized.body), formats=["WEBP"]) as opened:
                    image = opened.convert("RGBA")
            output = BytesIO()
            image.save(output, format="PNG", compress_level=9)
            data = output.getvalue()
            with Image.open(BytesIO(data), formats=["PNG"]) as decoded:
                if decoded.convert("RGBA").tobytes() != image.tobytes():
                    raise ValueError("PNG transport changed prepared pixels")
            derived[filename] = {
                "source_sha256": item["sha256"],
                "sha256": hashlib.sha256(data).hexdigest(),
                "width": image.width,
                "height": image.height,
                "size_bytes": len(data),
            }
            bodies[filename] = data
        if item["sha256"] != derived[filename]["source_sha256"]:
            raise ValueError("One filename has conflicting source checksums")
        items.append({**item, **derived[filename]})

    result = {
        **payload,
        "items": items,
        "source_manifest_sha256": hashlib.sha256(source_bytes).hexdigest(),
        "preview_processing": "process_image.gallery -> normalize_logo_derivative -> lossless PNG transport",
    }
    if lossless_vector:
        result["preview_preparation_mode"] = "lossless_vector"
        result["preview_processing"] = (
            "RGBA PNG decode -> alpha bounds + 4% (min 8px) padding -> "
            "thumbnail 960x640 LANCZOS -> PNG compress_level=9; no WebP intermediate"
        )
    # Do all decoding and validation before writing any generated files.
    output_root.mkdir(parents=True, exist_ok=True)
    for filename, body in bodies.items():
        target = output_root / filename
        if target.is_symlink():
            raise ValueError("Generated output must not overwrite a symbolic link")
        target.write_bytes(body)
    output_manifest = output_root / "preview-manifest.json"
    if output_manifest.is_symlink():
        raise ValueError("Generated manifest must not overwrite a symbolic link")
    output_manifest.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    # Check the final on-disk files using exactly the preview server's loader.
    LocalLogoOverrides.load(output_manifest, output_root)
    return {
        "targets": len(items),
        "unique_display_files": len(bodies),
        "output_manifest": str(output_manifest),
        "source_manifest_sha256": result["source_manifest_sha256"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--logo-directory", required=True, type=Path)
    parser.add_argument("--output-directory", required=True, type=Path)
    parser.add_argument(
        "--lossless-vector",
        action="store_true",
        help="Local preview only: trim reviewed transparent RGBA PNGs without WebP encoding",
    )
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                args.manifest,
                args.logo_directory,
                args.output_directory,
                lossless_vector=args.lossless_vector,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
