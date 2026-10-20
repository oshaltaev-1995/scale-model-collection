"""Deterministic P3.6B factory policy and curated planning coverage."""

from pathlib import Path

import pytest

from scale_model_collection.catalogue_illustration_factory import (
    FactoryError,
    assistant_approval_blockers,
    clean_credit,
    load_factory,
    resolve_target,
    validate_correction_instructions,
    validate_reference_licence,
    validate_reference_url,
    workload_readiness_bucket,
)
from scale_model_collection.catalogue_illustration_research import (
    RESEARCH_DOSSIER_KEY,
    GenerationGateResult,
    IllustrationGenerationMode,
)
from scale_model_collection.catalogue_illustration_resolution import resolve_source_title
from scale_model_collection.catalogue_media import (
    CatalogueMediaError,
    RightsDeclaration,
    validate_rights,
)
from scale_model_collection.models import (
    CatalogueIllustrationAttempt,
    CatalogueIllustrationJob,
    CatalogueIllustrationStatus,
)

REPOSITORY = Path(__file__).parents[3]
MANIFEST = REPOSITORY / "reference/catalogue/illustration-factory-v1.json"


def test_production_manifest_reuses_the_complete_closed_r1_vehicle_set() -> None:
    manifest, paths = load_factory(REPOSITORY, MANIFEST)

    assert len(manifest.targets) == 30
    assert paths.baseline_state.name == "poc-state.json"
    assert paths.revision_state.name == "r1-state.json"
    assert {row.granularity for row in manifest.targets} == {
        "exact_modification",
        "base_vehicle",
        "vehicle_family",
    }


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("ВАЗ-2101 милиция", "vaz-2101"),
        ("ГАЗ-24-02 Волга Аэрофлот", "gaz-24-02"),
        ("ГАЗ-24 Волга", "gaz-24"),
        ("УАЗ-452 санитарный", "uaz-452"),
        ("Unknown catalogue release", None),
    ],
)
def test_curated_rules_group_releases_without_merging_items(
    name: str, expected: str | None
) -> None:
    manifest, _paths = load_factory(REPOSITORY, MANIFEST)

    assert resolve_target(name, None, manifest.targets) == expected


def test_reference_rights_allowlist_keeps_cc_by_attribution_and_rejects_sharealike() -> None:
    validate_reference_licence(
        "cc-by", "Example creator / CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"
    )
    validate_reference_licence("cc0", None, "https://creativecommons.org/publicdomain/zero/1.0/")

    with pytest.raises(FactoryError):
        validate_reference_licence("cc-by", None)
    with pytest.raises(FactoryError):
        validate_reference_licence("cc-by-sa", "Example creator")


def test_generated_upload_requires_generation_evidence() -> None:
    with pytest.raises(CatalogueMediaError):
        validate_rights(RightsDeclaration(rights_basis="generated", confirmed=True))

    declaration = validate_rights(
        RightsDeclaration(
            rights_basis="generated",
            confirmed=True,
            evidence_note="Prepared by the Owner through the documented OMA illustration workflow.",
        )
    )
    assert declaration.rights_basis == "generated"


def test_commons_creator_template_css_is_not_persisted_as_credit() -> None:
    leaked = ".mw-parser-output .creator{color:inherit}} Artyom Svetlov (1986–)"

    assert clean_credit(leaked, fallback="source page", maximum_length=500) == (
        "Artyom Svetlov (1986–)"
    )
    assert clean_credit("x" * 501, fallback="source page", maximum_length=500) == "source page"


def test_reference_urls_require_an_approved_https_host() -> None:
    assert validate_reference_url("https://commons.wikimedia.org/wiki/File:Example.jpg")

    with pytest.raises(FactoryError):
        validate_reference_url("http://commons.wikimedia.org/wiki/File:Example.jpg")
    with pytest.raises(FactoryError):
        validate_reference_url("https://example.test/reference.jpg")


@pytest.mark.parametrize(
    ("source_key", "name", "canonical", "reason"),
    [
        (
            "deagostini.autolegends-ussr",
            'GAZ-31029 "Volga" (1992-1997)',
            'GAZ-31029 "Volga"',
            None,
        ),
        (
            "nash-avtoprom.catalogue",
            "БелАЗ-540А карьерный самосвал - красный/жёлтый",
            "БелАЗ-540А карьерный самосвал",
            None,
        ),
        (
            "nash-avtoprom.catalogue",
            "Самосвал 503А (1975)",
            "Самосвал 503А",
            "ambiguous_chassis_or_body_designation",
        ),
        (
            "nash-avtoprom.catalogue",
            "п/прицеп 9380 (1986)",
            "п/прицеп 9380",
            "ambiguous_chassis_or_body_designation",
        ),
    ],
)
def test_source_aware_resolution_preserves_identity_and_classifies_ambiguity(
    source_key: str, name: str, canonical: str, reason: str | None
) -> None:
    result = resolve_source_title(source_key=source_key, name=name)

    assert result.canonical_name == canonical
    assert result.unresolved_reason == reason
    assert (result.prototype_key is None) == (reason is not None)


def test_source_aware_keys_group_latin_and_cyrillic_maker_spellings() -> None:
    latin = resolve_source_title(
        source_key="deagostini.autolegends-ussr", name="GAZ-3302 (1995-1998)"
    )
    cyrillic = resolve_source_title(source_key="nash-avtoprom.catalogue", name="ГАЗ-3302 - белый")

    assert latin.prototype_key == cyrillic.prototype_key
    assert latin.granularity == cyrillic.granularity == "exact_modification"


def test_deagostini_issue_269_resolves_to_open_gaz_61_40_release() -> None:
    result = resolve_source_title(
        source_key="deagostini.autolegends-ussr",
        source_record_key="main:269",
        name="GAZ-61 (1939-1945)",
    )

    assert (
        result.canonical_name == "ГАЗ-61-40 ранний полноприводный фаэтон с поднятым тентом (1939)"
    )
    assert result.granularity == "exact_modification"
    assert result.identity_confidence == "high"
    assert result.unresolved_reason is None


def test_source_aware_keys_do_not_duplicate_gaz_model_family_nickname() -> None:
    plain = resolve_source_title(source_key="deagostini.autolegends-ussr", name="GAZ-21")
    named = resolve_source_title(source_key="deagostini.autolegends-ussr", name='GAZ-21 "Volga"')
    m21 = resolve_source_title(source_key="deagostini.autolegends-ussr", name='GAZ-M21 "Volga"')
    short_m21 = resolve_source_title(source_key="deagostini.autolegends-ussr", name='M-21 "Volga"')
    rally = resolve_source_title(
        source_key="deagostini.autolegends-ussr", name='GAZ-21 "Volga" Rally'
    )

    assert (
        plain.prototype_key == named.prototype_key == m21.prototype_key == short_m21.prototype_key
    )
    assert rally.prototype_key != plain.prototype_key


def test_source_aware_resolution_does_not_use_article_or_miniature_manufacturer() -> None:
    result = resolve_source_title(
        source_key="nash-avtoprom.catalogue", name="Модель 21И - светло-зелёный"
    )

    assert result.prototype_key is None
    assert result.unresolved_reason == "ambiguous_chassis_or_body_designation"


@pytest.mark.parametrize(
    ("source_record_key", "canonical", "granularity"),
    [
        ("article:H7050", "МАЗ-555102 самосвал", "exact_modification"),
        (
            "article:H721",
            "МАЗ-503 опытный самосвал с ковшовым кузовом (1963)",
            "vehicle_family",
        ),
        (
            "article:H722",
            "МАЗ-503Б опытный самосвал с прямобортным кузовом (1963)",
            "vehicle_family",
        ),
        ("article:H916", "ЗиС-5 АЦ «Молоко»", "vehicle_family"),
        (
            "article:H971",
            "МАЗ-500Ш АЦПТ-5,6 молоковоз (1965-1970)",
            "base_vehicle",
        ),
        ("article:H972", "АЦПТ-6", "exact_modification"),
        (
            "article:H986",
            "МАЗ-503 опытный самосвал с ковшовым кузовом (1963)",
            "vehicle_family",
        ),
    ],
)
def test_owner_authorized_final_fallbacks_preserve_honest_granularity(
    source_record_key: str, canonical: str, granularity: str
) -> None:
    result = resolve_source_title(
        source_key="nash-avtoprom.catalogue",
        source_record_key=source_record_key,
        name="source release title retained in provenance",
    )

    assert result.canonical_name == canonical
    assert result.granularity == granularity
    assert result.identity_confidence == "high"
    assert result.unresolved_reason is None


@pytest.mark.parametrize(
    ("source_record_key", "name", "canonical"),
    [
        (
            "article:H215",
            "500Г, длиннобазый грузовик с бортовой платформой.",
            "МАЗ-500Г длиннобазный бортовой",
        ),
        (
            "article:H210",
            "505 (1962) - полноприводный грузовик, с тентом",
            "МАЗ-505 (1962) полноприводный грузовик с тентом",
        ),
        (
            "article:H211",
            "505 (1963) - полноприводный грузовик",
            "МАЗ-505 (1963) полноприводный грузовик",
        ),
        ("article:H713", "509 лесовоз - жёлтый/красный", "МАЗ-509 лесовоз (1966-1969)"),
        (
            "article:H714",
            "509А лесовоз с роспуском (1970-1977), голубой / белый",
            "МАЗ-509А лесовоз с роспуском (1970-1977)",
        ),
        (
            "article:H715",
            "509А Лесовоз с роспуском бежевый (1978-90)",
            "МАЗ-509А лесовоз с роспуском (1978-1990)",
        ),
        (
            "article:H2830",
            "500 бортовой, светло-зеленый",
            "МАЗ-500 ранний бортовой, светло-зелёный",
        ),
        (
            "article:H2831",
            "500 бортовой, темно-зеленый",
            "МАЗ-500 ранний бортовой, тёмно-зелёный",
        ),
        ("article:500A.05", "500 бортовой - зелёный", "МАЗ-500 ранний бортовой, зелёный"),
        (
            "article:500A.06",
            "500 бортовой - светло-зелёный",
            "МАЗ-500 ранний бортовой, светло-зелёный",
        ),
        (
            "article:500A.01",
            "500А бортовой - голубой/серый",
            "МАЗ-500А бортовой с восьмиячеистой решёткой (1970–1977), голубой/серый",
        ),
        (
            "article:500A.03",
            "500А бортовой - бежевый",
            "МАЗ-500А бортовой с восьмиячеистой решёткой (1970–1977), бежевый",
        ),
        (
            "article:500A.04",
            "500А бортовой - красный",
            "МАЗ-500А бортовой с восьмиячеистой решёткой (1970–1977), красный",
        ),
        (
            "article:H2850",
            "500А бортовой, песочный",
            "МАЗ-500А бортовой с восьмиячеистой решёткой (1970–1977), песочный",
        ),
        (
            "article:H2851",
            "500А бортовой, красный",
            "МАЗ-500А бортовой с восьмиячеистой решёткой (1970–1977), красный",
        ),
        ("article:H2841", "500А бортовой Автоэкспорт", "МАЗ-500А бортовой Автоэкспорт"),
        (
            "article:H7571",
            "503А самосвал - голубой/зелёный",
            "МАЗ-503А самосвал 1970 года с ранней однофарной кабиной, голубой/зелёный",
        ),
        ("article:H7560", "503Б самосвал - горчично-жёлтый", "МАЗ-503Б самосвал"),
        ("article:H7561", "503Б самосвал - белый/оранжевый", "МАЗ-503Б самосвал"),
        ("article:H1530", "модель 11-73 - белая", "ГАЗ-11-73 седан"),
        ("article:H153A", "модель 11-73 - бордовая", "ГАЗ-11-73 седан"),
        ("article:H153B", "модель 11-73 - тёмно-зелёная", "ГАЗ-11-73 седан"),
        ("article:H153D", "модель 11-73 - чёрная", "ГАЗ-11-73 седан"),
        ("article:H154A", "модель М1 - чёрная", "ГАЗ-М1 седан"),
        ("article:H154B", "модель М1 - зелёная", "ГАЗ-М1 седан"),
        ("article:H156A", "Модель 6 - красный", "ГАЗ-6 «Пионер» седан"),
        ("article:H156B", "Модель 6 - чёрный", "ГАЗ-6 «Пионер» седан"),
        ("article:H157A", "Модель М1 Фаэтон, чёрная", "ГАЗ-11-40 третий опытный фаэтон открытый"),
        ("article:H157B", "Модель М1 Фаэтон, зелёная", "ГАЗ-11-40 третий опытный фаэтон открытый"),
        (
            "article:H158B",
            "Модель М1 Фаэтон (тент), зелёная",
            "ГАЗ-11-40 третий опытный фаэтон с тентом",
        ),
        (
            "article:H159B",
            "Модель 11-40, чёрная",
            "ГАЗ-11-40 открытый четырёхдверный фаэтон со сложенным тентом, серо-голубой (1938–1940)",
        ),
        ("article:H160A", "Модель 11-40 (Тент), синяя", "ГАЗ-11-40 фаэтон с тентом"),
        ("article:H160B", "Модель 11-40 (Тент), зелёная", "ГАЗ-11-40 фаэтон с тентом"),
        (
            "article:H1591",
            "11-40 открытый, белый",
            "ГАЗ-11-40 открытый четырёхдверный фаэтон со сложенным тентом, белый (1938–1940)",
        ),
        ("article:H1601", "11-40 с тентом, черный", "ГАЗ-11-40 фаэтон с тентом"),
        (
            "article:H925",
            "355 АЦ пожарная автоцистерна",
            "УралЗИС-355 АЦ, автоцистерна местного переоборудования для пожаротушения (1958)",
        ),
        ("article:H230", "355 бортовой - темно-зеленый", "УралЗИС-355 бортовой"),
        ("article:H2650", "ЗиС-5 бортовой - тёмно-бежевый", "ЗИС-5 бортовой"),
        ("article:H2651", "5 бортовой, т.зеленый", "ЗИС-5 бортовой"),
        ("article:Н-2651", "ЗиС-5 бортовой - тёмно-зелёный", "ЗИС-5 бортовой"),
        ("article:H2550", "51А бортовой, зеленый", "ГАЗ-51А бортовой"),
        ("article:H255A", "Модель 51A - Оранжевый", "ГАЗ-51А бортовой"),
        ("article:H255B", "Модель 51A - Темно-зеленый", "ГАЗ-51А бортовой"),
        ("article:H2561", "51Т высокий борт, зеленый", "ГАЗ-51Т высокий борт"),
        ("article:H256A", "Модель 51Т - Светло-голубой", "ГАЗ-51Т высокий борт"),
        ("article:H256B", "Модель 51Т - Бежевый", "ГАЗ-51Т высокий борт"),
        ("article:H2571", "52-04 бортовой, голубой / серый", "ГАЗ-52-04 бортовой"),
        (
            "article:H249",
            "52-05 бортовой - бежевый",
            "ГАЗ-52-05 грузовое такси с высокой бортовой платформой",
        ),
        (
            "article:H250",
            "52-05 бортовой - голубой",
            "ГАЗ-52-05 грузовое такси с высокой бортовой платформой",
        ),
        (
            "article:H258B",
            "52-84 Автоэкспорт бортовой, желтый",
            "ГАЗ-52-84 «Автоэкспорт» бортовой (1984)",
        ),
        ("article:H261a", "Модель 63 - бортовой, бежевый", "ГАЗ-63 бортовой"),
        ("article:H281A", "ММ - 1941 - хаки", "ГАЗ-ММ 1941 бортовой"),
        ("article:H281B", "ММ - 1941 - темно-зеленый", "ГАЗ-ММ 1941 бортовой"),
        ("article:H282A", "ААА - 1943 - песочный", "ГАЗ-ААА 1943 военного времени"),
        ("article:H282B", "ААА - 1943 - зеленый", "ГАЗ-ААА 1943 военного времени"),
        ("article:H2920", "516 бортовой - хаки", "МАЗ-516 бортовой 6×2 с подъёмной осью"),
        (
            "article:H2930",
            "516А бортовой - голубой/синий",
            "МАЗ-516А бортовой 6×2 с подъёмной осью",
        ),
        (
            "article:H294",
            "516Б бортовой тент - голубой",
            "МАЗ-516Б бортовой 6×2 с подъёмной осью и тентом",
        ),
        (
            "article:H295",
            "516Б бортовой тент - зелёный",
            "МАЗ-516Б бортовой 6×2 с подъёмной осью и тентом",
        ),
        (
            "article:H2960",
            "53352 бортовой тент - св.оранжевый",
            "МАЗ-53352 длиннобазный бортовой с тентом",
        ),
        (
            "article:H2970",
            "53352 бортовой тент - жёлтый",
            "МАЗ-53352 длиннобазный бортовой с тентом",
        ),
        ("article:H2980", "514 бортовой - оранжевый/зелёный", "МАЗ-514 бортовой 6×4"),
        ("article:H2990", "514 бортовой - жёлтый/синий", "МАЗ-514 бортовой 6×4"),
        (
            "article:H363A",
            "Модель 61 (фаэтон) - чёрный",
            "ГАЗ-61-40 фаэтон 4×4 с поднятым тентом",
        ),
        (
            "article:H363B",
            "Модель 61 (фаэтон) - синий",
            "ГАЗ-61-40 фаэтон 4×4 с поднятым тентом",
        ),
        ("article:H2600", "53-12 бортовой, бежевый / зеленый", "ГАЗ-53-12 бортовой"),
        ("article:H2621", "63А высокий борт, хаки, матовый", "ГАЗ-63А высокий борт"),
        ("article:H262A", "Модель 63A - Темно-зеленый", "ГАЗ-63А высокий борт"),
        ("article:H262B", "Модель 63A - Зеленый", "ГАЗ-63А высокий борт"),
        ("article:H227", "ЗиС-5В бортовой - зеленый", "ЗИС-5В бортовой"),
        ("article:H2660", "ЗиС-5В бортовой - зелёный", "ЗИС-5В бортовой"),
        ("article:H2661", "5В бортовой - тёмно-зелёный", "ЗИС-5В бортовой"),
        ("article:H2670", "5В бортовой - песочный", "УралЗИС-5В бортовой"),
        ("article:H2671", "5В бортовой - зелёный", "УралЗИС-5В бортовой"),
        ("article:H2680", "6 бортовой, т.зеленый", "ЗИС-6 бортовой"),
        ("article:H2681", "ЗиС-6 бортовой - тёмно-синий", "ЗИС-6 бортовой"),
        ("article:Н-2681", "ЗиС-6 бортовой - тёмно-зелёный", "ЗИС-6 бортовой"),
        ("article:H2800", "ЯГ-10 бортовой, серый агат", "ЯГ-10 бортовой"),
        ("article:H2801", "ЯГ-10 бортовой, оливковый светлый", "ЯГ-10 бортовой"),
        ("article:H2802", "ЯГ-10 бортовой, оливковый темный", "ЯГ-10 бортовой"),
        (
            "article:H2882",
            "КрАЗ-255Б бортовой тент - голубой",
            "КрАЗ-255Б бортовой с тентом",
        ),
        (
            "article:H288B",
            "КрАЗ-255Б бортовой тент - хаки/бежевый",
            "КрАЗ-255Б бортовой с тентом",
        ),
        (
            "article:H288C",
            "КрАЗ-255Б бортовой тент - хаки/серый",
            "КрАЗ-255Б бортовой с тентом",
        ),
        (
            "article:H2892",
            "КрАЗ-255Б1 бортовой тент - оранжевый",
            "КрАЗ-255Б поздний бортовой с тентом и коробчатой светотехникой",
        ),
        (
            "article:H289B",
            "КрАЗ-255Б1 бортовой тент - песочный",
            "КрАЗ-255Б поздний бортовой с тентом и коробчатой светотехникой",
        ),
        (
            "article:H289C",
            "КрАЗ-255Б1 бортовой тент - хаки",
            "КрАЗ-255Б поздний бортовой с тентом и коробчатой светотехникой",
        ),
        (
            "article:H6510a",
            "Модель 03-30 гражданский, зеленый",
            "ГАЗ-03-30 гражданский автобус, жёлто-зелёный",
        ),
        (
            "article:H6510b",
            "Модель 03-30 гражданский, красный",
            "ГАЗ-03-30 гражданский автобус, жёлто-красный",
        ),
        (
            "article:H6510c",
            "Модель 03-30 гражданский, синий",
            "ГАЗ-03-30 гражданский автобус, жёлто-синий",
        ),
        (
            "article:H2421To",
            "C41R13 бортовой (с тентом и обтекателем), бордовый / серый",
            "ГАЗон NEXT C41R13 короткобазный бортовой с серым тентом и обтекателем, бордовый",
        ),
        (
            "article:H2422TO",
            "C41R13 бортовой (с тентом и обтекателем), зеленый / серый",
            "ГАЗон NEXT C41R13 короткобазный бортовой с серым тентом и обтекателем, зелёный",
        ),
        (
            "article:H2431TO",
            "C41R33 бортовой (с тентом и обтекателем), зеленый / серый",
            "ГАЗон NEXT C41R33 длиннобазный бортовой с серым тентом и обтекателем, зелёный",
        ),
        (
            "article:H2432To",
            "C41R33 бортовой (с тентом и обтекателем), голубой / серый",
            "ГАЗон NEXT C41R33 длиннобазный бортовой с серым тентом и обтекателем, голубой",
        ),
        (
            "article:H952",
            "КрАЗ-255В «Аэрофлот» балластный тягач с тентом - красный",
            "КрАЗ-255В (релиз Н952) «Аэрофлот», красный балластный тягач с белым тентом",
        ),
        (
            "article:H2311",
            "C42R31 бортовой с тентом, серебристый / серый",
            "ГАЗон NEXT C42R31 семиместный бортовой с тентом, серебристый/серый",
        ),
        (
            "article:H2312",
            "C42R31 бортовой с тентом, черный / серый",
            "ГАЗон NEXT C42R31 семиместный бортовой с тентом, чёрный/серый",
        ),
        (
            "article:H2412T",
            "C42R31 бортовой (с тентом), тёмно-серый / серый",
            "ГАЗон NEXT C42R31 семиместный бортовой с тентом, тёмно-серый/серый",
        ),
        ("article:H6511d", "Модель 03-30 военный, болотный", "ГАЗ-03-30 военный автобус"),
        ("article:H6511e", "Модель 03-30 / хаки", "ГАЗ-03-30 военный автобус"),
        ("article:5335.01", "5335 бортовой Автоэкспорт - синий", "МАЗ-5335 бортовой Автоэкспорт"),
        ("article:5335.02", "5335 бортовой - красный/синий", "МАЗ-5335 бортовой"),
        ("article:H2060", "5337 бортовой - красный/синий", "МАЗ-5337 бортовой"),
        ("article:H2070", "5337 бортовой - голубой/серый", "МАЗ-5337 бортовой"),
        ("article:H2080", "5337 (бортовой) - хаки/зелёный", "МАЗ-5337 бортовой"),
        ("article:H2090", "53371 бортовой", "МАЗ-5337 бортовой"),
        (
            "article:H7030",
            "5551 самосвал - красный/синий",
            "МАЗ-5551 ранний самосвал (1985–1993), красная кабина/синий округло-рёберный кузов",
        ),
        (
            "article:H7040",
            "5551 самосвал - серый/жёлтый",
            "МАЗ-5551 самосвал (1991–1997), серая кабина/жёлтый округло-рёберный кузов",
        ),
        ("article:H956", "Самосвал 503Б 1968 г.", "МАЗ-503Б самосвал"),
        (
            "article:H957",
            "Самосвал 503А",
            "МАЗ-503А самосвал 1970 года с ранней однофарной кабиной",
        ),
        (
            "article:H958",
            "Самосвал 503А (1975)",
            "МАЗ-503А самосвал 1975 года с поздней четырёхфарной кабиной",
        ),
        ("article:H7590", "5549 самосвал - оранжевый", "МАЗ-5549 самосвал"),
        ("article:H759B", "5549 самосвал - бежевый/синий", "МАЗ-5549 самосвал"),
        ("article:H959", "Самосвал 5549 (1977)", "МАЗ-5549 самосвал"),
        ("article:H7920", "Модель 5432 (седельный тягач) - серый", "МАЗ-5432"),
        (
            "article:H251A",
            "Модель AA (ХРОМ ОБЛИЦОВКА РАДИАТОРА) - ЧЕРНЫЙ",
            "ГАЗ-АА довоенный бортовой грузовик, чёрный с хромированной облицовкой радиатора",
        ),
        ("article:H253A", "ММ - 1946 - серый двухцветный", "ГАЗ-ММ 1946 послевоенный бортовой"),
        ("article:H253B", "ММ - 1946 - бежевый с коричневым", "ГАЗ-ММ 1946 послевоенный бортовой"),
        (
            "article:H361a",
            "Модель 61-73 - зелёный",
            "ГАЗ-61-73 полноприводный закрытый седан, зелёный матовый",
        ),
        ("article:H553A", "Модель 4 Пикап - чёрный", "ГАЗ-4 пикап"),
        ("article:H553B", "Модель 4 Пикап - коричневый", "ГАЗ-4 пикап"),
        ("article:H551A", "Модель 11-415 - Черный", "ГАЗ-11-415 пикап"),
        ("article:H551B", "Модель 11-415 - серый", "ГАЗ-11-415 пикап"),
        ("article:H554A", "Модель 4 Пикап (тент) - Зеленый", "ГАЗ-4 пикап с тентом"),
        ("article:H554B", "Модель 4 Пикап (тент) - темно-зелёный/чёрный", "ГАЗ-4 пикап с тентом"),
        ("article:H7000", "Модель 5428 седельный тягач - белый", "МАЗ-5428 седельный тягач"),
        ("article:H7001", "Модель 5428 седельный тягач - бирюзовый", "МАЗ-5428 седельный тягач"),
        ("article:H7060", "555102 самосвал - жёлтый/оранжевый", "МАЗ-555102 самосвал"),
        ("article:H7620", "Модель 5429 седельный тягач - белый", "МАЗ-5429 седельный тягач"),
        ("article:H7621", "Модель 5429 седельный тягач - зелёный", "МАЗ-5429 седельный тягач"),
        ("article:H7600", "Модель 504Б седельный тягач - голубой", "МАЗ-504Б седельный тягач"),
        ("article:H7601", "Модель 504Б седельный тягач - зелёный", "МАЗ-504Б седельный тягач"),
        ("article:H7610", "Модель 504А седельный тягач - синий", "МАЗ-504А седельный тягач"),
        ("article:H7611", "Модель 504А седельный тягач - красный", "МАЗ-504А седельный тягач"),
        (
            "article:H7900",
            "Модель 5433 седельный тягач - оранжевый",
            "МАЗ-5433 седельный тягач (1987-1993)",
        ),
        (
            "article:H7901",
            "Модель 5433 седельный тягач - голубой",
            "МАЗ-5433 седельный тягач (1987-1993)",
        ),
        (
            "article:H7910",
            "Модель 5433 седельный тягач - бежевый",
            "МАЗ-5433 седельный тягач (1991-1997)",
        ),
        (
            "article:H7911",
            "Модель 5433 седельный тягач - белый",
            "МАЗ-5433 седельный тягач (1991-1997)",
        ),
        (
            "article:H717",
            "Модель 508В седельный тягач (1962) - зелёный",
            "МАЗ-508В полноприводный седельный тягач (1962)",
        ),
        (
            "article:H717-DIS",
            "Модель 508В седельный тягач (1962) - хаки",
            "МАЗ-508В полноприводный седельный тягач (1962)",
        ),
        (
            "article:H7010",
            "Модель 515А седельный тягач «Автопробег» - тёмно-красный",
            "МАЗ-515А опытный седельный тягач (1974)",
        ),
        (
            "article:H7011",
            "Модель 515А седельный тягач - синий",
            "МАЗ-515А опытный седельный тягач (1974)",
        ),
        (
            "article:H7020",
            "Модель 515В седельный тягач - бежевый",
            "МАЗ-515Б опытный седельный тягач (1977)",
        ),
        (
            "article:H7021",
            "Модель 515В (1977) седельный тягач - светло-серый",
            "МАЗ-515Б опытный седельный тягач (1977)",
        ),
        (
            "article:H7090",
            "Модель 54326 (седельный тягач) - белый",
            "МАЗ-54326 седельный тягач (1988-1993)",
        ),
        (
            "article:H710",
            "Модель 64226 седельный тягач - красный",
            "МАЗ-64226 седельный тягач (1989-1993)",
        ),
        ("article:H711", "5516 самосвал - голубой/оранжевый", "МАЗ-5516 самосвал (1995)"),
        ("article:H712", "551603 самосвал - белый/жёлтый", "МАЗ-5516 самосвал (1995)"),
        (
            "article:H8510",
            "5205 п/прицеп с тентом - синий",
            "МАЗ-5205 двухосный бортовой полуприцеп с тентом",
        ),
        (
            "article:H8520",
            "5205 п/прицеп - синий",
            "МАЗ-93801/2 одноосный бортовой полуприцеп с тентом",
        ),
        (
            "article:H853",
            "5205А п/прицеп с тентом - голубой/серый",
            "МАЗ-5205А двухосный бортовой полуприцеп с тентом",
        ),
        (
            "article:H854",
            "9380-2 п/прицеп с тентом - голубой/серый",
            "МАЗ-9380-2 одноосный бортовой полуприцеп с тентом",
        ),
        ("article:H8550", "5205 п/прицеп - синий", "МАЗ-5205 двухосный бортовой полуприцеп"),
        ("article:H8560", "5205А п/прицеп, синий", "МАЗ-5205А двухосный бортовой полуприцеп"),
        (
            "article:H785",
            "504В с п/прицепом 5205А «Sovtransavto» - голубой",
            "МАЗ-504В с двухосным полуприцепом МАЗ-5205А «Совтрансавто», голубой",
        ),
        (
            "article:H789",
            "504В с п/прицепом 5205А «Sovtransavto» - белый",
            "МАЗ-504В с двухосным полуприцепом МАЗ-5205А «Совтрансавто», белый",
        ),
        ("article:H8570", "93801/2 п/прицеп - хаки", "МАЗ-93801/2 одноосный бортовой полуприцеп"),
        ("article:H8580", "9380-2 п/прицеп - серый", "МАЗ-9380-2 одноосный бортовой полуприцеп"),
        ("article:H863", "п/прицеп 5205", "МАЗ-5205 двухосный бортовой полуприцеп"),
        (
            "article:H864",
            "п/прицеп 9380 (1986)",
            "МАЗ-9380 одноосный бортовой полуприцеп (1981-1986)",
        ),
        (
            "article:H865",
            "п/прицеп 9380 (1981)",
            "МАЗ-9380 одноосный бортовой полуприцеп (1981-1986)",
        ),
        (
            "article:H7830",
            "Модель 504В седельный тягач - синий",
            "МАЗ-504В седельный тягач (1970-1977)",
        ),
        (
            "article:H7840",
            "Модель 504В (седельный тягач) - голубой",
            "МАЗ-504В седельный тягач (1977-1982)",
        ),
        (
            "article:H7930",
            "Модель 54322 (седельный тягач) - жёлтый",
            "МАЗ-54322 седельный тягач (1985-1988)",
        ),
        (
            "article:H7940",
            "Модель 54321 (седельный тягач) - зелёный",
            "МАЗ-54321 седельный тягач (1988-1991)",
        ),
        (
            "article:H7950",
            "Модель 54327 (седельный тягач) - бежевый",
            "МАЗ-54327 седельный тягач (1988-1999)",
        ),
        (
            "article:H796",
            "Модель 6422 седельный тягач - синий",
            "МАЗ-6422 седельный тягач (1981-1985)",
        ),
        ("article:H7970", "Модель 64227 седельный тягач", "МАЗ-64227 седельный тягач (1985-1988)"),
        (
            "article:H7980",
            "Модель 64221 седельный тягач - голубой",
            "МАЗ-64221 седельный тягач (1989-1991)",
        ),
        ("article:H7990", "64224 (седельный тягач) - yellow", "МАЗ-64224 седельный тягач (с 1989)"),
        (
            "article:H975",
            "511 самосвал с бортовой разгрузкой - зелёный",
            "МАЗ-511 опытный самосвал с двусторонней боковой разгрузкой (1962)",
        ),
        (
            "article:H976",
            "511Б самосвал с бортовой разгрузкой - бирюзовый",
            "МАЗ-511Б опытный самосвал с двусторонней боковой разгрузкой",
        ),
        (
            "article:H977",
            "511А самосвал с боковой разгрузкой - жёлтый",
            "МАЗ-511А опытный самосвал с двусторонней боковой разгрузкой (1970)",
        ),
        (
            "article:H978",
            "5111 самосвал с боковой разгрузкой - голубой/жёлтый",
            "МАЗ-5111 опытный самосвал с двусторонней боковой разгрузкой",
        ),
        (
            "article:H990",
            "Cедельный тягач 515, 1965 г.в., с колесной формулой 6х4.",
            "МАЗ-515 опытный седельный тягач 6×4 (1965)",
        ),
        (
            "article:H991",
            "Cедельный тягач 504, 1963 г.в., колесная база - 3200 мм.",
            "МАЗ-504 опытный седельный тягач (1963)",
        ),
        (
            "article:H980",
            "Модель 503Б (1963) самосвал - жёлтый/зелёный",
            "МАЗ-503Б опытный самосвал с прямобортным кузовом (1963)",
        ),
        (
            "article:H981",
            "Модель 503 (1963) самосвал - голубой/синий",
            "МАЗ-503 опытный самосвал с ковшовым кузовом (1963)",
        ),
        (
            "article:H982",
            "Модель 510 (1962) самосвал - красный",
            "МАЗ-510 опытный одноместный самосвал (1962)",
        ),
        (
            "article:H983",
            "Модель 510Б (1962) самосвал - голубой/синий",
            "МАЗ-510Б опытный одноместный самосвал (1962)",
        ),
        (
            "article:H716",
            "509П лесовоз (1965), светло-зеленый",
            "МАЗ-509П полноприводный лесовоз (1965-1969)",
        ),
        (
            "article:H719",
            "Модель 5431 седельный тягач - синий",
            "МАЗ-5431 полноприводный седельный тягач 4×4",
        ),
        (
            "article:H720",
            "Модель 520 седельный тягач - голубой",
            "МАЗ-520 опытный седельный тягач 6×2 с двумя управляемыми осями (1965)",
        ),
        ("article:H969", "Автоцистерна АЦПТ-5,6 (500Ш)", "МАЗ-500Ш АЦПТ-5,6 молоковоз (1965-1970)"),
        (
            "article:H970",
            "Автоцистерна АЦПТ-5,6 (500A)",
            "МАЗ-500А АЦПТ-5,6 молоковоз, переходное исполнение",
        ),
        (
            "article:P101B",
            "Модель 21И - светло-зелёный",
            "ГАЗ-21И Волга второй серии с решёткой «акулья пасть» (1958–1962), светло-зелёная",
        ),
        ("article:H151A", "КИМ 10-50 - белый", "КИМ-10-50 двухдверный седан, белый"),
        ("article:H151B", "КИМ 10-50 - серый", "КИМ-10-50 двухдверный седан, серый"),
        ("article:H151C", "КИМ 10-50 - голубой", "КИМ-10-50 двухдверный седан, голубой"),
        ("article:H151D", "КИМ 10-50 - красный", "КИМ-10-50 двухдверный седан, красный"),
        (
            "article:H152A",
            "КИМ 10-51 - серый",
            "КИМ-10-51 двухдверный открытый фаэтон со сложенным тентом, серый",
        ),
        (
            "article:H152B",
            "КИМ 10-51 - голубой",
            "КИМ-10-51 двухдверный открытый фаэтон со сложенным тентом, голубой",
        ),
        (
            "article:H152C",
            "КИМ 10-51 - красный",
            "КИМ-10-51 двухдверный открытый фаэтон со сложенным тентом, красный",
        ),
        (
            "article:H152D",
            "КИМ 10-51 - горчичный",
            "КИМ-10-51 двухдверный открытый фаэтон со сложенным тентом, горчичный",
        ),
        (
            "article:H365",
            "61 (4х4), зеленый",
            "ГАЗ-61 ранний полноприводный открытый фаэтон 4×4, зелёный",
        ),
        (
            "article:H362b",
            "Модель 61-72 - чёрный",
            "ГАЗ-61-72 закрытый седан с запасным колесом на переднем крыле, чёрный",
        ),
        (
            "article:H7070",
            "55514020 (самосвал) - серый/синий",
            "МАЗ-5551-4020 самосвал (1996–1999), серая кабина/синий округло-рёберный кузов",
        ),
        (
            "article:H708",
            "55514023 самосвал - красный/оранжевый",
            "МАЗ-5551-4023 самосвал (1997–1999), красная кабина/оранжевый округло-рёберный кузов",
        ),
        ("article:H364b", "Модель 61-415 - чёрный", "ГАЗ-61-415 опытный пикап 4×4 с тентом (1940)"),
        ("article:H751A", "Модель M1 Такси - чёрный", "ГАЗ-М1 опытный такси (1936)"),
        (
            "article:H765",
            "516 Leipziger Messe (к/ф «Мировой парень»)",
            "МАЗ-516 «Мировой парень» Leipziger Messe (1971)",
        ),
        (
            "article:H718",
            "Модель 508В/504Г седельный тягач - красный",
            "МАЗ-508В полноприводный седельный тягач (1962)",
        ),
        ("article:H752A", "Модель 3 (6) Такси - Черный/Бежевый", "ГАЗ-3 специализированное такси"),
        ("article:H752B", "Модель 3 (6) Такси - Черный/Серый", "ГАЗ-3 специализированное такси"),
        (
            "article:H753",
            "ААА - Каракумский Пробег",
            "ГАЗ-ААА опытный участник Каракумского пробега (1933)",
        ),
        ("article:H7660", "516А «Avtoexport»", "МАЗ-516А бортовой 6×2 с подъёмной осью"),
        ("article:H748", "КрАЗ-6322 экскаватор ЭОВ-4422", "КрАЗ-6322 экскаватор ЭОВ-4421МУ"),
        ("article:H974", "Автоцистерна АЦПТ-6,2 (5334)", "МАЗ-5335 АЦПТ-6,2 молоковоз"),
        (
            "article:H961",
            'АЦ-8 (500А) АвтоЦистерна "Огнеопасно" - хаки',
            "МАЗ-500А АЦ-8 автоцистерна для нефтепродуктов (1970), хаки",
        ),
        (
            "article:H960",
            'АЦ-8 (500Б) АвтоЦистерна "Огнеопасно" - зелёный/серый',
            "МАЗ-500 ранний АЦ-8 автоцистерна (релиз «Минский-500Б»), зелёный/серый",
        ),
        (
            "article:H962",
            'АЦ-8 (5334) АвтоЦистерна "Огнеопасно" - синий/оранжевый',
            "МАЗ-5334 АЦ-8 автоцистерна для нефтепродуктов (1979), синий/оранжевый",
        ),
        ("article:H200", "514 бортовой тент - красный", "МАЗ-514Б бортовой с тентом (1974)"),
        (
            "article:H216",
            "514Б, (6х4), бортовой грузовик с тентом версия COBTPAHCABTO",
            "МАЗ-514Б бортовой с тентом, релиз «Совтрансавто»",
        ),
        ("article:H229", "5М бортовой - зеленый", "УралЗИС-5М бортовой"),
        (
            "article:P103A",
            "Модель 22 - слоновая кость",
            "ГАЗ-22 «Волга» грузопассажирский универсал третьей серии, слоновая кость",
        ),
        (
            "article:P109A",
            "Модель М-20 - бежевый",
            "ГАЗ-М20 «Победа» гражданский седан, бежевый",
        ),
        (
            "article:P109B",
            "Модель М-20 - тёмно-синий",
            "ГАЗ-М20 «Победа» гражданский седан, тёмно-синий",
        ),
        (
            "article:P102B",
            'ГАЗ 3110 "Волга" - синий',
            "ГАЗ-3110 «Волга» ранний седан, синий",
        ),
        ("article:H2860", "5335 бортовой Автоэкспорт, синий", "МАЗ-5335 бортовой Автоэкспорт"),
        ("article:H2861", "5335 бортовой, красный с голубым", "МАЗ-5335 бортовой"),
        ("article:H351A", "64, бежевый", "ГАЗ-64"),
        ("article:H351B", "64, светло-желтый", "ГАЗ-64"),
        ("article:H351C", "64, болотный", "ГАЗ-64"),
        ("article:H3520", "64 военный полноприводный автомобиль, камуфляж", "ГАЗ-64 военный"),
        ("article:H3521", "64 военный полноприводный автомобиль, хаки", "ГАЗ-64 военный"),
        ("article:H358A", "61-40 с тентом, св.зеленый", "ГАЗ-61-40 с тентом"),
        ("article:H358B", "61-40 с тентом, темно-зеленый", "ГАЗ-61-40 с тентом"),
        ("article:H359", "61-417 без тента, болотный", "ГАЗ-61-417 без тента"),
    ],
)
def test_verified_source_release_indices_resolve_identity_review_items(
    source_record_key: str, name: str, canonical: str
) -> None:
    result = resolve_source_title(
        source_key="nash-avtoprom.catalogue",
        source_record_key=source_record_key,
        name=name,
    )

    assert result.canonical_name == canonical
    assert result.identity_confidence == "high"
    assert result.granularity == "exact_modification"
    assert result.unresolved_reason is None
    assert result.parser == "source-release-index-v1:nash-avtoprom.catalogue"


def test_exact_deagostini_issue_separates_unrelated_nati_2_releases() -> None:
    passenger = resolve_source_title(
        source_key="deagostini.autolegends-ussr",
        source_record_key="main:139",
        name="NATI-2 (1931-1933)",
    )
    half_track = resolve_source_title(
        source_key="deagostini.autolegends-ussr",
        source_record_key="main:233",
        name="NATI-2 (1932)",
    )

    assert passenger.canonical_name == "НАТИ-II легковой фаэтон"
    assert half_track.canonical_name == "НАТИ-2 полугусеничный вездеход"
    assert passenger.prototype_key != half_track.prototype_key
    assert (
        passenger.parser
        == half_track.parser
        == ("source-release-index-v1:deagostini.autolegends-ussr")
    )


@pytest.mark.parametrize(
    ("source_record_key", "name", "canonical"),
    [
        (
            "saratov:numbered:A3",
            "Москвич-426",
            "Москвич-426 ранний универсал",
        ),
        (
            "saratov:numbered:A4",
            "Москвич-427",
            "Москвич-427 универсал",
        ),
        (
            "saratov:numbered:A5",
            "Москвич-433",
            "Москвич-433 фургон",
        ),
        (
            "saratov:numbered:A6",
            "Москвич-434",
            "Москвич-434 фургон",
        ),
    ],
)
def test_saratov_moskvich_releases_keep_distinct_fascia_identities(
    source_record_key: str, name: str, canonical: str
) -> None:
    result = resolve_source_title(
        source_key="saratov.project-curated-workbook",
        source_record_key=source_record_key,
        name=name,
    )

    assert result.canonical_name == canonical
    assert result.identity_confidence == "high"
    assert result.granularity == "exact_modification"
    assert result.unresolved_reason is None
    assert result.parser == "source-release-index-v1:saratov.project-curated-workbook"


def test_saratov_round_and_rectangular_fascia_releases_never_share_targets() -> None:
    resolved = {
        article: resolve_source_title(
            source_key="saratov.project-curated-workbook",
            source_record_key=f"saratov:numbered:{article}",
            name=name,
        ).prototype_key
        for article, name in {
            "A3": "Москвич-426",
            "A4": "Москвич-427",
            "A5": "Москвич-433",
            "A6": "Москвич-434",
        }.items()
    }

    assert len(set(resolved.values())) == 4
    assert resolved["A3"] != resolved["A4"]
    assert resolved["A5"] != resolved["A6"]


@pytest.mark.parametrize(
    ("source_record_key", "name", "canonical"),
    [
        (
            "saratov:numbered:A18",
            "РАФ-2203",
            "РАФ-2203 ранний дорестайлинговый пассажирский микроавтобус",
        ),
        (
            "saratov:numbered:A21",
            "РАФ-2907",
            "РАФ-2907 сопровождение Олимпийского огня Москва 1980",
        ),
        (
            "saratov:numbered:A24",
            "ГАЗ-24-02 / 24-03 Скорая помощь",
            "ГАЗ-24-03 Волга скорая медицинская помощь",
        ),
        (
            "saratov:numbered:A25",
            "РАФ-2203 ГАИ",
            "РАФ-2203 патрульный микроавтобус ГАИ СССР",
        ),
        (
            "saratov:numbered:A27",
            "РАФ-М-22031 Скорая помощь",
            "РАФ-22031 скорая медицинская помощь",
        ),
        (
            "saratov:numbered:A41",
            "УАЗ-452В",
            "УАЗ-452В ранний гражданский пассажирский микроавтобус",
        ),
        (
            "saratov:unnumbered:vaz-2108",
            "ВАЗ-2108",
            "ВАЗ-2108 ранний трёхдверный хэтчбек с коротким крылом",
        ),
        (
            "saratov:unnumbered:vaz-2109",
            "ВАЗ-2109",
            "ВАЗ-2109 ранний пятидверный хэтчбек с коротким крылом",
        ),
    ],
)
def test_saratov_wave_two_releases_keep_exact_body_and_service_identity(
    source_record_key: str, name: str, canonical: str
) -> None:
    result = resolve_source_title(
        source_key="saratov.project-curated-workbook",
        source_record_key=source_record_key,
        name=name,
    )

    assert result.canonical_name == canonical
    assert result.identity_confidence == "high"
    assert result.granularity == "exact_modification"
    assert result.unresolved_reason is None
    assert result.parser == "source-release-index-v1:saratov.project-curated-workbook"


def test_saratov_wave_two_service_and_body_variants_do_not_share_targets() -> None:
    rows = {
        "A18": ("saratov:numbered:A18", "РАФ-2203"),
        "A21": ("saratov:numbered:A21", "РАФ-2907"),
        "A24": ("saratov:numbered:A24", "ГАЗ-24-02 / 24-03 Скорая помощь"),
        "A25": ("saratov:numbered:A25", "РАФ-2203 ГАИ"),
        "A27": ("saratov:numbered:A27", "РАФ-М-22031 Скорая помощь"),
        "A41": ("saratov:numbered:A41", "УАЗ-452В"),
        "VAZ2108": ("saratov:unnumbered:vaz-2108", "ВАЗ-2108"),
        "VAZ2109": ("saratov:unnumbered:vaz-2109", "ВАЗ-2109"),
    }
    resolved = {
        article: resolve_source_title(
            source_key="saratov.project-curated-workbook",
            source_record_key=source_record_key,
            name=name,
        ).prototype_key
        for article, (source_record_key, name) in rows.items()
    }

    assert len(set(resolved.values())) == len(resolved)


def test_saratov_a42_remains_early_zil_115_4104_pending_identity_review() -> None:
    result = resolve_source_title(
        source_key="saratov.project-curated-workbook",
        source_record_key="saratov:numbered:A42",
        name="ЗИЛ-115 (ЗИЛ-4104)",
    )

    assert result.canonical_name == "ЗИЛ-115 (ЗИЛ-4104) серийный лимузин"
    assert result.prototype_key == "resolved:zil-115-zil-4104-seriinyi-limuzin:ba5ad6c729"
    assert "41047" not in result.canonical_name


@pytest.mark.parametrize(
    ("source_key", "source_record_key", "name", "canonical"),
    [
        (
            "deagostini.autolegends-ussr",
            "main:132",
            'RAF-977D "Latvija" (1962-1968)',
            "РАФ-977Д ранний пассажирский микроавтобус",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:221",
            "RAF-977B «Latvija» (1957)",
            "РАФ-977В ранний пассажирский микроавтобус (1957)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:47",
            'RAF-977DM "Latvia" (1968-1975)',
            "РАФ-977ДМ пассажирский микроавтобус",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:113",
            "GAZ-21 (1937)",
            "ГАЗ-21 опытный трёхосный пикап повышенной проходимости 6×4 (1937)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:41",
            'M-21 "Volga" (1956-1958)',
            "ГАЗ-М21 Волга первой серии с решёткой со звездой (1956–1958)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:6",
            'GAZ-M21 "Volga" (1958-1962)',
            "ГАЗ-21И Волга второй серии с решёткой «акулья пасть» (1958–1962)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:208",
            "GAZ-21 «Volga» (1965-1970)",
            "ГАЗ-21Р Волга третьей серии с решёткой «китовый ус» (1965–1970)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:51",
            "KIM-10-50 (1940-1941)",
            "КИМ-10-50 двухдверный закрытый седан (1940–1941), серый",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:5",
            "Moskvich-400-420A (1949-1952)",
            "Москвич-400-420А четырёхдверный кабриолимузин (1949–1952), тёмно-синий",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:1",
            "Moskvich-407 (1958-1963)",
            "Москвич-407 ранний седан с облицовкой типа 402 и клыками бампера, голубой (1958–1960)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:204",
            "Moskvich-407 (1958-1963)",
            "Москвич-407 поздний седан с решётчатой облицовкой, вишнёво-белый (1962)",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:police:3",
            "Moskvich-407",
            "Москвич-407 милиция с красно-белой служебной полосой и синей мигалкой, светло-зелёный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:22",
            "ZIS-101А (1940-1941)",
            "ЗИС-101А модернизированный семиместный лимузин (1940–1941), изумрудно-зелёный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:P105A",
            "ЗиС-101А - чёрный",
            "ЗИС-101А модернизированный семиместный лимузин, чёрный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:P105B",
            "ЗиС-101А - синий",
            "ЗИС-101А модернизированный семиместный лимузин, синий",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:16",
            "ZIS-110 (1945-1958)",
            "ЗИС-110 серийный семиместный закрытый лимузин (1945–1958), чёрный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:P106A",
            "ЗиС-110 - чёрный",
            "ЗИС-110 серийный семиместный закрытый лимузин, чёрный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:P106B",
            "ЗиС-110 - зелёный",
            "ЗИС-110 серийный семиместный закрытый лимузин, зелёный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:111",
            'VAZ-2108 "Natasha" (1990-1995)',
            "ВАЗ-2108 Natasha экспортный кабриолет со сложенным мягким верхом, светло-зелёный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:21",
            'VAZ-2108 "Satélite" (1984-2003)',
            "ВАЗ-2108 Спутник ранний трёхдверный хэтчбек с коротким крылом, светло-зелёный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:264",
            'VAZ-2108 "Satellite Sputnik" (1984-2003)',
            "ВАЗ-2108 Спутник ранний трёхдверный хэтчбек с коротким крылом, серый металлик",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:10",
            'VAZ-2121 "Niva" (1977 -1994)',
            "ВАЗ-2121 Нива раннего выпуска (1977–1994), жёлтая",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:sport:7",
            'VAZ-2121 "Niva" Rally "París Dakar"',
            "ВАЗ-2121 Lada-Poch №157 ралли Париж–Дакар 1981 года, белая",
        ),
        (
            "deagostini.new-era",
            "main:10",
            "LADA Niva Urban",
            "LADA 4×4 Urban трёхдверная с интегрированными бамперами и легкосплавными колёсами, коричневый металлик",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:P1100",
            "МОСКВИЧ 400-420А, бежевый",
            "Москвич-400-420А четырёхдверный кабриолимузин, слоновая кость",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:P1101",
            "МОСКВИЧ 400-420А, серый",
            "Москвич-400-420А четырёхдверный кабриолимузин, серый базальт",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:13",
            'GAZ-13 "Gaviota" (1959-1981)',
            "ГАЗ-13 Чайка серийный закрытый седан (1959–1981), чёрный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:203",
            "GAZ-13 «Gaviota» |Prototipo E-2| (1959—1981)",
            "ГАЗ-13 Чайка опытный выставочный прототип Э-2, бело-бирюзовый (1958)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:248",
            'GAZ-13 "Gaviota" (1961-1982)',
            "ГАЗ-13Б Чайка открытый парадный фаэтон, чёрный (1961–1982)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:268",
            'GAZ-13 "Gaviota" (1959-1981)',
            "ГАЗ-13 Чайка серийный закрытый седан, белый (1959–1981)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:89",
            'GAZ-13C "Gaviota" (1968)',
            "ГАЗ-13С Чайка санитарный пятидверный универсал РАФ, чёрный (1973–1982)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2902",
            "КрАЗ-260 бортовой тент - оранжевый",
            "КрАЗ-260 бортовой с тентом, позднее упрощённое оперение (релиз заявлен как 1979), оранжевый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H290A",
            "КрАЗ-260 бортовой тент - зелёный",
            "КрАЗ-260 бортовой с тентом, позднее упрощённое оперение (релиз заявлен как 1979), зелёный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H290B",
            "КрАЗ-260 бортовой тент - зелёный матовый",
            "КрАЗ-260 бортовой с тентом, позднее упрощённое оперение (релиз заявлен как 1979), зелёный матовый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2911",
            "КрАЗ-260 бортовой тент - песочный",
            "КрАЗ-260 бортовой с тентом, позднее упрощённое оперение (1989), песочный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H291B",
            "КрАЗ-260 бортовой тент - тёмно-зелёный",
            "КрАЗ-260 бортовой с тентом, позднее упрощённое оперение (1989), тёмно-зелёный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:245",
            "ZIL-118KA Ambulancia (1978)",
            "ЗИЛ-118КА Юность специализированная скорая медицинская помощь (1978)",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:taxi:2",
            'RAF-977 MD "Latvija" Taxi de ruta fija',
            "РАФ-977ДМ маршрутное такси",
        ),
        (
            "deagostini.car-in-service",
            "main:28",
            "РАФ-977ДМ Маршрутное такси",
            "РАФ-977ДМ маршрутное такси",
        ),
        (
            "deagostini.car-in-service",
            "main:76",
            "РАФ-977ИМ скорая помощь",
            "РАФ-977ИМ скорая медицинская помощь",
        ),
        (
            "deagostini.car-in-service",
            "main:77",
            "АЦЖР-2,5-53А (ГАЗ-53А) перевозка живой рыбы",
            "АЦЖР-2,5-53А на шасси ГАЗ-53А, автоцистерна для перевозки живой рыбы",
        ),
        (
            "deagostini.car-in-service",
            "main:14",
            'ГАЗ-3302 "Ратник" Инкассаторский автомобиль',
            "Ратник-2945 на шасси ГАЗ-3302, бронированный инкассаторский автомобиль",
        ),
        (
            "deagostini.car-in-service",
            "main:20",
            'ГАЗ-М21Т "ВОЛГА" Такси ("красная шапочка")',
            "ГАЗ-М21Т «Волга» московское такси «Красная шапочка», белая с красно-оранжевой крышей",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H951",
            "КрАЗ-214В «ГСВГ» балластный тягач с тентом - хаки",
            "КрАЗ-214В балластный тягач ГСВГ с коротким кузовом и тентом, хаки",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H953",
            "КрАЗ-255В1 «Буксировка» балластный тягач - синий/красный",
            "КрАЗ-255В1 балластный тягач «Буксировка» с коротким открытым кузовом, синий/красный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H556",
            "A21R23 бортовой - зелёный/серебристый",
            "ГАЗель NEXT A21R23 бортовой стандартной базы, зелёная кабина/серебристая платформа",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H557",
            "A21R23 бортовой - серебристый",
            "ГАЗель NEXT A21R23 бортовой стандартной базы, серебристая",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H556 BC",
            "A21R23 рефрижератор, зеленый / серый",
            "ГАЗель NEXT A21R23 рефрижератор, зелёная кабина/серый кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H557 BC",
            "A21R23 рефрижератор, серебристый",
            "ГАЗель NEXT A21R23 рефрижератор, серебристый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H558",
            "A21R33 бортовой - бордовый/серебристый",
            "ГАЗель NEXT A21R33 длиннобазный бортовой, бордовая кабина/серебристая платформа",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H559",
            "A21R33 бортовой - белый/серебристый",
            "ГАЗель NEXT A21R33 длиннобазный бортовой, белая кабина/серебристая платформа",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H560",
            "A22R23 бортовой - белый/серебристый",
            "ГАЗель NEXT A22R23 бортовой с двухрядной кабиной, белый/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H561",
            "A22R23 бортовой - бордовый/серебристый",
            "ГАЗель NEXT A22R23 бортовой с двухрядной кабиной, бордовый/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H560 T",
            "A22R23 бортовой c тентом, белый / серый",
            "ГАЗель NEXT A22R23 бортовой с двухрядной кабиной и серым тентом, белый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H561 T",
            "A22R23 бортовой c тентом, бордовый / серый",
            "ГАЗель NEXT A22R23 бортовой с двухрядной кабиной и серым тентом, бордовый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H562",
            "A22R33 бортовой - зелёный/серебристый",
            "ГАЗель NEXT A22R33 длиннобазный бортовой с двухрядной кабиной, зелёный/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H563",
            "A22R33 бортовой - серебристый",
            "ГАЗель NEXT A22R33 длиннобазный бортовой с двухрядной кабиной, серебристый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H562 BC",
            "A22R33 рефрижератор, зеленый / серый",
            "ГАЗель NEXT A22R33 длиннобазный рефрижератор с двухрядной кабиной, зелёный/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H563 BC",
            "A22R33 рефрижератор, серебристый",
            "ГАЗель NEXT A22R33 длиннобазный рефрижератор с двухрядной кабиной, серебристый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H660",
            "A32R22 грузопассажирская - белый",
            "ГАЗель NEXT A32R22 короткобазный грузопассажирский цельнометаллический фургон, белый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H661",
            "A32R22 грузопассажирская - тёмно-серый",
            "ГАЗель NEXT A32R22 короткобазный грузопассажирский цельнометаллический фургон, тёмно-серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H658",
            "A65R22 пассажирская, серый",
            "ГАЗель NEXT A65R22 короткобазный пассажирский автобус, серебристый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H659",
            "A65R22 пассажирская - тёмно-красный мет",
            "ГАЗель NEXT A65R22 короткобазный пассажирский автобус, тёмно-красный металлик",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H652",
            "A65R32 пассажирская - белый",
            "ГАЗель NEXT A65R32 длиннобазный пассажирский автобус, белый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H653",
            "A65R32 пассажирская - бежевый мет",
            "ГАЗель NEXT A65R32 длиннобазный пассажирский автобус, бежевый металлик",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2341",
            "C41A21 бортовой с тентом, хаки / бежевый тент",
            "Садко NEXT C41A21 бортовой 4×4 с бежевым тентом, хаки",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2342",
            "C41A21 бортовой с тентом, темно-красный / серый",
            "Садко NEXT C41A21 бортовой 4×4 с серым тентом, тёмно-красный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2441",
            "C41A23 бортовой, красно-коричневый / серый",
            "Садко NEXT C41A23 бортовой 4×4, красно-коричневый/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2442",
            "C41A23 бортовой, хаки",
            "Садко NEXT C41A23 бортовой 4×4, хаки",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2441T",
            "C41A23 бортовой (с тентом), красно-коричневый / серый",
            "Садко NEXT C41A23 бортовой 4×4 с серым тентом, красно-коричневый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2442T",
            "C41A23 бортовой (с тентом), хаки",
            "Садко NEXT C41A23 бортовой 4×4 с тентом, хаки",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2321",
            "C41R11 бортовой с тентом, зеленый / серый",
            "ГАЗон NEXT C41R11 короткобазный бортовой 4×2 с серым тентом, зелёный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2322",
            "C41R11 бортовой с тентом, голубой / серый",
            "ГАЗон NEXT C41R11 короткобазный бортовой 4×2 с серым тентом, голубой",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2421",
            "C41R13 бортовой, бордовый / серый",
            "ГАЗон NEXT C41R13 короткобазный бортовой 4×2, бордовый/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2422",
            "C41R13 бортовой, зеленый / серый",
            "ГАЗон NEXT C41R13 короткобазный бортовой 4×2, зелёный/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2331",
            "C41R31 бортовой с тентом, зеленый / серый",
            "ГАЗон NEXT C41R31 длиннобазный бортовой 4×2 с серым тентом, тёмно-зелёный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2332",
            "C41R31 бортовой с тентом, красный / серый",
            "ГАЗон NEXT C41R31 длиннобазный бортовой 4×2 с серым тентом, красный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2451",
            "C42A33 бортовой, черный / серый",
            "Садко NEXT C42A33 бортовой 4×4, трёхдверная двухрядная кабина, чёрный/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2452",
            "C42A33 бортовой, серебристый / серый",
            "Садко NEXT C42A33 бортовой 4×4, трёхдверная двухрядная кабина, серебристый/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2451T",
            "C42A33 бортовой (с тентом), черный / серый",
            "Садко NEXT C42A33 бортовой 4×4 с серым тентом, трёхдверная двухрядная кабина, чёрный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2452t",
            "C42A33 бортовой (с тентом), серебристый / серый",
            "Садко NEXT C42A33 бортовой 4×4 с серым тентом, трёхдверная двухрядная кабина, серебристый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2411",
            "C42R33 бортовой, белый / серый",
            "ГАЗон NEXT C42R33 бортовой 4×2, трёхдверная двухрядная кабина, белый/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2412",
            "C42R33 бортовой, тёмно-серый / серый",
            "ГАЗон NEXT C42R33 бортовой 4×2, трёхдверная двухрядная кабина, тёмно-серый/серый",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:102",
            "ErAZ-762B (1976-1981)",
            "ЕрАЗ-762Б развозной фургон 1976–1979 годов, светло-синий с белым",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:241",
            "ErAZ-762B (1966-1996)",
            "ЕрАЗ-762В поздний развозной фургон 1979–1996 годов, зелёный с белой крышей",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:19",
            "GAZ-11-73 (1940-1948)",
            "ГАЗ-11-73 четырёхдверный седан 1940–1948 годов, защитный хаки",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:255",
            "GAZ-11-73 (1940-1948)",
            "ГАЗ-11-73 четырёхдверный седан 1940–1948 годов, чёрный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:18",
            'GAZ-22 "Volga" (1962-1970)',
            "ГАЗ-22 «Волга» грузопассажирский универсал третьей серии, голубой",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:P103A",
            "Модель 22 - слоновая кость",
            "ГАЗ-22 «Волга» грузопассажирский универсал третьей серии, слоновая кость",
        ),
        (
            "deagostini.car-in-service",
            "main:62",
            "1АЧ (ГАЗ-51А) Перевозка замороженных продуктов",
            "1АЧ на шасси ГАЗ-51А, рефрижератор «Мясо» с установкой УФ-3 (1963)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:185",
            "GAZ-20 «Victoria» (1946-1955)",
            "ГАЗ-М20А «Победа» такси, серо-белая с шашечками (1946–1955)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:189",
            "GAZ-3110 «Volga» (1997-2004)",
            "ГАЗ-3110 «Волга» ранний седан (1997–2004), чёрный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:257",
            'GAZ-3110 "Volga" (1997-2004)',
            "ГАЗ-3110 «Волга» ранний седан (1997–2004), морская волна",
        ),
        (
            "deagostini.car-in-service",
            "main:32",
            "АМО-Ф-15 Скорая медицинская помощь",
            "АМО-Ф-15 санитарный автомобиль московской скорой медицинской помощи (1920-е)",
        ),
        (
            "deagostini.car-in-service",
            "main:34",
            "ГАЗ-АА фургон Доставка хлеба",
            "ГАЗ-АА развозной хлебный фургон московского типа 1935 года, зелёно-бирюзовый с надписью «ХЛЕБ»",
        ),
        (
            "deagostini.car-in-service",
            "main:1",
            "ГАЗ-12Б ЗИМ Скорая помощь",
            "ГАЗ-12Б ЗИМ санитарный седан с задним загрузочным люком (1951)",
        ),
        (
            "deagostini.car-in-service",
            "main:15",
            "ГАЗ-2403 Скорая помощь",
            "ГАЗ-24-03 Волга скорая медицинская помощь, раннее исполнение (1975–1987)",
        ),
        (
            "deagostini.car-in-service",
            "main:56",
            'ГАЗ-3302 "ГАЗЕЛЬ" автоэвакуатор',
            "ГАЗ-3302 ГАЗель автоэвакуатор, рестайлинг 2003, бело-оранжевый",
        ),
        (
            "deagostini.car-in-service",
            "main:46",
            'ГАЗ-3302 "Газель" молоковоз',
            "ГАЗ-3302 ГАЗель молоковоз Г6-ОТА-1,3, рестайлинг 2003 (2006–2010)",
        ),
        (
            "deagostini.car-in-service",
            "main:42",
            "ГАЗ-3302 ГАЗель (бортовая с тентом) Дорожная служба",
            "ГАЗ-3302 ГАЗель «Дорожный мастер» патрульное звено 1998 года, ранняя кабина и высокий оранжевый тент",
        ),
        (
            "deagostini.car-in-service",
            "main:39",
            "ЗИЛ-41044 Парадный кабриолет",
            "ЗИЛ-41044 (115В) парадный двухдверный фаэтон 1981 года, светло-серый с оранжевым салоном",
        ),
        (
            "deagostini.car-in-service",
            "main:3",
            "ГАЗ-69 ПМГ-20 пожарная",
            "ГАЗ-69 ПМГ-20 пожарный автонасос АНП-20 под тентом (1954–1960-е)",
        ),
        (
            "deagostini.car-in-service",
            "main:2",
            'ГАЗ-М21Р "ВОЛГА" ГАИ СССР',
            "ГАЗ-М21Р Волга ГАИ СССР, жёлто-синяя милицейская (1965–1970)",
        ),
        (
            "deagostini.car-in-service",
            "main:49",
            "ЗИЛ-118А Скорая помощь",
            "ЗИЛ-118А Юность специализированная скорая с подъёмной крышей (1964)",
        ),
        (
            "deagostini.car-in-service",
            "main:50",
            "УАЗ-451Д Фургон Мебель",
            "УАЗ-451Д мебельный фургон «Доставка грузов населению» 1966 года, сине-белый высокий кузов с тремя малыми окнами",
        ),
        (
            "deagostini.car-in-service",
            "main:25",
            'РАФ-2203 "Дежурная часть ГАИ"',
            "РАФ-22033 оперативная лаборатория дежурной части ГАИ СССР",
        ),
        (
            "deagostini.new-era",
            "main:8",
            "LADA Kalina wagon",
            "LADA Kalina II универсал ВАЗ-2194 (2013–2018)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:46",
            "Moskvich-412 (1967-1976)",
            "Москвич-412 АЗЛК гражданский, прямоугольные фары (1969–1976)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:136",
            "IZH Moskvitch-412 IE (1969-1982)",
            "ИЖ-412ИЭ гражданский, круглая оптика и ранняя ижевская решётка (1969–1982)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:85",
            "IZH-412-028 (1982-2001)",
            "ИЖ-412-028 поздний гражданский седан с чёрной решёткой (1982–1997)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:212",
            "Moskvich-412 rally (1967-1976)",
            "Москвич-412 ралли Лондон–Мехико 1970, экипаж №28",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:sport:5",
            "Moskvich-412 Rally Europe Tour",
            "ИЖ-412 ралли Тур Европы 1971, экипаж №51, белый с чёрным капотом",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:sport:6",
            "IZH-412 Rally",
            "ИЖ-412 ралли №48, жёлтый с чёрным капотом",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:sport:8",
            "Moskvich-412 Rally Londres-Sídney",
            "Москвич-412 ралли Лондон–Сидней 1968, экипаж №20",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:158",
            "BARKAS B1000 (Alemania Democrática)",
            "Barkas B1000 ранний пассажирский микроавтобус 1962 года, серо-голубой",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:152",
            "FSO POLONEZ (Polonia)",
            "FSO Polonez 1500 MR'78 ранний 1978–1984 годов, оранжевый",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:267",
            'GAZ-3302-288 "GAZelle-Business" (2010)',
            "ГАЗ-3302-288 «ГАЗель-Бизнес» 2010 года, тёмно-красная кабина и серый тентованный бортовой кузов",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:186",
            "Jeep Willys (USA) (1942-1950)",
            "Willys MB армейский джип образца 1942 года, хаки",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:general:4",
            'GAZ-51A TSARM "Autobus Turístico"',
            "ГАЗ-51А ЦАРМ «Рица» открытый курортный экскурсионный автобус 1954 года, морская волна/белый",
        ),
        (
            "deagostini.new-era",
            "main:3",
            "UAZ Patriot Pickup",
            "УАЗ-23632 Пикап первого исполнения 2008 года, четырёхдверная пятиместная кабина, золотисто-коричневый",
        ),
        (
            "deagostini.new-era",
            "main:4",
            "GAZelle Next",
            "ГАЗель NEXT A32R32 Комби грузопассажирский цельнометаллический фургон 2016 года, оранжевый",
        ),
        (
            "deagostini.new-era",
            "main:19",
            "Lada Kalina Sport",
            "LADA Kalina Sport ВАЗ-1119 первого поколения, серо-бежевый металлик",
        ),
        (
            "deagostini.new-era",
            "main:13",
            "LADA Largus",
            "LADA Largus R90 пассажирский универсал 2012 года до рестайлинга, золотистый",
        ),
        (
            "deagostini.new-era",
            "main:18",
            "Lada Largus Wagon",
            "LADA Largus F90 цельнометаллический двухместный фургон до рестайлинга (2012), серый",
        ),
        (
            "deagostini.new-era",
            "main:33",
            "Lada Largus Cross",
            "LADA Largus Cross первого поколения до рестайлинга, синий",
        ),
        (
            "deagostini.new-era",
            "main:11",
            "LADA Priora",
            "LADA Priora ВАЗ-2170 седан до рестайлинга 2007–2013 годов, баклажан",
        ),
        (
            "deagostini.new-era",
            "main:1",
            "LADA Vesta",
            "LADA Vesta седан первого поколения до рестайлинга, оснащённая версия, цвет Лайм",
        ),
        (
            "deagostini.new-era",
            "main:34",
            "Lada Vesta Cross",
            "LADA Vesta Cross седан первого поколения до рестайлинга, синий",
        ),
        (
            "deagostini.new-era",
            "main:38",
            "Lada 4X4 FORA",
            "ВАЗ-212180 LADA 4×4 Fora Бронто, удлинённый на 300 мм трёхдверный кузов с высокой крышей (1996–2011), тёмно-зелёный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:240",
            "Moskvich-2142 (1997-2002)",
            "Москвич-2142 базовый короткобазный седан 1997–2002 годов, тёмно-серый",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:162",
            "NYSA 521 (Polonia)",
            "Nysa 521T Towos грузопассажирский фургон 1969–1974 годов, бело-коричневый",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:49",
            "ZIL-111 (1958-1963)",
            "ЗИЛ-111 правительственный лимузин первого исполнения 1958–1962 годов, чёрный",
        ),
        (
            "deagostini.car-in-service",
            "main:44",
            "АВИЯ-21Ф (синий фургон) Школьные завтраки",
            "AVIA A21F фургон «Школьные завтраки», синий с белой крышей и служебной надписью",
        ),
        (
            "deagostini.autolegends-trucks",
            "main:13",
            "Г6-ОТА-4.2 (ГАЗ-3307) Молоко",
            "ГАЗ-3307 Г6-ОТА-4,2 молоковоз (1989), белый с синим подрамником",
        ),
        (
            "deagostini.autolegends-trucks",
            "main:4",
            "ГАЗ-51А Топливозаправщик АЦ-2-51А",
            "ГАЗ-51А АЦ-2-51А топливозаправщик с низкой эллиптической цистерной (1955)",
        ),
        (
            "deagostini.autolegends-trucks",
            "main:20",
            "НАМИ-012",
            "НАМИ-012 первый опытный паровой грузовик 1948 года с жалюзийным машинным отделением",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H556 XO",
            "A21R23 хлебный фургон с обтекателем, зеленый / серый",
            "ГАЗель NEXT A21R23 хлебный фургон 2013 года с низким обтекателем, зелёная кабина/серый кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H557 XO",
            "A21R23 хлебный фургон с обтекателем, серебристый",
            "ГАЗель NEXT A21R23 хлебный фургон 2013 года с низким обтекателем, серебристый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H556 X",
            "A21R23 хлебный фургон, зеленый / серый",
            "ГАЗель NEXT A21R23 хлебный фургон 2013 года без обтекателя, зелёная кабина/серый пятидверный кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H557 X",
            "A21R23 хлебный фургон, серебристый",
            "ГАЗель NEXT A21R23 хлебный фургон 2013 года без обтекателя, серебристый пятидверный кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H558BO",
            "A21R33 фургон с обтекателем, бордовый",
            "ГАЗель NEXT A21R33 промтоварный фургон 2013 года с простым клиновидным обтекателем, бордовый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H559BO",
            "A21R33 фургон с обтекателем, белый",
            "ГАЗель NEXT A21R33 промтоварный фургон 2013 года с простым клиновидным обтекателем, белый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H560 TO",
            "A22R23 бортовой c тентом и обтекателем, белый / серый",
            "ГАЗель NEXT A22R23 короткобазный бортовой 2013 года с серым тентом и простым клиновидным обтекателем, белый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H561 TO",
            "A22R23 бортовой c тентом и обтекателем, бордовый / серый",
            "ГАЗель NEXT A22R23 короткобазный бортовой 2013 года с серым тентом и простым клиновидным обтекателем, бордовый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H562 TO",
            "A22R33 бортовой с тентом и обтекателем, зеленый / серый",
            "ГАЗель NEXT A22R33 длиннобазный бортовой 2013 года с серым тентом и простым клиновидным обтекателем, зелёный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H563 TO",
            "A22R33 бортовой с тентом и обтекателем, серебристый",
            "ГАЗель NEXT A22R33 длиннобазный бортовой 2013 года с серым тентом и простым клиновидным обтекателем, серебристый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H861",
            "Тягач 504 (3200 мм) + п/прицеп 9380 (1986)",
            "МАЗ-504 (база 3200 мм) с одноосным полуприцепом МАЗ-9380, исполнение 1986 года, голубой/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H862",
            "Тягач 504 (3200 мм) + п/прицеп 9380 (1981)",
            "МАЗ-504 (база 3200 мм) с одноосным полуприцепом МАЗ-9380, исполнение 1981 года, красный/синий",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H911",
            "АСМ ассенизаторская машина на шасси ЗиС-5",
            "ЗИС-5 АСМ безнасосная ассенизационная машина с задней всасывающей петлёй и газовакуумной арматурой, серая",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H989",
            "АЦ-8(5334) - миротворческие силы ООН (UN) (L.E.760pcs)",
            "МАЗ-5334 АЦ-8 миротворческих сил ООН, полностью белый, с UN на кабине и INFLAMMABLE на цистерне",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H562 X",
            "A22R33 хлебный фургон, зеленый / серый",
            "ГАЗель NEXT A22R33 хлебный фургон 2013 года, двойная кабина, три секционные двери справа, зелёный/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H563 X",
            "A22R33 хлебный фургон, серебристый",
            "ГАЗель NEXT A22R33 хлебный фургон 2013 года, двойная кабина, три секционные двери справа, серебристый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H662",
            "A31R22 фургон, белый",
            "ГАЗель NEXT A31R22 цельнометаллический грузовой фургон 2016 года, белый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H663",
            "A31R22 фургон, серый",
            "ГАЗель NEXT A31R22 цельнометаллический грузовой фургон 2016 года, серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H656",
            "A31R32 фургон, белый",
            "ГАЗель NEXT A31R32 длиннобазный цельнометаллический фургон 2016 года, белый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H657",
            "A31R32 фургон, синий",
            "ГАЗель NEXT A31R32 длиннобазный цельнометаллический фургон 2016 года, синий",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2050",
            "КрАЗ-250 поздний, бортовой - бежевый",
            "КрАЗ-250 поздний бортовой 6×4 (1985–1995), бежевая кабина/светлая платформа",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2051",
            "КрАЗ-250 поздний, бортовой - серый",
            "КрАЗ-250 поздний бортовой 6×4 (1985–1995), серый",
        ),
        (
            "deagostini.car-in-service",
            "main:24",
            "ГАЗ-55 Военная санитарная служба",
            "ГАЗ-55 военный санитарный автомобиль на шасси ГАЗ-ММ с закрытым специализированным кузовом (1938)",
        ),
        (
            "deagostini.car-in-service",
            "main:67",
            "БА-6 Бронеавтомобиль",
            "БА-6 средний пушечный бронеавтомобиль на шасси ГАЗ-ААА (1936)",
        ),
        (
            "deagostini.autolegends-trucks",
            "main:2",
            "ЗиС-151 «Катюша» [БМ-13]",
            "ЗИС-151 БМ-13НН послевоенная реактивная установка с шестнадцатью направляющими (1949)",
        ),
        (
            "deagostini.autolegends-trucks",
            "main:10",
            "ГАЗ-3307 Фургон для перевозки хлеба",
            "ГАЗ-3307 Спектр-Авто 27901 хлебный фургон с пятью правыми боковыми дверями (около 2010)",
        ),
        (
            "deagostini.autolegends-trucks",
            "main:31",
            "МАЗ-5551",
            "МАЗ-5551 ранний самосвал (1988), красная кабина/хаки, низкий округло-рёберный кузов",
        ),
        (
            "deagostini.car-in-service",
            "main:69",
            "КАМАЗ-5320 (цистерна) Перевозка нефтепродуктов",
            "КАМАЗ-53215 НефАЗ-6606 автоцистерна для нефтепродуктов",
        ),
        (
            "deagostini.car-in-service",
            "main:72",
            "Робур Промтоварный фургон",
            "Robur LD 3001 промтоварный фургон, жёлто-оранжевая кабина и кремовая рифлёная будка «Промтовары»",
        ),
        (
            "deagostini.car-in-service",
            "main:52",
            "ПМГ-1 (ГАЗ-АА) Пожарный",
            "ГАЗ-АА ПМГ-1 пожарный автонасос-линейка с открытым расчётным кузовом (1932–1941)",
        ),
        (
            "deagostini.car-in-service",
            "main:4",
            "УАЗ-3909 Аварийная газовая служба",
            "УАЗ-3909 аварийная газовая служба Ростовгоргаз, жёлто-красный с багажником и лестницей",
        ),
        (
            "deagostini.car-in-service",
            "main:58",
            "Форд Краун Виктория ДПС ГАИ",
            "Ford Crown Victoria P71 ДПС ГАИ Москвы, ранняя серия 1992–1994, бело-синяя",
        ),
        (
            "deagostini.car-in-service",
            "main:31",
            "УАЗ-3741 (цельнометаллический фургон) Почта России",
            "УАЗ-3741 цельнометаллический фургон Почта России (2008), синий с фирменной разметкой",
        ),
        (
            "deagostini.car-in-service",
            "main:61",
            "РАФ-22031 Скорая помощь",
            "РАФ-22031 Латвия скорая медицинская помощь, серийное исполнение 1978",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:police:5",
            "VAZ-2101 Жигули",
            "ВАЗ-2101 Милиция СССР голубая служебная",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:police:8",
            'GAZ-22 "Volga" ORUD-GAI',
            "ГАЗ-М22 Волга дежурный ОРУД-ГАИ (1962), тёмно-синий с красной полосой",
        ),
        (
            "deagostini.car-in-service",
            "main:18",
            "ВАЗ-2101 Жигули ГАИ",
            "ВАЗ-2101 ГАИ СССР жёлто-синяя служебная",
        ),
        (
            "deagostini.car-in-service",
            "main:65",
            "ГАЗ-22Д Волга Скорая медицинская помощь",
            "ГАЗ-22Б Волга скорая медицинская помощь (1962)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:8",
            "UAZ-469B (1972-1985)",
            "УАЗ-469/469Б серийный внедорожник с мягким тентом (1972–1985), хаки",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:police:4",
            'UAZ-469 "Policía"',
            "УАЗ-469 Милиция СССР с жёсткой крышей, серо-синий, с синим маяком",
        ),
        (
            "deagostini.car-in-service",
            "main:48",
            "УАЗ-469 ППС",
            "УАЗ-469/31512-УМ ППС с жёсткой крышей, жёлто-синий с синим маяком",
        ),
        (
            "deagostini.car-in-service",
            "main:57",
            "УАЗ 469 войсковая коммендатура",
            "УАЗ-469 войсковая комендатура с тентом, полосой, знаком «К» и громкоговорителем",
        ),
        (
            "deagostini.car-in-service",
            "main:8",
            "УАЗ 469 ВАИ",
            "УАЗ-469 ВАИ с тентом, красно-белой служебной полосой и синим маяком",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H906",
            "ЗиС-5В БЗ (бензозаправщик)",
            "ЗИС-5В БЗ военный бензозаправщик с низкой широкопрофильной цистерной (1942–1945)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H909",
            "ЗиС-5В ВМЗ (водомаслозаправщик)",
            "ЗИС-5В ВМЗ-43А водомаслозаправщик с закрытым прямоугольным кузовом (1941–1948)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H7630",
            "КрАЗ-214Б аварийная служба - красный/жёлтый",
            "КрАЗ-214Б бортовой аварийный, красно-жёлтый (1963–1967)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H945",
            "КрАЗ-255Б эвакуатор БРО-200",
            "КрАЗ-255Б БРО-200 тяжёлый буксировщик SIAS, бело-синий (1969)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H741",
            "КрАЗ-255Б экскаватор ЭО-4421",
            "КрАЗ-255Б ЭО-4421 гидравлический экскаватор, ранняя установка хаки/жёлтая",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H740",
            "КрАЗ-255Б экскаватор ЭОВ-4421",
            "КрАЗ-255Б ЭОВ-4421 войсковой экскаватор, бежевый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H739",
            "КрАЗ-255Б1 ЭОВ-4421 экскаватор - хаки",
            "КрАЗ-255Б1 ЭОВ-4421 войсковой экскаватор, хаки",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H7640",
            "КрАЗ-260 «Аварийная Служба»",
            "КрАЗ-260 бортовой аварийный Мосгортранс, жёлто-красный (1989–1994)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H750",
            "КрАЗ-260 экскаватор ЭО-4422",
            "КрАЗ-260 ЭОВ-4422 войсковой экскаватор, красно-бежевый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H947",
            "КрАЗ-6322 эвакуатор БРО-200",
            "КрАЗ-6322 БРО-200 эвакуатор SIAS, бело-синий",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:Н0051",
            "БелАЗ-7510 карьерный самосвал-углевоз - красный/оранжевый",
            "БелАЗ-7510 самосвал-углевоз 19 м³, красная кабина/оранжевый кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:Н0052",
            "БелАЗ-7510 карьерный самосвал-углевоз - жёлтый/оранжевый",
            "БелАЗ-7510 самосвал-углевоз 19 м³, жёлтая кабина/оранжевый кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0031",
            "БелАЗ-7522 30-тонный карьерный самосвал - красный/зелёный",
            "БелАЗ-7522 30-тонный карьерный самосвал, красная кабина/зелёный кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0032",
            "БелАЗ-7522 30-тонный карьерный самосвал - жёлтый/зелёный",
            "БелАЗ-7522 30-тонный карьерный самосвал, жёлтая кабина/зелёный кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H213",
            "Автомобильное шасси 500АШ с бортовой универсальной платформой",
            "МАЗ-500АШ шасси с бортовой универсальной платформой и высокими решётчатыми надставками (1970)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H212",
            "Автомобильное шасси 500В с универсальной бортовой платформой и съемным тентом",
            "МАЗ-500В военный бортовой с цельнометаллической платформой и съёмным тентом, ранняя кабина",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H214",
            "Автомобильное шасси 5334 с бортовой универсальной платформой и тентом",
            "МАЗ-5334 военный с бортовой универсальной платформой и низким тентом (1977)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H5520b",
            "М415 Пикап - белый",
            "ГАЗ-М415 серийный пикап с трубчатыми поручнями и откидными лавками, белый (1939–1941)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H5520c",
            "М415 Пикап - коричневый",
            "ГАЗ-М415 серийный пикап с трубчатыми поручнями и откидными лавками, коричневый (1939–1941)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H5521",
            "М415 Пикап - черный",
            "ГАЗ-М415 серийный пикап с трубчатыми поручнями и откидными лавками, чёрный (1939–1941)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H552B",
            "М415 Пикап - зелёный",
            "ГАЗ-М415 серийный пикап с трубчатыми поручнями и откидными лавками, зелёный (1939–1941)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:150",
            'GAZ-24-12 "Volga" (1987-1992)',
            "ГАЗ-24-12 Волга универсал, белый (1987–1992)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:207",
            "GAZ-24-13 «Volga» (1987-1992)",
            "ГАЗ-24-13 Волга санитарный универсал, белый с медицинской разметкой (1987–1992)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:48",
            'GAZ-24-10 "Volga" (1985-1992)',
            "ГАЗ-24-10 Волга рестайлинг, белый (1985–1992)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:83",
            'GAZ-24-95 "Volga" (1974)',
            "ГАЗ-24-95 Волга опытная полноприводная 4×4, зелёная (1974)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:9",
            'GAZ-24 "Volga" (1970 -1984)',
            "ГАЗ-24 Волга серийный седан, белый (1970–1984)",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:police:1",
            'GAZ-24 "Volga" Policía de transito CCCP',
            "ГАЗ-24 Волга ГАИ СССР, жёлто-синяя с синим маяком",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:police:7",
            'GAZ-24 "Volga" Juegos olímpícos',
            "ГАЗ-24 Волга милиция Олимпиада-80, бело-золотая с красно-синими маяками",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:police:9",
            'GAZ-24-10 "Volga"',
            "ГАЗ-24-10 Волга милиция СССР, тёмно-синяя с голубой полосой",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:taxi:3",
            'GAZ-24-01 "Volga"',
            "ГАЗ-24-01 Волга такси, лимонно-жёлтая с шашечным поясом",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:general:3",
            'GAZ-233036 "Tigre" SPM-2',
            "ГАЗ-233036 «Тигр» СПМ-2, двухцветный камуфляж хаки",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:police:10",
            'GAZ-233036 "Tigre" SPM-2',
            "ГАЗ-233036 «Тигр» СПМ-2 милиции, бело-сине-серый камуфляж с проблесковыми маяками",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:196",
            "GAZ-27527 «Sable» (2010-2016)",
            "ГАЗ-27527 «Соболь-Бизнес» полноприводный грузопассажирский фургон, светло-зелёный (2010–2016)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:258",
            'GAZ-27527 "Sable" (2010-2016)',
            "ГАЗ-27527 «Соболь-Бизнес» полноприводный грузопассажирский фургон, тёмно-синий (2010–2016)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:211",
            "GAZ-31105 «Volga» (2003-2010)",
            "ГАЗ-31105 «Волга» седан 2005 года, тёмно-синий",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:270",
            'GAZ-31105 "Volga" (2003-2010)',
            "ГАЗ-31105 «Волга» седан 2004 года, бежевый металлик",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:109",
            "GAZ-62 (1959-1962)",
            "ГАЗ-62 третьего поколения, бескапотный десантный грузовик (1959–1962)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:229",
            "GAZ-62 (1958)",
            "ГАЗ-62 второго поколения, капотный опытный вездеход (1952–1958)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:79",
            "GAZ-AA (1932-1950)",
            "ГАЗ-АА довоенный бортовой грузовик, зелёный с чёрными крыльями",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:34",
            "GAZ-M1 (1936-1941)",
            "ГАЗ-М1 «Эмка» серийный четырёхдверный седан, чёрный (1936–1942)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:261",
            "GAZ-М1 (1936-1941)",
            "ГАЗ-М1 «Эмка» серийный четырёхдверный седан, бирюзовый (1936–1942)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:2",
            'GAZ-M20B "Victoria" (1955 -1958)',
            "ГАЗ-М20В «Победа» седан третьей серии с трёхэтажной решёткой, бежевый (1955–1958)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:23",
            'GAZ-M20B "Victoria" (1949-1955)',
            "ГАЗ-М20Б «Победа» кабриолет второй серии со сложенным верхом, серый (1949–1953)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:282",
            "Lada X-Ray (2015)",
            "LADA XRAY серийный пятидверный хэтчбек без обвеса Cross, светло-бежево-зелёный (2015)",
        ),
        (
            "deagostini.new-era",
            "main:32",
            "Lada X-Ray",
            "LADA XRAY серийный пятидверный хэтчбек без обвеса Cross, чёрный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:32",
            "Moskvich-403 (1962-1965)",
            "Москвич-403 базовый седан с поздней решёткой типа 407, белый (1962–1965)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:263",
            "Moskvich-403 (1962-1965)",
            "Москвич-403ИЭ экспортный седан с широкой прямоугольной решёткой, синий (1962–1965)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:259",
            "UAZ Patriot (UAZ-3163) (2005-2014)",
            "УАЗ-3163 Patriot дорестайлинговый внедорожник, вишнёвый металлик (2005–2014)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:283",
            "UAZ Patriot (UAZ-3163) (2005-2014)",
            "УАЗ-3163 Patriot после рестайлинга 2014 года, тёмно-зелёный металлик",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:213",
            "VAZ-21213 «Niva» (1994-2007)",
            "ВАЗ-21213 «Нива» модернизированный трёхдверный внедорожник, вишнёвый (1994–2007)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:279",
            'VAZ-21213 "Niva" (1994-2007)',
            "ВАЗ-21213 «Нива» модернизированный трёхдверный внедорожник, светло-зелёный (1994–2007)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:108",
            "ZIS-110B (1949-1958)",
            "ЗИС-110Б четырёхдверный парадный фаэтон со сложенным мягким верхом, серый (1949–1957)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:256",
            "ZIS-110B (1949-1957)",
            "ЗИС-110Б четырёхдверный парадный фаэтон со сложенным мягким верхом, чёрный (1949–1957)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H155A",
            "«Ленинград-1» - зелёный",
            "Л-1 «Ленинград-1» семиместный лимузин с двумя запасными колёсами в передних крыльях, зелёный (1933)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H155B",
            "«Ленинград-1» - чёрный",
            "Л-1 «Ленинград-1» семиместный лимузин с двумя запасными колёсами в передних крыльях, чёрный (1933)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2631",
            "АМО-2 бортовой - серый",
            "АМО-2 двухосный бортовой грузовик с вертикальной эмблемой АМО, серый (1930–1931)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:Н-2630",
            "АМО-2 бортовой - коричневый",
            "АМО-2 двухосный бортовой грузовик с вертикальной эмблемой АМО, коричневый (1930–1931)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2640",
            "АМО-3 бортовой - голубой",
            "АМО-3 двухосный бортовой грузовик с овальной эмблемой АМО, голубой (1931–1933)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2641",
            "АМО-3 бортовой - зелёный",
            "АМО-3 двухосный бортовой грузовик с овальной эмблемой АМО, тёмно-зелёный (1931–1933)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:50",
            'VAZ-2106 "Zhigulí" (1976-2006)',
            "ВАЗ-2106 «Жигули» стандартный советский седан со штатными тонкими бамперами, охра (1976–2006)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:266",
            "VAZ-2106 (1976—2006)",
            "ВАЗ-2106 «Жигули» стандартный советский седан со штатными тонкими бамперами, вишнёвый (1976–2006)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:31",
            'VAZ-2107 "Zhigulí" (1982-2012)',
            "ВАЗ-2107 «Жигули» серийный седан с высокой хромированной решёткой, тёмно-синий (1982–2012)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:262",
            'VAZ-2107 "Zhigulí" (1983-2012)',
            "ВАЗ-2107 «Жигули» серийный седан с высокой хромированной решёткой, красный (1982–2012)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:183",
            "VAZ-2112 «Lada» (1999-2008)",
            "ВАЗ-2112 гражданский пятидверный хэтчбек, вишнёвый (1999–2008)",
        ),
        (
            "deagostini.car-in-service",
            "main:10",
            "ВАЗ 2112 ДПС г. Москва",
            "ВАЗ-2112 ДПС Москвы, серебристый с синей цветографической схемой и проблесковой балкой",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H1591",
            "11-40 открытый, белый",
            "ГАЗ-11-40 открытый четырёхдверный фаэтон со сложенным тентом, белый (1938–1940)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H159B",
            "Модель 11-40 - серо-голубой",
            "ГАЗ-11-40 открытый четырёхдверный фаэтон со сложенным тентом, серо-голубой (1938–1940)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:P104A",
            "ЗАЗ-965Э «Ялта» - ярко-белый",
            "ЗАЗ-965Э «Ялта» экспортный двухдверный седан с левым крыльевым зеркалом, боковыми молдингами и выпуклой передней панелью, ярко-белый (1963–1968)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:P104B",
            "ЗАЗ-965Э «Ялта» - голубой",
            "ЗАЗ-965Э «Ялта» экспортный двухдверный седан с левым крыльевым зеркалом, боковыми молдингами и выпуклой передней панелью, голубой (1963–1968)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:61",
            "ZIL-117 (1971-1978)",
            "ЗИЛ-117 короткобазный пятиместный четырёхдверный седан, чёрный (1971–1978)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:129",
            "ZIL-117B (1972-1978)",
            "ЗИЛ-117В двухдверный парадный фаэтон со сложенным тентом, серый (1972–1978)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H4522",
            "ЗиС 101А Спорт откр.верх, синий",
            "ЗИС-101А-Спорт опытный двухместный открытый родстер, синий (1939)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H452c",
            "ЗиС 101А Спорт откр.верх, черный",
            "ЗИС-101А-Спорт опытный двухместный открытый родстер, чёрный (1939)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2690",
            "ЗиС-32 бортовой - зелёный",
            "ЗИС-32 малосерийный двухосный полноприводный бортовой грузовик 4×4, зелёный (1941)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2691",
            "ЗиС-32 бортовой - белый",
            "ЗИС-32 малосерийный двухосный полноприводный бортовой грузовик 4×4, белый (1941)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2700",
            "ЗиС-36 бортовой - белый",
            "ЗИС-36 опытный трёхосный полноприводный бортовой грузовик 6×6, белый (1940)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H2701",
            "ЗиС-36 бортовой - зелёный",
            "ЗИС-36 опытный трёхосный полноприводный бортовой грузовик 6×6, зелёный (1940)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H7730",
            "КрАЗ 256Б1 самосвал бежевый/серый",
            "КрАЗ-256Б1 трёхосный самосвал 6×4 со штатным низким ковшовым кузовом задней разгрузки, бежевый/серый (1987–1995)",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H7731",
            "КрАЗ 256Б1 самосвал хаки/зелёный",
            "КрАЗ-256Б1 трёхосный самосвал 6×4 со штатным низким ковшовым кузовом задней разгрузки, хаки/зелёный (1987–1995)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:27",
            "Moskvich-2140 (1976-1988)",
            "Москвич-2140 базовый четырёхдверный седан с хромированными бамперами и передними форточками, зелёный (1976–1988)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:67",
            "Moskvich-2140SL (1981-1988)",
            "Москвич-2140SL (2140-117) люксовый седан с широкими пластиковыми бамперами, иной решёткой и задними фонарями, серебристый металлик (1981–1987)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:39",
            "Moskvich-2141 (1986-2002)",
            "Москвич-2141 серийный переднеприводный пятидверный хэтчбек, бежевый (1986–2002)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:242",
            "Moskvich-2141 KP (1988)",
            "Москвич-2141КР (Aleko-141CR) среднемоторный раллийный прототип А5 с расширенным кузовом и развитым аэродинамическим обвесом, белый №10 (1988)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:166",
            "ARO 240 (Rumania)",
            "ARO 240 короткобазный двухдверный внедорожник 4×4 с открытым задним кузовом и мягким тентом, зелёный",
        ),
        (
            "deagostini.new-era",
            "main:2",
            "AURUS Senat",
            "AURUS Senat серийный длиннобазный представительский седан S600 с фирменной вертикальной решёткой и тонкими светодиодными фарами, вишнёвый",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:247",
            "BA-27M (1931-1942)",
            "БА-27М средний пушечный бронеавтомобиль на укороченном трёхосном шасси ГАЗ-ААА 6×4, защитно-зелёный (1937–1938)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:232",
            "BRDM-2 (1962-1989)",
            "БРДМ-2 серийная бронированная разведывательно-дозорная машина с малой закрытой конической башней БПУ-1 и четырьмя выдвижными колёсами, защитно-зелёная (1964–1989)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:164",
            "DACIA 1300 (Rumania)",
            "Dacia 1300 ранний четырёхдверный седан румынской лицензионной версии Renault 12 с двухфарной передней панелью, красный (1969–1979)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:176",
            "EMW 340-2 (Alemania Democrática)",
            "EMW 340-2 крупный четырёхдверный седан с раздельным ветровым стеклом и широкой горизонтальной решёткой, чёрный (1952–1955)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:165",
            "FIAT 125P (Polonia)",
            "Polski Fiat 125p ранний четырёхдверный седан с дорестайлинговой хромированной отделкой, вертикальными передними указателями и бамперами с клыками, белый (1967–1973)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:190",
            "FORD GPA (USA) (1941-1943)",
            "Ford GPA лёгкий плавающий армейский автомобиль 4×4 с лодочным корпусом, откидным ветровым стеклом и советской ленд-лизовской маркировкой, защитно-зелёный (1942–1943)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:116",
            "GAZ GL-1 (1938-1940)",
            "ГАЗ-ГЛ-1 второй рекордный вариант с закрытым асимметричным фонарём одноместной кабины, узкими гоночными колёсами и надписью «ГЛ-1», серебристый (1940)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:104",
            'GAZ-31029 "Volga" (1992-1997)',
            "ГАЗ-31029 Волга серийный четырёхдверный седан с прямоугольной оптикой, чёрной решёткой и пластиковыми бамперами, вишнёвый (1992–1997)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:98",
            'GAZ-3105 "Volga" (1992-1996)',
            "ГАЗ-3105 Волга мелкосерийный полноприводный представительский седан с вертикальной хромированной решёткой и широкими чёрными боковыми накладками, бордовый (1992–1996)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:223",
            "GAZ-3111 «Volga» (2000-2004)",
            "ГАЗ-3111 Волга мелкосерийный неоретро-седан с овальными фарами, раздвоенной решёткой и гладким передним бампером без вертикальных клыков, красный (2000–2004)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:194",
            "GAZ-3221 «GAZelle» (2003-2010)",
            "ГАЗ-3221 ГАЗель пассажирский микроавтобус первого рестайлинга с крупными каплевидными блок-фарами и обновлённой передней маской, тёмно-фиолетовый (2003–2010)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:100",
            "GAZ-46 (1953-1958)",
            "ГАЗ-46 МАВ лёгкий четырёхколёсный плавающий автомобиль с лодочным корпусом, поднятым ветровым стеклом и чёрным тентом, хаки (1953–1958)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:30",
            "GAZ-67B (1943-1953)",
            "ГАЗ-67Б поздний командирский автомобиль 4×4 со штампованной семищелевой решёткой и поднятым брезентовым тентом, хаки (1948–1953)",
        ),
        (
            "deagostini.new-era",
            "main:21",
            "IZH-2126 ODA",
            "ИЖ-2126 Ода серийный пятидверный заднеприводный хэтчбек с прямоугольными блок-фарами и чёрными пластиковыми бамперами, жёлтый (2001–2005)",
        ),
        (
            "deagostini.new-era",
            "main:16",
            "LADA Vesta SW",
            "LADA Vesta SW дорестайлинговый пятидверный универсал стандартной дорожной версии без кросс-обвеса, коричневый металлик (2017–2022)",
        ),
        (
            "deagostini.new-era",
            "main:7",
            "LADA Vesta SW Cross",
            "LADA Vesta SW Cross дорестайлинговый приподнятый универсал с чёрным защитным обвесом и 17-дюймовыми колёсами, оранжевый «Марс» (2017–2022)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:278",
            "Lada Samara Baltic GL (1996-1998)",
            "LADA Samara Baltic GL (ВАЗ-21093-22) финской сборки Valmet, пятидверный хэтчбек с кузовными бамперами, особой решёткой, спойлером и легкосплавными колёсами, голубой металлик (1996–1998)",
        ),
        (
            "deagostini.new-era",
            "main:22",
            "Lada Vesta Sport",
            "LADA Vesta Sport дорестайлинговый спортивный седан с заниженной подвеской, особыми бамперами, красным нижним акцентом и 17-дюймовыми двухцветными колёсами, серебристый (2018–2022)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:133",
            "Moskvich-2137 (1976-1985)",
            "Москвич-2137 пятидверный универсал на базе 2140 с тёмной передней панелью, прямоугольными фарами и цельной верхнеподвесной задней дверью, лимонный (1976–1985)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:105",
            "Moskvich-2335 (1993-2002)",
            "Москвич-2335 ранний переднеприводный двухместный пикап с передком 2141, удлинённой базой, открытой платформой и защитной решёткой за кабиной, тёмно-синий (1994–1998)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:137",
            "Moskvich-2734 (1976-1986)",
            "Москвич-2734 трёхдверный цельнометаллический фургон на базе семейства 2140/2137 с тёмной передней панелью, прямоугольными фарами, глухими рифлёными задними боковинами и задней грузовой дверью, белый (1976–1981)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:77",
            "Moskvich-400-422 (1948-1957)",
            "Москвич-400-422 компактный двухдверный развозной фургон с передней частью Москвича-400, деревянным каркасом грузового кузова, глухими фанерными боковинами и двустворчатой задней дверью, светло-бежевый (1948–1956)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:112",
            "Moskvich-415 (1957-1959)",
            "Москвич-415 опытный короткобазный рамный внедорожник третьей серии с открытым двухдверным кузовом, узкой вертикальной решёткой, откидным лобовым стеклом и голубым брезентовым тентом, бежевый (1959)",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:general:1",
            "PAZ-672M",
            "ПАЗ-672М серийный автобус малой вместимости с округлым вагонным кузовом, двумя пассажирскими дверями, четырьмя круглыми фарами, штампованной передней панелью и верхними скатными окнами, оранжевый (1983)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:173",
            "TRABANT P50 (Alemania Democrática)",
            "Trabant P50 Limousine de Luxe ранний двухдверный седан с округлым кузовом, малыми вентиляционными прорезями под фарами, эмблемой Sachsenring и двухцветной коричнево-белой окраской (1960)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:151",
            "TRABANT P601 (Alemania Democrática)",
            "Trabant 601 Limousine серийный двухдверный седан с угловатым кузовом, плоской решёткой, круглыми фарами, большим лобовым и задним стеклом, бежевый (1964–1989)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:280",
            "UAZ Hunter (UAZ-315195) (2003)",
            "UAZ Hunter УАЗ-315195 пятидверный рамный внедорожник с металлической крышей, пластиковой решёткой и бамперами, цельным лобовым стеклом, синим кузовом и чёрными оконными рамами (с 2003)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:228",
            "UAZ-3160 (1997-2004)",
            "УАЗ-3160 короткобазный пятидверный рамный внедорожник с высокой короткой кабиной, узкими задними дверями, почти вертикальной кормой, прямоугольными фарами и чёрным пластиковым обвесом, бежевый (1997–2004)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:224",
            "UAZ-3162 «Simbir» (2000-2005)",
            "УАЗ-3162 Симбир длиннобазный пятидверный рамный внедорожник с базой 2760 мм, удлинёнными задними дверями, почти вертикальной кормой, штатным гладким капотом без воздухозаборника и чёрным пластиковым обвесом, зелёный (2000–2005)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:182",
            "UAZ-3163 «Patriot» (2005-2014)",
            "УАЗ-3163 Patriot первого поколения до рестайлинга 2014 года, пятидверный рамный внедорожник с ранними крупными блок-фарами, узкой решёткой и раздельным чёрным нижним бампером, тёмно-зелёный (2005–2014)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:197",
            "UAZ-3741 (1985-2016)",
            "УАЗ-3741 цельнометаллический полноприводный грузовой фургон вагонной компоновки с двухместной кабиной, глухими боковинами грузового отсека, правой боковой грузовой дверью и поздним передком семейства СГР, белый (1985–2016)",
        ),
        (
            "deagostini.new-era",
            "main:36",
            "VAZ-2113",
            "ВАЗ-2113 LADA Samara-2 серийный трёхдверный переднеприводный хэтчбек с длинными боковыми дверями, модернизированным передком семейства 2113–2115 и сохранённой кормой ВАЗ-2108, серебристый (2004–2013)",
        ),
        (
            "deagostini.new-era",
            "main:6",
            "VAZ-2131",
            "ВАЗ-2131 LADA 4×4 5D длиннобазный пятидверный внедорожник семейства Нива с базой 2700 мм, дополнительной парой задних дверей, длинным центральным пролётом и классическим передком 21213/21214, серебристый",
        ),
        (
            "deagostini.new-era",
            "main:26",
            "VIS-2349",
            "ВИС-2349 развозной автомобиль-рефрижератор на базе рестайлинговой LADA Granta с двухместной двухдверной кабиной, отдельной рамной задней частью, высоким изотермическим фургоном и фронтальным холодильным агрегатом, серебристая кабина с белым фургоном",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:253",
            "VIS-294611 (1999)",
            "ВИС-294611 пожарно-спасательный автомобиль на полноприводном шасси семейства ВАЗ-21214 с удлинённой кабиной, компактным секционным кузовом оборудования, прожектором, красно-синей световой балкой и красно-белой разметкой ДПК «Служба спасения» (1999)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:172",
            "WARTBURG 312 (Alemania Democrática)",
            "Wartburg 1000 Typ 312 Limousine de Luxe переходной серии 1965–1967, четырёхдверный трёхобъёмный седан в кузове 311 с округлой отдельной кормой, боковыми молдингами и двухцветной голубо-белой окраской",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:156",
            "WARTBURG 353 (Alemania Democrática)",
            "Wartburg 353W Limousine позднего исполнения 1985–1988 с четырёхдверным трёхобъёмным кузовом, передним радиатором, прямоугольными слегка скошенными фарами, горизонтальной решёткой в окрашенной носовой панели и чёрными бамперами, бежевый",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:243",
            "ZAZ-1105 «Dana» (1994-1997)",
            "ЗАЗ-1105 Дана серийный пятидверный переднеприводный универсал на базе Таврии с округлённым капотом, удлинённой двухобъёмной кормой, отдельными задними боковыми дверями, большим задним боковым остеклением и вертикальными задними фонарями, голубой (1994–1997)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:131",
            'ZAZ-965 "Zaporozhets" (1960-1963)',
            "ЗАЗ-965 Запорожец самого раннего исполнения 1960 года с подфарниками на верхушках передних крыльев, боковыми воздухозаборниками с отверстиями в клеточку, вентиляционными прорезями крышки моторного отсека, без бокового молдинга и без решётки звукового сигнала на передке, тусклый голубовато-зелёный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:36",
            'ZAZ-966 "Zaporozhets" (1967-1971)',
            "ЗАЗ-966 Запорожец серийного исполнения 1967–1971 с двухдверным трёхобъёмным кузовом, крупными боковыми воздухозаборниками-ушами, широкой декоративной решёткой передка и объединёнными белыми подфарниками-поворотниками на её концах, без отдельных круглых указателей под фарами, голубой",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:193",
            "ZIL-111Д (1962-1967)",
            "ЗИЛ-111Д парадный четырёхдверный кабриолет 1963–1967 на базе ЗИЛ-111Г с полностью открывающимся кузовом, четырёхфарным передком и широкой хромированной решёткой, опущенным чёрным мягким верхом, чёрным кузовом и светлым салоном",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:58",
            "ZIL-4104 (1978-1984)",
            "ЗИЛ-4104 ранний правительственный семиместный лимузин 1978–1983 с четырьмя круглыми фарами, раздельными нижними прямоугольными указателями, высокой хромированной решёткой, хромированными накладками колёсных арок и низко расположенным боковым молдингом, чёрный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:135",
            "ZIL-41045 (1983-1985)",
            "ЗИЛ-41045 правительственный семиместный лимузин 1983–1985 с четырьмя круглыми фарами, объединёнными с прямоугольными указателями в общие блоки, обновлённой широкой решёткой, без хромированных накладок колёсных арок и с молдингом, перенесённым выше на двери, чёрный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:44",
            "ZIL-41047 (1985-2002)",
            "ЗИЛ-41047 правительственный семиместный лимузин позднего исполнения с четырьмя прямоугольными фарами, указателями поворота на торцах передних крыльев, обновлённой решёткой, цельными стёклами передних дверей без поворотных форточек и прямоугольными наружными зеркалами, чёрный (1985–2002)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:206",
            "ZIM-12 (1950-1959)",
            "ГАЗ-12 ЗИМ серийный шестиоконный длиннобазный представительский седан 1950–1959 с тремя боковыми окнами на сторону, задними дверями на передних петлях, вынесенными задними крыльями, широкой хромированной клетчатой решёткой и богатым боковым декором, бордовый с белой крышей",
        ),
        (
            "deagostini.autolegends-ussr",
            "special:taxi:1",
            "ZIM-12 Taxi",
            "ГАЗ-12А ЗИМ такси раннего светло-серого исполнения с белой полосой шашечек вдоль борта, шестиоконным длиннобазным кузовом, упрощённой служебной отделкой и таксометром, без поздней крупной эмблемы Т в круге на дверях",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:84",
            "ZIS-101 (1936-1940)",
            "ЗИС-101 серийный семиместный лимузин 1936–1940 раннего исполнения с высокой узкой хромированной решёткой из горизонтальных планок, отдельными круглыми фарами, запасными колёсами в нишах передних крыльев, длинным шестиоконным кузовом и выступающими подножками, чёрный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H251A",
            "Модель AA (ХРОМ ОБЛИЦОВКА РАДИАТОРА) - ЧЕРНЫЙ",
            "ГАЗ-АА довоенный бортовой грузовик, чёрный с хромированной облицовкой радиатора",
        ),
        (
            "deagostini.car-in-service",
            "main:30",
            'ГАЗ-24-01 "Волга" Такси',
            "ГАЗ-24-01 Волга такси, лимонно-жёлтая с зелёным сигнальным огнём",
        ),
        (
            "deagostini.car-in-service",
            "main:35",
            'ГАЗ-24 "Волга" Комендатура Комендатура гарнизонная',
            "ГАЗ-24 Волга военная комендатура, зелёная с красно-жёлтой разметкой",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:4",
            'ZAZ-968A "Zaporozhets" (1974-1980)',
            "ЗАЗ-968А Запорожец с боковыми воздухозаборниками-«ушами», оранжевый (1974–1980)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:53",
            'ZAZ-968M "Zaporozhets" (1979-1994)',
            "ЗАЗ-968М Запорожец без «ушей», коралловый (1979–1994)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:187",
            "IZH-2715 (1982-2001)",
            "ИЖ-2715-01 цельнометаллический фургон после рестайлинга 1982 года, зелёный",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:252",
            "IZH-2715 (1982-2001)",
            "ИЖ-2715-01 цельнометаллический фургон после рестайлинга 1982 года, жёлтый",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:12",
            "Moskvich-408 (1964-1975)",
            "Москвич-408 ранний двухфарный, вишнёво-красный (1964–1969)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:277",
            "Moskvich-408 (1964-1969)",
            "Москвич-408 ранний четырёхфарный, синий (1964–1969)",
        ),
        (
            "deagostini.autolegends-ussr",
            "main:54",
            'IZH-2125 "Kombi" (1973-1982)',
            "ИЖ-2125 «Комби» ранний пятидверный фастбэк 1973–1982 годов с глухой задней стойкой, охра",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:Н0021",
            "БелАЗ-540А карьерный самосвал - жёлтый",
            "БелАЗ-540А 27-тонный карьерный самосвал с ковшовым кузовом 15 м³, жёлтый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:Н0022",
            "БелАЗ-540А карьерный самосвал - красный/жёлтый",
            "БелАЗ-540А 27-тонный карьерный самосвал с ковшовым кузовом 15 м³, красная кабина/жёлтый кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:Н001о",
            "БелАЗ-540 - красный/белый",
            "БелАЗ-540 27-тонный карьерный самосвал с боковой кабиной и ковшовым кузовом, красный/белый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:Н007о",
            "БелАЗ-548 - красный/белый",
            "БелАЗ-548 40-тонный карьерный самосвал с боковой кабиной и ковшовым кузовом 21 м³, красный/белый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H772",
            "КрАЗ-256Б - зелёный",
            "КрАЗ-256Б ранний 6×4 самосвал 1969–1977 годов, зелёный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H7570",
            "503А самосвал - красный",
            "МАЗ-503А самосвал 1970 года с ранней однофарной кабиной, красный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H7571",
            "503А самосвал - голубой/зелёный",
            "МАЗ-503А самосвал 1970 года с ранней однофарной кабиной, голубой/зелёный",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H957",
            "Самосвал 503А",
            "МАЗ-503А самосвал 1970 года с ранней однофарной кабиной",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H7580",
            "503А самосвал - синий",
            "МАЗ-503А самосвал 1975 года с поздней четырёхфарной кабиной, синий",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H758B",
            "503А самосвал - темно-зелёный/серый",
            "МАЗ-503А самосвал 1975 года с поздней четырёхфарной кабиной, тёмно-зелёный/серый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H958",
            "Самосвал 503А (1975)",
            "МАЗ-503А самосвал 1975 года с поздней четырёхфарной кабиной",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0081",
            "БелАЗ-548А - жёлтый/зелёный",
            "БелАЗ-548А 40-тонный карьерный самосвал с ковшовым кузовом 21 м³, жёлтая кабина/зелёный кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0082",
            "БелАЗ-548А - синий/зелёный",
            "БелАЗ-548А 40-тонный карьерный самосвал с ковшовым кузовом 21 м³, синяя кабина/зелёный кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0091",
            "БелАЗ-7523 карьерный самосвал - синий/оранжевый",
            "БелАЗ-7523 42-тонный карьерный самосвал с ковшовым кузовом 21 м³, синяя кабина/оранжевый кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0092",
            "БелАЗ-7523 карьерный самосвал - жёлтый/оранжевый",
            "БелАЗ-7523 42-тонный карьерный самосвал с ковшовым кузовом 21 м³, жёлтая кабина/оранжевый кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0111",
            "БелАЗ-7525 самосвал-углевоз - жёлтый/оранжевый",
            "БелАЗ-7525 42-тонный самосвал-углевоз с увеличенным кузовом 27,3 м³, жёлтый/оранжевый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0112",
            "БелАЗ-7525 самосвал-углевоз - синий/оранжевый",
            "БелАЗ-7525 42-тонный самосвал-углевоз с увеличенным кузовом 27,3 м³, синий/оранжевый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0061",
            "БелАЗ-7526 (углевоз) - жёлтый",
            "БелАЗ-7526 30-тонный самосвал-углевоз с кузовом 18 м³ и задним бортом, жёлтый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0062",
            "БелАЗ-7526 (углевоз) - красный/жёлтый",
            "БелАЗ-7526 30-тонный самосвал-углевоз с кузовом 18 м³ и задним бортом, красный/жёлтый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0121",
            "БелАЗ-7527 (углевоз) - синий",
            "БелАЗ-7527 42-тонный самосвал-углевоз на базе БелАЗ-7523, синяя кабина/жёлтый кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0122",
            "БелАЗ-7527 (углевоз) - желтый",
            "БелАЗ-7527 42-тонный самосвал-углевоз на базе БелАЗ-7523, жёлтый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0041",
            "БелАЗ-7540 карьерный самосвал - желтый/серый",
            "БелАЗ-7540 ранний 30-тонный карьерный самосвал с кузовом 15,1 м³, жёлтая кабина/серый кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0042",
            "БелАЗ-7540 карьерный самосвал - красный/серый",
            "БелАЗ-7540 ранний 30-тонный карьерный самосвал с кузовом 15,1 м³, красная кабина/серый кузов",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0101",
            "БелАЗ-7548 карьерный самосвал - жёлтый",
            "БелАЗ-7548 ранний 42-тонный карьерный самосвал до 1995 года, жёлтый",
        ),
        (
            "nash-avtoprom.catalogue",
            "article:H0102",
            "БелАЗ-7548 карьерный самосвал - синий/жёлтый",
            "БелАЗ-7548 ранний 42-тонный карьерный самосвал до 1995 года, синяя кабина/жёлтый кузов",
        ),
        (
            "deagostini.car-in-service",
            "main:41",
            "ГАЗ-2705 ГАЗель (цельнометаллический фургон) ФСИН",
            "ГАЗ-2705-АЗ ФСИН автозак после рестайлинга 2003 года, светло-зелёный с белой полосой",
        ),
        (
            "deagostini.car-in-service",
            "main:68",
            "ЦАРМ (ГАЗ-51) Курортный автобус",
            "ЦАРМ «Торпедо» открытый курортный автобус на шасси ГАЗ-51 с цельным низким кузовом, бирюзовый/белый",
        ),
        (
            "deagostini.car-in-service",
            "main:26",
            "ГАЗ-322121 ГАЗель школьный автобус",
            "ГАЗ-322121 ГАЗель школьный автобус «Дети» 2009 года, жёлтый с красными надписями и детскими знаками",
        ),
        (
            "deagostini.autolegends-trucks",
            "main:26",
            "ГАЗ-3308 Садко",
            "ГАЗ-3308 «Садко» 4×4 бортовой грузовик с тентом, хаки",
        ),
        (
            "deagostini.autolegends-trucks",
            "main:48",
            "ГАЗ-53-12",
            "ГАЗ-53-12 поздний бортовой грузовик с низким штампованным металлическим кузовом, голубой/зелёный",
        ),
        (
            "deagostini.autolegends-trucks",
            "main:39",
            "ЗиЛ-138",
            "ЗИЛ-138 газобаллонный бортовой грузовик с поперечным красным баллоном под платформой, голубой/зелёный",
        ),
    ],
)
def test_exact_deagostini_issue_splits_raf_977_configurations(
    source_key: str, source_record_key: str, name: str, canonical: str
) -> None:
    result = resolve_source_title(
        source_key=source_key,
        source_record_key=source_record_key,
        name=name,
    )

    assert result.canonical_name == canonical
    assert result.granularity == "exact_modification"
    assert result.parser == f"source-release-index-v1:{source_key}"


def test_exact_deagostini_issue_normalizes_gaz_mm_v_transliteration() -> None:
    result = resolve_source_title(
        source_key="deagostini.autolegends-ussr",
        source_record_key="main:219",
        name="GAZ-MM-B (1938-1946)",
    )

    assert result.canonical_name == "ГАЗ-ММ-В военного времени"
    assert result.identity_confidence == "high"
    assert result.granularity == "exact_modification"
    assert result.unresolved_reason is None


def test_unverified_article_never_infers_a_maker_from_the_release_name() -> None:
    result = resolve_source_title(
        source_key="nash-avtoprom.catalogue",
        source_record_key="article:H9999",
        name="500 бортовой, светло-зеленый",
    )

    assert result.prototype_key is None
    assert result.unresolved_reason == "source_title_lacks_explicit_manufacturer_or_model"


def test_retry_requires_targeted_evidence_directed_correction() -> None:
    with pytest.raises(FactoryError, match="requires evidence-directed"):
        validate_correction_instructions([], attempt_number=2)
    with pytest.raises(FactoryError, match="generic correction"):
        validate_correction_instructions(["Make the car more accurate."], attempt_number=2)

    assert validate_correction_instructions(
        [
            "The verified prototype has four round headlights and the earlier horizontal grille. "
            "Preserve the body geometry and correct only the front fascia."
        ],
        attempt_number=2,
    ) == [
        "The verified prototype has four round headlights and the earlier horizontal grille. "
        "Preserve the body geometry and correct only the front fascia."
    ]


@pytest.mark.parametrize(
    ("allowed", "mode", "reasons", "dossier_present", "expected"),
    [
        (
            True,
            IllustrationGenerationMode.LICENSED_VISUAL_CONDITIONING,
            [],
            True,
            "licensed_visual_conditioning_ready",
        ),
        (
            True,
            IllustrationGenerationMode.RESEARCH_GROUNDED_TEXT_ONLY,
            [],
            True,
            "research_grounded_text_only_ready",
        ),
        (False, None, ["prototype_research_required"], False, "needs_factual_dossier"),
        (False, None, ["variant_conflict_unresolved"], True, "genuinely_blocked"),
    ],
)
def test_workload_readiness_distinguishes_generation_modes_and_blockers(
    allowed: bool,
    mode: IllustrationGenerationMode | None,
    reasons: list[str],
    dossier_present: bool,
    expected: str,
) -> None:
    gate = GenerationGateResult(
        allowed=allowed,
        reasons=reasons,
        missing_geometry=[],
        missing_fact_fields=[],
        generation_input_count=1 if mode == "licensed_visual_conditioning" else 0,
        verification_source_count=1,
        generation_mode=mode,
    )

    assert workload_readiness_bucket(gate, dossier_present=dossier_present) == expected


def _delegated_review_fixture() -> tuple[CatalogueIllustrationJob, CatalogueIllustrationAttempt]:
    dossier = {
        "dossier_version": "prototype-research-v1",
        "prototype_key": "vaz-2101",
        "generation_input_views": ["front_left_three_quarter"],
        "target_geometry_requirements": ["front", "left_side"],
        "verified_geometry": ["front", "left_side"],
        "verification_sources": [],
        "facts": {
            "body": "sedan",
            "front_lamps": "two round",
            "grille": "narrow horizontal grille",
            "bumper": "slim chrome bumper",
            "indicators": "small rectangular indicators",
            "windows": "four-door glazing",
            "wheel_body_proportions": "compact three-box body",
            "canonical_view": "front-left three-quarter",
            "identity_notes": "Resolved exact production variant",
        },
        "variant_conflicts": [],
        "unknown_visible_characteristics": [],
        "research_complete": True,
        "owner_review_required": False,
    }
    job = CatalogueIllustrationJob(
        prototype_key="vaz-2101",
        identity_confidence="exact",
        status=CatalogueIllustrationStatus.NEEDS_HUMAN_REVIEW,
        search_plan_json={RESEARCH_DOSSIER_KEY: dossier},
        generation_packet_json={"generation_mode": "licensed_visual_conditioning"},
        discovery_diagnostics_json={},
        batch_qa_json={},
    )
    attempt = CatalogueIllustrationAttempt(
        attempt_number=1,
        qa_recommendation="pass",
        candidate_qa_json={
            "recommendation": "pass",
            "categories": [{"category": "technical", "result": "pass"}],
            "r4": {
                "binding_consistent": True,
                "front_fascia_correct": True,
                "headlight_arrangement_correct": True,
                "orientation": {"classification": "canonical"},
            },
        },
    )
    return job, attempt


def test_assistant_campaign_approval_accepts_only_fully_verified_high_confidence_candidate() -> (
    None
):
    job, attempt = _delegated_review_fixture()

    assert (
        assistant_approval_blockers(
            job=job,
            attempt=attempt,
            selected_generation_inputs=1,
            attempt_count=1,
            confidence="high",
        )
        == []
    )


def test_assistant_campaign_approval_accepts_audited_retry_exhaustion_recovery() -> None:
    job, attempt = _delegated_review_fixture()
    attempt.template_version = "COLLECTOR_CATALOGUE_ILLUSTRATION_V2_RECOVERY1"
    attempt.candidate_qa_json["retry_exhaustion_recovery"] = {
        "reason": "Research resolved the repeated body-topology failure.",
        "normal_attempt_bound": 3,
        "preserved_prior_attempts": 3,
    }

    blockers = assistant_approval_blockers(
        job=job,
        attempt=attempt,
        selected_generation_inputs=1,
        attempt_count=4,
        confidence="high",
    )

    assert "bounded_retry_policy_exceeded" not in blockers


def test_assistant_campaign_approval_rejects_unaudited_over_bound_attempt() -> None:
    job, attempt = _delegated_review_fixture()

    blockers = assistant_approval_blockers(
        job=job,
        attempt=attempt,
        selected_generation_inputs=1,
        attempt_count=4,
        confidence="high",
    )

    assert "bounded_retry_policy_exceeded" in blockers


def test_assistant_campaign_approval_accepts_reviewed_r4_over_bound_replacement() -> None:
    job, attempt = _delegated_review_fixture()
    attempt.template_version = "COLLECTOR_CATALOGUE_ILLUSTRATION_V2_R4"
    r4 = attempt.candidate_qa_json["r4"]
    assert isinstance(r4, dict)
    r4["supersedes_media_id"] = "2f23cf4a-08ac-4f87-a834-6f19e167aa44"

    blockers = assistant_approval_blockers(
        job=job,
        attempt=attempt,
        selected_generation_inputs=1,
        attempt_count=5,
        confidence="high",
    )

    assert "bounded_retry_policy_exceeded" not in blockers


def test_assistant_campaign_approval_accepts_audited_immutable_legacy_research() -> None:
    job, attempt = _delegated_review_fixture()
    dossier = job.search_plan_json.pop(RESEARCH_DOSSIER_KEY)
    dossier["verification_sources"] = [
        {
            "role": "visual_verification_only",
            "url": "https://example.com/verified-vaz-2101",
            "title": "Verified VAZ-2101 reference",
            "verified_characteristics": ["front fascia", "four-door body"],
        }
    ]
    attempt.template_version = "COLLECTOR_CATALOGUE_ILLUSTRATION_V2_R4"
    r4 = attempt.candidate_qa_json["r4"]
    assert isinstance(r4, dict)
    r4["supersedes_media_id"] = "2f23cf4a-08ac-4f87-a834-6f19e167aa44"
    r4["immutable_legacy_research"] = {
        "recovery_version": "immutable-legacy-research-v1",
        "recovery_reason": "The generated legacy record cannot accept a dossier in place.",
        "source_release_context": "The source release names the exact production modification.",
        "preserved_prior_attempts": 4,
        "dossier": dossier,
    }

    blockers = assistant_approval_blockers(
        job=job,
        attempt=attempt,
        selected_generation_inputs=0,
        attempt_count=5,
        confidence="high",
    )

    assert blockers == []


def test_assistant_campaign_approval_rejects_incomplete_immutable_legacy_research() -> None:
    job, attempt = _delegated_review_fixture()
    dossier = job.search_plan_json.pop(RESEARCH_DOSSIER_KEY)
    dossier["unknown_visible_characteristics"] = ["front_fascia"]
    attempt.template_version = "COLLECTOR_CATALOGUE_ILLUSTRATION_V2_R4"
    r4 = attempt.candidate_qa_json["r4"]
    assert isinstance(r4, dict)
    r4["supersedes_media_id"] = "2f23cf4a-08ac-4f87-a834-6f19e167aa44"
    r4["immutable_legacy_research"] = {
        "recovery_version": "immutable-legacy-research-v1",
        "recovery_reason": "The generated legacy record cannot accept a dossier in place.",
        "source_release_context": "The source release names the exact production modification.",
        "preserved_prior_attempts": 4,
        "dossier": dossier,
    }

    blockers = assistant_approval_blockers(
        job=job,
        attempt=attempt,
        selected_generation_inputs=0,
        attempt_count=5,
        confidence="high",
    )

    assert "visible_characteristics_unresolved" in blockers


@pytest.mark.parametrize(
    ("mutation", "expected"),
    [
        ("identity", "prototype_identity_unresolved"),
        ("geometry", "target_geometry_unresolved"),
        ("variant", "variant_conflict_unresolved"),
        ("owner", "explicit_owner_review_required"),
        ("qa", "candidate_technical_or_factual_qa_not_passed"),
    ],
)
def test_assistant_campaign_approval_fails_closed_for_ambiguous_or_failed_cases(
    mutation: str, expected: str
) -> None:
    job, attempt = _delegated_review_fixture()
    dossier = job.search_plan_json[RESEARCH_DOSSIER_KEY]
    assert isinstance(dossier, dict)
    if mutation == "identity":
        job.identity_confidence = "review_required"
    elif mutation == "geometry":
        dossier["verified_geometry"] = ["left_side"]
    elif mutation == "variant":
        dossier["variant_conflicts"] = [
            {"description": "Early or facelift fascia", "status": "unresolved"}
        ]
    elif mutation == "owner":
        dossier["owner_review_required"] = True
    else:
        attempt.candidate_qa_json["recommendation"] = "fail"

    blockers = assistant_approval_blockers(
        job=job,
        attempt=attempt,
        selected_generation_inputs=1,
        attempt_count=1,
        confidence="high",
    )

    assert expected in blockers
