"""Marques are distinct from literal fragments and Saratov article numbers."""

import pytest

from scale_model_collection.catalogue_search import (
    catalogue_text_matcher,
    normalize_catalogue_search_text,
)


@pytest.mark.parametrize(
    ("query", "match", "other"),
    [
        ("efp", "УАЗ-452", "ЛуАЗ-969"),
        ("гфя469", "УАЗ-469", "КуАЗ-469"),
        ("kefp", "ЛуАЗ-969", "УАЗ-469"),
        ("vjcrdbx408", "Москвич-408", "Москвич-412"),
        ("ybdf", "Niva", "Универсал"),
        ("Нива", "Niva", "Станичная"),
        ("тшмф", "Нива", "Волга"),
        (";buekb", "Жигули", "УАЗ"),
        ("vfp", "МАЗ-500", "КамАЗ-500"),
        ("ufptkm", "ГАЗель", "ГАЗ-24"),
        ("ащкв", "Ford", "Bedford"),
        ("dfp 2102", "ВАЗ-2102", "ВАЗ-2101"),
        ("rfvfp", "КамАЗ", "МАЗ-500"),
        ("УАЗ", "Автомобиль УАЗ-452В", "ЛуАЗ-969"),
        ("UAZ", "УАЗ-469", "KuAZ-985"),
        ("УAЗ469", "UAZ 469Б", "ЛуАЗ-469"),
        ("UАZ 469", "УАЗ–469", "УАЗ-452"),
        ("ЛуАЗ", "ИЖ-ЛуАЗ-2717", "УАЗ-452"),
        ("МАЗ", "МАЗ-500А", "КамАЗ-5320"),
        ("maz", "MAZ 500", "Москвич «Амазон»"),
        ("КамАЗ5320", "КАМАЗ-5320", "МАЗ-5320"),
        ("ИЖ", "Иж-Москвич-412", "Рефрижератор передвижной"),
        ("RAF", "РАФ-2203", "Traffic police"),
        ("ГАЗ", "ГАЗель", "Аварийная газовая служба"),
        ("ГАЗ", "ПАЗ на шасси ГАЗ-52", "Рунефтегаз"),
        ("ЗИЛ", "Татра-ЗИЛ", "Бензил"),
        ("ВАЗ2101", "VAZ-2101", "ВАЗ-2102"),
        ("рефриж", "Рефрижератор", "ИЖ-2125"),
        ("469", "УАЗ-469", "ЛуАЗ-969"),
        ("УАЗ.*", "УАЗ.*", "УАЗ-469"),
    ],
)
def test_marque_match(query: str, match: str, other: str) -> None:
    matches = catalogue_text_matcher(normalize_catalogue_search_text(query))
    assert matches(normalize_catalogue_search_text(match))
    assert not matches(normalize_catalogue_search_text(other))
