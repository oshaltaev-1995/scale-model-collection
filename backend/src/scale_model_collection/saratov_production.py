"""Reviewed guide annotations. A factory is a positive attribution to a release.
Period notes describe the line or packaging and must never become maker identities.

Sources reviewed 2026-12-21:
- https://bibliomarks.edusite.ru/p36aa1.html (entry «Агат», workshop 60, A6
  in December 1975, transfer in 1976–78, corporate changes in 1996/2006/2007).
- https://antitrend143.wixsite.com/automodels/uej14 (first six Moskviches,
  pilot assembly in Saratov and serial production in Marks).
- https://mossarincotex.forumbb.ru/viewtopic.php?id=110 (especially 426/427
  packaging, VAZ 110/Argon and the separate operations remaining in Saratov).
- https://www.vavilovsar.ru/novosti/19-December-2022-i53280-provedeno-uchebnoe-zanyati
  (Mossar plant and Incotex holding).
- https://model-ussr143.ru/2025/12/11/model-uaz-452v-s-katalozhnym-nomerom-a41-masshtab-1-43/
  (A41 stamps, not a cutover date). See also reference/catalogue/saratov-curated-v2.json
  for reviewed production links, in particular the A21 Olympic release.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Production:
    ru: str
    en: str
    is_factory: bool = False

    def localized(self, locale: str) -> str:
        return self.ru if locale == "ru" else self.en


# Only explicit references on a specific guide generation are used. Do not infer
# from matching dates, family number, paint, catalogue maker or a box logo.
PRODUCTION = {
    "tantal": Production("«Тантал», Саратов", "Tantal, Saratov", is_factory=True),
    "radon": Production("«Радон», Маркс", "Radon, Marks", is_factory=True),
    "uaz": Production("УАЗ, Ульяновск", "UAZ, Ulyanovsk", is_factory=True),
    "a6-transfer": Production(
        "Первые фургоны выпускал «Тантал» в Саратове. В декабре 1975 года выпуск "
        "«Москвича-434» освоили и в Марксе.",
        "Tantal made the first vans in Saratov. Production of the Moskvich-434 "
        "also began in Marks in December 1975.",
    ),
    "transfer": Production(
        "В эти годы серийный выпуск постепенно передавали с «Тантала» в Саратове "
        "на «Радон» в Марксе. Уточнить завод поможет штамп на родной коробке.",
        "Series production gradually moved from Tantal in Saratov to Radon in Marks. "
        "Check the factory stamp on the original box.",
    ),
    "serial": Production(
        "Основные партии саратовских моделей в это время выпускал «Радон» в Марксе. "
        "В Саратове на «Тантале» продолжали собирать опытные партии.",
        "At the time, Radon in Marks handled most series production for the Saratov line. "
        "Tantal continued to assemble pilot batches in Saratov.",
    ),
    "radon-agat": Production(
        "В Марксе в 1996 году на смену «Радону» пришёл «Агат». "
        "Уточнить выпуск помогут дата и название предприятия на родной коробке.",
        "Agat took over from Radon in Marks in 1996. Check the date and maker on the original box.",
    ),
    "marks": Production(
        "В 1996 году в Марксе на смену «Радону» пришёл «Агат», в 2006-м появился «Агат-М», "
        "а в 2007-м — «Моссар» из группы «Инкотекс». Сверьте дату и штамп на родной коробке.",
        "In Marks, Agat succeeded Radon in 1996, followed by Agat-M in 2006 and Mossar, "
        "part of the Incotex group, in 2007. Check the date and stamp on the original box.",
    ),
    "reissue": Production(
        "В Марксе в эти годы работали «Агат», с 2006 года «Агат-М», с 2007-го — «Моссар» "
        "из группы «Инкотекс». Для уточнения сверьте дату и штамп на родной коробке.",
        "The Marks plant operated as Agat, then Agat-M in 2006 and Mossar, part of the "
        "Incotex group, from 2007. Check the date and factory stamp on the original box.",
    ),
    "estate-boxes": Production(
        "На коробках универсалов встречаются логотипы «Агат» и «Инкотекс». "
        "В 2006 году «Агат» стал «Агатом-М». С 2007 года в Марксе "
        "работал «Моссар» из группы «Инкотекс». Сверьте дату на родной коробке.",
        "The estates came in boxes bearing Agat and later Incotex logos. In Marks, Agat "
        "became Agat-M in 2006. From 2007 the plant was Mossar, part of the Incotex group. "
        "Check the date on the original box.",
    ),
    "argon": Production(
        "Ранние «десятки» с люком и отдельным подиумом коллекционеры связывают с «Аргоном». "
        "Проверьте название предприятия на упаковке.",
        "Collectors associate early cars with a sunroof and a separate display base with "
        "Argon. Check the maker on the packaging.",
    ),
}
