from types import SimpleNamespace

from scale_model_collection.catalogue_display_names import (
    catalogue_brand_display_name,
    catalogue_item_display_name,
    conservative_russian_catalogue_name,
    reviewed_english_catalogue_search_titles,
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


def test_known_marques_have_locale_labels_without_changing_release_text() -> None:
    assert catalogue_brand_display_name("Москвич", "en") == "Moskvich"
    assert catalogue_brand_display_name("ГАЗ", "en") == "GAZ"
    assert catalogue_brand_display_name("ВАЗ", "en") == "VAZ"
    assert catalogue_brand_display_name("Russo-Balt", "ru") == "Руссо-Балт"
    assert catalogue_brand_display_name("Eraz", "ru") == "ЕрАЗ"
    assert catalogue_brand_display_name("ЕрАЗ", "en") == "ErAZ"
    assert catalogue_brand_display_name("Ford", "en") == "Ford"
    assert (
        catalogue_brand_display_name("Новая неизвестная марка", "en") == "Новая неизвестная марка"
    )
    assert catalogue_brand_display_name("Москвич-408, такси", "en") == "Москвич-408, такси"


def test_reviewed_legacy_english_titles_preserve_source_and_manual_overrides() -> None:
    item = SimpleNamespace(
        name="Москвич-408", display_name_ru="Москвич-408", display_name_en="Москвич-408"
    )
    assert catalogue_item_display_name(item, "en") == "Moskvich-408"
    assert catalogue_item_display_name(item, "ru") == "Москвич-408"
    assert item.name == item.display_name_en == "Москвич-408"
    item.display_name_en = "Owner's reviewed special release"
    assert catalogue_item_display_name(item, "en") == "Owner's reviewed special release"
    item.display_name_en = "Особое название"
    assert catalogue_item_display_name(item, "en") == "Особое название"
    assert (
        catalogue_item_display_name(
            SimpleNamespace(name="Unknown Source", display_name_en=None), "en"
        )
        == "Unknown Source"
    )
    assert (
        catalogue_item_display_name(
            SimpleNamespace(name="Руссо-Балт С24/35 Лимузин", display_name_en=None), "en"
        )
        == "Russo-Balt C24/35 Limousine"
    )


def test_reviewed_english_search_matches_known_titles_without_fuzzy_identity() -> None:
    assert "Москвич-408" in reviewed_english_catalogue_search_titles("Moskvich-408")
    assert "Москвич-408" in reviewed_english_catalogue_search_titles("moskvich 408")
    assert "Москвич-408" in reviewed_english_catalogue_search_titles("Moskvich－408")
    assert "Москвич-408" not in reviewed_english_catalogue_search_titles("Moskvich-409")
    assert reviewed_english_catalogue_search_titles("") == ()
