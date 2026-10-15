"""Saratov/Gazelle scope and cross-series media safety contract."""

import hashlib
import json
from pathlib import Path

import pytest

from scale_model_collection.catalogue_illustration_resolution import resolve_source_title
from scale_model_collection.catalogue_media import (
    PUBLIC_MEDIA_POLICY_VERSION,
    public_catalogue_media_is_eligible,
)

REPOSITORY = Path(__file__).parents[3]
MANIFEST = REPOSITORY / "reference/catalogue/saratov-cross-series-reconciliation-v1.json"


def load_manifest() -> dict[str, object]:
    return json.loads(MANIFEST.read_bytes())


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve(source_key: str, source_record_key: str, name: str) -> str | None:
    return resolve_source_title(
        source_key=source_key,
        source_record_key=source_record_key,
        name=name,
    ).prototype_key


@pytest.mark.parametrize(
    ("saratov_key", "saratov_name", "service_key", "service_name", "target"),
    [
        (
            "saratov:numbered:A21",
            "РАФ-2907",
            "main:33",
            "РАФ-2907 Сопровождение олимпийского огня",
            "resolved:raf-2907-soprovozhdenie-olimpiiskogo-ognya:795800f93f",
        ),
        (
            "saratov:numbered:A24",
            "ГАЗ-24-02 / 24-03 Скорая помощь",
            "main:15",
            "ГАЗ-2403 Скорая помощь",
            "resolved:gaz-2403-skoraya-pomoshch:9c16a449ab",
        ),
        (
            "saratov:numbered:A27",
            "РАФ-М-22031 Скорая помощь",
            "main:61",
            "РАФ-22031 Скорая помощь",
            "resolved:raf-22031-skoraya-pomoshch:bec770ada6",
        ),
    ],
)
def test_exact_cross_series_reuse_pins_existing_append_only_target(
    saratov_key: str,
    saratov_name: str,
    service_key: str,
    service_name: str,
    target: str,
) -> None:
    assert (
        resolve(
            "saratov.project-curated-workbook",
            saratov_key,
            saratov_name,
        )
        == target
    )
    assert resolve("deagostini.car-in-service", service_key, service_name) == target


@pytest.mark.parametrize(
    ("left_source", "left_key", "left_name", "right_source", "right_key", "right_name"),
    [
        (
            "saratov.project-curated-workbook",
            "saratov:numbered:A2",
            "Москвич-412",
            "deagostini.autolegends-ussr",
            "special:sport:8",
            'Moskvich-412 Rally "Londres-Sídney"',
        ),
        (
            "saratov.project-curated-workbook",
            "saratov:numbered:A3",
            "Москвич-426",
            "saratov.project-curated-workbook",
            "saratov:numbered:A4",
            "Москвич-427",
        ),
        (
            "saratov.project-curated-workbook",
            "saratov:numbered:A5",
            "Москвич-433",
            "saratov.project-curated-workbook",
            "saratov:numbered:A6",
            "Москвич-434",
        ),
    ],
)
def test_different_executions_never_resolve_to_one_target(
    left_source: str,
    left_key: str,
    left_name: str,
    right_source: str,
    right_key: str,
    right_name: str,
) -> None:
    left = resolve(left_source, left_key, left_name)
    right = resolve(right_source, right_key, right_name)

    assert left is not None
    assert right is not None
    assert left != right


@pytest.mark.parametrize(
    ("saratov_key", "saratov_name", "target_source", "target_key", "target_name"),
    [
        (
            "saratov:numbered:A25",
            "РАФ-2203 ГАИ",
            "deagostini.car-in-service",
            "main:25",
            "РАФ-2203 Дежурная часть ГАИ",
        ),
        (
            "saratov:numbered:A17",
            "ВАЗ-2101 ГАИ",
            "deagostini.car-in-service",
            "main:18",
            "ВАЗ-2101 Жигули ГАИ",
        ),
        (
            "saratov:numbered:A23",
            "ГАЗ-24-02 Аэрофлот-Эскорт",
            "deagostini.car-in-service",
            "main:21",
            "ГАЗ-24-02 Эскорт Аэрофлот",
        ),
        (
            "saratov:numbered:A26",
            "ГАЗ-24 Волга ГАИ",
            "deagostini.autolegends-ussr",
            "special:police:1",
            "ГАЗ-24 Волга ГАИ",
        ),
        (
            "saratov:numbered:A18",
            "РАФ-2203",
            "deagostini.autolegends-ussr",
            "main:26",
            "РАФ-2203 Латвия",
        ),
        (
            "saratov:numbered:A2",
            "Москвич-412",
            "deagostini.autolegends-ussr",
            "main:46",
            "Москвич-412",
        ),
        (
            "saratov:numbered:A9",
            "ВАЗ-2101",
            "deagostini.autolegends-ussr",
            "main:25",
            "ВАЗ-2101 Жигули",
        ),
        (
            "saratov:numbered:A13",
            "ГАЗ-24-02",
            "deagostini.autolegends-ussr",
            "main:71",
            "ГАЗ-24-02 Волга",
        ),
        ("saratov:numbered:A14", "ГАЗ-24", "deagostini.autolegends-ussr", "main:9", "ГАЗ-24 Волга"),
    ],
)
def test_owner_approved_prototype_reuse_is_source_identity_bounded(
    saratov_key: str,
    saratov_name: str,
    target_source: str,
    target_key: str,
    target_name: str,
) -> None:
    assert resolve("saratov.project-curated-workbook", saratov_key, saratov_name) == resolve(
        target_source, target_key, target_name
    )


def test_vaz_2101_owner_target_never_absorbs_vaz_21011() -> None:
    vaz_2101 = resolve("deagostini.autolegends-ussr", "main:25", "ВАЗ-2101 Жигули, белый")
    vaz_21011 = resolve("deagostini.autolegends-ussr", "main:123", "ВАЗ-21011 Жигули")

    assert vaz_2101 == "resolved:vaz-2101-civilian-a9-al25:owner-v1"
    assert vaz_21011 is not None
    assert vaz_21011 != vaz_2101


def test_reconciliation_manifest_is_bounded_and_fail_closed() -> None:
    manifest = load_manifest()

    assert manifest["schema_version"] == "saratov-cross-series-reconciliation-v1"
    assert manifest["publication_policy_version"] == PUBLIC_MEDIA_POLICY_VERSION
    assert manifest["publication_status"] == "internal-review-only"
    assert manifest["snapshot"] == {
        "database": "isolated smc_visual_test",
        "alembic_revision": "20261010_0051",
        "catalogue_item_count": 1042,
        "approved_media_count": 798,
        "read_only": True,
    }
    assert len(manifest["safe_reconciliations"]) == 3
    assert {row["classification"] for row in manifest["safe_reconciliations"]} == {
        "EXACT_VISUAL_REUSE"
    }
    assert all(row["public_eligible"] is False for row in manifest["safe_reconciliations"])
    assert public_catalogue_media_is_eligible(series_id=None) is False


def test_wrong_legacy_mappings_have_no_automatic_rebind() -> None:
    findings = load_manifest()["mapping_findings"]
    allowed = {
        "EXACT_VISUAL_REUSE",
        "DIFFERENT_EXECUTION",
        "WRONG_LEGACY_MAPPING",
        "NEEDS_OWNER_REVIEW",
        "NO_APPROPRIATE_ASSET",
    }

    assert findings
    assert {row["classification"] for row in findings} <= allowed
    wrong = [row for row in findings if row["classification"] == "WRONG_LEGACY_MAPPING"]
    assert len(wrong) >= 8
    assert all(row["action"] == "keep_distinct_no_rebind" for row in wrong)


def test_gazelle_extension_is_deferred_without_expanding_the_52_record_cohort() -> None:
    scope = load_manifest()["gazelle_scope"]

    assert scope["source_role"] == "historical_research_only"
    assert scope["position_semantics"] == (
        "AVBar catalogue positions, not proven Agat article numbers"
    )
    assert scope["baseline_record_count"] == 52
    assert scope["baseline_expanded"] is False
    assert len(scope["existing_records"]) == 5
    assert [row["position"] for row in scope["deferred_inventory"]] == list(range(155, 169))
    assert scope["deferred_inventory"][-1]["classification"] == "NOT_A_RELEASE"


def test_contact_sheet_is_checksum_pinned() -> None:
    sheet = load_manifest()["contact_sheet"]
    path = REPOSITORY / sheet["path"]

    assert sheet["panel_count"] == 10
    assert path.is_file()
    assert digest(path) == sheet["sha256"]


def test_reconciliation_records_no_external_mutations() -> None:
    assert load_manifest()["safety"] == {
        "database_mutations": False,
        "storage_mutations": False,
        "production_changes": False,
        "public_media_activated": False,
        "existing_assets_overwritten": False,
        "new_images_generated": False,
        "unrestricted_planner_run": False,
    }
