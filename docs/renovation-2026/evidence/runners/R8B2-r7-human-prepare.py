"""Prepare one isolated Owner-guided R7 handoff without acting as the operator."""

# This bounded evidence runner performs small local fixture-file operations around
# the async database workflow; they never touch network-backed paths.
# ruff: noqa: ASYNC240

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib
import json
import os
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw
from sqlalchemy.engine import make_url
from tests.integration.test_r7d_handoff import _graph

from scale_model_collection.database import Database
from scale_model_collection.r7_media_recovery import R7PacketEvidenceMode


def _guarded_database_url() -> str:
    value = os.environ.get("SMC_DATABASE_URL", "")
    parsed = make_url(value)
    if os.environ.get("SMC_ENVIRONMENT") != "test":
        raise RuntimeError("R8B2 R7 preparation requires SMC_ENVIRONMENT=test")
    if parsed.drivername != "postgresql+psycopg" or not (parsed.database or "").endswith("_test"):
        raise RuntimeError("R8B2 R7 preparation requires an isolated PostgreSQL *_test database")
    return value


def _safe_png() -> bytes:
    image = Image.new("RGB", (960, 720), "#5f443a")
    draw = ImageDraw.Draw(image)
    draw.rectangle((80, 110, 880, 610), fill="#b56f4f", outline="#f6e7d5", width=8)
    draw.text((300, 320), "R8B2 HUMAN R7", fill="#fff8ee")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


async def _run(output: Path, image_path: Path) -> None:
    database = Database(_guarded_database_url())
    try:
        api = importlib.import_module("scale_model_collection.r7_handoff")
        graph = await _graph(
            database,
            api,
            evidence_mode=R7PacketEvidenceMode.OWNER_GUIDED_VISUAL_RECONSTRUCTION,
        )
        body = _safe_png()
        image_path.parent.mkdir(parents=True, exist_ok=True)
        image_path.write_bytes(body)
        payload = {
            "attempt_id": str(graph.attempt_id),
            "catalogue_item_id": str(graph.item_id),
            "handoff_id": str(graph.handoff_id),
            "image_path": str(image_path.resolve()),
            "image_sha256": hashlib.sha256(body).hexdigest(),
            "job_id": str(graph.job_id),
            "owner_user_id": str(graph.owner_id),
            "packet_id": str(graph.packet_id),
            "subject_id": str(graph.subject_id),
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps({"ok": True, **payload}, sort_keys=True), flush=True)
    finally:
        await database.dispose()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    arguments = parser.parse_args()
    asyncio.run(_run(arguments.output, arguments.image))


if __name__ == "__main__":
    main()
