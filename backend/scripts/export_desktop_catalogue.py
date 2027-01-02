"""Build a public, bilingual snapshot from one read-only database transaction.

Run in the API environment, then validate/sign on the publishing host. No user login,
private media, preview credentials or writes to the catalogue are involved.
"""

import argparse
import asyncio
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote, urlsplit

from sqlalchemy import select, text

from scale_model_collection.api import catalogue as catalogue
from scale_model_collection.api.catalogue_executions import list_catalogue_executions
from scale_model_collection.api.catalogue_logos import public_logo_display
from scale_model_collection.catalogue_guides import guide_for_item
from scale_model_collection.config import get_settings
from scale_model_collection.database import Database
from scale_model_collection.models import (
    CatalogueAlias,
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueVariant,
)
from scale_model_collection.storage import build_object_storage


class DisplayAssets:
    def __init__(self, path, settings):
        self.src = build_object_storage(settings)
        self.path = path
        self.names = {}

    async def create_read_grant(self, *, key, expires_seconds):
        if key not in self.names:
            data = await self.src.get(key=key)
            if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
                raise ValueError("Unexpected display derivative")
            name = hashlib.sha256(data).hexdigest() + ".webp"
            (self.path / name).write_bytes(data)
            self.names[key] = "../offline/" + name
        return SimpleNamespace(url=self.names[key], expires_at=datetime(2099, 1, 1, tzinfo=UTC))


def strip_transient(obj):
    if isinstance(obj, list):
        return [strip_transient(x) for x in obj]
    if isinstance(obj, dict):
        return {
            key: strip_transient(value)
            for key, value in obj.items()
            if key
            not in {
                "url_expires_at",
                "wishlist_item_id",
                "owned",
                "wishlist_state",
                "logo_source_url",
            }
        }
    return obj


async def taxonomy(request, session, assets):
    async def pages(source, **options):
        result = []
        page = 1
        while True:
            batch = await source(
                request=request, auth=None, session=session, page=page, page_size=100, **options
            )
            result.extend(batch.model_dump(mode="json")["items"])
            if len(result) >= batch.total:
                return result
            page += 1

    groups = await catalogue.list_catalogue_manufacturer_groups(request, None, session)
    overview = await catalogue.get_catalogue_overview(request, None, session)
    result = {
        "groups": groups.model_dump(mode="json")["items"],
        "overview": overview.model_dump(mode="json"),
        "manufacturers": await pages(catalogue.list_catalogue_manufacturers),
        "series": await pages(catalogue.list_catalogue_series),
        "factories": await pages(
            catalogue.list_group_manufacturers, group_key="soviet-factory-models"
        ),
    }
    for kind in ("groups", "manufacturers", "series", "factories"):
        for record in result[kind]:
            if url := record.get("logo_url"):
                scope, target, key = urlsplit(url).path.split("/")[-3:]
                redirect = await public_logo_display(
                    scope, target, unquote(key), request, session, assets
                )
                record["logo_url"] = redirect.headers["location"]
    return result


async def export_snapshot(directory: Path):
    settings = get_settings()
    await asyncio.to_thread(directory.mkdir, parents=True, exist_ok=False)
    db = Database(settings.database_url.get_secret_value())
    assets = DisplayAssets(directory, settings)
    manifest = {"version": 1, "revision": datetime.now(UTC).date().isoformat(), "languages": {}}
    try:
        async with db.sessions.begin() as session:
            await session.execute(
                text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            )
            items = (
                await session.execute(
                    catalogue._item_statement()[0]
                    .where(
                        CatalogueItem.merged_into_id.is_(None),
                        CatalogueItem.editorial_state == "published",
                        CatalogueManufacturer.editorial_state == "published",
                    )
                    .order_by(CatalogueItem.id)
                )
            ).all()
            ids = {item.id for item, *_ in items}
            variants = (
                set(
                    (
                        await session.scalars(
                            select(CatalogueVariant.catalogue_item_id)
                            .distinct()
                            .where(CatalogueVariant.confirmation_state == "confirmed")
                        )
                    ).all()
                )
                & ids
            )
            aliases = {}
            for item_id, value in (
                await session.execute(
                    select(CatalogueAlias.catalogue_item_id, CatalogueAlias.value)
                    .where(CatalogueAlias.catalogue_item_id.in_(ids))
                    .order_by(CatalogueAlias.normalized_value, CatalogueAlias.id)
                )
            ).all():
                aliases.setdefault(item_id, []).append(value)
            facts = await catalogue.public_saratov_facts(session, ids)
            for lang in ("ru", "en"):
                # DisplayAssets caches the files. Each locale needs its own alt text and notes.
                primary = {}
                for start in range(0, len(items), 400):
                    primary.update(
                        await catalogue.primary_image_projections(
                            session,
                            assets,
                            settings,
                            [(item, maker) for item, maker, *_ in items[start : start + 400]],
                            derivative_kind="detail",
                            locale=lang,
                        )
                    )
                request = SimpleNamespace(
                    headers={"x-oma-locale": lang},
                    app=SimpleNamespace(state=SimpleNamespace(settings=settings)),
                )
                doc = await taxonomy(request, session, assets)
                doc.update(items=[], executions={})
                for row in items:
                    item = row[0]
                    dto = catalogue._item_response(
                        *row,
                        aliases=aliases.get(item.id, []),
                        locale=lang,
                        historical_facts=facts.items.get(item.id),
                        primary_image=primary.get(item.id),
                    )
                    dto.guide = guide_for_item(settings, item, lang)
                    doc["items"].append(dto.model_dump(mode="json"))
                    if item.id in variants:
                        page = 1
                        while True:
                            result = await list_catalogue_executions(
                                item.id, request, None, session, assets, page, 100, "detail"
                            )
                            doc["executions"].setdefault(str(item.id), []).extend(
                                result.model_dump(mode="json")["items"]
                            )
                            if not result.has_more:
                                break
                            page += 1
                raw = json.dumps(
                    strip_transient(doc), ensure_ascii=False, separators=(",", ":")
                ).encode()
                (directory / (lang + ".json")).write_bytes(raw)
                manifest["languages"][lang] = hashlib.sha256(raw).hexdigest()
                executions = [row for rows in doc["executions"].values() for row in rows]
                colours = [shade for row in executions for shade in row["colours"]]
                manifest.update(
                    items=len(items),
                    covers=sum(bool(x.get("primary_image")) for x in doc["items"]),
                    guides=sum(bool(x.get("guide")) for x in doc["items"]),
                    executions=len(executions),
                    colours=len(colours),
                    illustratedColours=sum(bool(x.get("image")) for x in colours),
                )
        manifest["assets"] = len(set(assets.names.values()))
        (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        print(manifest)
    finally:
        await db.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="A new, non-public staging directory")
    asyncio.run(export_snapshot(parser.parse_args().directory))
