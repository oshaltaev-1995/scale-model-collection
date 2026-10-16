# Catalogue Recovery 3A — поиск и терминология

Дата реализации: 2026-10-16. Схема БД остаётся `20261010_0051`; миграция не требуется.

## Термины

- `CatalogueManufacturer`: **Scale-model maker / publisher** / **Изготовитель модели / издатель**.
- `CatalogueBrand`: **Prototype marque** / **Марка автомобиля**.
- `CatalogueSeries`: **Series** / **Серия**.

Это изменение отображения и read API. Исторические identities `CatalogueManufacturer`, включая
раздельные Тантал, Радон, Аргон, Агат и Моссар, не объединяются и не переименовываются.

## Поиск

Поиск сохраняет literal substring для имени, артикула, номера/обозначения прототипа и aliases, но
дополнительно использует существующие нормализованные имена/aliases. Нормализация ограничена
Unicode NFKC, регистром и пробелами; глобального удаления пунктуации и fuzzy matching нет.

Проверенные варианты ИЖ-2125 находятся в
[`catalogue-search-aliases-v1.json`](../reference/catalogue/catalogue-search-aliases-v1.json).
Manifest привязан к production-stable Catalogue ID A12 и двум сохранённым источникам. Он не
создаёт и не объединяет Catalogue items.

Без `--apply` команда только проверяет target и показывает план:

```bash
uv run python -m scale_model_collection.catalogue_search_aliases_cli
```

Запись требует явного подтверждения и выполняется одной транзакцией:

```bash
uv run python -m scale_model_collection.catalogue_search_aliases_cli \
  --apply \
  --confirm APPLY_CATALOGUE_SEARCH_ALIASES_V1
```

Повторный запуск безопасен: существующие normalized aliases не добавляются повторно. Несовпадение
ID, canonical name или merged state останавливает операцию до записи.

## Неизменные границы

Публичная media-политика `complete-reviewed-series-v1`, 52 Saratov entries, 990 placeholders,
личные фотографии CollectionItem, provenance, cross-series mappings и feature flags не меняются.
Recovery 3B отдельно рассмотрит unified Saratov presentation; этот пакет её не реализует.
