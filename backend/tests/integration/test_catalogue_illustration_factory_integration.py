"""P3.6B planning, reuse, and private-media boundary integration coverage."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from PIL import Image, ImageDraw
from sqlalchemy import func, select, text
from tests.destructive_safety import isolated_database_url

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_illustration_factory import (
    CAMPAIGN_REVIEW_ACTION,
    FactoryError,
    FactoryPaths,
    build_plan,
    campaign_next_candidates,
    campaign_wave_summary,
    import_closed_experiment,
    import_generated_candidate,
    import_replacement_candidate,
    load_factory,
    metrics,
    reconcile_processing_states,
    record_campaign_review,
    record_research_dossier,
    sync_illustration_moderation,
)
from scale_model_collection.catalogue_illustration_factory_cli import _review_bundle
from scale_model_collection.catalogue_illustration_poc import SemanticQaInput
from scale_model_collection.catalogue_illustration_r4 import R4CandidateQaInput
from scale_model_collection.catalogue_illustration_research import PrototypeResearchDossier
from scale_model_collection.catalogue_media import approved_primary_rows, reviewed_primary_rows
from scale_model_collection.config import Settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    AuditEvent,
    BackgroundJob,
    CatalogueIllustrationAttempt,
    CatalogueIllustrationItemPlan,
    CatalogueIllustrationJob,
    CatalogueIllustrationReference,
    CatalogueIllustrationStatus,
    CatalogueMedia,
    CatalogueMediaDerivative,
    CatalogueMediaStatus,
    CollectionItem,
    Media,
)
from scale_model_collection.security import utcnow

REPOSITORY = Path(__file__).parents[3]
MANIFEST = REPOSITORY / "reference/catalogue/illustration-factory-v1.json"


class ImportStorage:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    async def put_path(self, *, key: str, path: Path, content_type: str) -> None:
        self.objects[key] = path.read_bytes()  # noqa: ASYNC240 -- local fixture bytes

    async def get(self, *, key: str) -> bytes:
        return self.objects[key]


def isolated_closed_evidence(paths: FactoryPaths, tmp_path: Path) -> FactoryPaths:
    revision_root = tmp_path / "r1"
    revision_root.mkdir()
    candidate = revision_root / "candidate.png"
    Image.new("RGB", (64, 48), "ivory").save(candidate)
    reference = {
        "source_system": "wikimedia_commons",
        "source_page_url": "https://commons.wikimedia.org/wiki/File:Fixture.jpg",
        "original_file_url": "https://upload.wikimedia.org/fixture.jpg",
        "retrieval_url": "https://upload.wikimedia.org/fixture.jpg",
        "creator": "Fixture creator",
        "licence": {
            "identifier": "cc0",
            "name": "CC0 1.0",
            "url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "author": "Fixture creator",
            "attribution_text": None,
        },
        "retrieved_at": datetime.now(UTC).isoformat(),
        "width": 64,
        "height": 48,
        "mime_type": "image/jpeg",
        "checksum": "a" * 64,
        "matching_confidence": "exact",
    }
    attempt = {
        "attempt": 1,
        "provider": "fixture",
        "model": "fixture",
        "template_version": "COLLECTOR_CATALOGUE_ILLUSTRATION_V2",
        "candidate_path": "candidate.png",
        "correction_instructions": [],
        "qa": {"recommendation": "pass", "total_score": 100},
    }
    baseline_state = tmp_path / "poc-state.json"
    revision_state = revision_root / "r1-state.json"
    baseline_state.write_text(
        json.dumps({"vehicles": [{"vehicle_key": "vaz-2101", "attempts": []}]}),
        encoding="utf-8",
    )
    revision_state.write_text(
        json.dumps(
            {
                "vehicles": [
                    {
                        "vehicle_key": "vaz-2101",
                        "packet_v2": {
                            "selected_references": [reference],
                            "reference_assessments": [
                                {
                                    "candidate_checksum": "a" * 64,
                                    "recommendation": "pass",
                                }
                            ],
                        },
                        "reference_candidates": [{"candidate": reference}],
                        "attempts": [attempt],
                        "selected_attempt": 1,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    return replace(
        paths,
        baseline_state=baseline_state,
        revision_state=revision_state,
        baseline_artifacts=tmp_path,
        revision_artifacts=revision_root,
    )


@pytest.mark.integration
async def test_planner_is_idempotent_and_one_prototype_can_cover_multiple_releases() -> None:
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE background_jobs, catalogue_illustration_jobs, catalogue_media, users, "
                "catalogue_manufacturers RESTART IDENTITY CASCADE"
            )
        )
    manifest, paths = load_factory(REPOSITORY, MANIFEST)
    user_id, collection_id = uuid4(), uuid4()
    async with database.engine.begin() as connection:
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users (id, default_collection_id, email, password_hash, "
                "preferred_locale, preferred_currency, status) VALUES "
                "(:user, :collection, 'factory@example.test', 'hash', 'en', 'EUR', 'active')"
            ),
            {"user": user_id, "collection": collection_id},
        )
        await connection.execute(
            text(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                "VALUES (:collection, :user, 'Factory', 'factory', true)"
            ),
            {"user": user_id, "collection": collection_id},
        )
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        maker = await mutation.create_manufacturer("Two release maker")
        first = await mutation.create_item(manufacturer_id=maker.id, name="ВАЗ-2101 журнал №1")
        second = await mutation.create_item(manufacturer_id=maker.id, name="VAZ-2101 export issue")
        unresolved = await mutation.create_item(
            manufacturer_id=maker.id, name="Prototype identity requires curation"
        )
        result = await build_plan(session, manifest, paths, apply=True)
        assert (result.scanned, result.target_items, result.unresolved_items) == (3, 2, 1)
        assert result.unique_targets == 1
    async with database.sessions.begin() as session:
        repeated = await build_plan(session, manifest, paths, apply=True)
        assert repeated.created_jobs == 0
        assert repeated.created_item_plans == 0
        assert repeated.changed_item_plans == 0
        plans = list(
            await session.scalars(
                select(CatalogueIllustrationItemPlan).order_by(
                    CatalogueIllustrationItemPlan.catalogue_item_id
                )
            )
        )
        targeted = [row for row in plans if row.illustration_job_id is not None]
        assert len({row.illustration_job_id for row in targeted}) == 1
        assert next(
            row for row in plans if row.catalogue_item_id == unresolved.id
        ).unresolved_reason

        job = await session.scalar(select(CatalogueIllustrationJob))
        assert job is not None
        media_id = uuid4()
        media = CatalogueMedia(
            id=media_id,
            catalogue_item_id=first.id,
            original_target_catalogue_item_id=first.id,
            submitter_user_id=user_id,
            quarantine_storage_key=f"catalogue-media/quarantine/{user_id}/{media_id}/upload",
            original_storage_key=f"catalogue-media/originals/{media_id}/original",
            original_filename="vaz-2101.png",
            declared_media_type="image/png",
            detected_media_type="image/png",
            byte_size=100,
            width=100,
            height=80,
            content_sha256=b"a" * 32,
            processing_status=CatalogueMediaStatus.APPROVED,
            media_type="general",
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            rights_basis="generated",
            rights_declaration_version="catalogue-prototype-illustration-v1",
            rights_declared_at=utcnow(),
            rights_confirmed=True,
            attribution_required=False,
            review_fingerprint=b"b" * 32,
            sort_order=0,
            is_primary=False,
            upload_expires_at=utcnow() + timedelta(days=1),
        )
        session.add(media)
        await session.flush([media])
        session.add(
            CatalogueMediaDerivative(
                catalogue_media_id=media_id,
                kind="thumbnail",
                storage_key=f"catalogue-media/derivatives/{media_id}/v1/thumbnail.webp",
                media_type="image/webp",
                byte_size=50,
                width=80,
                height=64,
            )
        )
        session.add(
            CatalogueIllustrationAttempt(
                illustration_job_id=job.id,
                attempt_number=1,
                provider="fixture",
                model="fixture",
                template_version="COLLECTOR_CATALOGUE_ILLUSTRATION_V2",
                candidate_storage_key=f"catalogue-illustration/candidates/{job.id}/attempt-1.png",
                candidate_checksum=b"a" * 32,
                byte_size=100,
                width=100,
                height=80,
                mime_type="image/png",
                correction_instructions_json=[],
                candidate_qa_json={"recommendation": "pass"},
                qa_recommendation="pass",
                catalogue_media_id=media_id,
            )
        )
        job.selected_attempt_number = 1
        await session.flush()
        await sync_illustration_moderation(
            session,
            media,
            reviewer_user_id=user_id,
            decision="approved",
            reason="Reviewed fixture candidate",
        )
        assert job.status == "published"
        assert all(row.planning_status == "covered" for row in targeted)
        reviewed = await reviewed_primary_rows(session, [first.id, second.id])
        assert reviewed[first.id][0].id == media_id
        assert reviewed[second.id][0].id == media_id
        assert await approved_primary_rows(session, [first.id, second.id]) == {}
        assert int(await session.scalar(select(func.count()).select_from(CollectionItem)) or 0) == 0
        assert int(await session.scalar(select(func.count()).select_from(Media)) or 0) == 0
    await database.dispose()


@pytest.mark.integration
async def test_planner_supersedes_only_unselected_planned_targets_removed_by_resolution() -> None:
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE catalogue_illustration_jobs, catalogue_media, users, "
                "catalogue_manufacturers RESTART IDENTITY CASCADE"
            )
        )
    manifest, paths = load_factory(REPOSITORY, MANIFEST)
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        maker = await mutation.create_manufacturer("Supersession maker")
        await mutation.create_item(manufacturer_id=maker.id, name="ВАЗ-2101")
        stale = CatalogueIllustrationJob(
            prototype_key="resolved:obsolete:0000000000",
            canonical_name="Obsolete",
            normalized_identity="obsolete",
            identity_confidence="high",
            target_granularity="exact_modification",
            status="planned",
            manifest_version="old",
            planner_version="old",
            search_plan_json={},
            discovery_diagnostics_json={},
        )
        restored = CatalogueIllustrationJob(
            prototype_key="vaz-2101",
            canonical_name="ВАЗ-2101",
            normalized_identity="ваз 2101",
            identity_confidence="exact",
            target_granularity="exact_modification",
            status="superseded",
            manifest_version="old",
            planner_version="old",
            search_plan_json={},
            discovery_diagnostics_json={},
        )
        session.add_all([stale, restored])
        await build_plan(session, manifest, paths, apply=True)
        assert stale.status == "superseded"
        assert restored.status == "generation_ready"
    await database.dispose()


@pytest.mark.integration
async def test_closed_experiment_import_flushes_media_before_attempt_and_is_idempotent(
    settings: Settings, tmp_path: Path
) -> None:
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE background_jobs, catalogue_illustration_jobs, catalogue_media, users, "
                "catalogue_manufacturers RESTART IDENTITY CASCADE"
            )
        )
    manifest, paths = load_factory(REPOSITORY, MANIFEST)
    paths = isolated_closed_evidence(paths, tmp_path)
    user_id, collection_id = uuid4(), uuid4()
    async with database.engine.begin() as connection:
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users (id, default_collection_id, email, password_hash, "
                "preferred_locale, preferred_currency, status) VALUES "
                "(:user, :collection, 'import@example.test', 'hash', 'en', 'EUR', 'active')"
            ),
            {"user": user_id, "collection": collection_id},
        )
        await connection.execute(
            text(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                "VALUES (:collection, :user, 'Import', 'import', true)"
            ),
            {"user": user_id, "collection": collection_id},
        )
    storage = ImportStorage()
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        maker = await mutation.create_manufacturer("Import maker")
        await mutation.create_item(manufacturer_id=maker.id, name="ВАЗ-2101")
        await build_plan(session, manifest, paths, apply=True)
    async with database.sessions.begin() as session:
        imported = await import_closed_experiment(
            session,
            storage,  # type: ignore[arg-type]
            settings,
            manifest,
            paths,
            submitter_user_id=user_id,
            apply=True,
        )
        assert imported.jobs == 1
        assert imported.media_candidates == 1
        assert imported.attempts >= 1
    async with database.sessions.begin() as session:
        repeated = await import_closed_experiment(
            session,
            storage,  # type: ignore[arg-type]
            settings,
            manifest,
            paths,
            submitter_user_id=user_id,
            apply=True,
        )
        assert repeated.references == 0
        assert repeated.attempts == 0
        assert repeated.media_candidates == 0
        assert repeated.already_present > 0
        selected = await session.scalar(
            select(CatalogueIllustrationAttempt).where(
                CatalogueIllustrationAttempt.catalogue_media_id.is_not(None)
            )
        )
        assert selected is not None
        assert await session.get(CatalogueMedia, selected.catalogue_media_id) is not None
        selected_media = await session.get(CatalogueMedia, selected.catalogue_media_id)
        assert selected_media is not None
        selected_media.original_storage_key = (
            f"catalogue-media/originals/{selected_media.id}/original"
        )
        selected_media.detected_media_type = "image/png"
        selected_media.byte_size = selected.byte_size
        selected_media.width = selected.width
        selected_media.height = selected.height
        selected_media.content_sha256 = selected.candidate_checksum
        selected_media.review_fingerprint = b"r" * 32
        selected_media.processing_status = CatalogueMediaStatus.PENDING_REVIEW
        selected_job = await session.get(CatalogueIllustrationJob, selected.illustration_job_id)
        assert selected_job is not None
        selected_job.selected_attempt_number = selected.attempt_number
        reconciled = await reconcile_processing_states(session, apply=True)
        assert reconciled.changed == 1
        job = await session.get(CatalogueIllustrationJob, selected.illustration_job_id)
        assert job is not None
        assert job.status == "needs_human_review"
    await database.dispose()


@pytest.mark.integration
@pytest.mark.parametrize("conditioned", [True, False])
async def test_live_candidate_import_is_idempotent_and_never_auto_approves(
    settings: Settings, tmp_path: Path, conditioned: bool
) -> None:
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE background_jobs, catalogue_illustration_jobs, catalogue_media, users, "
                "catalogue_manufacturers RESTART IDENTITY CASCADE"
            )
        )
    manifest, paths = load_factory(REPOSITORY, MANIFEST)
    user_id, collection_id = uuid4(), uuid4()
    async with database.engine.begin() as connection:
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users (id, default_collection_id, email, password_hash, "
                "preferred_locale, preferred_currency, status) VALUES "
                "(:user, :collection, 'live-import@example.test', 'hash', 'en', 'EUR', 'active')"
            ),
            {"user": user_id, "collection": collection_id},
        )
        await connection.execute(
            text(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default) "
                "VALUES (:collection, :user, 'Live import', 'live-import', true)"
            ),
            {"user": user_id, "collection": collection_id},
        )
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        maker = await mutation.create_manufacturer("Live import maker")
        await mutation.create_item(manufacturer_id=maker.id, name="ВАЗ-2101")
        await build_plan(session, manifest, paths, apply=True)
        job = await session.scalar(select(CatalogueIllustrationJob))
        assert job is not None
        if conditioned:
            job.generation_packet_json = {"template_version": "COLLECTOR_CATALOGUE_ILLUSTRATION_V2"}
            session.add(
                CatalogueIllustrationReference(
                    illustration_job_id=job.id,
                    ordinal=1,
                    selected=True,
                    source_system="wikimedia_commons",
                    source_page_url="https://commons.wikimedia.org/wiki/File:Fixture.jpg",
                    original_file_url="https://upload.wikimedia.org/fixture.jpg",
                    retrieval_url="https://upload.wikimedia.org/fixture.jpg",
                    creator="Fixture creator",
                    licence_identifier="cc0",
                    licence_name="CC0 1.0",
                    licence_url="https://creativecommons.org/publicdomain/zero/1.0/",
                    attribution_text=None,
                    attribution_required=False,
                    retrieved_at=datetime.now(UTC),
                    reference_checksum=b"x" * 32,
                    width=1600,
                    height=1200,
                    mime_type="image/jpeg",
                    reference_granularity="exact_modification",
                    primary_verified=True,
                    visual_qa_json={"recommendation": "pass", "total_score": 100},
                    selection_reason="Deterministic integration fixture",
                )
            )
        await session.flush()
        research = await record_research_dossier(
            session,
            prototype_key="vaz-2101",
            dossier=PrototypeResearchDossier.model_validate(
                {
                    "prototype_key": "vaz-2101",
                    "generation_input_views": ["front_left_three_quarter"],
                    "target_geometry_requirements": ["front", "left_side"],
                    "verified_geometry": ["front", "left_side"],
                    "verification_sources": (
                        []
                        if conditioned
                        else [
                            {
                                "url": "https://example.test/vaz-2101-archive",
                                "title": "VAZ-2101 archive views",
                                "verified_characteristics": ["front fascia", "left side"],
                            }
                        ]
                    ),
                    "facts": {
                        "body": "sedan",
                        "front_lamps": "two round",
                        "grille": "narrow horizontal grille",
                        "bumper": "slim chrome bumper",
                        "indicators": "small rectangular indicators below the headlights",
                        "windows": "four-door sedan glazing",
                        "wheel_body_proportions": "compact wheels beneath a three-box body",
                        "canonical_view": "front-left three-quarter",
                        "identity_notes": "Exact VAZ-2101 fixture identity",
                    },
                    "variant_conflicts": [],
                    "research_complete": True,
                }
            ),
            apply=True,
        )
        assert research.generation_allowed is True
        assert research.generation_mode == (
            "licensed_visual_conditioning" if conditioned else "research_grounded_text_only"
        )
    candidate = tmp_path / "candidate.png"
    image = Image.new("RGB", (1536, 1024), (243, 234, 216))
    ImageDraw.Draw(image).rectangle((125, 150, 1410, 880), fill="navy")
    image.save(candidate)
    semantic = SemanticQaInput(
        overall_vehicle_identity=98,
        body_type=98,
        door_count=98,
        body_proportions=98,
        wheelbase_impression=98,
        window_geometry=98,
        roofline=98,
        bonnet_and_boot=98,
        grille=98,
        headlights=98,
        taillights=98,
        wheels_and_hubcaps=98,
        obvious_artifacts=98,
        registration_plates=100,
        random_text=100,
        watermarks=100,
        problems=[],
        confidence="high",
        visual_standard={
            "orientation": "compliant",
            "camera_at_headlamp_height": True,
            "complete_vehicle_visible": True,
            "balanced_framing": True,
            "restrained_catalogue_lighting": True,
            "uniform_studio_background": True,
            "calibrated_against_late_v2_r4": True,
        },
    )
    storage = ImportStorage()
    async with database.sessions.begin() as session:
        first = await import_generated_candidate(
            session,
            storage,  # type: ignore[arg-type]
            settings,
            prototype_key="vaz-2101",
            candidate_path=candidate,
            submitter_user_id=user_id,
            semantic=semantic,
            provider="fixture",
            model="fixture",
            apply=True,
        )
        assert first.media_candidate is True
        assert first.already_present is False
        media = await session.scalar(select(CatalogueMedia))
        assert media is not None
        assert media.processing_status == CatalogueMediaStatus.QUARANTINED
        assert media.reviewer_user_id is None
        assert media.reviewed_at is None
        snapshot = await metrics(session)
        assert snapshot["potential_catalogue_items_covered"] == 1
        assert snapshot["generated_unique_prototypes"] == 1
    async with database.sessions.begin() as session:
        repeated = await import_generated_candidate(
            session,
            storage,  # type: ignore[arg-type]
            settings,
            prototype_key="vaz-2101",
            candidate_path=candidate,
            submitter_user_id=user_id,
            semantic=semantic,
            provider="fixture",
            model="fixture",
            apply=True,
        )
        assert repeated.already_present is True
        assert int(await session.scalar(select(func.count()).select_from(CatalogueMedia)) or 0) == 1
        assert (
            int(
                await session.scalar(select(func.count()).select_from(CatalogueIllustrationAttempt))
                or 0
            )
            == 1
        )

    retry_candidate = tmp_path / "retry-candidate.png"
    retry_image = Image.new("RGB", (1536, 1024), (243, 234, 216))
    ImageDraw.Draw(retry_image).rectangle((125, 160, 1410, 860), fill="navy")
    retry_image.save(retry_candidate)
    async with database.sessions.begin() as session:
        retry_job = await session.scalar(select(CatalogueIllustrationJob))
        assert retry_job is not None
        retry_job.status = CatalogueIllustrationStatus.RETRY_QUEUED
    async with database.sessions.begin() as session:
        retry = await import_generated_candidate(
            session,
            storage,  # type: ignore[arg-type]
            settings,
            prototype_key="vaz-2101",
            candidate_path=retry_candidate,
            submitter_user_id=user_id,
            semantic=semantic,
            provider="fixture",
            model="fixture",
            correction_instructions=("Increase the vehicle crop margin.",),
            apply=True,
        )
        assert retry.attempt_number == 2
        assert retry.media_candidate is True
        media_ids = list(await session.scalars(select(CatalogueMedia.id)))
        assert len(media_ids) == 2
        assert len(set(media_ids)) == 2

    async with database.sessions.begin() as session:
        source_attempt = await session.scalar(
            select(CatalogueIllustrationAttempt).where(
                CatalogueIllustrationAttempt.attempt_number == 2
            )
        )
        assert source_attempt is not None
        assert source_attempt.candidate_qa_json["visual_conditioning_used"] is conditioned
        source_media = await session.get(CatalogueMedia, source_attempt.catalogue_media_id)
        source_job = await session.scalar(select(CatalogueIllustrationJob))
        assert source_media is not None and source_attempt is not None and source_job is not None
        source_media.original_storage_key = f"catalogue-media/originals/{source_media.id}/original"
        source_media.detected_media_type = "image/png"
        source_media.byte_size = source_attempt.byte_size
        source_media.width = source_attempt.width
        source_media.height = source_attempt.height
        source_media.content_sha256 = source_attempt.candidate_checksum
        source_media.review_fingerprint = b"r" * 32
        source_media.processing_status = CatalogueMediaStatus.APPROVED
        source_media.reviewer_user_id = user_id
        source_media.reviewed_at = utcnow()
        source_media.review_reason = "Original owner decision"
        source_job.status = "published"
        for plan in await session.scalars(select(CatalogueIllustrationItemPlan)):
            plan.planning_status = "covered"
        source_media_id = source_media.id
    replacement_path = tmp_path / "replacement.png"
    replacement_image = Image.new("RGB", (1536, 1024), (243, 234, 216))
    replacement_draw = ImageDraw.Draw(replacement_image)
    replacement_draw.polygon([(125, 850), (300, 180), (1410, 300), (1370, 875)], fill="navy")
    replacement_image.save(replacement_path)
    assessment = R4CandidateQaInput.model_validate(
        {
            "semantic": semantic.model_dump(mode="json"),
            "correction_kind": "orientation",
            "correction_reason": "Orientation standardized",
            "supersedes_media_id": str(source_media_id),
            "orientation": {
                "classification": "canonical",
                "nose_direction": "left",
                "visible_side": "driver",
                "viewpoint_compliant": True,
                "framing_compliant": True,
            },
            "bindings": {
                "candidate_prototype_key": "vaz-2101",
                "reference_prototype_key": "vaz-2101",
                "media_prototype_key": "vaz-2101",
            },
            "front_fascia_correct": True,
            "headlight_arrangement_correct": True,
        }
    )
    async with database.sessions.begin() as session:
        replacement = await import_replacement_candidate(
            session,
            storage,  # type: ignore[arg-type]
            settings,
            prototype_key="vaz-2101",
            candidate_path=replacement_path,
            submitter_user_id=user_id,
            assessment=assessment,
            provider="fixture",
            model="fixture",
            apply=True,
        )
        assert replacement.attempt_number == 3
        assert replacement.media_candidate is True
        assert replacement.replacement_media_id != source_media_id
        old_media = await session.get(CatalogueMedia, source_media_id)
        new_media = await session.get(CatalogueMedia, replacement.replacement_media_id)
        job = await session.scalar(select(CatalogueIllustrationJob))
        assert old_media is not None and new_media is not None and job is not None
        assert old_media.processing_status == CatalogueMediaStatus.APPROVED
        assert old_media.review_reason == "Original owner decision"
        assert old_media.reviewer_user_id == user_id
        assert new_media.processing_status == CatalogueMediaStatus.QUARANTINED
        assert new_media.reviewer_user_id is None
        assert job.selected_attempt_number == 2
        assert job.status == "published"
        assert all(
            plan.planning_status == "covered"
            for plan in await session.scalars(select(CatalogueIllustrationItemPlan))
        )
    async with database.sessions.begin() as session:
        replacement_repeated = await import_replacement_candidate(
            session,
            storage,  # type: ignore[arg-type]
            settings,
            prototype_key="vaz-2101",
            candidate_path=replacement_path,
            submitter_user_id=user_id,
            assessment=assessment,
            provider="fixture",
            model="fixture",
            apply=True,
        )
        assert replacement_repeated.already_present is True
        assert int(await session.scalar(select(func.count()).select_from(CatalogueMedia)) or 0) == 3
    async with database.sessions.begin() as session:
        old_media = await session.get(CatalogueMedia, source_media_id)
        new_media = await session.get(CatalogueMedia, replacement.replacement_media_id)
        new_attempt = await session.scalar(
            select(CatalogueIllustrationAttempt).where(
                CatalogueIllustrationAttempt.catalogue_media_id == replacement.replacement_media_id
            )
        )
        job = await session.scalar(select(CatalogueIllustrationJob))
        assert (
            old_media is not None
            and new_media is not None
            and new_attempt is not None
            and job is not None
        )
        old_media.processing_status = CatalogueMediaStatus.HIDDEN
        new_media.original_storage_key = f"catalogue-media/originals/{new_media.id}/original"
        new_media.detected_media_type = "image/png"
        new_media.byte_size = new_attempt.byte_size
        new_media.width = new_attempt.width
        new_media.height = new_attempt.height
        new_media.content_sha256 = new_attempt.candidate_checksum
        new_media.review_fingerprint = b"n" * 32
        new_media.processing_status = CatalogueMediaStatus.APPROVED
        new_media.reviewer_user_id = user_id
        new_media.reviewed_at = utcnow()
        new_media.review_reason = "Final owner decision"
        job.selected_attempt_number = 3
        job.status = "published"
        for plan in await session.scalars(select(CatalogueIllustrationItemPlan)):
            plan.planning_status = "covered"
    async with database.sessions.begin() as session:
        reconciled = await reconcile_processing_states(session, apply=False)
        replayed = await build_plan(session, manifest, paths, apply=False)
        assert reconciled.inspected == 1
        assert reconciled.changed == 0
        assert replayed.changed_item_plans == 0
        old_media = await session.get(CatalogueMedia, source_media_id)
        new_media = await session.get(CatalogueMedia, replacement.replacement_media_id)
        job = await session.scalar(select(CatalogueIllustrationJob))
        plans = list(await session.scalars(select(CatalogueIllustrationItemPlan)))
        assert old_media is not None and new_media is not None and job is not None
        assert old_media.processing_status == CatalogueMediaStatus.HIDDEN
        assert new_media.processing_status == CatalogueMediaStatus.APPROVED
        assert job.status == "published"
        assert all(plan.planning_status == "covered" for plan in plans)
    await database.dispose()


@pytest.mark.integration
async def test_assistant_campaign_review_is_auditable_resumable_and_excludes_completion(
    settings: Settings,
) -> None:
    database = Database(isolated_database_url())
    async with database.engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE background_jobs, audit_events, catalogue_illustration_jobs, "
                "catalogue_media, users, catalogue_manufacturers RESTART IDENTITY CASCADE"
            )
        )
    submitter_id, submitter_collection_id = uuid4(), uuid4()
    reviewer_id, reviewer_collection_id = uuid4(), uuid4()
    owner_id, owner_collection_id = uuid4(), uuid4()
    async with database.engine.begin() as connection:
        await connection.execute(text("SET CONSTRAINTS ALL DEFERRED"))
        await connection.execute(
            text(
                "INSERT INTO users (id, default_collection_id, email, password_hash, "
                "preferred_locale, preferred_currency, status, is_catalogue_reviewer, "
                "is_owner_admin) VALUES "
                "(:submitter, :submitter_collection, 'campaign-submit@example.test', 'hash', "
                "'en', 'EUR', 'active', false, false), "
                "(:reviewer, :reviewer_collection, 'campaign-review@example.test', 'hash', "
                "'en', 'EUR', 'active', true, false), "
                "(:owner, :owner_collection, 'campaign-owner@example.test', 'hash', "
                "'en', 'EUR', 'active', false, true)"
            ),
            {
                "submitter": submitter_id,
                "submitter_collection": submitter_collection_id,
                "reviewer": reviewer_id,
                "reviewer_collection": reviewer_collection_id,
                "owner": owner_id,
                "owner_collection": owner_collection_id,
            },
        )
        await connection.execute(
            text(
                "INSERT INTO collections (id, owner_user_id, name, slug, is_default) VALUES "
                "(:submitter_collection, :submitter, 'Submitter', 'campaign-submit', true), "
                "(:reviewer_collection, :reviewer, 'Reviewer', 'campaign-review', true), "
                "(:owner_collection, :owner, 'Owner', 'campaign-owner', true)"
            ),
            {
                "submitter": submitter_id,
                "submitter_collection": submitter_collection_id,
                "reviewer": reviewer_id,
                "reviewer_collection": reviewer_collection_id,
                "owner": owner_id,
                "owner_collection": owner_collection_id,
            },
        )
    async with database.sessions.begin() as session:
        mutation = CatalogueMutationService(session)
        maker = await mutation.create_manufacturer("Campaign maker")
        first = await mutation.create_item(manufacturer_id=maker.id, name="Campaign vehicle A")
        second = await mutation.create_item(manufacturer_id=maker.id, name="Campaign vehicle B")
        dossier = {
            "dossier_version": "prototype-research-v1",
            "prototype_key": "campaign-vehicle",
            "generation_input_views": [],
            "target_geometry_requirements": ["front", "left_side"],
            "verified_geometry": ["front", "left_side"],
            "verification_sources": [
                {
                    "role": "visual_verification_only",
                    "url": "https://example.test/campaign-vehicle",
                    "title": "Campaign vehicle archive",
                    "verified_characteristics": ["front fascia", "left side"],
                }
            ],
            "facts": {
                "body": "sedan",
                "front_lamps": "two round",
                "grille": "horizontal",
                "bumper": "slim",
                "indicators": "below headlights",
                "windows": "four-door glazing",
                "wheel_body_proportions": "compact three-box body",
                "canonical_view": "front-left three-quarter",
                "identity_notes": "Resolved campaign fixture",
            },
            "variant_conflicts": [],
            "unknown_visible_characteristics": [],
            "research_complete": True,
            "owner_review_required": False,
        }
        job = CatalogueIllustrationJob(
            prototype_key="campaign-vehicle",
            canonical_name="Campaign vehicle",
            normalized_identity="campaign vehicle",
            identity_confidence="exact",
            target_granularity="exact_modification",
            status="needs_human_review",
            manifest_version="campaign-test-v1",
            planner_version="campaign-test-v1",
            search_plan_json={"prototype_research_v1": dossier},
            discovery_diagnostics_json={},
            generation_packet_json={"generation_mode": "research_grounded_text_only"},
            selected_attempt_number=1,
        )
        session.add(job)
        await session.flush([job])
        for item in (first, second):
            session.add(
                CatalogueIllustrationItemPlan(
                    catalogue_item_id=item.id,
                    original_catalogue_item_id=item.id,
                    illustration_job_id=job.id,
                    planning_status="targeted",
                    coverage_granularity="exact_modification",
                    planner_version="campaign-test-v1",
                )
            )
        deep_job = CatalogueIllustrationJob(
            prototype_key="campaign-deep-research",
            canonical_name="Campaign deep research",
            normalized_identity="campaign deep research",
            identity_confidence="review_required",
            target_granularity="exact_modification",
            status="identity_review_required",
            manifest_version="campaign-test-v1",
            planner_version="campaign-test-v1",
            search_plan_json={},
            discovery_diagnostics_json={},
        )
        session.add(deep_job)
        media_id = uuid4()
        media = CatalogueMedia(
            id=media_id,
            catalogue_item_id=first.id,
            original_target_catalogue_item_id=first.id,
            submitter_user_id=submitter_id,
            quarantine_storage_key=f"catalogue-media/quarantine/{submitter_id}/{media_id}/upload",
            original_storage_key=f"catalogue-media/originals/{media_id}/original",
            original_filename="campaign.png",
            declared_media_type="image/png",
            detected_media_type="image/png",
            byte_size=100,
            width=1024,
            height=768,
            content_sha256=b"c" * 32,
            processing_status=CatalogueMediaStatus.PENDING_REVIEW,
            media_type="general",
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            rights_basis="generated",
            rights_declaration_version="catalogue-prototype-illustration-v1",
            rights_declared_at=utcnow(),
            rights_confirmed=True,
            attribution_required=False,
            review_fingerprint=b"f" * 32,
            sort_order=0,
            is_primary=False,
            upload_expires_at=utcnow() + timedelta(days=1),
        )
        session.add(media)
        await session.flush([media])
        for kind in ("thumbnail", "gallery", "detail"):
            session.add(
                CatalogueMediaDerivative(
                    catalogue_media_id=media_id,
                    kind=kind,
                    storage_key=f"catalogue-media/derivatives/{media_id}/v1/{kind}.webp",
                    media_type="image/webp",
                    byte_size=50,
                    width=80,
                    height=64,
                )
            )
        session.add(
            CatalogueIllustrationAttempt(
                illustration_job_id=job.id,
                attempt_number=1,
                provider="fixture",
                model="fixture",
                template_version="campaign-test-v1",
                candidate_storage_key=f"catalogue-illustration/candidates/{job.id}/attempt-1.png",
                candidate_checksum=b"c" * 32,
                byte_size=100,
                width=1024,
                height=768,
                mime_type="image/png",
                correction_instructions_json=[],
                candidate_qa_json={
                    "recommendation": "pass",
                    "total_score": 98,
                    "detected_problems": [],
                    "categories": [{"category": "technical", "result": "pass"}],
                    "r4": {
                        "binding_consistent": True,
                        "front_fascia_correct": True,
                        "headlight_arrangement_correct": True,
                        "orientation": {"classification": "canonical"},
                    },
                },
                qa_recommendation="pass",
                catalogue_media_id=media_id,
            )
        )
    async with database.sessions() as session:
        candidates = await campaign_next_candidates(session)
        assert [row["prototype_key"] for row in candidates] == ["campaign-vehicle"]
        assert candidates[0]["coverage_gain"] == 2
        assert candidates[0]["delegated_approval_eligible"] is True
        assert candidates[0]["delegated_approval_blockers"] == []
    async with database.sessions() as session:
        preview = await record_campaign_review(
            session,
            settings,
            prototype_key="campaign-vehicle",
            decision="approved",
            reviewer_user_id=reviewer_id,
            campaign_id="reviewer-preview",
            confidence="high",
            evidence_fingerprint=(b"f" * 32).hex(),
            reason="Read-only Reviewer preview must leave every durable row unchanged.",
            apply=False,
        )
        assert preview.dry_run is True
        assert preview.already_recorded is False
    for denied_decision in ("approved", "rejected", "retry", "deep_research_required"):
        async with database.sessions() as session:
            with pytest.raises(
                FactoryError, match="campaign review apply requires an active Owner Admin"
            ):
                await record_campaign_review(
                    session,
                    settings,
                    prototype_key="campaign-vehicle",
                    decision=denied_decision,
                    reviewer_user_id=reviewer_id,
                    campaign_id=f"reviewer-denied-{denied_decision}",
                    confidence="high",
                    evidence_fingerprint=(b"f" * 32).hex(),
                    reason="Reviewer preview is allowed, but product-effect apply is not.",
                    apply=True,
                )
    async with database.sessions() as session:
        unchanged_media = await session.get(CatalogueMedia, media_id)
        unchanged_job = await session.get(CatalogueIllustrationJob, job.id)
        assert unchanged_media is not None
        assert unchanged_job is not None
        assert unchanged_media.processing_status == CatalogueMediaStatus.PENDING_REVIEW
        assert unchanged_media.reviewer_user_id is None
        assert unchanged_job.status == CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW
        unchanged_plans = list(
            await session.scalars(
                select(CatalogueIllustrationItemPlan).where(
                    CatalogueIllustrationItemPlan.illustration_job_id == job.id
                )
            )
        )
        unchanged_attempt = await session.scalar(
            select(CatalogueIllustrationAttempt).where(
                CatalogueIllustrationAttempt.illustration_job_id == job.id,
                CatalogueIllustrationAttempt.attempt_number == 1,
            )
        )
        assert unchanged_plans and all(row.planning_status == "targeted" for row in unchanged_plans)
        assert unchanged_attempt is not None
        assert unchanged_attempt.catalogue_media_id == media_id
        assert unchanged_attempt.qa_recommendation == "pass"
        assert await session.scalar(select(func.count()).select_from(AuditEvent)) == 0
        assert await session.scalar(select(func.count()).select_from(BackgroundJob)) == 0
    async with database.sessions.begin() as session:
        reviewed = await record_campaign_review(
            session,
            settings,
            prototype_key="campaign-vehicle",
            decision="approved",
            reviewer_user_id=owner_id,
            campaign_id="wave-001",
            confidence="high",
            evidence_fingerprint=(b"f" * 32).hex(),
            reason="Routine high-confidence candidate passed factual and technical QA.",
            apply=True,
        )
        assert reviewed.reviewer_type == "assistant_campaign"
        assert reviewed.coverage_gain == 2
    async with database.sessions() as session:
        with pytest.raises(
            FactoryError, match="campaign review apply requires an active Owner Admin"
        ):
            await record_campaign_review(
                session,
                settings,
                prototype_key="campaign-vehicle",
                decision="approved",
                reviewer_user_id=reviewer_id,
                campaign_id="wave-001",
                confidence="high",
                evidence_fingerprint=(b"f" * 32).hex(),
                reason="A historical Owner decision cannot be replayed as Reviewer success.",
                apply=True,
            )
        assert await session.scalar(select(func.count()).select_from(AuditEvent)) == 1
    async with database.sessions.begin() as session:
        replayed = await record_campaign_review(
            session,
            settings,
            prototype_key="campaign-vehicle",
            decision="approved",
            reviewer_user_id=owner_id,
            campaign_id="wave-001",
            confidence="high",
            evidence_fingerprint=(b"f" * 32).hex(),
            reason="Routine high-confidence candidate passed factual and technical QA.",
            apply=True,
        )
        assert replayed.already_recorded is True
    async with database.sessions() as session:
        assert await campaign_next_candidates(session) == []
        event = await session.scalar(
            select(AuditEvent).where(AuditEvent.action == CAMPAIGN_REVIEW_ACTION)
        )
        assert event is not None
        assert event.actor_user_id == owner_id
        assert event.metadata_json["reviewer_type"] == "assistant_campaign"
        assert event.metadata_json["catalogue_item_ids"] == sorted([str(first.id), str(second.id)])
        summary = await campaign_wave_summary(session, campaign_id="wave-001")
        assert summary["decision_counts"] == {
            "approved": 1,
            "rejected": 0,
            "retry": 0,
            "deep_research_required": 0,
        }
        assert summary["deep_research_queue"] == ["campaign-deep-research"]
        assert summary["completed_prototypes"] == ["campaign-vehicle"]
        assert summary["next_candidates"] == []
        bundle = await _review_bundle(session)
        jobs = bundle["jobs"]
        assert isinstance(jobs, list)
        reviewed_job = next(row for row in jobs if row["prototype_key"] == "campaign-vehicle")
        attempts = reviewed_job["attempts"]
        assert attempts[0]["review"]["reviewer_type"] == "assistant_campaign"
        assert attempts[0]["review"]["campaign_id"] == "wave-001"
    stale_media_id = uuid4()
    async with database.sessions.begin() as session:
        stale_job = CatalogueIllustrationJob(
            prototype_key="campaign-legacy-superseded",
            canonical_name="Campaign vehicle legacy candidate",
            normalized_identity="campaign vehicle legacy candidate",
            identity_confidence="exact",
            target_granularity="exact_modification",
            status="needs_human_review",
            manifest_version="campaign-test-v1",
            planner_version="campaign-test-v1",
            search_plan_json={},
            discovery_diagnostics_json={},
            generation_packet_json={"generation_mode": "research_grounded_text_only"},
            selected_attempt_number=1,
        )
        session.add(stale_job)
        await session.flush([stale_job])
        stale_media = CatalogueMedia(
            id=stale_media_id,
            catalogue_item_id=first.id,
            original_target_catalogue_item_id=first.id,
            submitter_user_id=submitter_id,
            quarantine_storage_key=(
                f"catalogue-media/quarantine/{submitter_id}/{stale_media_id}/upload"
            ),
            original_storage_key=f"catalogue-media/originals/{stale_media_id}/original",
            original_filename="legacy-campaign.png",
            declared_media_type="image/png",
            detected_media_type="image/png",
            byte_size=100,
            width=1024,
            height=768,
            content_sha256=b"s" * 32,
            processing_status=CatalogueMediaStatus.PENDING_REVIEW,
            media_type="general",
            content_kind="prototype_illustration",
            prototype_granularity="exact_modification",
            rights_basis="generated",
            rights_declaration_version="catalogue-prototype-illustration-v1",
            rights_declared_at=utcnow(),
            rights_confirmed=True,
            attribution_required=False,
            review_fingerprint=b"s" * 32,
            sort_order=0,
            is_primary=False,
            upload_expires_at=utcnow() + timedelta(days=1),
        )
        session.add(stale_media)
        await session.flush([stale_media])
        session.add(
            CatalogueIllustrationAttempt(
                illustration_job_id=stale_job.id,
                attempt_number=1,
                provider="fixture",
                model="fixture",
                template_version="legacy-fixture-v1",
                candidate_storage_key=(
                    f"catalogue-illustration/candidates/{stale_job.id}/attempt-1.png"
                ),
                candidate_checksum=b"s" * 32,
                byte_size=100,
                width=1024,
                height=768,
                mime_type="image/png",
                correction_instructions_json=[],
                candidate_qa_json={"recommendation": "pass", "categories": []},
                qa_recommendation="pass",
                catalogue_media_id=stale_media_id,
            )
        )
    async with database.sessions.begin() as session:
        stale_review = await record_campaign_review(
            session,
            settings,
            prototype_key="campaign-legacy-superseded",
            decision="rejected",
            reviewer_user_id=owner_id,
            campaign_id="legacy-recovery-001",
            confidence="high",
            evidence_fingerprint=(b"s" * 32).hex(),
            reason="Superseded legacy candidate; the same item has current published coverage.",
            apply=True,
        )
        assert stale_review.coverage_gain == 0
    async with database.sessions() as session:
        stale_media = await session.get(CatalogueMedia, stale_media_id)
        assert stale_media is not None
        assert stale_media.processing_status == CatalogueMediaStatus.REJECTED
        stale_event = await session.scalar(
            select(AuditEvent).where(AuditEvent.request_id == "campaign:legacy-recovery-001")
        )
        assert stale_event is not None
        assert stale_event.metadata_json["legacy_superseded_candidate"] is True
        assert stale_event.metadata_json["coverage_gain"] == 0
        assert stale_event.metadata_json["catalogue_item_ids"] == [str(first.id)]
    await database.dispose()
