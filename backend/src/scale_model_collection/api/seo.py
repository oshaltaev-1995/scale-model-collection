"""Public search metadata. No sessions, account state, uploaded photos or signed URLs."""

import asyncio
import re
from collections import defaultdict
from dataclasses import dataclass
from html import escape
from time import monotonic
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.api.catalogue import (
    Storage,
    _public_taxonomy_description,
    _published_manufacturer_navigation_child,
)
from scale_model_collection.auth import DBSession
from scale_model_collection.catalogue_display_names import catalogue_item_display_name
from scale_model_collection.catalogue_guides import guide_for_item, pilot_for_item
from scale_model_collection.catalogue_manufacturer_scope import verified_production_pairs
from scale_model_collection.catalogue_media import approved_primary_rows
from scale_model_collection.catalogue_presentation_groups import (
    public_saratov_item_ids,
    saratov_label,
)
from scale_model_collection.catalogue_renditions import CatalogueZoomKeys
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    CatalogueItem as Item,
)
from scale_model_collection.models import (
    CatalogueManufacturer as Maker,
)
from scale_model_collection.models import (
    CatalogueMediaDerivative,
)
from scale_model_collection.models import (
    CatalogueScale as Scale,
)
from scale_model_collection.models import (
    CatalogueSeries as Series,
)
from scale_model_collection.storage import ObjectStorage, StorageError

router = APIRouter(prefix="/api/v1/seo", include_in_schema=False)
type Language = Literal["ru", "en"]

ORIGIN = "https://omaverstas.com"
PREVIEW = ORIGIN + "/brand/oma-verstas-social-preview.png?v=20261210"
HIDDEN = '<title>OMA VERSTAS</title><meta name="robots" content="noindex" />'
STATIC = {
    "contacts": (
        ("Контакты", "Как связаться с командой OMA VERSTAS и сообщить об ошибке в каталоге."),
        ("Contact us", "Contact the OMA VERSTAS team or report a catalogue error."),
    ),
    "support-project": (
        ("Поддержать проект", "Как поддержать развитие каталога масштабных моделей OMA VERSTAS."),
        ("Support the project", "Help us expand the OMA VERSTAS catalogue of scale model cars."),
    ),
    "terms": (
        (
            "Пользовательское соглашение",
            "Правила использования каталога и личной коллекции OMA VERSTAS.",
        ),
        ("Terms of Use", "Terms for using the OMA VERSTAS catalogue and personal collections."),
    ),
    "privacy-policy": (
        (
            "Политика обработки персональных данных",
            "Как OMA VERSTAS обрабатывает и защищает данные пользователей.",
        ),
        ("Privacy Policy", "How OMA VERSTAS handles and protects personal data."),
    ),
    "catalogue/sections/saratov-lineage": (
        (
            "Саратовская линия",
            "Масштабные модели из Саратова и Маркса. Поколения, отличия выпусков, расцветки и варианты упаковки.",
        ),
        (
            "Saratov line",
            "Diecast models from Saratov and Marks. Compare generations, colours, packaging and production details.",
        ),
    ),
    "catalogue/sections/soviet-factory-models": (
        (
            "Советские заводские модели",
            "Масштабные модели автомобилей СССР по заводам и производственным объединениям.",
        ),
        (
            "Soviet factory models",
            "Browse Soviet scale models by factory and production association.",
        ),
    ),
    "catalogue/sections/nash-avtoprom": (
        (
            "Наш автопром",
            "Каталог масштабных моделей «Наш автопром». Модели автомобилей, исполнения и номера выпусков.",
        ),
        ("Nash Avtoprom", "Explore the Nash Avtoprom model car catalogue by vehicle and release."),
    ),
}
_PATH = re.compile(r"catalogue/(items|series|manufacturers)/([0-9a-f-]{36})(/guide)?")
_PUBLIC = (
    Item.editorial_state == "published",
    Item.merged_into_id.is_(None),
    Maker.editorial_state == "published",
)
_IMAGE_PREFIX = ORIGIN + "/api/v1/seo/images/"


def _short(text: str, limit: int = 170) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0].rstrip(",.:;") + "…"


def _label(row: Maker | Series, lang: Language) -> str:
    return (row.display_name_ru if lang == "ru" else row.display_name_en) or row.name


@dataclass(frozen=True, slots=True)
class Page:
    title: str
    description: str
    image: str = PREVIEW

    def head(self, lang: Language, path: str) -> str:
        # Only known, normalized paths get here, never a request host, query or fragment.
        title, description = escape(self.title), escape(self.description)
        url = f"{ORIGIN}/{lang}/{path}"
        locale, alternate = ("ru_RU", "en_US") if lang == "ru" else ("en_US", "ru_RU")
        image_type = "image/png" if self.image == PREVIEW else "image/webp"
        return (
            f"<title>{title}</title>"
            f'<meta name="description" content="{description}" />'
            f'<link rel="canonical" href="{url}" />'
            f'<link rel="alternate" hreflang="ru" href="{ORIGIN}/ru/{path}" />'
            f'<link rel="alternate" hreflang="en" href="{ORIGIN}/en/{path}" />'
            f'<meta property="og:url" content="{url}" />'
            f'<meta property="og:locale" content="{locale}" />'
            f'<meta property="og:locale:alternate" content="{alternate}" />'
            '<meta property="og:site_name" content="OMA VERSTAS" />'
            '<meta property="og:type" content="website" />'
            f'<meta property="og:title" content="{title}" />'
            f'<meta property="og:description" content="{description}" />'
            f'<meta property="og:image" content="{self.image}" />'
            f'<meta property="og:image:secure_url" content="{self.image}" />'
            f'<meta property="og:image:type" content="{image_type}" />'
            f'<meta property="og:image:alt" content="{title}" />'
            '<meta name="twitter:card" content="summary_large_image" />'
            f'<meta name="twitter:title" content="{title}" />'
            f'<meta name="twitter:description" content="{description}" />'
            f'<meta name="twitter:image" content="{self.image}" />'
            f'<meta name="twitter:image:alt" content="{title}" />'
        )


async def _illustrations(
    db: AsyncSession,
    storage: ObjectStorage,
    ids: list[UUID],
) -> dict[UUID, CatalogueMediaDerivative]:
    # Reuse the public gallery's exact publication, revocation and rendition checks.
    rows = await approved_primary_rows(
        db, ids, derivative_kind="gallery", zoom_keys=CatalogueZoomKeys(storage)
    )
    return {
        item_id: derivative
        for item_id, (media, derivative) in rows.items()
        if media.content_kind == "prototype_illustration"
        and not media.attribution_required
        and derivative.kind in ("thumbnail", "gallery")
        and derivative.media_type == "image/webp"
        and derivative.storage_key.startswith(
            ("catalogue-media/derivatives/", "catalogue-media/renditions/v1/")
        )
    }


def _model(
    item: Item,
    maker: Maker,
    series: Series | None,
    scale: Scale | None,
    lang: Language,
    settings: Settings,
    guide_page: bool,
    illustrated: bool,
) -> Page | None:
    ru = lang == "ru"
    name = catalogue_item_display_name(item, lang)
    guide = guide_for_item(settings, item, lang)
    brand = saratov_label(lang) if guide else _label(maker, lang)
    details = [name]
    if guide:
        details.append(guide.number)
    if scale:
        details.append(scale.display_name)
    details.append(brand)
    if series and series.editorial_state == "published" and not series.is_navigation_container:
        details.append(_label(series, lang))
    if item.issue_number:
        details.append(("выпуск №" if ru else "issue ") + item.issue_number)
    elif item.article_number and not guide:
        details.append(item.article_number)
    identity = " · ".join(dict.fromkeys(details))
    if guide_page:
        if not guide:
            return None
        title = f"{name} {guide.number} — " + (
            "как отличить выпуски" if ru else "identification guide"
        )
        description = guide.description or identity
    else:
        title = identity
        if guide:
            versions = ", ".join(
                dict.fromkeys(opt.name.split(",")[0] for opt in guide.options if opt.name)
            )
            description = (
                identity
                + (". Исполнения модели — " if ru else ". Versions include ")
                + versions
                + "."
                if versions
                else identity
            )
        else:
            description = (
                f"Масштабная модель {identity}. Сведения о выпуске в каталоге OMA VERSTAS."
                if ru
                else f"Scale model {identity}. Release details in the OMA VERSTAS catalogue."
            )
    image = f"{_IMAGE_PREFIX}{item.id}.webp" if illustrated else PREVIEW
    return Page(_short(title, 120) + " — OMA VERSTAS", _short(description), image)


async def _page(
    db: AsyncSession, storage: ObjectStorage, settings: Settings, lang: Language, path: str
) -> Page | None:
    if path in STATIC:
        title, description = STATIC[path][0 if lang == "ru" else 1]
        return Page(f"{title} — OMA VERSTAS", description)
    match = _PATH.fullmatch(path)
    if not match:
        return None
    kind, identifier, guide_path = match.groups()
    try:
        key = UUID(identifier)
    except ValueError:
        return None
    if str(key) != identifier or (guide_path and kind != "items"):
        return None
    if kind == "items":
        row = (
            await db.execute(
                select(Item, Maker, Series, Scale)
                .join(Maker, Maker.id == Item.manufacturer_id)
                .outerjoin(Series, Series.id == Item.series_id)
                .outerjoin(Scale, Scale.id == Item.scale_id)
                .where(Item.id == key, *_PUBLIC)
            )
        ).one_or_none()
        if row is None:
            return None
        return _model(
            row[0],
            row[1],
            row[2],
            row[3],
            lang,
            settings,
            bool(guide_path),
            key in await _illustrations(db, storage, [key]),
        )
    if kind == "series":
        pair = (
            await db.execute(
                select(Series, Maker)
                .join(Maker)
                .where(
                    Series.id == key,
                    Series.editorial_state == "published",
                    Series.is_navigation_container.is_(False),
                    Maker.editorial_state == "published",
                )
            )
        ).one_or_none()
        if pair is None:
            return None
        series, maker = pair
        label = f"{_label(series, lang)} · {_label(maker, lang)}"
        description = series.description_ru if lang == "ru" else series.description_en
    else:
        maker = await db.scalar(
            select(Maker).where(Maker.id == key, Maker.editorial_state == "published")
        )
        if maker is None:
            return None
        label = _label(maker, lang)
        description = maker.description_ru if lang == "ru" else maker.description_en
    fallback = (
        f"Масштабные модели {label} в каталоге OMA VERSTAS."
        if lang == "ru"
        else f"Scale models from {label} in the OMA VERSTAS catalogue."
    )
    return Page(
        f"{label} — OMA VERSTAS", _short(_public_taxonomy_description(description) or fallback)
    )


@router.get("/head/{lang}/{path:path}", response_class=HTMLResponse)
async def page_head(
    request: Request, session: DBSession, storage: Storage, lang: Language, path: str
) -> HTMLResponse:
    page = await _page(session, storage, request.app.state.settings, lang, path)
    return HTMLResponse(
        page.head(lang, path) if page else HIDDEN, headers={"X-Robots-Tag": "noindex"}
    )


@router.get("/page/{lang}/{path:path}")
async def page_summary(
    request: Request, session: DBSession, storage: Storage, lang: Language, path: str
) -> Page:
    page = await _page(session, storage, request.app.state.settings, lang, path)
    if not page:
        raise HTTPException(404)
    return page


@router.api_route("/images/{item_id}.webp", methods=["GET", "HEAD"])
async def illustration(session: DBSession, storage: Storage, item_id: UUID) -> Response:
    derivative = (await _illustrations(session, storage, [item_id])).get(item_id)
    if not derivative:
        raise HTTPException(404)
    try:
        data = await storage.get(key=derivative.storage_key)
    except StorageError as exc:
        raise HTTPException(503) from exc
    if len(data) != derivative.byte_size or not data.startswith(b"RIFF") or data[8:12] != b"WEBP":
        raise HTTPException(503)
    return Response(data, media_type="image/webp", headers={"Cache-Control": "public, max-age=60"})


async def _routes(
    db: AsyncSession,
    storage: ObjectStorage,
    settings: Settings,
) -> list[tuple[str, bool]]:
    """Only public canonical paths. A collection, query or private image cannot enter this list."""
    routes = [(path, False) for path in ("", "catalogue", *STATIC)]
    rows = (
        await db.execute(
            select(Item.id, Item.manufacturer_id, Item.id.in_(public_saratov_item_ids()))
            .join(Maker)
            .where(*_PUBLIC)
            .order_by(Item.id)
        )
    ).all()
    all_ids = {row[0] for row in rows}
    line = {row[0] for row in rows if row[2]}
    by_maker: dict[UUID, set[UUID]] = defaultdict(set)
    for item_id, maker_id, _ in rows:
        by_maker[maker_id].add(item_id)
    for maker_id, related in (await verified_production_pairs(db)).items():
        by_maker[maker_id].update(related & all_ids)
    # Mirror the manufacturer's Angular redirect for Saratov-only makers.
    makers = await db.execute(
        select(Maker.id, _published_manufacturer_navigation_child(Maker.id))
        .where(Maker.editorial_state == "published")
        .order_by(Maker.id)
    )
    for maker_id, child in makers:
        if child or not by_maker[maker_id] or by_maker[maker_id] - line:
            routes.append((f"catalogue/manufacturers/{maker_id}", False))
    series = await db.scalars(
        select(Series.id)
        .join(Maker)
        .where(
            Series.editorial_state == "published",
            Series.is_navigation_container.is_(False),
            Maker.editorial_state == "published",
        )
        .order_by(Series.id)
    )
    routes.extend((f"catalogue/series/{key}", False) for key in series)
    for start in range(0, len(rows), 512):
        ids = [row[0] for row in rows[start : start + 512]]
        images = await _illustrations(db, storage, ids)
        for key in ids:
            routes.append((f"catalogue/items/{key}", key in images))
            if pilot_for_item(settings, key):
                routes.append((f"catalogue/items/{key}/guide", False))
    return routes


def _urlset(rows: list[tuple[str, bool]]) -> bytes:
    # Path components are fixed slugs and canonical UUIDs, never imported free text.
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml" '
        'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">',
    ]
    for path, has_image in rows:
        variants = [(language, f"{ORIGIN}/{language}/{path}") for language in ("ru", "en")]
        if not path:
            variants.append(("x-default", ORIGIN + "/"))
        alternatives = "".join(
            f'<xhtml:link rel="alternate" hreflang="{lang}" href="{url}" />'
            for lang, url in variants
        )
        image = ""
        if has_image:
            src = _IMAGE_PREFIX + path.rsplit("/", 1)[1] + ".webp"
            image = f"<image:image><image:loc>{src}</image:loc></image:image>"
        parts.extend(f"<url><loc>{url}</loc>{alternatives}{image}</url>" for _, url in variants)
    parts.append("</urlset>")
    return "\n".join(parts).encode()


def _maps(rows: list[tuple[str, bool]]) -> tuple[bytes, ...]:
    # Stay below both Google limits (50k URLs, 50 MiB) even for two locales.
    step = 20000
    pages = tuple(_urlset(rows[i : i + step]) for i in range(0, len(rows), step))
    if len(pages) == 1:
        return pages
    parts = "".join(
        f"<sitemap><loc>{ORIGIN}/sitemap-{i}.xml</loc></sitemap>" for i in range(1, len(pages) + 1)
    )
    return (
        (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            f"{parts}</sitemapindex>"
        ).encode(),
        *pages,
    )


class SitemapCache:
    """One bounded-lived snapshot per API process. No DB work on cache hits."""

    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.until: float = 0
        self.maps: tuple[bytes, ...] = ()

    async def get(
        self, db: AsyncSession, storage: ObjectStorage, settings: Settings
    ) -> tuple[bytes, ...]:
        async with self.lock:
            if monotonic() >= self.until:
                self.maps = _maps(await _routes(db, storage, settings))
                self.until = monotonic() + 300
            return self.maps


@router.api_route("/sitemap.xml", methods=["GET", "HEAD"])
@router.api_route("/sitemap-{number}.xml", methods=["GET", "HEAD"])
async def sitemap(
    request: Request, session: DBSession, storage: Storage, number: int = 0
) -> Response:
    cache: SitemapCache = request.app.state.sitemap
    maps = await cache.get(session, storage, request.app.state.settings)
    if "number" not in request.path_params:
        number = 0
    elif number < 1 or number >= len(maps):
        raise HTTPException(404)
    return Response(
        maps[number], media_type="application/xml", headers={"Cache-Control": "public, max-age=60"}
    )
