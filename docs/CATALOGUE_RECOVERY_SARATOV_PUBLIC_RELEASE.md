# Catalogue Recovery — публичный Saratov cohort

Дата решения владельца: 2026-10-15. Политика:
`complete-reviewed-series-v1`. Машинный источник решения:
[`saratov-complete-reviewed-cohort-v1.json`](../reference/catalogue/saratov-complete-reviewed-cohort-v1.json).

## Граница публикации

Историческая группа Saratov состоит из 52 стабильных Catalogue records: 39 номерных и 13
неномерных. Периоды выпуска образуют одну связанную историческую линию, но в текущей Catalogue
модели у этих записей нет общего `series_id`. Поэтому release не создаёт фиктивную Series и не
меняет taxonomy.

Public registry содержит ровно 52 `CatalogueItem.id` и SHA-256 выбранного media. Для выдачи нужны
все условия:

- item присутствует в реестре;
- его illustration plan указывает на published job;
- выбран immutable attempt;
- attempt checksum совпадает с реестром;
- media имеет статус `approved`;
- media content checksum совпадает с реестром;
- существует запрошенный derivative.

Отсутствие любого условия даёт branded placeholder. `is_primary`, индивидуальный `approved`,
общий prototype target или совпадение автомобиля сами по себе публичность не дают.

## Owner acceptance и фактическая семантика

Владелец визуально принял все 52 выбранных изображения. Последние решения относятся к A7,
A10 и неномерной ВАЗ-2109. Это решение о каталожном представлении, а не утверждение, что каждый
визуал независимо доказан как точное исполнение конкретной миниатюры.

Три ранее подтверждённые service relationships A21/ANS 33, A24/ANS 15 и A27/ANS 61 сохраняют
`RELEASE_EXACT`. Остальные записи имеют более узкую семантику `PROTOTYPE_REPRESENTATIVE`, если
отдельное доказательство exact release не зафиксировано.

## Cross-series safety

Approved reuse mappings сохраняются append-only, но DeAgostini destinations не входят в Saratov
public registry. Поэтому общий selected asset не публикует автоматически другую серию. ВАЗ-2101
A9 и ВАЗ-21011 Autolegends №123 остаются разными targets; гражданские и материально отличающиеся
служебные исполнения не объединяются.

## Reconciliation и rollback

Reconciliation ограничена manifest identities, idempotent и append-only. Старые media, attempts,
checksums, provenance и moderation history не удаляются и не перезаписываются. Новые кандидаты
проходят обычный media processing и получают derivatives до переключения plan binding.

Предыдущий application release не знает public registry и поэтому при code rollback снова скрывает
все Catalogue media за placeholder. Добавленные внутренние rows совместимы со схемой
`20261010_0051`; восстановление полной БД не является штатным способом доставки этого пакета.
