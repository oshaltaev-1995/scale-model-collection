"""The reviewed editorial pool stays exact across runtime and the local preview."""

import ast
import json
from pathlib import Path

from scale_model_collection.catalogue_discovery import CURATED_MODEL_IDS, DISCOVERY_MODEL_LIMIT

ROOT = Path(__file__).parents[3]


def test_editorial_pool_matches_reviewed_manifest_and_preview() -> None:
    manifest = json.loads(
        (ROOT / "reference/catalogue/catalogue-home-editorial-v1.json").read_text()
    )
    ids = tuple(str(value) for value in CURATED_MODEL_IDS)
    assert ids == tuple(row["item_id"] for row in manifest["items"])
    assert len(set(ids)) == len(ids) == DISCOVERY_MODEL_LIMIT == manifest["model_limit"] == 22
    preview = ast.parse((ROOT / "scripts/dev/catalogue_preview.py").read_text())
    defaults = next(
        ast.literal_eval(node.value)
        for node in preview.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "DEFAULT_CURATED"
            for target in node.targets
        )
    )
    assert ids == defaults
    assert all(
        row["family"].startswith(("gaz", "moskvich", "vaz")) for row in manifest["items"][12:]
    )
    assert manifest["selection_basis"] == "editorial_fallback_not_measured_popularity"
