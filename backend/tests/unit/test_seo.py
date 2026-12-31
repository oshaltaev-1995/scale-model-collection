"""Public search metadata, stable previews and localized sitemap boundaries."""

from unittest.mock import AsyncMock
from uuid import UUID
from xml.etree import ElementTree

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from tests.conftest import StubDatabase

from scale_model_collection.api import seo
from scale_model_collection.config import Settings
from scale_model_collection.database import database_session
from scale_model_collection.factory import create_app
from scale_model_collection.models import (
    CatalogueItem,
    CatalogueManufacturer,
    CatalogueMedia,
    CatalogueMediaDerivative,
)
from scale_model_collection.storage import UnavailableStorage

ITEM_ID = UUID("3aed2932-abcf-4024-9c92-7ea9457eac96")
ITEM_PATH = f"catalogue/items/{ITEM_ID}"
URL = "https://omaverstas.com"
API = "/api/v1/seo"


def test_title_escapes_catalogue_text_and_never_uses_query_parameters() -> None:
    page = seo.Page('A & "B" </title>', '<a href="example">test</a>')
    html = page.head("ru", ITEM_PATH)
    assert "A &amp; &quot;B&quot; &lt;/title&gt;" in html
    assert "<a href" not in html and "example" in html
    assert f'rel="canonical" href="{URL}/ru/{ITEM_PATH}"' in html
    for lang in ("ru", "en"):
        assert f'hreflang="{lang}" href="{URL}/{lang}/{ITEM_PATH}"' in html
    assert 'property="og:locale" content="ru_RU"' in html


def test_model_summary_respects_published_guide_flag_and_locale(settings: Settings) -> None:
    item = CatalogueItem(id=ITEM_ID, name="Model", display_name_ru="Модель", article_number="A2")
    maker = CatalogueManufacturer(name="Radon", display_name_ru="Радон")
    assert seo._model(item, maker, None, None, "ru", settings, True, True) is None
    ru = seo._model(item, maker, None, None, "ru", settings, False, True)
    en = seo._model(item, maker, None, None, "en", settings, False, False)
    assert ru and "Модель" in ru.title and "Радон" in ru.title
    assert ru.image == f"{URL}{API}/images/{ITEM_ID}.webp"
    assert en and "Model" in en.title and "Radon" in en.title
    assert en.image == seo.PREVIEW
    settings.saratov_catalogue_enabled = True
    guide = seo._model(item, maker, None, None, "ru", settings, True, True)
    assert guide and "отличить" in guide.title


async def test_private_and_unknown_paths_never_query_catalogue(settings: Settings) -> None:
    db = AsyncMock(spec=AsyncSession)
    for path in [
        "collections",
        "s/token",
        "login",
        "catalogue/search",
        "catalogue/items/bad-id",
        "account",
        "feed",
        "apps",
        "register",
        "catalogue/series/" + str(ITEM_ID) + "/guide",
    ]:
        assert not await seo._page(db, UnavailableStorage(), settings, "ru", path)
    db.execute.assert_not_awaited()
    db.scalar.assert_not_awaited()


async def test_public_web_endpoints_and_sitemap_cache(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(settings=settings, database=StubDatabase())
    app.dependency_overrides[database_session] = lambda: AsyncMock(spec=AsyncSession)
    routes = AsyncMock(return_value=[("", False), ("catalogue", False), (ITEM_PATH, True)])
    monkeypatch.setattr(seo, "_routes", routes)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        for path in seo.STATIC:
            for lang in ["ru", "en"]:
                response = await client.get(f"{API}/head/{lang}/{path}?token=private")
                assert response.status_code == 200 and "private" not in response.text
                assert f"{URL}/{lang}/{path}" in response.text
                summary = await client.get(f"{API}/page/{lang}/{path}")
                assert summary.status_code == 200 and summary.json()["title"] in response.text
        assert (await client.get(f"{API}/head/ru/s/token")).text == seo.HIDDEN
        assert (await client.get(f"{API}/page/ru/collections")).status_code == 404
        assert (await client.head(f"{API}/sitemap.xml")).status_code == 200
        assert (await client.get(f"{API}/sitemap-1.xml")).status_code == 404
        response = await client.get(f"{API}/sitemap.xml")
        assert response.headers["content-type"] == "application/xml"
        root = ElementTree.fromstring(response.content)  # noqa: S314 - generated test fixture
        assert len(root) == 7
        assert {loc.text for loc in root.findall("./{*}url/{*}loc")} == {
            URL + "/",
            *(
                f"{URL}/{lang}/{path}"
                for lang in ["ru", "en"]
                for path in ["", "catalogue", ITEM_PATH]
            ),
        }
        assert len(root.findall(".//{*}link")) == 17
        images = root.findall(".//{*}image/{*}loc")
        assert len(images) == 2 and all(
            image.text == f"{URL}{API}/images/{ITEM_ID}.webp" for image in images
        )
        routes.assert_awaited_once()


async def test_image_endpoint_only_accepts_public_previews(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(settings=settings, database=StubDatabase())
    app.dependency_overrides[database_session] = lambda: AsyncMock(spec=AsyncSession)
    storage = AsyncMock()
    app.state.storage = storage
    data = b"RIFF1234WEBPtest"
    storage.get.return_value = data
    derivative = CatalogueMediaDerivative(
        kind="gallery",
        storage_key="catalogue-media/derivatives/id/gallery.webp",
        media_type="image/webp",
        byte_size=len(data),
    )
    media = CatalogueMedia(content_kind="prototype_illustration", attribution_required=False)
    approved = AsyncMock(return_value={ITEM_ID: (media, derivative)})
    monkeypatch.setattr(seo, "approved_primary_rows", approved)
    path = f"{API}/images/{ITEM_ID}.webp"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(path)
        assert response.status_code == 200 and response.content == data
        assert response.headers["content-type"] == "image/webp"
        assert (await client.head(path)).status_code == 200
        storage.get.reset_mock()
        media.attribution_required = True
        assert (await client.get(path)).status_code == 404
        media.attribution_required = False
        media.content_kind = "photograph"
        assert (await client.get(path)).status_code == 404
        media.content_kind = "prototype_illustration"
        derivative.kind = "detail"
        assert (await client.get(path)).status_code == 404
        derivative.kind = "gallery"
        derivative.storage_key = "private/original.webp"
        assert (await client.get(path)).status_code == 404
        approved.return_value = {}
        assert (await client.get(path)).status_code == 404
        storage.get.assert_not_awaited()
