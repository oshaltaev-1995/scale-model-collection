# Catalogue Recovery — V2/R4 correction

## 2026-10-14 — bounded local staging

Пакет исправляет активный визуальный контракт и подготавливает семь новых внутренних media
candidate без публикации. Источник истины для машинных данных, prompt provenance, checksums и
review state —
[`catalogue-v2r4-correction-v1.json`](../reference/catalogue/catalogue-v2r4-correction-v1.json).

### Исправленный контракт

- master остаётся строго `1536 × 1024`, 3:2, opaque, с фоном `#F3EAD8`;
- канонический ракурс остаётся nose-left, driver-side visible, с камерой примерно на высоте фар;
- ориентир ширины легкового автомобиля остаётся 80–88%;
- высота исправлена на естественный диапазон 55–75%, а не обязательные 68–78%;
- небольшие отклонения фона из-за освещения/кодирования допустимы;
- числовой framing gate является калибровочным: он не разрешает искажать пропорции автомобиля.

### Повторная классификация

- без изменений: A2, A8, A14, A17, A23, A26;
- техническая нормализация без новой генерации: A13;
- один bounded image-edit request и затем недеструктивная canvas normalization: A3, A4, A5,
  A6, A19 и A12;
- автоматических повторов не было; использовано 6 из максимально разрешённых 8 запросов;
- случаев, заблокированных отсутствием owner reference, нет.

A17 остаётся без изменений согласно owner visual acceptance. A2/A8 сохраняют последние
owner-guided исправления морды и колёс. A23/A26 сохраняют ранее принятые геометрические
исправления. A19 был заново построен nose-left; готовый nose-right raster не зеркалировался.

### Identity и mapping safety

Saratov A3/A4 и A5/A6 теперь закреплены как четыре source-release-first identity. A3/A5 имеют
круглые фары, A4/A6 — прямоугольные. A4 и A6 подготовлены как atomic split replacement от
исторически слишком широких A3/A5 reuse mappings; remap может произойти только в транзакции
явного moderation approval. До него прежние approved media и item plans остаются неизменными.

### Локальная интеграция

Интеграция выполнена только в изолированном visual Compose project:

- database: `smc_visual_test`;
- bucket: `smc-visual-private-media-test`;
- Alembic: `20261010_0051`;
- исходный manual-development database и Garage bucket не изменялись;
- pre-import dump сохранён локально; его SHA-256:
  `969b4d420491cd53840901d1e4939f4a9c400340ff673eb06a0d1c321a68347f`;
- каждый новый media row имеет immutable source object, checksum, R4 attempt, prompt/input
  provenance и три производных (`thumbnail`, `gallery`, `detail`);
- все семь media rows имеют `pending_review`, `is_primary=false`;
- пять прежних approved media rows остались `approved`;
- production PostgreSQL, Yandex Object Storage и публичные mappings не менялись.

Новые local media IDs:

| Release | Media ID | SHA-256 |
| --- | --- | --- |
| A3 | `380dbfef-7deb-5d9a-883b-b31838424ca1` | `d1087e321be0efcc12a6ee9125f9e745f5bbaa4dc2a74470b0860616ebbe8b41` |
| A4 | `cce3ba37-501f-51dc-a3ef-44618b13932a` | `d7b0d21998df07702f5f1eb1a5125fb1d66ffd33d63531674ad1370733388838` |
| A5 | `8d759304-35a2-582b-83ce-5294b6145ff3` | `2a5f6e3c8a759cc92f369594c5128c0fba768dd1f25b16888f1f1e875da0f16c` |
| A6 | `033b2af1-4f8a-5ba9-907d-6624d3128356` | `cb0afbb073f43de435c6c4d621d585ce00c33fd29be1ff7c16cb328842185061` |
| A19 | `59ec5764-5b98-5c12-bdf4-3f88665eb732` | `af88f4e91d1197c559411d2467db5236b52cc8f7d490a6ea32eb89470113e84c` |
| A12 | `0ee6d320-e379-5816-98fa-3e0ef7228241` | `bf919f50f403892bb13fb80368be2c61957b7a7632603f60187b86346fe36c92` |
| A13 | `1818e532-bf99-5ed4-a077-c910d10d31ba` | `0f679886927fc25c8166cf866c85057d285a122705599b426117285714c01c50` |

### Owner review

Высококачественный sheet находится в
`artifacts/catalogue-recovery-v2r4-correction/v2r4-correction-contact-sheet-v1.jpg`.
Он показывает previous candidate, фиксированный late-V2/R4 style anchor и staged candidate.

Ни один кандидат не считается исторически `VERIFIED_EXACT`. Для A6 отдельно требуется решение
владельца по зеркалам на крыльях/капоте. Для остальных требуется обычное итоговое accept/reject
целого изображения. Публичная политика `complete-reviewed-series-v1` остаётся fail-closed; этот
пакет не делает ни один объект публично доступным.
