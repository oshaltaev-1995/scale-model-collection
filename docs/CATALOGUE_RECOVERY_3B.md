# Catalogue Recovery 3B — единое представление Saratov

Дата: 2026-10-16
Статус: реализовано локально; production deployment не входит в этот checkpoint.

## Граница решения

52 проверенные Saratov-записи образуют связанную историческую линию, но не одну серию и не одного
изготовителя. Номерный, постномерный и неномерный периоды не превращаются в новые доменные
сущности. `CatalogueItem`, `CatalogueManufacturer`, `CatalogueSeries`, варианты, артикулы,
производственные назначения и provenance остаются без изменений.

Recovery 3B добавляет только read-only presentation group
`saratov-historical-lineage-v1`. Её состав и порядок точно повторяют 52 отношения из
`reference/catalogue/saratov-complete-reviewed-cohort-v1.json`: сначала 39 фактически выпущенных
номерных моделей в порядке A1…A42 с историческими пропусками, затем 13 неномерных моделей в порядке
канонического manifest.

Runtime-реестр хранится в backend-коде, потому что reference-каталог не обязан входить в production
image. Unit-тест требует точного совпадения UUID и порядка с manifest, а также совпадения состава с
checksum-pinned public-media registry.

## API и интерфейс

Authenticated Catalogue browse принимает необязательный
`presentation_group=saratov-historical-lineage-v1`. Фильтр:

- выбирает только точные UUID группы и сортирует их в историческом порядке;
- комбинируется с поиском, изготовителем/издателем, маркой прототипа, серией и масштабом;
- отклоняет неизвестный ключ с `422 CATALOGUE_PRESENTATION_GROUP_INVALID`;
- не меняет detail route, DTO записей или обычный алфавитный порядок всего Каталога.

В EN/RU Catalogue UI добавлен URL-backed фильтр «Историческая группа» и пояснение, что исходные
изготовители, артикулы и provenance сохранены. Карточки продолжают показывать фактического
изготовителя каждой записи; виртуальная группа нигде не называется серией или производителем.

## Безопасность данных и media

Миграций и записей в БД нет. `complete-reviewed-series-v1`, 52 checksum-pinned изображения,
990 quarantined placeholders, signed-media grants, reviewer workflow и личные фотографии не
изменяются. Членство не выводится из общего prototype/target и не распространяется на DeAgostini
или другие cross-series releases.

## Отложено

- Новые исторические группы требуют отдельного owner-reviewed точного manifest.
- Production deployment выполняется только отдельным bounded release после обычных backup,
  immutable-image, security, smoke и rollback gates.
