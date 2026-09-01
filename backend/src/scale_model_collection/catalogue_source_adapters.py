"""Bounded live adapters for the initial P3.2b Catalogue sources."""

from __future__ import annotations

import base64
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup, Tag

from scale_model_collection.catalogue_ingestion import (
    AdapterParseFailed,
    AdapterUnavailable,
    AdapterUnrecognized,
    CatalogueSourceAdapter,
    CatalogueSourceConfig,
    CatalogueSourceFacts,
    CatalogueSourceRecordInput,
    SourceReleaseDateInput,
    SourceSnapshot,
    canonical_json_bytes,
)

_USER_AGENT = "ScaleModelCollection-Catalogue/0.1 (+source-metadata-ingestion)"
_MAX_PAGE_BYTES = 2 * 1024 * 1024
_MAX_SNAPSHOT_BYTES = 10 * 1024 * 1024
_MAX_REDIRECTS = 3
_MAX_PAGES = 30
_DATE = re.compile(r"^(\d{2})[.\-/_](\d{2})[.\-/_](\d{2}|\d{4})$")
_ISSUE_NAME = re.compile(r"^(\d+)\.\s*(.+)$", re.S)


@dataclass(frozen=True)
class InitialSourceDefinition:
    source_key: str
    name: str
    source_type: str
    adapter_key: str
    base_url: str
    locale: str


INITIAL_SOURCE_DEFINITIONS: tuple[InitialSourceDefinition, ...] = (
    InitialSourceDefinition(
        "deagostini.autolegends-ussr",
        "Автолегенды СССР — Colecciones Chéveres release index",
        "publication_list",
        "coleccionescheveres.autolegends-ussr",
        "https://coleccionescheveres.blogspot.com/2018/11/cars-cccp143-ru.html",
        "es",
    ),
    InitialSourceDefinition(
        "deagostini.car-in-service",
        "Автомобиль на службе — Rudic completed issue index",
        "publication_list",
        "rudic.car-in-service",
        "https://hobby.rudic.ru/page/avtomobil-na-sluzhbe",
        "ru",
    ),
    InitialSourceDefinition(
        "deagostini.autolegends-trucks",
        "Автолегенды СССР. Грузовики — Diecast43 historical schedule",
        "publication_list",
        "rudiecast.deagostini-schedules",
        "https://rudiecast.wordpress.com/2017/04/05/grafik-avtolegendy-diecast43/",
        "ru",
    ),
    InitialSourceDefinition(
        "deagostini.new-era",
        "Автолегенды. Новая эпоха — Colecciones Chéveres release index",
        "publication_list",
        "coleccionescheveres.new-era",
        "https://coleccionescheveres.blogspot.com/2021/09/"
        "autolegends-nueva-era-143-deagostini.html",
        "es",
    ),
    InitialSourceDefinition(
        "deagostini.autolegends-best",
        "Автолегенды СССР. Лучшее — official DeAgostini schedule",
        "publication_list",
        "deagostini.best-schedule",
        "https://cars.deagostini.ru/ussr-best-grafik",
        "ru",
    ),
    InitialSourceDefinition(
        "nash-avtoprom.catalogue",
        "Наш Автопром — Model Cars Heritage catalogue",
        "manufacturer_catalogue",
        "modelcarsheritage.initial-catalogues",
        "https://www.modelcarsheritage.ru/model/nash-avtoprom.php",
        "ru",
    ),
)


def _clean(value: str) -> str:
    return " ".join(value.replace("\xa0", " ").split())


def _exact_date(value: str) -> SourceReleaseDateInput | None:
    cleaned = _clean(value)
    match = _DATE.fullmatch(cleaned)
    if match is None:
        return None
    day, month, year = match.groups()
    if len(year) == 2:
        year = f"20{year}"
    try:
        parsed = datetime.strptime(f"{day}.{month}.{year}", "%d.%m.%Y").date()
    except ValueError:
        return None
    return SourceReleaseDateInput(value=parsed.isoformat(), precision="exact_day")


def _manifest(pages: Sequence[tuple[str, bytes]]) -> bytes:
    return canonical_json_bytes(
        {
            "pages": [
                {"url": url, "content_base64": base64.b64encode(content).decode("ascii")}
                for url, content in pages
            ]
        }
    )


def _manifest_pages(snapshot: SourceSnapshot) -> list[tuple[str, bytes]]:
    try:
        import json

        value = json.loads(snapshot.payload)
        rows = value["pages"]
        if not isinstance(rows, list) or not rows:
            raise TypeError
        pages: list[tuple[str, bytes]] = []
        for row in rows:
            if not isinstance(row, dict):
                raise TypeError
            url = row["url"]
            content = row["content_base64"]
            if not isinstance(url, str) or not isinstance(content, str):
                raise TypeError
            pages.append((url, base64.b64decode(content, validate=True)))
        return pages
    except (KeyError, TypeError, ValueError) as exc:
        raise AdapterParseFailed from exc


def _table_headers(table: Tag) -> set[str]:
    row = table.find("tr")
    if not isinstance(row, Tag):
        return set()
    return {_clean(cell.get_text(" ", strip=True)) for cell in row.find_all(["th", "td"])}


class BoundedHttpFetcher:
    """Small fixed-source HTTP reader; it is intentionally not a general crawler."""

    def __init__(self, *, allowed_host: str, allowed_path: re.Pattern[str]) -> None:
        self.allowed_host = allowed_host
        self.allowed_path = allowed_path

    def validate_url(self, url: str) -> None:
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or parsed.hostname != self.allowed_host
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port not in (None, 443)
            or bool(parsed.query)
            or bool(parsed.fragment)
            or not self.allowed_path.fullmatch(parsed.path)
        ):
            raise AdapterUnrecognized

    async def get(self, url: str) -> bytes:
        self.validate_url(url)
        timeout = httpx.Timeout(20.0, connect=8.0, read=20.0, write=8.0, pool=8.0)
        try:
            async with httpx.AsyncClient(
                headers={"User-Agent": _USER_AGENT, "Accept": "text/html"},
                timeout=timeout,
                follow_redirects=True,
                max_redirects=_MAX_REDIRECTS,
            ) as client:
                async with client.stream("GET", url) as response:
                    for prior in response.history:
                        self.validate_url(str(prior.url))
                    self.validate_url(str(response.url))
                    if response.status_code >= 500:
                        raise AdapterUnavailable
                    if response.status_code != 200:
                        raise AdapterUnrecognized
                    media_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
                    if media_type not in {"text/html", "application/xhtml+xml"}:
                        raise AdapterUnrecognized
                    chunks: list[bytes] = []
                    size = 0
                    async for chunk in response.aiter_bytes():
                        size += len(chunk)
                        if size > _MAX_PAGE_BYTES:
                            raise AdapterUnrecognized
                        chunks.append(chunk)
                    return b"".join(chunks)
        except AdapterUnavailable:
            raise
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise AdapterUnavailable from exc
        except (httpx.TooManyRedirects, httpx.HTTPError) as exc:
            raise AdapterUnrecognized from exc


def _publication_record(
    *,
    key: str,
    issue: str,
    name: str,
    series: str,
    source_url: str,
    colour: str | None = None,
    release_date: SourceReleaseDateInput | None = None,
    raw: dict[str, object] | None = None,
) -> CatalogueSourceRecordInput:
    payload: dict[str, object] = {"issue": issue, "name": name}
    if colour:
        payload["colour"] = colour
    if release_date:
        payload["release_date"] = release_date.value
    payload.update(raw or {})
    return CatalogueSourceRecordInput(
        source_record_key=key,
        identity_kind="series_issue",
        identity_stability="stable",
        external_key=issue,
        source_url=source_url,
        raw_payload=payload,
        facts=CatalogueSourceFacts(
            manufacturer="DeAgostini",
            series=series,
            scale="1:43",
            name=name,
            issue_number=issue,
            colour_name=colour,
            release_date=release_date,
        ),
    )


class RudiecastScheduleAdapter:
    adapter_key = "rudiecast.deagostini-schedules"
    parser_version = "rudiecast-schedules-1"
    _url = INITIAL_SOURCE_DEFINITIONS[2].base_url

    async def fetch(self, source: CatalogueSourceConfig) -> SourceSnapshot:
        if source.source_key != "deagostini.autolegends-trucks" or source.base_url != self._url:
            raise AdapterUnrecognized
        fetcher = BoundedHttpFetcher(
            allowed_host="rudiecast.wordpress.com",
            allowed_path=re.compile(r"/2017/04/05/grafik-avtolegendy-diecast43/?"),
        )
        content = await fetcher.get(self._url)
        return SourceSnapshot(
            observed_at=datetime.now(UTC),
            payload=_manifest([(self._url, content)]),
            media_type="application/vnd.smc.catalogue-manifest+json",
            complete=True,
        )

    def parse(
        self, source: CatalogueSourceConfig, snapshot: SourceSnapshot
    ) -> Sequence[CatalogueSourceRecordInput]:
        url, content = _manifest_pages(snapshot)[0]
        soup = BeautifulSoup(content, "html.parser")
        tables = soup.find_all("table")
        if source.source_key != "deagostini.autolegends-trucks":
            raise AdapterUnrecognized
        table_index = 1
        if table_index >= len(tables):
            raise AdapterUnrecognized
        series = "Автолегенды СССР. Грузовики"
        records: list[CatalogueSourceRecordInput] = []
        special_counts: dict[str, int] = {}
        for row in tables[table_index].find_all("tr")[1:]:
            cells = [_clean(cell.get_text(" ", strip=True)) for cell in row.find_all(["th", "td"])]
            if not cells or not cells[0]:
                continue
            match = _ISSUE_NAME.fullmatch(cells[0])
            if match is not None:
                issue, name = match.groups()
                colour = None
                release = _exact_date(cells[2]) if len(cells) > 2 else None
                records.append(
                    _publication_record(
                        key=f"main:{issue}",
                        issue=issue,
                        name=name,
                        series=series,
                        source_url=url,
                        colour=colour or None,
                        release_date=release,
                    )
                )
                continue
        del special_counts
        if not records:
            raise AdapterUnrecognized
        return records


class AutolegendsUssrAdapter:
    adapter_key = "coleccionescheveres.autolegends-ussr"
    parser_version = "coleccionescheveres-autolegends-ussr-1"
    _url = INITIAL_SOURCE_DEFINITIONS[0].base_url

    async def fetch(self, source: CatalogueSourceConfig) -> SourceSnapshot:
        if source.source_key != "deagostini.autolegends-ussr" or source.base_url != self._url:
            raise AdapterUnrecognized
        fetcher = BoundedHttpFetcher(
            allowed_host="coleccionescheveres.blogspot.com",
            allowed_path=re.compile(r"/2018/11/cars-cccp143-ru\.html"),
        )
        content = await fetcher.get(self._url)
        soup = BeautifulSoup(content, "html.parser")
        text = _clean(soup.get_text(" ", strip=True))
        complete = re.search(r"ENTREGAS:\s*\d+", text, re.IGNORECASE) is not None
        return SourceSnapshot(
            observed_at=datetime.now(UTC),
            payload=_manifest([(self._url, content)]),
            media_type="application/vnd.smc.catalogue-manifest+json",
            complete=complete,
            warnings=() if complete else ({"code": "source-completeness-unproven"},),
        )

    def parse(
        self, _source: CatalogueSourceConfig, snapshot: SourceSnapshot
    ) -> Sequence[CatalogueSourceRecordInput]:
        url, content = _manifest_pages(snapshot)[0]
        soup = BeautifulSoup(content, "html.parser")
        page_text = _clean(soup.get_text(" ", strip=True))
        declared_match = re.search(r"ENTREGAS:\s*(\d+)", page_text, re.IGNORECASE)
        if "Автолегенды СССР" not in page_text or declared_match is None:
            raise AdapterUnrecognized
        declared_count = int(declared_match.group(1))

        main_rows: dict[int, tuple[str, str]] = {}
        special_groups: list[list[tuple[str, str]]] = []
        for ordered_list in soup.find_all("ol"):
            date_rows: list[tuple[str, str]] = []
            for item in ordered_list.find_all("li", recursive=False):
                text = _clean(item.get_text(" ", strip=True))
                match = re.match(r"^(\d{2}[.\-/_]\d{2}[.\-/_](?:\d{2}|\d{4}))\s+(.+)$", text)
                if match is not None and _exact_date(match.group(1)) is not None:
                    date_rows.append((match.group(1), match.group(2)))
            if not date_rows:
                continue
            start_value = ordered_list.get("start")
            if isinstance(start_value, str) and start_value.isdigit():
                start = int(start_value)
                for offset, row in enumerate(date_rows):
                    main_rows[start + offset] = row
            elif not main_rows and len(date_rows) >= 10:
                for offset, row in enumerate(date_rows, start=1):
                    main_rows[offset] = row
            else:
                special_groups.append(date_rows)

        expected = list(range(1, declared_count + 1))
        if sorted(main_rows) != expected:
            raise AdapterUnrecognized
        records = [
            _publication_record(
                key=f"main:{issue}",
                issue=str(issue),
                name=main_rows[issue][1],
                series="Автолегенды СССР",
                source_url=url,
                release_date=_exact_date(main_rows[issue][0]),
            )
            for issue in expected
        ]
        special_kinds = ("general", "sport", "police", "taxi")
        for group_index, rows in enumerate(special_groups):
            kind = (
                special_kinds[group_index]
                if group_index < len(special_kinds)
                else f"group-{group_index + 1}"
            )
            for issue, (date_text, name) in enumerate(rows, start=1):
                records.append(
                    _publication_record(
                        key=f"special:{kind}:{issue}",
                        issue=f"Special {kind} {issue}",
                        name=name,
                        series="Автолегенды СССР",
                        source_url=url,
                        release_date=_exact_date(date_text),
                        raw={"special_kind": kind},
                    )
                )
        return records


class ServiceScheduleAdapter:
    adapter_key = "rudic.car-in-service"
    parser_version = "rudic-car-in-service-1"
    _url = INITIAL_SOURCE_DEFINITIONS[1].base_url

    async def fetch(self, source: CatalogueSourceConfig) -> SourceSnapshot:
        if source.source_key != "deagostini.car-in-service" or source.base_url != self._url:
            raise AdapterUnrecognized
        fetcher = BoundedHttpFetcher(
            allowed_host="hobby.rudic.ru",
            allowed_path=re.compile(r"/page/avtomobil-na-sluzhbe"),
        )
        content = await fetcher.get(self._url)
        soup = BeautifulSoup(content, "html.parser")
        text = _clean(soup.get_text(" ", strip=True))
        complete = (
            re.search(r"Выпуск\s+1[–-]\d+", text, re.IGNORECASE) is not None
            and "Серия завершена" in text
        )
        return SourceSnapshot(
            observed_at=datetime.now(UTC),
            payload=_manifest([(self._url, content)]),
            media_type="application/vnd.smc.catalogue-manifest+json",
            complete=complete,
            warnings=() if complete else ({"code": "source-completeness-unproven"},),
        )

    def parse(
        self, _source: CatalogueSourceConfig, snapshot: SourceSnapshot
    ) -> Sequence[CatalogueSourceRecordInput]:
        url, content = _manifest_pages(snapshot)[0]
        soup = BeautifulSoup(content, "html.parser")
        page_text = _clean(soup.get_text(" ", strip=True))
        terminal_match = re.search(r"Выпуск\s+1[–-](\d+)", page_text, re.IGNORECASE)
        if "Автомобиль на службе" not in page_text or terminal_match is None:
            raise AdapterUnrecognized
        terminal_issue = int(terminal_match.group(1))
        observed: dict[int, str] = {}
        for element in soup.find_all(["p", "a"]):
            text = _clean(
                " ".join(str(value) for value in element.find_all(string=True, recursive=False))
            )
            match = re.fullmatch(r"№\s*(\d+)\s+(.+)", text)
            if match is None:
                continue
            issue = int(match.group(1))
            name = match.group(2)
            prior = observed.get(issue)
            if prior is not None and prior != name:
                raise AdapterUnrecognized
            observed[issue] = name
        expected = list(range(1, terminal_issue + 1))
        if snapshot.complete and sorted(observed) != expected:
            raise AdapterUnrecognized
        if not observed:
            raise AdapterUnrecognized
        return [
            _publication_record(
                key=f"main:{issue}",
                issue=str(issue),
                name=observed[issue],
                series="Автомобиль на службе",
                source_url=url,
            )
            for issue in sorted(observed)
        ]


class ModelCarsHeritageAdapter:
    adapter_key = "modelcarsheritage.initial-catalogues"
    parser_version = "modelcarsheritage-initial-1"

    @staticmethod
    def _source_pattern(source: CatalogueSourceConfig) -> tuple[re.Pattern[str], str]:
        if source.source_key == "nash-avtoprom.catalogue":
            return re.compile(r"/model/nash-avtoprom\d*\.php"), "nash-avtoprom"
        raise AdapterUnrecognized

    async def fetch(self, source: CatalogueSourceConfig) -> SourceSnapshot:
        if source.base_url is None:
            raise AdapterUnrecognized
        path_pattern, stem = self._source_pattern(source)
        fetcher = BoundedHttpFetcher(
            allowed_host="www.modelcarsheritage.ru", allowed_path=path_pattern
        )
        page_link = re.compile(rf"{re.escape(stem)}(?:\d+)?\.php$")
        pending = {source.base_url}
        fetched: dict[str, bytes] = {}
        while pending:
            current = min(pending)
            pending.remove(current)
            if current in fetched:
                continue
            content = await fetcher.get(current)
            fetched[current] = content
            soup = BeautifulSoup(content, "html.parser")
            for link in soup.find_all("a", href=True):
                href = str(link["href"])
                if not page_link.search(href):
                    continue
                candidate = urljoin(current, href)
                try:
                    fetcher.validate_url(candidate)
                except AdapterUnrecognized:
                    continue
                candidate_parts = urlsplit(candidate)
                canonical = f"https://{candidate_parts.hostname}{candidate_parts.path}"
                if canonical not in fetched:
                    pending.add(canonical)
            if len(fetched) + len(pending) > _MAX_PAGES:
                raise AdapterUnrecognized

        page_numbers: dict[int, str] = {}
        for url in fetched:
            filename = urlsplit(url).path.rsplit("/", 1)[-1]
            match = re.fullmatch(rf"{re.escape(stem)}(\d*)\.php", filename)
            if match is None:
                raise AdapterUnrecognized
            number = int(match.group(1) or "1")
            if number < 1 or number in page_numbers:
                raise AdapterUnrecognized
            page_numbers[number] = url
        if sorted(page_numbers) != list(range(1, max(page_numbers) + 1)):
            raise AdapterUnrecognized
        pages = [
            (page_numbers[number], fetched[page_numbers[number]]) for number in sorted(page_numbers)
        ]
        payload = _manifest(pages)
        if len(payload) > _MAX_SNAPSHOT_BYTES:
            raise AdapterUnrecognized
        return SourceSnapshot(
            observed_at=datetime.now(UTC),
            payload=payload,
            media_type="application/vnd.smc.catalogue-manifest+json",
            complete=True,
        )

    def parse(
        self, source: CatalogueSourceConfig, snapshot: SourceSnapshot
    ) -> Sequence[CatalogueSourceRecordInput]:
        records: list[CatalogueSourceRecordInput] = []
        for page_url, content in _manifest_pages(snapshot):
            soup = BeautifulSoup(content, "html.parser")
            table = next(
                (
                    value
                    for value in soup.find_all("table")
                    if {"Артикул", "Наименование", "Масштаб"} <= _table_headers(value)
                ),
                None,
            )
            if table is None:
                raise AdapterUnrecognized
            for row in table.find_all("tr")[1:]:
                cells = row.find_all(["th", "td"])
                if len(cells) < 4:
                    continue
                article = _clean(cells[1].get_text(" ", strip=True))
                title = _clean(cells[2].get_text(" ", strip=True))
                scale = _clean(cells[3].get_text(" ", strip=True))
                link = cells[2].find("a", href=True)
                detail_url = (
                    urljoin(page_url, str(link["href"])) if isinstance(link, Tag) else page_url
                )
                detail_parts = urlsplit(detail_url)
                if (
                    detail_parts.scheme != "https"
                    or detail_parts.hostname != "www.modelcarsheritage.ru"
                    or not detail_parts.path.startswith("/model/")
                ):
                    detail_url = page_url
                if not article or not title or scale != "1:43":
                    continue
                name = re.sub(r"^Модель\s+", "", title, flags=re.IGNORECASE)
                records.append(
                    CatalogueSourceRecordInput(
                        source_record_key=f"article:{article}",
                        identity_kind="article",
                        identity_stability="stable",
                        external_key=article,
                        source_url=detail_url,
                        raw_payload={"article": article, "name": name, "scale": scale},
                        facts=CatalogueSourceFacts(
                            manufacturer="Наш Автопром",
                            name=name,
                            scale=scale,
                            article_number=article,
                        ),
                    )
                )
        if not records:
            raise AdapterUnrecognized
        return records


class NewEraAdapter:
    adapter_key = "coleccionescheveres.new-era"
    parser_version = "coleccionescheveres-new-era-1"
    _url = INITIAL_SOURCE_DEFINITIONS[3].base_url

    async def fetch(self, source: CatalogueSourceConfig) -> SourceSnapshot:
        if source.base_url != self._url:
            raise AdapterUnrecognized
        fetcher = BoundedHttpFetcher(
            allowed_host="coleccionescheveres.blogspot.com",
            allowed_path=re.compile(r"/2021/09/autolegends-nueva-era-143-deagostini\.html"),
        )
        content = await fetcher.get(self._url)
        soup = BeautifulSoup(content, "html.parser")
        text = _clean(soup.get_text(" ", strip=True))
        complete = re.search(r"Reducida a:\s*\d+", text, re.IGNORECASE) is not None
        return SourceSnapshot(
            observed_at=datetime.now(UTC),
            payload=_manifest([(self._url, content)]),
            media_type="application/vnd.smc.catalogue-manifest+json",
            complete=complete,
            warnings=() if complete else ({"code": "source-completeness-unproven"},),
        )

    def parse(
        self, _source: CatalogueSourceConfig, snapshot: SourceSnapshot
    ) -> Sequence[CatalogueSourceRecordInput]:
        url, content = _manifest_pages(snapshot)[0]
        soup = BeautifulSoup(content, "html.parser")
        page_text = _clean(soup.get_text(" ", strip=True))
        declared_match = re.search(r"Reducida a:\s*(\d+)", page_text, re.IGNORECASE)
        if snapshot.complete and declared_match is None:
            raise AdapterUnrecognized
        table = next(
            (
                value
                for value in soup.find_all("table")
                if "Miniatura" in value.get_text(" ") and "Prensa" in value.get_text(" ")
            ),
            None,
        )
        if table is None:
            raise AdapterUnrecognized
        records: list[CatalogueSourceRecordInput] = []
        for row in table.find_all("tr")[1:]:
            cells = [_clean(cell.get_text(" ", strip=True)) for cell in row.find_all(["th", "td"])]
            if len(cells) < 3 or not cells[0].isdigit() or not cells[1]:
                continue
            issue, name, date_text = cells[:3]
            records.append(
                _publication_record(
                    key=f"main:{issue}",
                    issue=issue,
                    name=name,
                    series="Автолегенды. Новая эпоха",
                    source_url=url,
                    release_date=_exact_date(date_text),
                )
            )
        if not records:
            raise AdapterUnrecognized
        if snapshot.complete and declared_match is not None:
            declared_count = int(declared_match.group(1))
            issues = sorted(int(record.facts.issue_number or "0") for record in records)
            if issues != list(range(1, declared_count + 1)):
                raise AdapterUnrecognized
        return records


class DeagostiniBestScheduleAdapter:
    adapter_key = "deagostini.best-schedule"
    parser_version = "deagostini-best-schedule-1"
    _url = INITIAL_SOURCE_DEFINITIONS[4].base_url

    async def fetch(self, source: CatalogueSourceConfig) -> SourceSnapshot:
        if source.base_url != self._url:
            raise AdapterUnrecognized
        fetcher = BoundedHttpFetcher(
            allowed_host="cars.deagostini.ru",
            allowed_path=re.compile(r"/ussr-best-grafik"),
        )
        content = await fetcher.get(self._url)
        soup = BeautifulSoup(content, "html.parser")
        cards = soup.select(".instr")
        missing_names = 0
        observed_pairs: list[tuple[str, str]] = []
        for card in cards:
            issue_node = card.select_one(".vyp")
            name_node = card.select_one(".inst-cont")
            if name_node is None or not _clean(name_node.get_text(" ", strip=True)):
                missing_names += 1
            elif issue_node is not None:
                observed_pairs.append(
                    (
                        _clean(issue_node.get_text(" ", strip=True)),
                        _clean(name_node.get_text(" ", strip=True)),
                    )
                )
        exact_duplicates = len(observed_pairs) - len(set(observed_pairs))
        warnings = (
            {
                "code": "official-schedule-incomplete-metadata",
                "cards": len(cards),
                "missing_names": missing_names,
                "exact_duplicate_cards": exact_duplicates,
            },
        )
        return SourceSnapshot(
            observed_at=datetime.now(UTC),
            payload=_manifest([(self._url, content)]),
            media_type="application/vnd.smc.catalogue-manifest+json",
            complete=False,
            warnings=warnings,
        )

    def parse(
        self, _source: CatalogueSourceConfig, snapshot: SourceSnapshot
    ) -> Sequence[CatalogueSourceRecordInput]:
        url, content = _manifest_pages(snapshot)[0]
        soup = BeautifulSoup(content, "html.parser")
        heading = _clean((soup.find("h1") or soup).get_text(" ", strip=True))
        if "Автолегенды СССР Лучшее" not in heading:
            raise AdapterUnrecognized
        records: list[CatalogueSourceRecordInput] = []
        seen: set[tuple[str, str]] = set()
        for card in soup.select(".instr"):
            issue_node = card.select_one(".vyp")
            name_node = card.select_one(".inst-cont")
            date_node = card.select_one(".vprod")
            issue_text = _clean(issue_node.get_text(" ", strip=True)) if issue_node else ""
            name = _clean(name_node.get_text(" ", strip=True)) if name_node else ""
            date_text = _clean(date_node.get_text(" ", strip=True)) if date_node else ""
            issue_match = re.fullmatch(r"Выпуск\s+(\d+)", issue_text)
            if issue_match is None or not name:
                continue
            issue = issue_match.group(1)
            identity = (issue, name)
            if identity in seen:
                continue
            seen.add(identity)
            records.append(
                _publication_record(
                    key=f"main:{issue}",
                    issue=issue,
                    name=name,
                    series="Автолегенды СССР. Лучшее",
                    source_url=url,
                    release_date=_exact_date(date_text.removeprefix("В продаже с ")),
                )
            )
        if not records:
            raise AdapterUnrecognized
        return records


def build_live_adapter_registry() -> dict[str, CatalogueSourceAdapter]:
    adapters: Iterable[CatalogueSourceAdapter] = (
        AutolegendsUssrAdapter(),
        ServiceScheduleAdapter(),
        RudiecastScheduleAdapter(),
        ModelCarsHeritageAdapter(),
        NewEraAdapter(),
        DeagostiniBestScheduleAdapter(),
    )
    return {adapter.adapter_key: adapter for adapter in adapters}
