"""Frozen execution import boundaries, portable evidence and isolated operator targets."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from scale_model_collection.catalogue_execution_import import ExecutionImportManifest
from scale_model_collection.catalogue_execution_import_cli import validate_execution_import_target


def manifest_payload():
    return {
        "schema_version": "saratov-executions-v1",
        "source_key": "saratov.executions.fixture",
        "source_name": "Reviewed fixture",
        "snapshot_sha256": "a" * 64,
        "items": [
            {
                "catalogue_item_id": str(uuid4()),
                "expected_base_facts_sha256": "b" * 64,
                "source_record_key": "A1",
                "evidence": [
                    {
                        "asset_path": "evidence/a1.json",
                        "sha256": "c" * 64,
                        "note": "Reviewed exact combination",
                    }
                ],
                "executions": [
                    {
                        "id": str(uuid4()),
                        "key": "ordinary",
                        "designation": "Обычное",
                        "execution_type": "decoration",
                        "name_ru": "Обычное",
                        "name_en": "Standard",
                        "colours": [
                            {
                                "id": str(uuid4()),
                                "key": "red",
                                "name_ru": "Красный",
                                "name_en": "Red",
                                "colour_hex": "#b63e40",
                            }
                        ],
                    }
                ],
            }
        ],
    }


def test_manifest_contains_only_explicit_colour_children_and_keeps_stable_ids():
    payload = manifest_payload()
    model = ExecutionImportManifest.model_validate(payload)
    colour = model.items[0].executions[0].colours[0]
    assert colour.colour_hex == "#B63E40"
    assert str(colour.id) == payload["items"][0]["executions"][0]["colours"][0]["id"]
    assert colour.media_sha256 is None


@pytest.mark.parametrize("locator", ["../evidence.json", "/etc/passwd", "a/../b", "a\\b", "./a"])
def test_bundle_evidence_rejects_nonportable_paths(locator):
    payload = manifest_payload()
    payload["items"][0]["evidence"][0]["asset_path"] = locator
    with pytest.raises(ValidationError):
        ExecutionImportManifest.model_validate(payload)


@pytest.mark.parametrize(
    "url", ["file:///tmp/x", "https://user:secret@example.com/x", "javascript:alert(1)"]
)
def test_evidence_never_accepts_credentials_or_non_http_urls(url):
    payload = manifest_payload()
    payload["items"][0]["evidence"][0] = {"source_url": url, "sha256": "c" * 64, "note": "Test"}
    with pytest.raises(ValidationError):
        ExecutionImportManifest.model_validate(payload)


@pytest.mark.parametrize(
    "mutation",
    ["hold", "duplicate_colour_key", "duplicate_id", "bad_hash", "other_source", "unknown_fact"],
)
def test_uncertain_or_ambiguous_manifests_are_not_implicitly_promoted(mutation):
    payload = manifest_payload()
    execution = payload["items"][0]["executions"][0]
    if mutation == "hold":
        execution["confirmation_state"] = "hold"
    elif mutation == "duplicate_colour_key":
        execution["colours"].append({**execution["colours"][0], "id": str(uuid4())})
    elif mutation == "duplicate_id":
        execution["colours"][0]["id"] = execution["id"]
    elif mutation == "bad_hash":
        payload["snapshot_sha256"] = "not-a-sha"
    elif mutation == "other_source":
        payload["source_key"] = "other-maker.executions.fixture"
    else:
        execution["colours"][0]["unreviewed_colours"] = ["blue", "green"]
    with pytest.raises(ValidationError):
        ExecutionImportManifest.model_validate(payload)


@pytest.mark.parametrize(
    "environment,host,port,database,bucket",
    [
        (
            "production",
            "127.0.0.1",
            55439,
            "smc_account_ui_visual_test",
            "smc-account-ui-20261211-test",
        ),
        (
            "test",
            "remote.example",
            55439,
            "smc_account_ui_visual_test",
            "smc-account-ui-20261211-test",
        ),
        ("test", "127.0.0.1", 5432, "smc_account_ui_visual_test", "smc-account-ui-20261211-test"),
        ("test", "127.0.0.1", 55439, "manual_dev", "smc-account-ui-20261211-test"),
        ("test", "127.0.0.1", 55439, "smc_account_ui_visual_test", "manual-media"),
        ("test", "127.0.0.1", 55439, "unreviewed_test", "unreviewed-test"),
    ],
)
def test_operator_command_refuses_unreviewed_or_nonisolated_targets(
    environment, host, port, database, bucket
):
    with pytest.raises(ValueError):
        validate_execution_import_target(
            database_url=f"postgresql+psycopg://test:test@{host}:{port}/{database}",
            environment=environment,
            bucket=bucket,
            expected_database=database,
            expected_bucket=bucket,
        )


def test_operator_command_requires_exact_expected_bucket_and_database_pair():
    args = dict(
        database_url="postgresql+psycopg://test:test@127.0.0.1:55439/smc_account_ui_visual_test",
        environment="test",
        bucket="smc-account-ui-20261211-test",
        expected_database="smc_account_ui_visual_test",
        expected_bucket="smc-account-ui-20261211-test",
    )
    validate_execution_import_target(**args)
    with pytest.raises(ValueError):
        validate_execution_import_target(**{**args, "expected_bucket": "other-test"})
