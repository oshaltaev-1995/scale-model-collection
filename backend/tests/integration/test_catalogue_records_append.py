"""Normal Owner authoring/source link, then a distinct bounded records append."""

import hashlib
import json
from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from PIL import Image
from sqlalchemy import delete, func, select, text, update
from tests.integration.test_catalogue_logos import _intent, _payload
from tests.integration.test_catalogue_media import _approve_candidate, _authenticate, _submit
from tests.integration.test_p2_3a_migration import _alembic
from tests.integration.test_private_media import MemoryStorage
from tests.schema_head import EXPECTED_RELEASE_SCHEMA_HEAD

from scale_model_collection.catalogue_domain import CatalogueMutationService
from scale_model_collection.catalogue_ingestion import (
    CatalogueSourceRecordInput,
    SourceSnapshot,
    apply_catalogue_record,
    approve_catalogue_record,
    canonical_json_bytes,
    create_catalogue_source,
    process_ingestion_batch,
    request_ingestion_batch,
    sha256_json,
)
from scale_model_collection.catalogue_media_review import (
    item_publication_readiness,
    public_rows_from_cohort_publications,
    publish_item,
    select_item_media,
    set_item_decision,
)
from scale_model_collection.catalogue_records_append import (
    AUDIT_ACTION,
    SCALE43_ID,
    TABLE_ORDER,
    TECHNOPARK_ID,
    ExistingMakerBridge,
    RecordsAppendBundle,
    ReviewedRecordIdentity,
    apply_records_append,
    ensure_source_record_brands,
    preview_records_append,
    records_protected_hashes,
    reviewed_record_scope_sha256,
)
from scale_model_collection.catalogue_records_append_export import export_records_append
from scale_model_collection.catalogue_selective_append import (
    SelectiveAppendError,
    _reflect,
    encode_value,
)
from scale_model_collection.models import (
    AuditEvent,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueScale,
    CatalogueSourceRecord,
    Collection,
    CollectionItem,
)

pytest_plugins = ("tests.integration.test_catalogue_media",)


class SourceAdapter:
    adapter_key = "records-fixture"
    parser_version = "records-fixture-v1"

    def __init__(self, rows):
        self.rows = rows

    async def fetch(self, _source):
        return SourceSnapshot(
            datetime.now(UTC), canonical_json_bytes(self.rows), "application/json", True
        )

    def parse(self, _source, _snapshot):
        return [CatalogueSourceRecordInput.model_validate(row) for row in self.rows]


def row(key, **facts):
    return {
        "source_record_key": key,
        "identity_kind": "opaque",
        "identity_stability": "snapshot_only",
        "external_key": key,
        "source_url": "https://example.com/research/" + key,
        "raw_payload": {"allow_import": False, "source_status": "REVIEW", "key": key},
        "facts": facts,
    }


async def source_batch(db, maker, rows):
    adapter = SourceAdapter(rows)
    async with db.sessions.begin() as s:
        source = await create_catalogue_source(
            s,
            source_key="records-fixture." + uuid4().hex,
            name="Synthetic reviewed source",
            source_type="structured_file",
            adapter_key=adapter.adapter_key,
            catalogue_manufacturer_id=maker,
        )
        batch, _ = await request_ingestion_batch(
            s,
            source_id=source.id,
            request_key=uuid4().hex,
            parser_version=adapter.parser_version,
            operator_ref="test-owner",
        )
        source_id, batch_id = source.id, batch.id
    await process_ingestion_batch(
        db.sessions, batch_id=batch_id, adapters={adapter.adapter_key: adapter}
    )
    async with db.sessions() as s:
        records = {
            r.source_record_key: r
            for r in await s.scalars(
                select(CatalogueSourceRecord).where(CatalogueSourceRecord.batch_id == batch_id)
            )
        }
    return source_id, records


async def prepare(context, *, keep_source=False, logos=False):
    collector, reviewer, db, settings, storage = context
    headers, review_headers, _collector_id, owner = await _authenticate(context)
    async with db.sessions.begin() as s:
        await s.execute(
            text("TRUNCATE catalogue_brands, catalogue_scales RESTART IDENTITY CASCADE")
        )
        s.add(
            CatalogueManufacturer(id=TECHNOPARK_ID, name="Technopark", normalized_name="technopark")
        )
        s.add(CatalogueScale(id=SCALE43_ID, denominator=43, display_name="1:43"))
        await s.flush()
        mutation = CatalogueMutationService(s)
        # A trade article can repeat across distinct releases; it is not an
        # identity key and must not block a different new reviewed Item.
        old1 = await mutation.create_item(
            manufacturer_id=TECHNOPARK_ID, name="Old Senat", article_number="OBSERVED-TRADE-1"
        )
        old2 = await mutation.create_item(manufacturer_id=TECHNOPARK_ID, name="Old Arsenal")
        old_ids = [old1.id, old2.id]
        other = await mutation.create_manufacturer("Prior AVD catalogue fixture")
        await mutation.create_item(
            manufacturer_id=other.id, name="Prior kit", article_number="1001KIT"
        )
        collection = await s.scalar(select(Collection).where(Collection.owner_user_id == owner))
        s.add(
            CollectionItem(
                owner_user_id=owner,
                collection_id=collection.id,
                name="Private preserved item",
                private_notes="must stay private",
            )
        )
        brand_map = await ensure_source_record_brands(
            s,
            owner_id=owner,
            names=["Audi"],
            root_review_sha256="a" * 64,
            expected_database=settings.database_url.get_secret_value().rsplit("/", 1)[-1],
        )
    storage.objects["private/non-target"] = b"untouched private bytes"
    for old_id in old_ids:
        body = BytesIO()
        Image.new("RGB", (120, 80), "red").save(body, format="JPEG")
        candidate = await _submit(
            collector,
            db,
            settings,
            storage,
            headers,
            old_id,
            body.getvalue(),
            rights={
                "rights_basis": "generated",
                "rights_confirmed": True,
                "evidence_note": "Owned synthetic previous illustration",
            },
            content_kind="prototype_illustration",
            prototype_granularity="base_vehicle",
        )
        await _approve_candidate(reviewer, review_headers, candidate)
        async with db.sessions.begin() as s:
            selection = await select_item_media(
                s, item_id=old_id, media_id=UUID(candidate["id"]), selected_by_user_id=owner
            )
            item = await s.get(CatalogueItem, old_id)
            await set_item_decision(
                s,
                item_id=old_id,
                expected_fingerprint=selection.selection_fingerprint,
                expected_item_lock_version=item.lock_version,
                decision="suitable",
                comment="Keep old image",
                reviewer_user_id=owner,
                decision_source="owner",
            )
            ready = await item_publication_readiness(s, old_id)
            await publish_item(
                s,
                item_id=old_id,
                expected_readiness_fingerprint=ready.publication_fingerprint,
                publisher_user_id=owner,
            )
    made = await reviewer.post(
        "/api/v1/catalogue/authoring/manufacturers", headers=review_headers, json={"name": "Bauer"}
    )
    assert made.status_code == 201, made.text
    bauer_id = UUID(made.json()["id"])
    assert (
        await reviewer.post(
            f"/api/v1/catalogue/authoring/manufacturers/{bauer_id}/publish",
            headers=review_headers,
            json={"expected_lock_version": 1},
        )
    ).status_code == 200
    series_ids = {}
    for name in ["Autobahn", "Cararama"]:
        response = await reviewer.post(
            "/api/v1/catalogue/authoring/series",
            headers=review_headers,
            json={"manufacturer_id": str(bauer_id), "name": name},
        )
        assert response.status_code == 201, response.text
        sid = UUID(response.json()["id"])
        series_ids[name] = sid
        assert (
            await reviewer.post(
                f"/api/v1/catalogue/authoring/series/{sid}/publish",
                headers=review_headers,
                json={"expected_lock_version": 1},
            )
        ).status_code == 200
    logo_digests = {}
    if logos:
        for kind, target_id in [
            ("manufacturer", bauer_id),
            *(("series", sid) for sid in series_ids.values()),
        ]:
            output = BytesIO()
            Image.new("RGB", (1536, 1024), "navy").save(output, format="JPEG")
            body = output.getvalue()
            payload = _payload(target_id, body)
            payload["target_kind"] = kind
            created = await _intent(reviewer, review_headers, storage, payload, body)
            done = await reviewer.post(
                f"/api/v1/catalogue/logos/operations/{created['operation']['id']}/finalize",
                headers=review_headers,
            )
            assert done.status_code == 200 and done.json()["status"] == "succeeded", done.text
            logo_digests[(kind, target_id)] = hashlib.sha256(body).hexdigest()
    # An exact UUID avoids source-name resolution creating a second manufacturer.
    made = await reviewer.post(
        "/api/v1/catalogue/authoring/items",
        headers=review_headers,
        json={
            "manufacturer_id": str(TECHNOPARK_ID),
            "name": "Audi fixture · black",
            "brand_id": str(brand_map["Audi"]),
            "scale_id": str(SCALE43_ID),
            "article_number": "OBSERVED-TRADE-1",
            "colour_name": "black",
        },
    )
    assert made.status_code == 201, made.text
    tech_id = UUID(made.json()["id"])
    assert made.json()["editorial_state"] == "draft"
    tech_source, tech_records = await source_batch(
        db,
        TECHNOPARK_ID,
        [
            row(
                "technopark:fixture",
                manufacturer="Technopark",
                name="Audi fixture · black",
                brand="Audi",
                scale="1:43",
                article_number="OBSERVED-TRADE-1",
                colour_name="black",
            ),
            row("technopark:held", manufacturer="Technopark", name="Unresolved source observation"),
        ],
    )
    record = tech_records["technopark:fixture"]
    async with db.sessions.begin() as s:
        await approve_catalogue_record(
            s,
            record_id=record.id,
            action="link",
            target_catalogue_item_id=tech_id,
            operator_ref="test-owner",
        )
    await apply_catalogue_record(
        db.sessions,
        record_id=record.id,
        expected_candidate_hash=record.candidate_sha256,
        operator_ref="test-owner",
    )
    # Normal LINK works on a newly authored draft without changing its facts/state.
    async with db.sessions() as s:
        linked = await s.get(CatalogueItem, tech_id)
        assert linked.editorial_state == "draft" and linked.manufacturer_id == TECHNOPARK_ID
        assert (
            await s.scalar(
                select(func.count())
                .select_from(CatalogueManufacturer)
                .where(CatalogueManufacturer.normalized_name == "технопарк")
            )
            == 0
        )
    assert (
        await reviewer.post(
            f"/api/v1/catalogue/authoring/items/{tech_id}/publish",
            headers=review_headers,
            json={"expected_lock_version": 1},
        )
    ).status_code == 200
    bauer_source, bauer_records = await source_batch(
        db,
        bauer_id,
        [
            row(
                "bauer:fixture43",
                manufacturer="Bauer",
                series="Autobahn",
                name="Publisher specimen",
                scale="1:43",
            ),
            row(
                "bauer:fixture50",
                manufacturer="Bauer",
                series="Cararama",
                name="Publisher specimen 50",
                scale="1:50",
            ),
            row(
                "bauer:fixture-unknown-scale",
                manufacturer="Bauer",
                series="Autobahn",
                name="Specimen with unconfirmed scale",
            ),
        ],
    )
    for record in bauer_records.values():
        async with db.sessions.begin() as s:
            await approve_catalogue_record(
                s, record_id=record.id, action="create", operator_ref="test-owner"
            )
        await apply_catalogue_record(
            db.sessions,
            record_id=record.id,
            expected_candidate_hash=record.candidate_sha256,
            operator_ref="test-owner",
        )
    async with db.sessions.begin() as s:
        records = list(
            await s.scalars(
                select(CatalogueSourceRecord).where(
                    CatalogueSourceRecord.source_id.in_([tech_source, bauer_source])
                )
            )
        )
        scope = [
            ReviewedRecordIdentity(
                source_id=r.source_id,
                record_id=r.id,
                source_record_key=r.source_record_key,
                candidate_sha256=r.candidate_sha256.hex(),
                disposition="create" if r.status == "applied" else "hold",
                new_item_id=r.target_catalogue_item_id,
            )
            for r in records
        ]
        metadata = await _reflect(s, [])
        maker = metadata.tables["catalogue_manufacturers"]
        original = dict(
            (await s.execute(select(maker).where(maker.c.id == TECHNOPARK_ID))).mappings().one()
        )
        target = dict(original, name="Технопарк", normalized_name="технопарк")
        target_hash = sha256_json({k: encode_value(v) for k, v in target.items()}).hex()
        bridge = ExistingMakerBridge(
            id=TECHNOPARK_ID,
            source_values={
                k: encode_value(original[k])
                for k in ["id", "name", "normalized_name", "editorial_state"]
            },
            target_values={
                k: encode_value(target[k])
                for k in ["id", "name", "normalized_name", "editorial_state"]
            },
            expected_target_row_sha256=target_hash,
        )
        scale50 = await s.scalar(select(CatalogueScale.id).where(CatalogueScale.denominator == 50))
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        bundle, assets = await export_records_append(
            s,
            existing_maker=bridge,
            bauer_id=bauer_id,
            series_ids=series_ids,
            record_scope=scope,
            new_brand_ids={brand_map["Audi"]},
            new_scale_ids={scale50},
            expected_logo_sha256_by_target=logo_digests,
            root_review_sha256="a" * 64,
            approved_record_scope_sha256=reviewed_record_scope_sha256(scope),
            storage=storage,
            target_revision=EXPECTED_RELEASE_SCHEMA_HEAD,
        )
    if keep_source:
        return bundle, assets, owner, old_ids, storage, reviewer, review_headers
    async with db.sessions.begin() as s:
        metadata = await _reflect(s, [])
        # Source authoring revisions are not target snapshot rows. Remove only
        # their dependent new-Item links while constructing this distinct test
        # target; the real importer never deletes revisions or any old rows.
        revisions = metadata.tables["catalogue_content_revision_items"]
        await s.execute(
            delete(revisions).where(
                revisions.c.catalogue_item_id.in_(
                    [UUID(r["id"]) for r in bundle.rows["catalogue_items"]]
                )
            )
        )
        operations = metadata.tables["catalogue_logo_operations"]
        await s.execute(
            delete(operations).where(
                operations.c.logo_id.in_([UUID(r["id"]) for r in bundle.rows["catalogue_logos"]])
            )
        )
        for name in reversed(TABLE_ORDER):
            table = metadata.tables[name]
            await s.execute(
                delete(table).where(table.c.id.in_([UUID(r["id"]) for r in bundle.rows[name]]))
            )
        # Distinct existing target facts are preserved; never exported from source.
        await s.execute(
            update(metadata.tables["catalogue_manufacturers"])
            .where(metadata.tables["catalogue_manufacturers"].c.id == TECHNOPARK_ID)
            .values(
                name="Технопарк", normalized_name="технопарк", updated_at=original["updated_at"]
            )
        )
    target_storage = MemoryStorage()
    target_storage.objects.update(storage.objects)
    return bundle, assets, owner, old_ids, target_storage, reviewer, review_headers


async def plan(db, bundle, owner):
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION READ ONLY"))
        return await preview_records_append(s, bundle, owner_id=owner)


async def hashes(db, bundle):
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION READ ONLY"))
        return await records_protected_hashes(s, await _reflect(s, []), bundle)


@pytest.mark.integration
async def test_normal_authoring_draft_link_then_bounded_append_preserves_old_data(
    catalogue_media_context, tmp_path
):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, old, storage, client, _headers = await prepare(catalogue_media_context)
    before = await hashes(db, bundle)
    objects = dict(storage.objects)
    proposed = await plan(db, bundle, owner)
    assert any(r["scale_id"] is None for r in bundle.rows["catalogue_items"])
    async with db.sessions.begin() as s:
        await apply_records_append(
            s,
            bundle,
            owner_id=owner,
            expected_plan_sha256=proposed.plan_sha256,
            storage=storage,
            assets=assets,
            journal_path=tmp_path / "append.jsonl",
            target_identity={
                "environment": "test",
                "database": "records_test",
                "bucket": "records-test",
            },
        )
    assert await hashes(db, bundle) == before and storage.objects == objects
    async with db.sessions() as s:
        maker = await s.get(CatalogueManufacturer, TECHNOPARK_ID)
        assert maker.name == "Технопарк"
        public = await public_rows_from_cohort_publications(s, old, derivative_kind="detail")
        assert len(public) == 2
        assert (
            await s.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.action == AUDIT_ACTION)
            )
            == 1
        )
        assert (
            await s.scalar(
                select(func.count())
                .select_from(CatalogueScale)
                .where(CatalogueScale.denominator == 50)
            )
            == 1
        )
    async with db.sessions.begin() as s:
        await apply_records_append(
            s,
            bundle,
            owner_id=owner,
            expected_plan_sha256=proposed.plan_sha256,
            storage=storage,
            assets=assets,
            journal_path=tmp_path / "unused-retry.jsonl",
            target_identity={
                "environment": "test",
                "database": "records_test",
                "bucket": "records-test",
            },
        )
    assert not (tmp_path / "unused-retry.jsonl").exists()
    assert await hashes(db, bundle) == before


async def apply(db, bundle, assets, owner, storage, journal, plan_sha):
    async with db.sessions.begin() as s:
        return await apply_records_append(
            s,
            bundle,
            owner_id=owner,
            expected_plan_sha256=plan_sha,
            storage=storage,
            assets=assets,
            journal_path=journal,
            target_identity={
                "environment": "test",
                "database": "smc_catalogue_records_append_test",
                "bucket": "records-test",
            },
        )


@pytest.mark.integration
async def test_provenance_and_source_scope_fail_closed(catalogue_media_context):
    _, _, db, _, _ = catalogue_media_context
    bundle, _assets, owner, *_ = await prepare(catalogue_media_context)
    before = await hashes(db, bundle)
    held = next(r for r in bundle.record_scope if r.disposition == "hold")
    creates = [r for r in bundle.record_scope if r.disposition == "create"]
    cases = []
    data = bundle.model_dump(mode="json")
    data["rows"]["catalogue_fact_assertions"][0]["source_record_id"] = str(held.record_id)
    cases.append((data, "FACT_PROVENANCE"))
    data = bundle.model_dump(mode="json")
    assertion = data["rows"]["catalogue_fact_assertions"][0]
    other = next(r for r in creates if str(r.new_item_id) != assertion["catalogue_item_id"])
    assertion["source_record_id"] = str(other.record_id)
    cases.append((data, "FACT_PROVENANCE"))
    data = bundle.model_dump(mode="json")
    assertion = data["rows"]["catalogue_fact_assertions"][0]
    assertion["value_json"] = "Fabricated verified source claim"
    assertion["value_sha256"] = {"hex": sha256_json(assertion["value_json"]).hex()}
    cases.append((data, "FACT_PROVENANCE"))
    data = bundle.model_dump(mode="json")
    data["rows"]["catalogue_fact_assertions"][0]["evidence_status"] = "verified"
    cases.append((data, "FACT_PROVENANCE"))
    data = bundle.model_dump(mode="json")
    link = data["rows"]["catalogue_item_source_links"][0]
    link["catalogue_item_id"] = str(
        next(r.new_item_id for r in creates if str(r.new_item_id) != link["catalogue_item_id"])
    )
    cases.append((data, "LINK_PROVENANCE"))
    data = bundle.model_dump(mode="json")
    record = next(
        r for r in data["rows"]["catalogue_source_records"] if r["id"] == str(creates[0].record_id)
    )
    record["reviewed_candidate_sha256"] = {"hex": "0" * 64}
    cases.append((data, "SOURCE_NOT_REVIEWED"))
    for data, error in cases:
        changed = RecordsAppendBundle.model_validate(data)
        with pytest.raises(SelectiveAppendError, match=error):
            await plan(db, changed, owner)
    assert await hashes(db, bundle) == before
    data = bundle.model_dump(mode="json")
    data["record_scope"][0]["candidate_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="scope hash"):
        RecordsAppendBundle.model_validate(data)


@pytest.mark.integration
async def test_new_logos_and_dictionaries_append_without_changing_old_rows(
    catalogue_media_context, tmp_path
):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _old, storage, *_ = await prepare(catalogue_media_context, logos=True)
    assert len(bundle.objects) == 6 and len(bundle.rows["catalogue_logos"]) == 3
    assert len(bundle.rows["catalogue_brands"]) == len(bundle.rows["catalogue_scales"]) == 1
    assert len(bundle.rows["catalogue_series"]) == 2
    before, old_objects = await hashes(db, bundle), dict(storage.objects)
    proposed = await plan(db, bundle, owner)
    journal = tmp_path / "logos.jsonl"
    await apply(db, bundle, assets, owner, storage, journal, proposed.plan_sha256)
    assert await hashes(db, bundle) == before
    assert all(storage.objects[k] == v for k, v in old_objects.items())
    assert {obj.key for obj in bundle.objects} == set(storage.objects) - set(old_objects)
    assert all(storage.objects[obj.key] == assets[obj.asset_path] for obj in bundle.objects)
    entries = [json.loads(line) for line in journal.read_text().splitlines()]
    assert len([r for r in entries if r["event"] == "put_verified"]) == 6
    assert journal.stat().st_mode & 0o777 == 0o600


@pytest.mark.integration
async def test_target_private_edit_or_maker_change_requires_fresh_plan(
    catalogue_media_context, tmp_path
):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _old, storage, *_ = await prepare(catalogue_media_context)
    proposed = await plan(db, bundle, owner)
    async with db.sessions.begin() as s:
        await s.execute(update(CollectionItem).values(private_notes="new legitimate private edit"))
    before = await hashes(db, bundle)
    with pytest.raises(SelectiveAppendError, match="PLAN_CHANGED"):
        await apply(db, bundle, assets, owner, storage, tmp_path / "no-write", proposed.plan_sha256)
    assert await hashes(db, bundle) == before and not (tmp_path / "no-write").exists()
    async with db.sessions.begin() as s:
        await s.execute(
            update(CatalogueManufacturer)
            .where(CatalogueManufacturer.id == TECHNOPARK_ID)
            .values(lock_version=10)
        )
    with pytest.raises(SelectiveAppendError, match="EXISTING_MAKER_CHANGED"):
        await plan(db, bundle, owner)


@pytest.mark.integration
@pytest.mark.parametrize("equal", [True, False])
async def test_logo_object_occupation_rolls_back_reserved_rows(
    catalogue_media_context, tmp_path, equal
):
    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _old, storage, *_ = await prepare(catalogue_media_context, logos=True)
    proposed = await plan(db, bundle, owner)
    obj = bundle.objects[-1]
    storage.objects[obj.key] = assets[obj.asset_path] if equal else b"other protected bytes"
    before, old_objects = await hashes(db, bundle), dict(storage.objects)
    with pytest.raises(SelectiveAppendError, match="RESERVED_OBJECT_ALREADY_EXISTS"):
        await apply(db, bundle, assets, owner, storage, tmp_path / "no-write", proposed.plan_sha256)
    assert await hashes(db, bundle) == before and storage.objects == old_objects
    assert not (tmp_path / "no-write").exists()


@pytest.mark.integration
async def test_late_constraint_failure_leaves_only_exact_journaled_new_objects(
    catalogue_media_context, tmp_path
):
    from sqlalchemy.exc import IntegrityError

    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _old, storage, *_ = await prepare(catalogue_media_context, logos=True)
    before, old_objects = await hashes(db, bundle), dict(storage.objects)
    async with db.sessions.begin() as s:
        await s.execute(
            text(
                "ALTER TABLE audit_events ADD CONSTRAINT ck_records_append_test_reject CHECK(action != 'catalogue.records_append.applied')"
            )
        )
    try:
        proposed = await plan(db, bundle, owner)
        journal = tmp_path / "orphans.jsonl"
        with pytest.raises(IntegrityError):
            await apply(db, bundle, assets, owner, storage, journal, proposed.plan_sha256)
        assert await hashes(db, bundle) == before
        assert all(storage.objects[k] == v for k, v in old_objects.items())
        assert set(storage.objects) - set(old_objects) == {o.key for o in bundle.objects}
        entries = [json.loads(line) for line in journal.read_text().splitlines()]
        assert len([r for r in entries if r["event"] == "put_verified"]) == 6
        with pytest.raises(SelectiveAppendError, match="RESERVED_OBJECT_ALREADY_EXISTS"):
            await apply(
                db, bundle, assets, owner, storage, tmp_path / "no-adopt", proposed.plan_sha256
            )
        assert not (tmp_path / "no-adopt").exists()
    finally:
        async with db.sessions.begin() as s:
            await s.execute(
                text("ALTER TABLE audit_events DROP CONSTRAINT ck_records_append_test_reject")
            )


@pytest.mark.integration
async def test_dictionary_exact_owner_allowlist_and_no_rename(catalogue_media_context):
    _, _, db, settings, _ = catalogue_media_context
    _headers, _review_headers, collector, owner = await _authenticate(catalogue_media_context)
    from scale_model_collection.models import User

    async with db.sessions.begin() as s:
        await s.execute(update(User).where(User.id == collector).values(is_owner_admin=False))
    database = settings.database_url.get_secret_value().rsplit("/", 1)[-1]
    from scale_model_collection.models import CatalogueBrand

    async with db.sessions.begin() as s:
        await s.execute(text("TRUNCATE catalogue_brands CASCADE"))
        ids = await ensure_source_record_brands(
            s,
            owner_id=owner,
            names=["Audi", "BMW"],
            root_review_sha256="a" * 64,
            expected_database=database,
        )
    async with db.sessions.begin() as s:
        assert ids == await ensure_source_record_brands(
            s,
            owner_id=owner,
            names=["BMW", "Audi"],
            root_review_sha256="a" * 64,
            expected_database=database,
        )
    for who, names, expected_db in [
        (collector, ["Audi"], database),
        (owner, ["Unreviewed Brand"], database),
        (owner, ["Audi"], "production"),
    ]:
        with pytest.raises(SelectiveAppendError):
            async with db.sessions.begin() as s:
                await ensure_source_record_brands(
                    s,
                    owner_id=who,
                    names=names,
                    root_review_sha256="a" * 64,
                    expected_database=expected_db,
                )
    async with db.sessions.begin() as s:
        await s.execute(
            update(CatalogueBrand).where(CatalogueBrand.id == ids["Audi"]).values(name="AUDI")
        )
    with pytest.raises(SelectiveAppendError, match="EXISTING_SPELLING_CHANGED"):
        async with db.sessions.begin() as s:
            await ensure_source_record_brands(
                s,
                owner_id=owner,
                names=["Audi"],
                root_review_sha256="a" * 64,
                expected_database=database,
            )


@pytest.mark.integration
async def test_real_current_schema_records_and_series_logos_project_to_0080(
    catalogue_media_migration_context, tmp_path
):
    _, _, db, settings, _ = catalogue_media_migration_context
    database_url = settings.database_url.get_secret_value()
    bundle, assets, owner, old, storage, *_ = await prepare(
        catalogue_media_migration_context, logos=True
    )
    await db.dispose()
    try:
        downgraded = await _alembic(database_url, "downgrade", "20261117_0080")
        assert downgraded.returncode == 0, downgraded.stderr
        data = bundle.model_dump(mode="json")
        data["target_revision"] = "20261117_0080"
        async with db.sessions.begin() as s:
            metadata = await _reflect(s, [])
            table = metadata.tables["catalogue_manufacturers"]
            row = (
                (await s.execute(select(table).where(table.c.id == TECHNOPARK_ID))).mappings().one()
            )
            data["existing_maker"]["expected_target_row_sha256"] = sha256_json(
                {k: encode_value(v) for k, v in row.items()}
            ).hex()
        projected = RecordsAppendBundle.model_validate(data)
        before = await hashes(db, projected)
        proposed = await plan(db, projected, owner)
        await apply(
            db, projected, assets, owner, storage, tmp_path / "0080.jsonl", proposed.plan_sha256
        )
        assert await hashes(db, projected) == before
        async with db.sessions() as s:
            metadata = await _reflect(s, [])
            assert "is_navigation_container" not in metadata.tables["catalogue_series"].c
            assert "locale_scope" not in metadata.tables["catalogue_logos"].c
            assert (
                len(await public_rows_from_cohort_publications(s, old, derivative_kind="detail"))
                == 2
            )
            assert (
                await s.scalar(select(func.count()).select_from(metadata.tables["catalogue_logos"]))
                == 3
            )
    finally:
        await db.dispose()
        restored = await _alembic(database_url, "upgrade", "head")
        assert restored.returncode == 0, restored.stderr


@pytest.mark.integration
async def test_uuid_dictionary_and_complete_product_collisions_rejected(catalogue_media_context):
    from sqlalchemy import insert

    from scale_model_collection.catalogue_records_append import records_project_row
    from scale_model_collection.models import CatalogueBrand

    _, _, db, _, _ = catalogue_media_context
    bundle, _assets, owner, old, *_ = await prepare(catalogue_media_context)
    original_id = bundle.rows["catalogue_items"][0]["id"]
    data = json.loads(bundle.model_dump_json().replace(original_id, str(old[0])))
    data["approved_record_scope_sha256"] = reviewed_record_scope_sha256(
        [ReviewedRecordIdentity.model_validate(r) for r in data["record_scope"]]
    )
    changed = RecordsAppendBundle.model_validate(data)
    with pytest.raises(SelectiveAppendError, match="UUID_COLLISION"):
        await plan(db, changed, owner)
    async with db.sessions.begin() as s:
        s.add(CatalogueBrand(name="Audi", normalized_name="audi"))
    with pytest.raises(SelectiveAppendError, match="SEMANTIC_COLLISION"):
        await plan(db, bundle, owner)
    async with db.sessions.begin() as s:
        await s.execute(delete(CatalogueBrand).where(CatalogueBrand.normalized_name == "audi"))
        metadata = await _reflect(s, [])
        table = metadata.tables["catalogue_items"]
        row = dict(
            next(
                r
                for r in bundle.rows["catalogue_items"]
                if r["manufacturer_id"] == str(TECHNOPARK_ID)
            ),
            id=str(uuid4()),
        )
        # Seed the declared brand dependency solely in this dedicated target
        # fixture, then omit it from the candidate closure for the identity case.
        brand = metadata.tables["catalogue_brands"]
        await s.execute(
            insert(brand).values(**records_project_row(brand, bundle.rows["catalogue_brands"][0]))
        )
        await s.execute(insert(table).values(**records_project_row(table, row)))
    data = bundle.model_dump(mode="json")
    brand = data["rows"]["catalogue_brands"].pop()
    data["references"].append(
        {
            "table": "catalogue_brands",
            "values": {k: brand[k] for k in ["id", "name", "normalized_name"]},
        }
    )
    with pytest.raises(SelectiveAppendError, match="EXISTING_PRODUCT_IDENTITY"):
        await plan(db, RecordsAppendBundle.model_validate(data), owner)


@pytest.mark.integration
async def test_export_requires_consistent_read_only_and_refuses_product_media(
    catalogue_media_context,
):
    _, _, db, _, _ = catalogue_media_context
    bundle, _assets, owner, *_ = await prepare(catalogue_media_context, keep_source=True)
    arguments = dict(
        existing_maker=bundle.existing_maker,
        bauer_id=bundle.bauer_id,
        series_ids=bundle.series_ids,
        record_scope=bundle.record_scope,
        new_brand_ids={UUID(r["id"]) for r in bundle.rows["catalogue_brands"]},
        new_scale_ids={UUID(r["id"]) for r in bundle.rows["catalogue_scales"]},
        expected_logo_sha256_by_target={},
        root_review_sha256=bundle.root_review_sha256,
        approved_record_scope_sha256=bundle.approved_record_scope_sha256,
        storage=MemoryStorage(),
    )
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION READ ONLY"))
        with pytest.raises(SelectiveAppendError, match="CONSISTENT_READ_ONLY"):
            await export_records_append(s, **arguments)
    collector, reviewer, _db, settings, storage = catalogue_media_context
    body = BytesIO()
    Image.new("RGB", (120, 80), "blue").save(body, format="JPEG")
    # Use the existing authenticated Owner client and its normal CSRF token.
    from tests.integration.test_private_media import _headers

    headers = await _headers(reviewer)
    target = UUID(bundle.rows["catalogue_items"][0]["id"])
    await _submit(
        reviewer,
        db,
        settings,
        storage,
        headers,
        target,
        body.getvalue(),
        rights={
            "rights_basis": "generated",
            "rights_confirmed": True,
            "evidence_note": "Synthetic export boundary test",
        },
        content_kind="prototype_illustration",
        prototype_granularity="base_vehicle",
    )
    async with db.sessions.begin() as s:
        await s.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        with pytest.raises(SelectiveAppendError, match="PRODUCT_MEDIA_FORBIDDEN"):
            await export_records_append(s, **arguments)


@pytest.mark.integration
async def test_all_new_uuid_reservations_precede_logo_storage_put(
    catalogue_media_context, tmp_path
):
    from sqlalchemy import insert
    from sqlalchemy.exc import OperationalError

    from scale_model_collection.catalogue_records_append import records_project_row

    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, _old, initial, *_ = await prepare(catalogue_media_context, logos=True)

    class ReservedStorage(MemoryStorage):
        checked = False

        async def put(self, *, key, body, content_type):
            if not self.checked:
                self.checked = True
                for name in [
                    "catalogue_brands",
                    "catalogue_scales",
                    "catalogue_series",
                    "catalogue_logos",
                ]:
                    with pytest.raises(OperationalError):
                        async with db.sessions.begin() as competing:
                            await competing.execute(text("SET LOCAL lock_timeout='100ms'"))
                            metadata = await _reflect(competing, [])
                            table = metadata.tables[name]
                            await competing.execute(
                                insert(table).values(
                                    **records_project_row(table, bundle.rows[name][0])
                                )
                            )
            await super().put(key=key, body=body, content_type=content_type)

    storage = ReservedStorage()
    storage.objects.update(initial.objects)
    proposed = await plan(db, bundle, owner)
    before = await hashes(db, bundle)
    await apply(
        db, bundle, assets, owner, storage, tmp_path / "reserved.jsonl", proposed.plan_sha256
    )
    assert storage.checked and await hashes(db, bundle) == before


@pytest.mark.integration
async def test_invalid_asset_metadata_rights_and_parent_rejected_before_io(
    catalogue_media_context, tmp_path
):
    from scale_model_collection.catalogue_records_append import validate_records_assets

    _, _, db, _, _ = catalogue_media_context
    bundle, assets, owner, old, storage, *_ = await prepare(catalogue_media_context, logos=True)
    original = dict(storage.objects)
    data = bundle.model_dump(mode="json")
    data["rows"]["catalogue_logos"][0]["width"] += 1
    bad_dimensions = RecordsAppendBundle.model_validate(data)
    with pytest.raises(SelectiveAppendError, match="LOGO_DIMENSIONS_CHANGED"):
        validate_records_assets(bad_dimensions, assets)
    data = bundle.model_dump(mode="json")
    data["rows"]["catalogue_logos"][0]["author"] = None
    with pytest.raises(ValueError):
        RecordsAppendBundle.model_validate(data)
    data = bundle.model_dump(mode="json")
    data["rows"]["catalogue_logos"][0]["target_kind"] = "manufacturer"
    data["rows"]["catalogue_logos"][0]["target_key"] = str(TECHNOPARK_ID)
    with pytest.raises(ValueError, match="new Bauer"):
        RecordsAppendBundle.model_validate(data)
    data = bundle.model_dump(mode="json")
    data["rows"]["catalogue_items"][0]["scale_id"] = str(uuid4())
    with pytest.raises(ValueError, match="reference"):
        RecordsAppendBundle.model_validate(data)
    data = bundle.model_dump(mode="json")
    data["rows"]["catalogue_fact_assertions"][0]["catalogue_item_id"] = str(old[0])
    with pytest.raises(ValueError, match="existing Items"):
        RecordsAppendBundle.model_validate(data)
    data = bundle.model_dump(mode="json")
    source = data["rows"]["catalogue_sources"][0]
    source["catalogue_manufacturer_id"] = (
        str(bundle.bauer_id)
        if source["catalogue_manufacturer_id"] == str(TECHNOPARK_ID)
        else str(TECHNOPARK_ID)
    )
    changed = RecordsAppendBundle.model_validate(data)
    with pytest.raises(SelectiveAppendError, match="SOURCE_PARENT_CHANGED"):
        await plan(db, changed, owner)
    assert storage.objects == original
