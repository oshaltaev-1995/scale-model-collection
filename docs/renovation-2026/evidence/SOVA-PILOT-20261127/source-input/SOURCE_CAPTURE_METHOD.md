# Источники и методика — SOVA / OMA VERSTAS

**Дата исследования:** 2026-11-20. Обзор публичных страниц через поисковые индексы и страницы инструментов поиска; транскрипция строк вручную с сохранением ссылок. **Не официальный каталог производителя**. Изображения из торговых каталогов не копировались.

## Иерархия доказательств

1. `PACKAGE_FACTORY` — оригинальная коробка с обозначением / производственный первичный каталог, в этом наборе **не получены**.
2. `PRINT_RETAIL_AD` — историческая печатная реклама Ritmonexx, 2019 (фотографический разворот, 16 позиций). Рекламодатель — продавец, не изготовитель. PDF извлечён как текст; проверить скриншот напрямую не удалось (превышен лимит размера в инструменте).
3. `INDIVIDUAL_RETAIL_ITEM` — персональные карточки магазинов, иногда дата начала продаж и явно отличающийся магазинный артикул. УралИгрушка `4272` у «Магнолии» — **магазинный SKU**, а `900452` — указанный там модельный код.
4. `COLLECTOR_LIST` — список 2020 года с сохранёнными номерами, датами и вариантами. Не официальный реестр производителя.
5. `RETAIL_CATEGORY` — категория бренда. Для скриншотов и товара выдать отдельный фото-аудит.

**Независимость источников:** `RIT_CURRENT`, `RIT_ARCHIVE`, `RIT_AD_2019`, `RIT_900...` один seller group; `MINI_MAIN`, `MINI_PRICE`, `MINI_NAME` тоже один seller group. В таблице кандидатов `independent_source_group_count` устранены подобные повторы.

## Эталон идентификатора

- `retailer_article_raw`: ровно то, что продавец напечатал. Столбец строковый, Excel принудительно строковый; не менять пункты и шрифт букв.
- `identifier_kind_assessment=EAN13_CHECKSUM_VALID` если все 13 цифр и контрольный разряд математически согласован. **Это не доказательство заводского артикула**, а формат номера; код может быть GTIN/штрихкод.
- `RETAILER_REPORTED_MODEL_CODE_UNVERIFIED` если иной код без независимой заводской упаковки.
- `PRINT_OCR_PUNCTUATION_REVIEW` если печатное объявление передало `360003,бк` или `350004,чк` вместо возможной точки; не приводить самовольно к общему виду.
- `RETAIL_MODIFIER_OR_DAMAGE_ID` — `DEF`, `-X1`, `-OW`, `-Z1`, `-KNF`. Эти строки есть в отдельном CSV и **не** основной таблице кандидатов.

## Исторический прототип, модель и форма

`Коллекционный объект` = производитель миниатюры + конкретный выпуск + подтверждённый код/вариант.
`Реальный прототип` = ЛиАЗ-677М, Икарус-280.64 и др. Несколько производителей могут делать один прототип.
`Происхождение оснастки` = использованная пресс-форма/основная геометрия: требует фотографического или производственного подтверждения. У СОВА упоминают оснастку ClassicBus, **не** всем выпускам назначать `same_cad_model`.

## Тематический охват

СОВА выпускала миниатюры и советской, и венгерской техники. В контексте OMA решение про Икарусы должно основываться на действующих правилах каталога о советском автопроме и зарубежных транспортных средствах, массово эксплуатировавшихся в СССР. Нельзя автоматически считать все Икарусы «сделано в СССР».

## Неохваченные источники

Mini-Koleso отмечает 81 товар в 3 страницах, но доступны лишь индексированные выборки первых страниц в разных сортировках; полнота **не** доказана. Ritmonexx archive неполный по индексированным выдержкам. Исторический архивный план 2012/2013 годов не использовался как доказательство состоявшегося выпуска.

## Source URLs

- **FORUM2020:** https://43forum.ru/masshtabnye-modeli-sovetskij-avtobus-sova/2448-katalog-produktsii-soveskij-avtobus-sova — historical list with shop-oriented codes, titles and prices; not official brand archive
- **MODELLISIMO:** https://modellisimo.ru/brendy/sova/ — 23 listings as displayed; may include incorrect category/colour text; visible page includes 900421-KNF code
- **MINI_MAIN:** https://www.mini-koleso.ru/Sovetsky_Avtobus_SOVA/ — first of three reported pages, not the full 81; contains DEF defective-sale shop codes
- **MINI_PRICE:** https://www.mini-koleso.ru/Sovetsky_Avtobus_SOVA/?sidx=price — overlaps MINI_MAIN, is not an independent business
- **MINI_NAME:** https://www.mini-koleso.ru/Sovetsky_Avtobus_SOVA/?sidx=name — overlaps other Mini-Koleso sorting
- **RIT_CURRENT:** https://ritmonexx.ru/catalog?manufacturer_id%5B%5D=153 — approximately 24 listings in current view; incomplete historical coverage
- **RIT_ARCHIVE:** https://ritmonexx.ru/catalog/archive-items?manufacturer_id=153 — search-index snippets only; not exhaustive; product-article numbers merchant reported
- **BECHET1:** https://bechet.su/sovetskij_avtobus_sova/ — 21 rows verified from page text; same seller as BECHET2
- **BECHET2:** https://bechet.su/sovetskij_avtobus_sova/?page=2 — second page of same shop
- **MODELCAR:** https://model-car.ru/catalog/builders/sovetskiy_avtobus/?set_filter=y — limited to visible first page; -X1, -Z1, -OW codes may be merchant variants
- **AVTOMIX:** https://avtomix143.ru/shop/vendor/sovetskij-avtobus-sova — independent product listing, selected verified snippets only
- **RIT_AD_2019:** https://modimio.ru/upload/icms/files/catalog_files/15a-tanki.pdf — 16 photographed model listings; PDF text extract available, visual screenshot tool failed on 12.86 MB file; do not assert packaging verified
- **URALI_900452:** https://mail.43forum.ru/kollektsionnye-modeli/avtobusy/magnoliya-5932-pts-tst-liaz-5932-masshtabnaya-model-1-43-sovetskij-avtobus-sova-kupit-besplatnaya-dostavka-po-rossii-detail — shop SKU 4272 distinct from model code 900452; source erroneously mentions Modimio as brand elsewhere
- **URALI_900490:** https://mail.43forum.ru/kollektsionnye-modeli/kavz-3270-sluzhebnyj-avtobus-belyj-krasnyj-masshtabnaya-model-1-43-sovetskij-avtobus-sova-kupit-besplatnaya-dostavka-po-rossii-detail — dated release claim 2024-07-10
- **URALI_900537:** https://uraligrushka.ru/kollektsionnye-modeli/ikarus-280-64-planetarnye-dveri-sochlenennyj-garmoshka-zheltyj-masshtabnaya-model-1-43-sovetskij-avtobus-sova-kupit-besplatnaya-dostavka-po-rossii-detail — dated release claim 2024-04-17
- **URALI_900551:** https://uraligrushka.ru/kollektsionnye-modeli/avtobusy/ikarus-280-64-avtobus-gorodskoj-sochlenennyj-garmoshka-belyj-krasnyj-masshtabnaya-model-1-43-sovetskij-avtobus-sova-kupit-besplatnaya-dostavka-po-rossii-detail — dated release claim 2024-06-26
- **URALI_900186:** https://mail.43forum.ru/kollektsionnye-modeli/avtobusy/masshtabnaya-model-1-43-gorodskoj-avtobus-ikarus-260-2c-ikarus-260-2c-zheltyj-sovetskij-avtobus-detail — dated release claim 2020-11-20
- **URALI_900078120003:** https://uraligrushka.ru/kollektsionnye-modeli/kollektsionnaya-masshtabnaya-model-1-43-avtobus-paz-672m-pozharnyj-sovetskij-avtobus-detail — 12-digit printed code corroborated; do not invent a 13-digit zero-padded EAN
- **RIT_900452:** https://test6.ritmonexx.ru/product/magnoliya-5932-113958 — 2024 model issue; store price not a catalogue property
- **RIT_900513:** https://ritmonexx.ru/product/ikarus-280-33-115245 — retailer says 900513
- **RIT_900544:** https://ritmonexx.ru/product/ikarus-280-64-115244 — retailer says 900544
- **RIT_900551:** https://ritmonexx.ru/product/ikarus-280-64-115243 — retailer says 900551
- **RIT_900078230009:** https://ritmonexx.ru/product/paz-3742-refrizherator-produkty--13075 — corroborates 12-digit raw code
- **SCALCAR_900186:** https://scalecar.ru/models/sovetskii-avtobus-ikarus-260-zheltyi-900186.html — product listing archive, model product and shop catalog code distinct
- **HOBBYLAND_900078300009:** https://hobbylandbg.com/index.php/sov1013-soviet-bus-liaz-677m-city-bus-1990.html — SOV1013 = store SKU; 900078300009 reported manufacturer code; EAN 6900078900063 is ALSO listed and may collide with separate item
