from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import pytest

from scale_model_collection.catalogue_ingestion import (
    AdapterUnrecognized,
    CatalogueSourceConfig,
    SourceSnapshot,
    canonical_json_bytes,
)
from scale_model_collection.catalogue_source_adapters import (
    INITIAL_SOURCE_DEFINITIONS,
    AutolegendsUssrAdapter,
    BoundedHttpFetcher,
    DeagostiniBestScheduleAdapter,
    ModelCarsHeritageAdapter,
    NewEraAdapter,
    RudiecastScheduleAdapter,
    ServiceScheduleAdapter,
    _manifest,
)

FIXTURES = Path(__file__).parents[1] / "fixtures" / "catalogue_sources"


def _source(index: int) -> CatalogueSourceConfig:
    value = INITIAL_SOURCE_DEFINITIONS[index]
    return CatalogueSourceConfig(
        id=uuid4(),
        source_key=value.source_key,
        name=value.name,
        source_type=value.source_type,
        adapter_key=value.adapter_key,
        base_url=value.base_url,
        locale=value.locale,
    )


def _snapshot(*pages: tuple[str, str], complete: bool = False) -> SourceSnapshot:
    return SourceSnapshot(
        observed_at=datetime(2026, 9, 1, tzinfo=UTC),
        payload=_manifest([(url, (FIXTURES / filename).read_bytes()) for url, filename in pages]),
        media_type="application/vnd.smc.catalogue-manifest+json",
        complete=complete,
    )


ADAPTER_CASES = (
    (0, AutolegendsUssrAdapter, "autolegends_ussr.html", True),
    (1, ServiceScheduleAdapter, "service.html", True),
    (2, RudiecastScheduleAdapter, "trucks.html", True),
    (3, NewEraAdapter, "new_era.html", True),
    (4, DeagostiniBestScheduleAdapter, "best_incomplete.html", False),
    (5, ModelCarsHeritageAdapter, "nash_avtoprom.html", True),
)


def test_autolegends_parser_preserves_unicode_dates_and_special_identity() -> None:
    source = _source(0)
    adapter = AutolegendsUssrAdapter()
    snapshot = _snapshot((source.base_url or "", "autolegends_ussr.html"), complete=True)

    records = adapter.parse(source, snapshot)

    assert [record.source_record_key for record in records] == [
        "main:1",
        "main:2",
        "special:general:1",
    ]
    assert records[1].facts.name == "ГАЗ-М20 «Победа»"
    assert records[1].facts.release_date is not None
    assert records[1].facts.release_date.value == "2009-02-24"


def test_autolegends_parser_accepts_issue_numbers_above_99() -> None:
    rows = "".join(f"<li>01-01-2020 Модель {issue}</li>" for issue in range(1, 102))
    html = f"<p>Автолегенды СССР</p><p>ENTREGAS: 101</p><ol>{rows}</ol>".encode()
    snapshot = SourceSnapshot(
        datetime(2026, 9, 1, tzinfo=UTC),
        _manifest([(INITIAL_SOURCE_DEFINITIONS[0].base_url, html)]),
        "application/vnd.smc.catalogue-manifest+json",
        True,
    )

    records = AutolegendsUssrAdapter().parse(_source(0), snapshot)

    assert records[99].facts.issue_number == "100"
    assert records[100].facts.issue_number == "101"


def test_trucks_parser_does_not_assume_an_early_50s_terminal_issue() -> None:
    source = _source(2)
    records = RudiecastScheduleAdapter().parse(
        source, _snapshot((source.base_url or "", "trucks.html"))
    )

    assert [record.facts.issue_number for record in records] == ["55", "56"]
    assert records[1].facts.release_date is not None


def test_service_schedule_derives_terminal_issue_and_retains_designations() -> None:
    source = _source(1)
    snapshot = _snapshot((source.base_url or "", "service.html"), complete=True)

    records = ServiceScheduleAdapter().parse(source, snapshot)

    assert [record.facts.issue_number for record in records] == ["1", "2", "3"]
    assert records[0].facts.name == "ГАЗ-12Б ЗИМ Скорая помощь"
    assert records[1].facts.name == "ГАЗ-М21Р «ВОЛГА» ГАИ СССР"
    assert all(record.source_url == source.base_url for record in records)


def test_new_era_and_incomplete_best_fixtures() -> None:
    new_source = _source(3)
    new_rows = NewEraAdapter().parse(
        new_source, _snapshot((new_source.base_url or "", "new_era.html"))
    )
    best_source = _source(4)
    best_rows = DeagostiniBestScheduleAdapter().parse(
        best_source,
        _snapshot((best_source.base_url or "", "best_incomplete.html")),
    )

    assert [row.facts.issue_number for row in new_rows] == ["1", "2"]
    assert [row.facts.issue_number for row in best_rows] == ["1"]


def test_nash_avtoprom_articles_preserve_script_and_leading_zeroes() -> None:
    source = _source(5)
    records = ModelCarsHeritageAdapter().parse(
        source, _snapshot((source.base_url or "", "nash_avtoprom.html"))
    )

    assert records[0].facts.article_number == "H0007А"
    assert records[0].source_url == "https://www.modelcarsheritage.ru/model/nap/h0007.php"
    assert records[1].facts.article_number == "H2701"
    assert records[1].source_url == source.base_url


@pytest.mark.asyncio
async def test_nash_avtoprom_pagination_fails_closed_on_a_missing_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = _source(5)
    base_url = source.base_url or ""
    third_url = "https://www.modelcarsheritage.ru/model/nash-avtoprom3.php"
    pages = {
        base_url: b'<a href="nash-avtoprom3.php">3</a>',
        third_url: b"<html></html>",
    }

    async def fake_get(_fetcher: BoundedHttpFetcher, url: str) -> bytes:
        return pages[url]

    monkeypatch.setattr(BoundedHttpFetcher, "get", fake_get)

    with pytest.raises(AdapterUnrecognized):
        await ModelCarsHeritageAdapter().fetch(source)


@pytest.mark.parametrize(("source_index", "adapter_type", "_fixture", "_complete"), ADAPTER_CASES)
def test_structural_drift_is_a_sanitized_failure(
    source_index: int,
    adapter_type: type[
        AutolegendsUssrAdapter
        | ServiceScheduleAdapter
        | RudiecastScheduleAdapter
        | NewEraAdapter
        | DeagostiniBestScheduleAdapter
        | ModelCarsHeritageAdapter
    ],
    _fixture: str,
    _complete: bool,
) -> None:
    source = _source(source_index)
    snapshot = SourceSnapshot(
        datetime(2026, 9, 1, tzinfo=UTC),
        _manifest(
            [(source.base_url or "", b"<html><table><tr><td>changed</td></tr></table></html>")]
        ),
        "application/vnd.smc.catalogue-manifest+json",
        False,
    )

    with pytest.raises(AdapterUnrecognized):
        adapter_type().parse(source, snapshot)


@pytest.mark.parametrize(
    "url",
    [
        "http://example.test/catalogue",
        "https://user:password@example.test/catalogue",
        "https://attacker.test/catalogue",
        "https://example.test/private",
        "https://example.test/catalogue?next=https://attacker.test",
        "https://example.test/catalogue#fragment",
    ],
)
def test_bounded_fetcher_rejects_urls_outside_exact_allowlist(url: str) -> None:
    fetcher = BoundedHttpFetcher(
        allowed_host="example.test", allowed_path=__import__("re").compile(r"/catalogue")
    )

    with pytest.raises(AdapterUnrecognized):
        fetcher.validate_url(url)


@pytest.mark.parametrize(("source_index", "adapter_type", "fixture", "complete"), ADAPTER_CASES)
def test_common_adapter_contract_is_deterministic_and_minimal(
    source_index: int,
    adapter_type: type[
        AutolegendsUssrAdapter
        | ServiceScheduleAdapter
        | RudiecastScheduleAdapter
        | NewEraAdapter
        | DeagostiniBestScheduleAdapter
        | ModelCarsHeritageAdapter
    ],
    fixture: str,
    complete: bool,
) -> None:
    source = _source(source_index)
    snapshot = _snapshot((source.base_url or "", fixture), complete=complete)
    adapter = adapter_type()

    first_rows = adapter.parse(source, snapshot)
    second_rows = adapter.parse(source, snapshot)
    first = canonical_json_bytes([row.model_dump(mode="json") for row in first_rows])
    second = canonical_json_bytes([row.model_dump(mode="json") for row in second_rows])

    assert first == second
    assert adapter.parser_version and adapter.parser_version != "application-version"
    assert snapshot.complete is complete
    assert len({row.source_record_key for row in first_rows}) == len(first_rows)
    assert any("А" <= letter <= "я" for row in first_rows for letter in row.facts.name)
    assert all(urlsplit(row.source_url).scheme == "https" for row in first_rows)
    assert all(len(canonical_json_bytes(row.raw_payload)) < 2_048 for row in first_rows)
    forbidden = {"description", "editorial", "image", "photo", "html", "article_body"}
    assert all(forbidden.isdisjoint(row.raw_payload) for row in first_rows)
