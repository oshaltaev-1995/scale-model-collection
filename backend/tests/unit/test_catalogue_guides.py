from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest

from scale_model_collection.catalogue_executions import ColourProjection, ExecutionProjection
from scale_model_collection.catalogue_guides import _pilots, colour_generations, guide_for_item
from scale_model_collection.catalogue_selection import (
    CatalogueChoice,
    InvalidChoice,
    resolve_choice,
)
from scale_model_collection.config import RuntimeEnvironment, Settings
from scale_model_collection.models import (
    CatalogueColourVariant,
    CatalogueItem,
    CatalogueMedia,
    CatalogueVariant,
)

A1 = UUID("b5cab3c2-412e-460e-accf-e8378aa629f2")


def preview(settings: Settings) -> Settings:
    return settings.model_copy(update={"saratov_guide_preview": True})


def test_guide_stays_local_and_uses_only_the_requested_translation(settings: Settings) -> None:
    model = CatalogueItem(id=A1, description_ru="Правка владельца", description_en=None)
    assert guide_for_item(settings, model, "ru") is None
    local = preview(settings)
    ru = guide_for_item(local, model, "ru")
    en = guide_for_item(local, model, "en")
    assert ru and en and ru.number == en.number == "A1"
    assert ru.description == model.description_ru
    assert "Moskvich" in en.description
    assert ru.generations[0].label != en.generations[0].label
    assert "evidence" not in ru.model_dump_json()
    assert guide_for_item(local, CatalogueItem(id=uuid4()), "ru") is None
    model.merged_into_id = uuid4()
    assert guide_for_item(local, model, "ru") is None


@pytest.mark.parametrize("environment", [RuntimeEnvironment.STAGING, RuntimeEnvironment.PRODUCTION])
def test_deployed_environments_ignore_preview(
    settings: Settings, environment: RuntimeEnvironment
) -> None:
    deployed = preview(settings).model_copy(update={"environment": environment})
    assert guide_for_item(deployed, CatalogueItem(id=A1), "ru") is None
    link = _pilots()[A1].bindings[0]
    assert (
        colour_generations(deployed, A1, link.execution_id, link.colour_id, link.colour_key) == []
    )


def test_pilot_relationships_are_explicit_and_never_inferred_from_paint(settings: Settings) -> None:
    local = preview(settings)
    pilots = _pilots()
    assert len(pilots) == 61
    assert {row.number for row in pilots.values()} >= {"A1", "A2", "A9", "A14", "A42", "П1"}
    for item_id, pilot in pilots.items():
        stages = {row.key for row in pilot.generations}
        assert len(stages) == len(pilot.generations)
        options = {row.id: row for row in pilot.options}
        assert len(options) == len(pilot.options)
        assert stages == {key for option in pilot.options for key in option.generations}
        if pilot.civilian_execution_id:
            assert set(options[pilot.civilian_execution_id].generations) == stages
        for option in pilot.options:
            assert option.evidence.strip()
            if option.id.startswith("guide-"):
                assert option.name and option.name.ru and option.name.en
            else:
                assert str(UUID(option.id)) == option.id
            assert len({shade.key for shade in option.shades}) == len(option.shades)
            for shade in option.shades:
                assert set(shade.generations) <= set(option.generations)
                assert shade.evidence and shade.name.ru and shade.name.en
                assert len(shade.hex) == 7 and shade.hex.startswith("#")
        for stage in pilot.generations:
            assert stage.label.ru and stage.label.en and stage.text.ru and stage.text.en
            assert bool(stage.example_colour_id) == bool(stage.example_caption)
        for locale in ("ru", "en"):
            result = guide_for_item(local, CatalogueItem(id=item_id), locale)
            assert result and result.description and "evidence" not in result.model_dump()
        assert len(
            set((row.generation, row.execution_id, row.colour_id) for row in pilot.bindings)
        ) == len(pilot.bindings)
        for link in pilot.bindings:
            assert link.generation in stages and link.evidence.strip()
            assert link.generation in options[str(link.execution_id)].generations
            args = item_id, link.execution_id, link.colour_id, link.colour_key
            assert link.generation in colour_generations(local, *args)
            assert not colour_generations(settings, *args)
            assert not colour_generations(local, item_id, uuid4(), link.colour_id, link.colour_key)
            assert not colour_generations(
                local, item_id, link.execution_id, uuid4(), link.colour_key
            )
            assert not colour_generations(
                local, item_id, link.execution_id, link.colour_id, "other"
            )
    rack = UUID("bce7f100-91c7-540a-9246-19cfa650612c")
    assert [row.generation for row in pilots[A1].bindings if row.execution_id == rack] == ["plain"]


def test_moskvich_fronts_and_post_numbered_civilian_are_independent_of_artwork() -> None:
    guides = {row.number: row for row in _pilots().values()}
    assert [s.key for s in guides["A1"].generations[:3]] == ["first", "transition", "early"]
    assert [s.key for s in guides["A2"].generations[:4]] == ["cast", "first", "transition", "early"]
    a1 = guides["A1"]
    example = a1.generations[0].example_colour_id
    assert example and all(
        link.generation != "first" for link in a1.bindings if link.colour_id == example
    )
    assert "АРТ С-СО-51" in a1.generations[1].text.ru
    assert not guides["A8"].civilian_execution_id
    a9 = guides["A9"]
    civilian = next(row for row in a9.options if row.id == a9.civilian_execution_id)
    assert "post" in civilian.generations
    assert any(
        "post" in shade.generations and shade.key == "light-blue" for shade in civilian.shades
    )
    assert {
        link.colour_key
        for link in a9.bindings
        if link.generation == "post" and str(link.execution_id) == civilian.id
    } == {"light-blue"}
    assert all(o.generations == ["plain"] for o in a9.options if o.id == "guide-rack")


def test_moskvich_patrol_is_not_an_a1_factory_execution() -> None:
    guides = _pilots()
    patrol = UUID("db8e66ac-b875-5000-a7dc-defce5ebccf1")
    assert all(o.id != str(patrol) for o in guides[A1].options)
    assert all(link.execution_id != patrol for link in guides[A1].bindings)
    a8 = guides[UUID("a349bb9a-6491-406f-b91e-a7ffb6778fd2")]
    assert a8.number == "A8" and a8.civilian_execution_id is None
    assert {link.generation for link in a8.bindings} >= {"stripe", "oval", "bold", "screw", "cup"}
    assert {"post", "russia"} <= {key for option in a8.options for key in option.generations}
    assert "Москвич-412" in a8.description.ru and "408-е с индексом А8" in a8.description.ru
    assert "Moskvich-412" in a8.description.en and "Moskvich-408" in a8.description.en


@pytest.mark.parametrize(
    ("stage", "execution"), [("post", "guide-unnumbered"), ("russia", "guide-police")]
)
async def test_late_412_patrol_colours_are_selectable_only_on_the_right_release(
    settings: Settings, stage: str, execution: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = CatalogueItem(id=UUID("a349bb9a-6491-406f-b91e-a7ffb6778fd2"))
    pilot = _pilots()[model.id]
    option = next(o for o in pilot.options if execution in (o.id, o.previous_id))
    projections = []
    for link in pilot.bindings:
        if str(link.execution_id) != option.id:
            continue
        shade = next(shade for shade in option.shades if shade.key == link.colour_key)
        projections.append(
            ColourProjection(
                colour=CatalogueColourVariant(
                    id=link.colour_id,
                    execution_id=link.execution_id,
                    colour_key=link.colour_key,
                    name_ru=shade.name.ru,
                    name_en=shade.name.en,
                    colour_hex=shade.hex,
                ),
                media=CatalogueMedia(id=uuid4()),
            )
        )
    if option.previous_id:
        monkeypatch.setattr(
            "scale_model_collection.catalogue_selection._published_execution",
            AsyncMock(
                return_value=ExecutionProjection(
                    execution=CatalogueVariant(
                        id=UUID(option.id),
                        display_name_ru=option.name.ru,
                        display_name_en=option.name.en,
                    ),
                    colours=projections,
                )
            ),
        )
    for key, ru, en in (
        ("yellow", "Жёлтый", "Yellow"),
        ("orange", "Оранжевый", "Orange"),
        ("gray", "Серый", "Grey"),
        ("white", "Белый", "White"),
    ):
        choice = CatalogueChoice(
            generation_key=stage, execution_id=execution, colour_id=f"guide-{key}"
        )
        saved, paint = await resolve_choice(AsyncMock(), preview(settings), model, choice)
        assert saved.colour and (saved.colour.ru, saved.colour.en) == (ru, en)
        assert paint and saved.generation and saved.execution
        assert saved.family_number == "A8"
        assert saved.execution_id == option.id
        if projections:
            selected = next(c for c in projections if c.colour.colour_key == key)
            assert saved.media_id == selected.media.id
            assert saved.image_colour_id == selected.colour.id
        else:
            assert saved.media_id is None and saved.image_colour_id is None
        with pytest.raises(InvalidChoice):
            await resolve_choice(
                AsyncMock(),
                preview(settings),
                model,
                choice.model_copy(update={"generation_key": "cup"}),
            )


def test_followup_keeps_the_black_bonnet_and_undated_colours_separate() -> None:
    guides = {row.number: row for row in _pilots().values()}
    bonnet = next(o for o in guides["A1"].options if "guide-black-bonnet" in (o.id, o.previous_id))
    assert bonnet.generations == ["transition"]
    assert {s.key for s in bonnet.shades} == {"red-black", "blue-black", "white-black"}
    assert all(s.generations == ["transition"] for s in bonnet.shades)
    assert all("guide-black-bonnet" not in (o.id, o.previous_id) for o in guides["A2"].options)
    early_412 = guides["A2"]
    assert "МОСКВИЧ 408" in guides["A1"].generations[0].text.ru
    assert "MOSKVITCH 412" in early_412.description.ru
    assert "71 А1" in guides["A1"].generations[0].clue.ru
    assert "408 А2" in guides["A1"].generations[0].text.ru
    assert "А1 71" in early_412.description.ru
    assert "A1 71" in early_412.description.en
    for stage in early_412.generations[:2]:
        assert "71 А1" in stage.clue.ru
        assert "1/43 71 А1" in stage.text.ru
    for number, colour in (("A9", "turquoise"), ("A14", "light-green")):
        guide = guides[number]
        civilian = next(o for o in guide.options if o.id == guide.civilian_execution_id)
        assert not next(s for s in civilian.shades if s.key == colour).generations


def test_gazelle_bodies_and_fronts_do_not_share_unverified_liveries() -> None:
    guides = _pilots()
    ambulance = guides[UUID("cf0a1f7e-f491-4acb-879c-e2e7893be652")]
    assert [s.key for s in ambulance.generations] == ["nose", "chrome", "facelift"]
    colours = {s.key: s.generations for o in ambulance.options for s in o.shades}
    assert colours["white-red"] == ["nose", "chrome"]
    assert colours["yellow-red"] == ["facelift"]
    for item_id, ids in (
        ("9cc721b6-4a92-4ed4-a1e8-959cd5a69fca", {"guide-rescue", "guide-tax"}),
        ("78076223-b06a-4464-bb43-9a223c9a3f93", {"guide-gas"}),
    ):
        options = {o.previous_id or o.id: o for o in guides[UUID(item_id)].options}
        for key in ids:
            assert not options[key].generations
            assert options[key].shades and all(not s.generations for s in options[key].shades)
    bastion = guides[UUID("fea677a9-ba02-4b3e-85f1-e602ba100650")]
    assert [s.key for s in bastion.generations] == ["armour"]


async def test_old_niva_link_now_saves_the_reviewed_image(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = CatalogueItem(id=UUID("bda9fc22-47f8-46c2-b592-976b3276321a"))
    guide = _pilots()[model.id]
    option = next(o for o in guide.options if o.previous_id == "guide-militia")
    link = next(b for b in guide.bindings if b.colour_key == "sand-stripe")
    assert str(link.execution_id) == option.id
    media = CatalogueMedia(id=uuid4())
    colour = CatalogueColourVariant(
        id=link.colour_id,
        execution_id=link.execution_id,
        colour_key=link.colour_key,
        colour_hex="#E7C486",
        name_ru="Песочный с тёмной полосой",
        name_en="Sand with dark stripe",
    )
    published = AsyncMock(
        return_value=ExecutionProjection(
            execution=CatalogueVariant(id=link.execution_id, display_name_ru="Милиция СССР"),
            colours=[ColourProjection(colour=colour, media=media)],
        )
    )
    monkeypatch.setattr(
        "scale_model_collection.catalogue_selection._published_execution", published
    )
    choice = CatalogueChoice(
        generation_key="plain", execution_id="guide-militia", colour_id="guide-sand-stripe"
    )
    saved, _ = await resolve_choice(AsyncMock(), preview(settings), model, choice)
    assert saved.execution_id == option.id
    assert saved.colour_id == str(link.colour_id)
    assert saved.media_id == media.id and saved.image_colour_id == link.colour_id
    with pytest.raises(InvalidChoice):
        await resolve_choice(
            AsyncMock(), preview(settings), model, choice.model_copy(update={"media_id": uuid4()})
        )


async def test_guide_only_copy_respects_generation_and_never_takes_an_unrelated_photo(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = CatalogueItem(id=UUID("a349bb9a-6491-406f-b91e-a7ffb6778fd2"))
    # Simulate the pre-publication guide without depending on a missing live illustration.
    pilot = _pilots()[model.id].model_copy(deep=True)
    option = next(o for o in pilot.options if o.previous_id == "guide-police")
    published_id = option.id
    pilot.options = [
        o.model_copy(update={"id": "guide-police", "previous_id": None})
        if o.id == published_id
        else o
        for o in pilot.options
    ]
    pilot.bindings = [b for b in pilot.bindings if str(b.execution_id) != published_id]
    monkeypatch.setattr(
        "scale_model_collection.catalogue_guides._pilots", lambda: {model.id: pilot}
    )
    session = AsyncMock()
    choice = CatalogueChoice(
        generation_key="russia", execution_id="guide-police", colour_id="guide-white"
    )
    saved, paint = await resolve_choice(session, preview(settings), model, choice)
    assert saved.generation and saved.generation.ru and saved.generation.en
    assert saved.execution and saved.colour and paint
    assert saved.media_id is None and saved.image_colour_id is None
    for changes in (
        {"generation_key": "post"},
        {"media_id": uuid4()},
        {"colour_id": "guide-unknown"},
    ):
        with pytest.raises(InvalidChoice):
            await resolve_choice(
                session, preview(settings), model, choice.model_copy(update=changes)
            )
    with pytest.raises(InvalidChoice):
        await resolve_choice(session, settings, model, choice)


def test_saratov_factory_and_period_context_are_distinct(settings: Settings) -> None:
    from scale_model_collection.catalogue_guides import generation_factory

    local = preview(settings)
    model = CatalogueItem(id=UUID("01606bcd-5316-481c-b1f4-a6794d1d3606"))
    for locale, maker, successor in [
        ("ru", "«Тантал», Саратов", "Моссар"),
        ("en", "Tantal, Saratov", "Mossar"),
    ]:
        guide = guide_for_item(local, model, locale)
        assert guide
        stages = {stage.key: stage for stage in guide.generations}
        assert stages["initial"].factory == maker
        assert generation_factory(local, model.id, "initial", locale) == maker
        assert generation_factory(settings, model.id, "initial", locale) is None
        assert generation_factory(local, model.id, "reissue", locale) is None
        assert not stages["reissue"].factory
        note = stages["reissue"].production_note or ""
        assert successor in note and "2007" in note
        assert "Радон" not in note and "Radon" not in note
        assert not stages["early"].factory
        assert not stages["initial"].production_note
        assert generation_factory(local, model.id, "missing", locale) is None
    assert generation_factory(local, A1, "post", "en") == "Radon, Marks"
    assert generation_factory(local, A1, "plain", "ru") is None
    for pilot in _pilots().values():
        for stage in pilot.generations:
            if stage.production:
                assert stage.production.ru and stage.production.en
                if stage.key == "reissue":
                    assert not stage.production.is_factory


@pytest.mark.parametrize("number", ["A3", "A4"])
def test_aeroflot_decals_and_direct_prints_have_separate_palettes(
    settings: Settings, number: str
) -> None:
    from scale_model_collection.catalogue_guides import guide_colour_label

    g = next(guide for guide in _pilots().values() if guide.number == number)
    local = preview(settings)
    decals = next(o for o in g.options if "guide-aeroflot-decal" in (o.id, o.previous_id))
    assert decals.generations == ["early"]
    assert {s.key for s in decals.shades} == {"white", "blue"}
    assert all(s.generations == ["early"] for s in decals.shades)
    assert decals.note and "1976" in decals.note.ru and "1976–77" in decals.note.en
    printed = next(o for o in g.options if o.colour_labels)
    assert set(printed.generations) == {"early", "late", "post", "plain", "reissue"}
    for link in g.bindings:
        if str(link.execution_id) != printed.id:
            continue
        args = (g.item_id, link.execution_id, link.colour_id)
        label = guide_colour_label(local, *args)
        if link.colour_id in printed.colour_labels:
            assert label and "тамповка" in label.ru and "print" in label.en
        assert guide_colour_label(settings, *args) is None
        stages = colour_generations(local, *args, link.colour_key)
        assert set(stages) == (
            set(printed.generations) if link.colour_key == "light-blue" else {"early"}
        )
    assert any(
        str(b.execution_id) == printed.id and b.colour_key == "light-blue" for b in g.bindings
    )
    assert all(set(s.generations) <= set(printed.generations) for s in printed.shades)


def test_late_rally_designs_are_not_offered_on_numbered_cars() -> None:
    guides = {g.number: g for g in _pilots().values()}
    for number in ("A13", "A14", "A38", "A39"):
        rally = next(o for o in guides[number].options if "guide-rally" in (o.id, o.previous_id))
        assert "plain" in rally.generations
        assert not {"early", "numbered", "late", "post"}.intersection(rally.generations)
        assert all(set(s.generations) <= set(rally.generations) for s in rally.shades)


def test_early_bodies_and_base_changes_are_in_the_relevant_period() -> None:
    guides = {g.number: g for g in _pilots().values()}
    for number, body in (
        ("A3", "426"),
        ("A4", "427"),
        ("A5", "433"),
        ("A6", "434"),
        ("A9", ""),
        ("A11", ""),
    ):
        early = next(s for s in guides[number].generations if s.key == "early")
        for text in (early.text.ru, early.text.en):
            assert "1976" in text
            if body:
                assert body in text and "1977" in text
        assert "чёрн" in early.text.ru and "серебрист" in early.text.ru
        assert "параллельно" in early.text.ru.lower()
        assert "side by side" in early.text.en or "alongside" in early.text.en
        assert "black" in early.text.en.lower() and "silver" in early.text.en.lower()
    gaz = _pilots()[UUID("7d72bd76-cdc3-4f3b-a40e-e4977c35e1ad")]
    stages = {s.key: s for s in gaz.generations}
    assert "металла" in stages["initial"].text.ru
    assert "1993" in stages["transition"].text.ru
    assert "1993" in stages["transition"].text.en


def test_saratov_anniversary_preserves_five_paired_schemes_and_compatible_baskets() -> None:
    guides = {g.number: g for g in _pilots().values()}
    for n in (1, 2, 3, 4, 5, 6, 9, 11, 13, 14):
        guide = guides[f"A{n}"]
        options = [o for o in guide.options if "guide-saratov-rack" in (o.id, o.previous_id)]
        assert len(options) == int(n in (1, 2, 3, 4, 9))
        # Some earlier releases already had a published colour and no guide-only shade.
        options.extend(
            o
            for o in guide.options
            if (o.name and o.name.ru == "400 лет Саратову")
            or o.colour_labels
            and any("эмблемы" in t.ru or "венок" in t.ru for t in o.colour_labels.values())
        )
        assert len(options) == 1 + int(n in (1, 2, 3, 4, 9))
        for option in options:
            assert option.generations == ["plain"]
            paints = {shade.key: shade.name for shade in option.shades}
            for link in guide.bindings:
                if str(link.execution_id) == option.id and link.colour_id in option.colour_labels:
                    paints[link.colour_key] = option.colour_labels[link.colour_id]
            assert set(paints) == {"blue", "light-blue", "green", "red", "beige"}
            for key, label in paints.items():
                if key in {"light-blue", "beige"}:
                    assert "синий венок, красный герб" in label.ru
                    assert "blue wreath, red arms" in label.en
                else:
                    assert "белые эмблемы" in label.ru and "white emblems" in label.en


def test_lada_dealer_and_two_rally_designs_follow_generation() -> None:
    guides = {g.number: g for g in _pilots().values()}
    early = {"yellow", "light-blue", "mint", "white"}
    late = early | {"light-gray", "light-brown", "ochre", "beige"}
    for number in ("A9", "A11"):
        guide = guides[number]
        dealer = next(o for o in guide.options if o.previous_id == "guide-lada")
        service = next(o for o in guide.options if o.name and "Автоэкспорт СССР" in o.name.ru)
        sport = next(o for o in guide.options if o.previous_id == "guide-sport")
        assert dealer.generations == ["early"]
        assert any(s.key == "yellow" for s in dealer.shades)
        assert sport.generations == ["reissue"]
        assert {s.key for s in sport.shades} == late
        assert service.generations == (
            ["early", "late", "post", "plain"] if number == "A11" else ["post", "plain"]
        )
        for stage in service.generations:
            keys = {s.key for s in service.shades if stage in s.generations}
            keys.update(
                b.colour_key
                for b in guide.bindings
                if str(b.execution_id) == service.id and b.generation == stage
            )
            expected = early if stage in {"early", "late"} else late
            if number == "A11" and stage == "plain":
                expected = expected | {"ivory"}  # Existing separate illustrated shade.
            assert keys == expected


def test_bizon_cab_and_canopy_are_one_choice() -> None:
    guide = _pilots()[UUID("35a52b22-fb6e-4836-bc1f-23981cc677cb")]
    expected = {
        "red-tilt-green",
        "red-tilt-blue",
        "deep-cherry-tilt-green",
        "deep-cherry-tilt-blue",
        "green-tilt-blue",
        "blue-tilt-green",
    }
    assert {b.colour_key for b in guide.bindings if b.generation == "pickup"} == expected
    assert len({b.colour_id for b in guide.bindings}) == 6


@pytest.mark.parametrize(
    ("item_id", "stage", "variant", "shade", "title"),
    [
        (
            "0ffdb744-d5c8-4dd6-83e9-6b89f955e9c2",
            "middle",
            "plastic",
            "blue-plastic",
            "Пластиковый кузов",
        ),
        (
            "ed4b6aef-7195-4c2c-b08e-70bbfee77205",
            None,
            "rally-20",
            "white-blue-20",
            "«Марафон Лада» № 20",
        ),
        (
            "2d9578ce-ec5f-441a-8920-baadc2fd9bfb",
            None,
            "rally-15",
            "white-red-15",
            "Ралли «ЛУКОЙЛ» № 15",
        ),
        (
            "35a52b22-fb6e-4836-bc1f-23981cc677cb",
            "pickup",
            "trailer",
            "turquoise-blue-tilts",
            "С прицепом",
        ),
    ],
)
async def test_photographed_variants_save_without_borrowing_civilian_artwork(
    settings: Settings, item_id: str, stage: str | None, variant: str, shade: str, title: str
) -> None:
    model = CatalogueItem(id=UUID(item_id))
    choice = CatalogueChoice(
        generation_key=stage, execution_id=f"guide-{variant}", colour_id=f"guide-{shade}"
    )
    saved, paint = await resolve_choice(AsyncMock(), preview(settings), model, choice)
    assert saved.execution and saved.execution.ru == title
    assert saved.colour and paint and saved.colour_id == choice.colour_id
    assert saved.media_id is None and saved.image_colour_id is None


def test_festival_prints_have_independent_colour_evidence(settings: Settings) -> None:
    guides = {p.number: p for p in _pilots().values()}
    for number in ("A1", "A2", "A3", "A4", "A5", "A6"):
        pilot = guides[number]
        (daisy,) = [o for o in pilot.options if o.previous_id == "guide-emblem"]
        assert daisy.note and "XII · MOSCOW · 1985" in daisy.note.ru
        assert daisy.name and "Daisy" in daisy.name.en
        expected = {"light-blue"} if number in {"A3", "A4"} else set()
        assert {shade.key for shade in daisy.shades} == expected
        assert daisy.unconfirmed_colour_ids.isdisjoint(b.colour_id for b in pilot.bindings)
        assert {b.colour_key for b in pilot.bindings if str(b.execution_id) == daisy.id} == expected
        item = CatalogueItem(id=pilot.item_id)
        for locale in ("ru", "en"):
            dto = guide_for_item(preview(settings), item, locale)
            assert dto and "unconfirmed_colour_ids" not in dto.model_dump_json()
            assert any(
                o.id == daisy.id and o.name == daisy.name.localized(locale) for o in dto.options
            )
    katya = next(o for o in guides["A1"].options if o.note and "кокошнике" in o.note.ru)
    assert {"emerald", "mint"} <= {shade.key for shade in katya.shades}
    volga_katya = next(
        o for o in guides["A14"].options if o.id == "abacdcab-3187-53a6-9727-31182b72cb94"
    )
    assert {"blue", "light-blue"} <= {shade.key for shade in volga_katya.shades}
    for number in ("A9", "A11", "A13", "A14"):
        assert not any(o.name and "Ромашка" in o.name.ru for o in guides[number].options)


def test_photographed_festival_prints_remain_separate_from_standard_daisy() -> None:
    guides = {p.number: p for p in _pilots().values()}
    photographed = {
        "A1": ("guide-daisy-doors", "МОСКВА·85", "122246386"),
        "A6": ("guide-daisy-cyrillic", "XII МОСКВА 1985", "125180498"),
    }
    for number in ("A1", "A2", "A3", "A4", "A5", "A6"):
        guide = guides[number]
        extra = [o for o in guide.options if (o.previous_id or "").startswith("guide-daisy-")]
        if number not in photographed:
            assert not extra
            continue
        (option,) = extra
        legacy, text, lot = photographed[number]
        assert option.previous_id == legacy and lot in option.evidence
        assert option.note and text in option.note.ru and text in option.note.en
        assert "не установлена" in option.note.ru and "unconfirmed" in option.note.en
        assert [shade.key for shade in option.shades] == ["light-blue"]
        (link,) = [b for b in guide.bindings if str(b.execution_id) == option.id]
        assert link.colour_key == "light-blue" and link.generation == "late"
        assert lot in link.evidence and link.evidence == option.shades[0].evidence
        assert all(link.colour_id not in o.unconfirmed_colour_ids for o in guide.options)


def test_saratov_interior_and_wheel_observations_stay_with_their_periods() -> None:
    volga = {"A13", "A14", "A23", "A24", "A26", "A38"}
    wheels = {
        "A13": {"early"},
        "A14": {"early"},
        "A15": {"early", "electric"},
        "A18": {"initial", "early"},
        "A21": {"olympic"},
        "A23": {"early"},
        "A24": {"early"},
        "A26": {"early"},
        "A27": {"initial"},
    }
    found: dict[str, set[str]] = {}
    for guide in _pilots().values():
        number = guide.number
        if number not in volga | wheels.keys() | {"A25"}:
            continue
        first = guide.generations[0].text
        if number in volga:
            assert "салоны из капрона" in first.ru
            assert "Nylon interiors" in first.en
        if number in {"A13", "A14"}:
            assert "1978–1982" in first.ru and "чёрный салон" in first.ru
            assert "1978–1982" in first.en and "black interiors" in first.en
        for stage in guide.generations:
            ru, en = stage.text.ru, stage.text.en
            assert ("капроновый диск" in ru) == ("nylon wheel discs" in en)
            if "капроновый диск" in ru:
                assert "хромированным колпаком" in ru and "chrome hubcaps" in en
                found.setdefault(number, set()).add(stage.key)
    assert found == wheels


@pytest.mark.parametrize(("number", "stage"), [("A25", "early"), ("A27", "initial")])
def test_first_service_raf_batches_used_leftover_civilian_parts(number: str, stage: str) -> None:
    guide = next(g for g in _pilots().values() if g.number == number)
    text = next(g.text for g in guide.generations if g.key == stage)
    for year in ("1981", "1983"):
        assert year in text.ru and year in text.en
    assert "хромированн" in text.ru and "chrome front bumper" in text.en
    assert "белые днища" in text.ru and "white A18 bases" in text.en
    assert "один-два месяца" in text.ru and "month or two" in text.en
    assert "А18" in text.ru and "декальн" in text.ru and "decal" in text.en
    if number == "A27":
        assert "А26" in text.ru and "A26" in text.en


def test_a42_aerial_change_is_independent_of_the_base_marking() -> None:
    guide = next(g for g in _pilots().values() if g.number == "A42")
    stages = {g.key: g.text for g in guide.generations}
    roof = stages["numbered"]
    assert "стационарной или откидной" in roof.ru
    assert "fixed or hinged" in roof.en
    assert "С 1986 года антенну уже не устанавливали" in roof.ru
    assert "omitted from 1986" in roof.en
    assert "1986" in stages["post"].ru and "1986" in stages["post"].en


def test_moskvich_rally_conversion_is_excluded_and_olympic_403_is_a_reissue() -> None:
    guides = _pilots()
    aleko = guides[UUID("79c236b7-f960-49a2-9412-0902d0efab02")]
    assert all(o.id != "guide-rally" for o in aleko.options)
    m403 = guides[UUID("cbffb2b6-feed-4a0a-8eca-b218b0460dca")]
    assert [g.key for g in m403.generations if "2010" in g.text.ru] == ["reissue"]
