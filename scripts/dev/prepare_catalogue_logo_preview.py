"""Prepare local PNG previews with the application's actual logo display pipeline.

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


def prepare(manifest: Path, logo_directory: Path, output_directory: Path) -> dict:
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
            source = checked.targets[(item["target_kind"], item["target_key"])]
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
                        raise ValueError("PNG transport changed normalized WebP pixels")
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
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(args.manifest, args.logo_directory, args.output_directory), indent=2
        )
    )


if __name__ == "__main__":
    main()
