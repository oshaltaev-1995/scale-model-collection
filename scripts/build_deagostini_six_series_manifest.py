#!/usr/bin/env python3
"""Build the reviewed six-series manifest from the owner's research workbook.

This maintainer utility is intentionally local-only.  It reads the immutable owner workbook,
combines it with a JSON snapshot of the existing Catalogue identities, and emits the normalized
manifest consumed by the bounded reconciliation command.  It never connects to a database or
changes media.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from python_calamine import CalamineWorkbook

WORKBOOK_SHA256 = "4bb21c1fc50ff8573866fa10f0600d17e72171c4459a01537520d95600b3f60a"
MANUFACTURER_ID = "b9f200e2-d4dd-4b82-801b-09b131384cfc"
SOURCE_SERIES_ID = "9247bf3c-4983-4377-9e6b-b305c685d627"

SERIES = {
    "best": {
        "sheet": "Лучшее",
        "name": "Autolegendy SSSR — Best",
        "display_name_ru": "Автолегенды СССР — Лучшее",
        "display_name_en": "Autolegends of the USSR — Best",
        "expected_item_count": 148,
        "display_order": 110,
        "logo_filename": "АЛ-лучшее",
        "logo_sha256": "b1a595c693aff7e0ff5f961848559724ce899130b9cb238c867966470589fa05",
    },
    "sport": {
        "sheet": "Спорт",
        "name": "Autolegendy SSSR — Sport Special",
        "display_name_ru": "Автолегенды СССР. Спецвыпуск «Спорт»",
        "display_name_en": "Autolegends of the USSR — Sport Special",
        "expected_item_count": 9,
        "display_order": 120,
        "logo_filename": "АЛ-Спорт.png",
        "logo_sha256": "4dee5a75f21e6c64bac2e4835ea9ab91dc4426c2d01e31a5fe64db4287ed95f0",
    },
    "militia": {
        "sheet": "Милиция",
        "name": "Autolegendy SSSR — Militia SSSR",
        "display_name_ru": "Автолегенды СССР — Милиция СССР",
        "display_name_en": "Autolegends of the USSR — USSR Militia",
        "expected_item_count": 11,
        "display_order": 130,
        "logo_filename": "АЛ-милиция.png",
        "logo_sha256": "6b859314f5c97421037f2d651d5bee73168710ec011d2a8ae16f1f3b0b4c1cf0",
    },
    "socstran": {
        "sheet": "Соцстраны",
        "name": "Autolegendy SSSR and Socialist Countries",
        "display_name_ru": "Автолегенды СССР и Соцстран",
        "display_name_en": "Autolegends of the USSR and Socialist Countries",
        "expected_item_count": 133,
        "display_order": 140,
        "logo_filename": "АЛ ссср-соцстран.png",
        "logo_sha256": "7306c8af063c0426c962001bba94fe7c97398ddfb8e3119e67bbe4722ce1ca16",
    },
    "specials": {
        "sheet": "Спецвыпуски",
        "name": "Autolegendy SSSR — Specials",
        "display_name_ru": "Автолегенды СССР. Спецвыпуски",
        "display_name_en": "Autolegends of the USSR — Specials",
        "expected_item_count": 4,
        "display_order": 150,
        "logo_filename": "АЛ-спецвыпуски.png",
        "logo_sha256": "02dd1cd7331b1f499bcde6b76268f5a45060fd30d58b7a77bba93cbcf8392f3c",
    },
    "uaz": {
        "sheet": "УАЗ на службе",
        "name": "Autolegendy SSSR — UAZ in Service",
        "display_name_ru": "Автолегенды СССР. УАЗ на службе",
        "display_name_en": "Autolegends of the USSR — UAZ in Service",
        "expected_item_count": 8,
        "display_order": 160,
        "logo_filename": "АЛ-уаз.png",
        "logo_sha256": "99eba5e83314366fdc1d8b559f24478a09549a4702afeda984aa5c907d3dcfd3",
    },
}

# The owner workbook intentionally left these rows blank.  These titles were read from official
# DeAgostini schedule cover images and corroborated where an independent index was available.
BEST_RESEARCH_COMPLETIONS = {
    21: "ГАЗ-М415",
    33: "НАМИ-1",
    56: "ЗАЗ-1102 «Таврия»",
    59: "ГАЗ М-22 «Волга»",
    61: "«Эстония-21М»",
    62: "ГЛ-1",
    64: "«Охта»",
    65: "ВАЗ-1801 «Пони»",
    66: "Бронеавтомобиль БА-64",
    68: "ЕрАЗ-762Б",
    69: "«Москвич-3-5-6»",
    76: "АР-НАТИ",
    77: "УАЗ-451М",
    82: "ГАЗ-М73",
    88: "«Москвич-415»",
    90: "ИМЗ-НАМИ-А50 «Белка»",
    94: "УАЗ-3172",
    96: "ЕрАЗ-3730",
    98: "РАФ-977ДМ «Латвия»",
    109: "FSO POLONEZ",
    110: "ŠKODA 105/120",
    111: "ARO 243",
    113: "TRABANT P601",
    114: "WARSZAWA 203",
    117: "DACIA 1300/1310",
    119: "NYSA N-59/NYSA 501",
    123: "УАЗ-3972",
    126: "БА-20",
    127: "АЗЛК-2335",
    128: "ЗИМ (ГАЗ-12)",
    129: "«Москвич-407 купе»",
    132: "Русско-Балтийский тип «С24/40», модель 1922 года («Промбронь»)",
    134: "ГАЗ-21Р «Волга»",
    135: "ЗИС-110/ЗИС-110Б",
    136: "ЗИС-101",
    137: "ГАЗ-24-02 «Волга»",
    138: "НАМИ-1",
    139: "ГАЗ-М415",
    140: "БА-27",
    143: "«Москвич-444»",
    144: "НАМИ-013",
    146: "СемАР-3234",
}


def stable_id(kind: str, key: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"oma-verstas:deagostini-six-series:{kind}:{key}:v1"))


def optional_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def rows(workbook: CalamineWorkbook, sheet: str) -> list[dict[str, object]]:
    values = workbook.get_sheet_by_name(sheet).to_python(skip_empty_area=False)
    headers = [str(value) for value in values[0]]
    return [
        dict(zip(headers, row, strict=True)) for row in values[1:] if row and row[0] is not None
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workbook", type=Path, required=True)
    parser.add_argument("--existing-identities", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    body = args.workbook.read_bytes()
    if hashlib.sha256(body).hexdigest() != WORKBOOK_SHA256:
        raise SystemExit("owner workbook checksum changed")
    existing = json.loads(args.existing_identities.read_text(encoding="utf-8"))
    existing_by_key = {(row["kind"], int(row["issue"])): row for row in existing}
    workbook = CalamineWorkbook.from_path(args.workbook)

    series_rows = []
    records = []
    for key, definition in SERIES.items():
        series_id = stable_id("series", key)
        series_rows.append({"key": key, "id": series_id, **definition})
        source_rows = rows(workbook, definition["sheet"])
        if key == "uaz":
            # One base identity per numbered release.  Conflicting colour candidates are backlog.
            source_rows = [
                next(row for row in source_rows if int(row["Выпуск"]) == issue)
                for issue in range(1, 9)
            ]
        for source in source_rows:
            issue = int(source["Выпуск"])
            name_ru = optional_text(source["Модель / исполнение"])
            research_completion = False
            if key == "best" and not name_ru:
                name_ru = BEST_RESEARCH_COMPLETIONS[issue]
                research_completion = True
            if not name_ru:
                raise ValueError(f"{key}:{issue}: unresolved release name")
            existing_row = existing_by_key.get((key, issue))
            operation = "reassign" if existing_row else "create"
            records.append(
                {
                    "series_key": key,
                    "series_id": series_id,
                    "issue_number": str(issue),
                    "name_ru": name_ru,
                    "name_en": existing_row["name"] if existing_row else None,
                    "colour_name": (
                        None
                        if key == "uaz" and issue in {1, 2}
                        else optional_text(source["Окраска"])
                    ),
                    "evidence_status": (
                        "source_found" if research_completion else str(source["Достоверность"])
                    ),
                    "source_url": str(source["Источник"]),
                    "additional_source_url": optional_text(source["Доп. источник"]),
                    "research_note": optional_text(source["Что уточнить"]),
                    "operation": operation,
                    "catalogue_item_id": existing_row["id"]
                    if existing_row
                    else stable_id("item", f"{key}:{issue}"),
                    "previous_series_id": existing_row["series_id"] if existing_row else None,
                    "previous_issue_number": existing_row["issue_number"] if existing_row else None,
                    "operation_reason": (
                        "Preserve the existing stable identity while correcting series membership."
                        if existing_row
                        else "Create the researched numbered release without media."
                    ),
                    "research_completion": research_completion,
                }
            )

    workbook.close()
    payload = {
        "schema_version": "deagostini-six-series-v1",
        "publication_policy_version": "complete-reviewed-series-v1",
        "public_media_activation": False,
        "source_workbook": {
            "filename": args.workbook.name,
            "sha256": WORKBOOK_SHA256,
            "classification": "owner_research_seed_not_direct_import",
        },
        "manufacturer_id": MANUFACTURER_ID,
        "source_series_id": SOURCE_SERIES_ID,
        "series": series_rows,
        "records": records,
        "deferred": [
            {
                "series_key": "uaz",
                "issues": ["1", "2"],
                "candidate_rows_deferred": 2,
                "reason": "Official and collector sources disagree which release owns the three colour executions; no extra Catalogue variants are created.",
                "official_source": "https://www.deagostini.ru/blog/uaz-na-zlushbe.html",
            },
            {
                "series_key": "militia",
                "issues": ["6", "7"],
                "candidate_rows_deferred": 0,
                "reason": "Series membership is certain; exact vehicle modification remains review-required and the existing canonical title is preserved.",
            },
        ],
        "safety": {
            "expected_total_records": 313,
            "expected_create_count": 156,
            "expected_reassign_count": 157,
            "expected_catalogue_delta": 156,
            "expected_source_series_remaining": 153,
            "preserve_existing_item_ids": True,
            "preserve_media_and_user_links": True,
            "unrestricted_planner_allowed": False,
        },
        "research_sources": [
            "https://cars.deagostini.ru/ussr-best-grafik",
            "https://car43.su/grafik_avtolegendi_best.html",
            "https://smodels.kz/grafics/comparison.php?journal=all",
            "https://www.deagostini.ru/blog/uaz-na-zlushbe.html",
            "https://www.deagostini.ru/kollekcii/modelizm/avtolegendy-sssr-uaz/",
        ],
    }
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
