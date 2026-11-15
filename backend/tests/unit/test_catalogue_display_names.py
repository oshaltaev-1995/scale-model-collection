from types import SimpleNamespace

from scale_model_collection.catalogue_display_names import (
    catalogue_item_display_name,
    conservative_russian_catalogue_name,
)


def test_display_name_prefers_the_requested_locale_and_keeps_the_source() -> None:
    item = SimpleNamespace(
        name='RAF-977DM "Latvija"',
        display_name_ru=" РАФ-977ДМ «Латвия» ",
        display_name_en=' RAF-977DM "Latvia" ',
    )
    assert catalogue_item_display_name(item, "ru") == "РАФ-977ДМ «Латвия»"
    assert catalogue_item_display_name(item, "en") == 'RAF-977DM "Latvia"'
    assert item.name == 'RAF-977DM "Latvija"'


def test_display_name_applies_locale_specific_legacy_fallback() -> None:
    item = SimpleNamespace(name='RAF-2203 "Latvija"', display_name_ru=None, display_name_en=" ")
    assert catalogue_item_display_name(item, "ru") == 'РАФ-2203 "Латвия"'
    assert catalogue_item_display_name(item, "en") == 'RAF-2203 "Latvija"'


def test_projects_only_reviewed_domestic_vocabulary() -> None:
    assert conservative_russian_catalogue_name('VAZ-2101 "Zhigulí"') == 'ВАЗ-2101 "Жигули"'
    assert conservative_russian_catalogue_name("UAZ Profi") == "УАЗ Профи"
    assert conservative_russian_catalogue_name('GAZ-24 "Volga"') == 'ГАЗ-24 "Волга"'
    assert conservative_russian_catalogue_name("Moskvich-412") == "Москвич-412"
    assert conservative_russian_catalogue_name('IZH-2125 "Kombi"') == 'ИЖ-2125 "Комби"'
    assert conservative_russian_catalogue_name('RAF-2203 "Latvija"') == 'РАФ-2203 "Латвия"'
    assert conservative_russian_catalogue_name('NAMI-050 "Belka"') == 'НАМИ-050 "Belka"'
    assert conservative_russian_catalogue_name("Russo-Balt S24/40") == "Руссо-Балт S24/40"
    assert conservative_russian_catalogue_name("AURUS Senat") == "Аурус Senat"
    assert conservative_russian_catalogue_name("Lada 4x4") == "Лада 4x4"


def test_preserves_foreign_and_ambiguous_source_wording() -> None:
    assert conservative_russian_catalogue_name("Ford Transit") == "Ford Transit"
    assert conservative_russian_catalogue_name("GAZ Concept X") == "ГАЗ Concept X"
    assert conservative_russian_catalogue_name("ARO 240") == "ARO 240"
