"""Deterministic source-aware prototype resolution for P3.6B bulk planning.

Catalogue titles are curated scale-model release evidence.  This module extracts identities that
are explicit in those titles and a deliberately bounded set of independently verified source
release/article mappings.  It never infers from colours or the miniature manufacturer.  Ambiguous
rows remain review work with a useful reason code.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass

from scale_model_collection.catalogue_domain import normalize_catalogue_name

SUPPORTED_SOURCE_KEYS = frozenset(
    {
        "deagostini.autolegends-trucks",
        "deagostini.autolegends-ussr",
        "deagostini.car-in-service",
        "deagostini.new-era",
        "nash-avtoprom.catalogue",
        "saratov.project-curated-workbook",
    }
)

# Some Nash Avtoprom source titles omit the vehicle maker even though the release article is a
# stable, corroborated identity key.  Keep this allowlist intentionally small: every entry was
# checked against an independent release listing and the documented MAZ-500 family chronology.
# Values describe the represented visual prototype; colour variants intentionally reuse it.
_VERIFIED_SOURCE_RELEASE_IDENTITIES: dict[tuple[str, str], str] = {
    # Recovery 2A.1: the numbered Saratov releases are exact historical
    # release identities, not broad vehicle-family matches. Keep service
    # executions separate from their civilian counterparts.
    ("saratov.project-curated-workbook", "saratov:numbered:A2"): "Москвич-412",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A3",
    ): "Москвич-426 ранний универсал",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A4",
    ): "Москвич-427 универсал",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A5",
    ): "Москвич-433 фургон",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A6",
    ): "Москвич-434 фургон",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A8",
    ): "Москвич-412 патрульный автомобиль ГАИ СССР",
    ("saratov.project-curated-workbook", "saratov:numbered:A9"): "ВАЗ-2101",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A13",
    ): "ГАЗ-24-02 Волга",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A14",
    ): "ГАЗ-24 Волга",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A17",
    ): "ВАЗ-2101 патрульный автомобиль ГАИ СССР",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A18",
    ): "РАФ-2203 ранний дорестайлинговый пассажирский микроавтобус",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A21",
    ): "РАФ-2907 сопровождение Олимпийского огня Москва 1980",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A23",
    ): "ГАЗ-24-02 Аэрофлот-Эскорт аэродромный",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A24",
    ): "ГАЗ-24-03 Волга скорая медицинская помощь",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A25",
    ): "РАФ-2203 патрульный микроавтобус ГАИ СССР",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A26",
    ): "ГАЗ-24 Волга патрульный автомобиль ГАИ СССР",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A32",
    ): "Руссо-Балт С24/35 Лимузин",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A27",
    ): "РАФ-22031 скорая медицинская помощь",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A41",
    ): "УАЗ-452В ранний гражданский пассажирский микроавтобус",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A42",
    ): "ЗИЛ-115 (ЗИЛ-4104) серийный лимузин",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:vaz-2108",
    ): "ВАЗ-2108 ранний трёхдверный хэтчбек с коротким крылом",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:vaz-2109",
    ): "ВАЗ-2109 ранний пятидверный хэтчбек с коротким крылом",
    # The early RAF umbrella target was historically reused across body generations and
    # service executions. Exact issue context is structural here: 977V, early 977D, late
    # 977DM, route taxi and 977IM ambulance are not interchangeable illustrations.
    ("deagostini.autolegends-ussr", "main:132"): "РАФ-977Д ранний пассажирский микроавтобус",
    ("deagostini.autolegends-ussr", "main:221"): "РАФ-977В ранний пассажирский микроавтобус (1957)",
    ("deagostini.autolegends-ussr", "main:47"): "РАФ-977ДМ пассажирский микроавтобус",
    # The shared legacy GAZ-21 label collapsed one unrelated 1930s prototype
    # and all three production fascia series. Exact issue identity is material.
    (
        "deagostini.autolegends-ussr",
        "main:113",
    ): "ГАЗ-21 опытный трёхосный пикап повышенной проходимости 6×4 (1937)",
    (
        "deagostini.autolegends-ussr",
        "main:41",
    ): "ГАЗ-М21 Волга первой серии с решёткой со звездой (1956–1958)",
    (
        "deagostini.autolegends-ussr",
        "main:6",
    ): "ГАЗ-21И Волга второй серии с решёткой «акулья пасть» (1958–1962)",
    (
        "deagostini.autolegends-ussr",
        "main:208",
    ): "ГАЗ-21Р Волга третьей серии с решёткой «китовый ус» (1965–1970)",
    (
        "deagostini.autolegends-ussr",
        "main:51",
    ): "КИМ-10-50 двухдверный закрытый седан (1940–1941), серый",
    (
        "deagostini.autolegends-ussr",
        "main:5",
    ): "Москвич-400-420А четырёхдверный кабриолимузин (1949–1952), тёмно-синий",
    (
        "deagostini.autolegends-ussr",
        "main:1",
    ): "Москвич-407 ранний седан с облицовкой типа 402 и клыками бампера, голубой (1958–1960)",
    (
        "deagostini.autolegends-ussr",
        "main:204",
    ): "Москвич-407 поздний седан с решётчатой облицовкой, вишнёво-белый (1962)",
    (
        "deagostini.autolegends-ussr",
        "special:police:3",
    ): "Москвич-407 милиция с красно-белой служебной полосой и синей мигалкой, светло-зелёный",
    (
        "deagostini.autolegends-ussr",
        "main:22",
    ): "ЗИС-101А модернизированный семиместный лимузин (1940–1941), изумрудно-зелёный",
    (
        "nash-avtoprom.catalogue",
        "article:P105A",
    ): "ЗИС-101А модернизированный семиместный лимузин, чёрный",
    (
        "nash-avtoprom.catalogue",
        "article:P105B",
    ): "ЗИС-101А модернизированный семиместный лимузин, синий",
    (
        "deagostini.autolegends-ussr",
        "main:16",
    ): "ЗИС-110 серийный семиместный закрытый лимузин (1945–1958), чёрный",
    (
        "nash-avtoprom.catalogue",
        "article:P106A",
    ): "ЗИС-110 серийный семиместный закрытый лимузин, чёрный",
    (
        "nash-avtoprom.catalogue",
        "article:P106B",
    ): "ЗИС-110 серийный семиместный закрытый лимузин, зелёный",
    (
        "deagostini.autolegends-ussr",
        "main:111",
    ): "ВАЗ-2108 Natasha экспортный кабриолет со сложенным мягким верхом, светло-зелёный",
    (
        "deagostini.autolegends-ussr",
        "main:21",
    ): "ВАЗ-2108 Спутник ранний трёхдверный хэтчбек с коротким крылом, светло-зелёный",
    (
        "deagostini.autolegends-ussr",
        "main:264",
    ): "ВАЗ-2108 Спутник ранний трёхдверный хэтчбек с коротким крылом, серый металлик",
    (
        "deagostini.autolegends-ussr",
        "main:10",
    ): "ВАЗ-2121 Нива раннего выпуска (1977–1994), жёлтая",
    (
        "deagostini.autolegends-ussr",
        "special:sport:7",
    ): "ВАЗ-2121 Lada-Poch №157 ралли Париж–Дакар 1981 года, белая",
    (
        "deagostini.new-era",
        "main:10",
    ): "LADA 4×4 Urban трёхдверная с интегрированными бамперами и легкосплавными колёсами, коричневый металлик",
    (
        "deagostini.autolegends-ussr",
        "main:13",
    ): "ГАЗ-13 Чайка серийный закрытый седан (1959–1981), чёрный",
    (
        "deagostini.autolegends-ussr",
        "main:203",
    ): "ГАЗ-13 Чайка опытный выставочный прототип Э-2, бело-бирюзовый (1958)",
    (
        "deagostini.autolegends-ussr",
        "main:248",
    ): "ГАЗ-13Б Чайка открытый парадный фаэтон, чёрный (1961–1982)",
    (
        "deagostini.autolegends-ussr",
        "main:268",
    ): "ГАЗ-13 Чайка серийный закрытый седан, белый (1959–1981)",
    (
        "deagostini.autolegends-ussr",
        "main:89",
    ): "ГАЗ-13С Чайка санитарный пятидверный универсал РАФ, чёрный (1973–1982)",
    (
        "nash-avtoprom.catalogue",
        "article:P1100",
    ): "Москвич-400-420А четырёхдверный кабриолимузин, слоновая кость",
    (
        "nash-avtoprom.catalogue",
        "article:P1101",
    ): "Москвич-400-420А четырёхдверный кабриолимузин, серый базальт",
    # Issue 245 is the two-off 1978 high-roof specialised ambulance based on the
    # modernised 118K/119 "Yunost" body, not a conventional full-size city bus.
    (
        "deagostini.autolegends-ussr",
        "main:245",
    ): "ЗИЛ-118КА Юность специализированная скорая медицинская помощь (1978)",
    (
        "deagostini.autolegends-ussr",
        "special:taxi:2",
    ): "РАФ-977ДМ маршрутное такси",
    ("deagostini.car-in-service", "main:28"): "РАФ-977ДМ маршрутное такси",
    ("deagostini.car-in-service", "main:76"): "РАФ-977ИМ скорая медицинская помощь",
    # Issue 77 is the live-fish carrier: its shallow, box-sided blue tank sits
    # inside green drop-side rails and has two large top hatches.  It is not a
    # generic round milk/water/fuel tanker on the same GAZ-53A chassis.
    (
        "deagostini.car-in-service",
        "main:77",
    ): "АЦЖР-2,5-53А на шасси ГАЗ-53А, автоцистерна для перевозки живой рыбы",
    # Issue 14 depicts the early Ratnik-2945 armoured cash-in-transit van: the
    # low faceted body is integrated closely with the first-series Gazelle cab,
    # with small armoured windows and two amber roof beacons.
    (
        "deagostini.car-in-service",
        "main:14",
    ): "Ратник-2945 на шасси ГАЗ-3302, бронированный инкассаторский автомобиль",
    # Issue 20 is the post-overhaul Moscow taxi execution known as the "red
    # cap": a third-series M-21T with a light body, red-orange roof and taxi
    # markings.  Police/GAI striping and a blue beacon are a different service.
    (
        "deagostini.car-in-service",
        "main:20",
    ): "ГАЗ-М21Т «Волга» московское такси «Красная шапочка», белая с красно-оранжевой крышей",
    # H951 is the GSVG ballast-tractor execution.  Its short weighted body and
    # compact high canvas hood are distinct from the standard long troop/cargo
    # platform of the ordinary KrAZ-214/214B.
    (
        "nash-avtoprom.catalogue",
        "article:H951",
    ): "КрАЗ-214В балластный тягач ГСВГ с коротким кузовом и тентом, хаки",
    # H953 is the blue/red airport-service ballast conversion with an open
    # short body and БУКСИРОВКА lettering, not a yellow fifth-wheel tractor.
    (
        "nash-avtoprom.catalogue",
        "article:H953",
    ): "КрАЗ-255В1 балластный тягач «Буксировка» с коротким открытым кузовом, синий/красный",
    (
        "nash-avtoprom.catalogue",
        "article:H556",
    ): "ГАЗель NEXT A21R23 бортовой стандартной базы, зелёная кабина/серебристая платформа",
    (
        "nash-avtoprom.catalogue",
        "article:H557",
    ): "ГАЗель NEXT A21R23 бортовой стандартной базы, серебристая",
    (
        "nash-avtoprom.catalogue",
        "article:H556 BC",
    ): "ГАЗель NEXT A21R23 рефрижератор, зелёная кабина/серый кузов",
    (
        "nash-avtoprom.catalogue",
        "article:H557 BC",
    ): "ГАЗель NEXT A21R23 рефрижератор, серебристый",
    (
        "nash-avtoprom.catalogue",
        "article:H558",
    ): "ГАЗель NEXT A21R33 длиннобазный бортовой, бордовая кабина/серебристая платформа",
    (
        "nash-avtoprom.catalogue",
        "article:H559",
    ): "ГАЗель NEXT A21R33 длиннобазный бортовой, белая кабина/серебристая платформа",
    (
        "nash-avtoprom.catalogue",
        "article:H560",
    ): "ГАЗель NEXT A22R23 бортовой с двухрядной кабиной, белый/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H561",
    ): "ГАЗель NEXT A22R23 бортовой с двухрядной кабиной, бордовый/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H560 T",
    ): "ГАЗель NEXT A22R23 бортовой с двухрядной кабиной и серым тентом, белый",
    (
        "nash-avtoprom.catalogue",
        "article:H561 T",
    ): "ГАЗель NEXT A22R23 бортовой с двухрядной кабиной и серым тентом, бордовый",
    (
        "nash-avtoprom.catalogue",
        "article:H562",
    ): "ГАЗель NEXT A22R33 длиннобазный бортовой с двухрядной кабиной, зелёный/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H563",
    ): "ГАЗель NEXT A22R33 длиннобазный бортовой с двухрядной кабиной, серебристый",
    (
        "nash-avtoprom.catalogue",
        "article:H562 BC",
    ): "ГАЗель NEXT A22R33 длиннобазный рефрижератор с двухрядной кабиной, зелёный/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H563 BC",
    ): "ГАЗель NEXT A22R33 длиннобазный рефрижератор с двухрядной кабиной, серебристый",
    (
        "nash-avtoprom.catalogue",
        "article:H660",
    ): "ГАЗель NEXT A32R22 короткобазный грузопассажирский цельнометаллический фургон, белый",
    (
        "nash-avtoprom.catalogue",
        "article:H661",
    ): "ГАЗель NEXT A32R22 короткобазный грузопассажирский цельнометаллический фургон, тёмно-серый",
    (
        "nash-avtoprom.catalogue",
        "article:H658",
    ): "ГАЗель NEXT A65R22 короткобазный пассажирский автобус, серебристый",
    (
        "nash-avtoprom.catalogue",
        "article:H659",
    ): "ГАЗель NEXT A65R22 короткобазный пассажирский автобус, тёмно-красный металлик",
    (
        "nash-avtoprom.catalogue",
        "article:H652",
    ): "ГАЗель NEXT A65R32 длиннобазный пассажирский автобус, белый",
    (
        "nash-avtoprom.catalogue",
        "article:H653",
    ): "ГАЗель NEXT A65R32 длиннобазный пассажирский автобус, бежевый металлик",
    (
        "nash-avtoprom.catalogue",
        "article:H2341",
    ): "Садко NEXT C41A21 бортовой 4×4 с бежевым тентом, хаки",
    (
        "nash-avtoprom.catalogue",
        "article:H2342",
    ): "Садко NEXT C41A21 бортовой 4×4 с серым тентом, тёмно-красный",
    (
        "nash-avtoprom.catalogue",
        "article:H2441",
    ): "Садко NEXT C41A23 бортовой 4×4, красно-коричневый/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H2442",
    ): "Садко NEXT C41A23 бортовой 4×4, хаки",
    (
        "nash-avtoprom.catalogue",
        "article:H2441T",
    ): "Садко NEXT C41A23 бортовой 4×4 с серым тентом, красно-коричневый",
    (
        "nash-avtoprom.catalogue",
        "article:H2442T",
    ): "Садко NEXT C41A23 бортовой 4×4 с тентом, хаки",
    (
        "nash-avtoprom.catalogue",
        "article:H2321",
    ): "ГАЗон NEXT C41R11 короткобазный бортовой 4×2 с серым тентом, зелёный",
    (
        "nash-avtoprom.catalogue",
        "article:H2322",
    ): "ГАЗон NEXT C41R11 короткобазный бортовой 4×2 с серым тентом, голубой",
    (
        "nash-avtoprom.catalogue",
        "article:H2421",
    ): "ГАЗон NEXT C41R13 короткобазный бортовой 4×2, бордовый/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H2422",
    ): "ГАЗон NEXT C41R13 короткобазный бортовой 4×2, зелёный/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H2331",
    ): "ГАЗон NEXT C41R31 длиннобазный бортовой 4×2 с серым тентом, тёмно-зелёный",
    (
        "nash-avtoprom.catalogue",
        "article:H2332",
    ): "ГАЗон NEXT C41R31 длиннобазный бортовой 4×2 с серым тентом, красный",
    (
        "nash-avtoprom.catalogue",
        "article:H2451",
    ): "Садко NEXT C42A33 бортовой 4×4, трёхдверная двухрядная кабина, чёрный/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H2452",
    ): "Садко NEXT C42A33 бортовой 4×4, трёхдверная двухрядная кабина, серебристый/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H2451T",
    ): "Садко NEXT C42A33 бортовой 4×4 с серым тентом, трёхдверная двухрядная кабина, чёрный",
    (
        "nash-avtoprom.catalogue",
        "article:H2452t",
    ): "Садко NEXT C42A33 бортовой 4×4 с серым тентом, трёхдверная двухрядная кабина, серебристый",
    (
        "nash-avtoprom.catalogue",
        "article:H2411",
    ): "ГАЗон NEXT C42R33 бортовой 4×2, трёхдверная двухрядная кабина, белый/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H2412",
    ): "ГАЗон NEXT C42R33 бортовой 4×2, трёхдверная двухрядная кабина, тёмно-серый/серый",
    (
        "deagostini.autolegends-ussr",
        "main:102",
    ): "ЕрАЗ-762Б развозной фургон 1976–1979 годов, светло-синий с белым",
    (
        "deagostini.autolegends-ussr",
        "main:241",
    ): "ЕрАЗ-762В поздний развозной фургон 1979–1996 годов, зелёный с белой крышей",
    (
        "deagostini.autolegends-ussr",
        "main:19",
    ): "ГАЗ-11-73 четырёхдверный седан 1940–1948 годов, защитный хаки",
    (
        "deagostini.autolegends-ussr",
        "main:255",
    ): "ГАЗ-11-73 четырёхдверный седан 1940–1948 годов, чёрный",
    (
        "deagostini.autolegends-ussr",
        "main:18",
    ): "ГАЗ-22 «Волга» грузопассажирский универсал третьей серии, голубой",
    # Issue 32 is the dedicated red ambulance/medical-bus body on the early
    # right-hand-drive AMO-F-15 chassis, with an open driver's compartment.
    (
        "deagostini.car-in-service",
        "main:32",
    ): "АМО-Ф-15 санитарный автомобиль московской скорой медицинской помощи (1920-е)",
    # Service issue 34 represents the compact 1935 Moscow bread-delivery van
    # popularised by the film prop: a simple square two-tone enclosed box with
    # large ХЛЕБ lettering, not a long bakery rack body with many side doors.
    (
        "deagostini.car-in-service",
        "main:34",
    ): "ГАЗ-АА развозной хлебный фургон московского типа 1935 года, зелёно-бирюзовый с надписью «ХЛЕБ»",
    # Service issue 1 retains the standard long six-window ZIM saloon shell.
    # Its medical conversion uses a rear loading hatch; it is not a stretched
    # station wagon or a separate high-roof ambulance body.
    (
        "deagostini.car-in-service",
        "main:1",
    ): "ГАЗ-12Б ЗИМ санитарный седан с задним загрузочным люком (1951)",
    # Service issue 15 is the first-generation 24-03 ambulance with the exact
    # ГОСТ medical markings, opaque patient glazing and early GAZ-24 fascia.
    (
        "deagostini.car-in-service",
        "main:15",
    ): "ГАЗ-24-03 Волга скорая медицинская помощь, раннее исполнение (1975–1987)",
    # Issue 56 depicts the post-2003 facelift Gazelle on the long tow-truck
    # chassis with the release's low orange broken platform, not an early-cab
    # generic flatbed with freestanding loading ramps.
    (
        "deagostini.car-in-service",
        "main:56",
    ): "ГАЗ-3302 ГАЗель автоэвакуатор, рестайлинг 2003, бело-оранжевый",
    # Issue 46 is the compact post-2003 Gazelle milk tanker with one top hatch,
    # a blue lower tank cradle and explicit milk marking, not a generic larger
    # two-compartment liquid tank on an early cab.
    (
        "deagostini.car-in-service",
        "main:46",
    ): "ГАЗ-3302 ГАЗель молоковоз Г6-ОТА-1,3, рестайлинг 2003 (2006–2010)",
    # Service issue 42 is the early-cab 1998 Road Master patrol truck.  Its
    # tall orange tilt carries the sweeping white/brown Rosavtodor graphics
    # and the cab has the documented road-service crest; generic chevrons and
    # a roof beacon describe a different service execution.
    (
        "deagostini.car-in-service",
        "main:42",
    ): "ГАЗ-3302 ГАЗель «Дорожный мастер» патрульное звено 1998 года, ранняя кабина и высокий оранжевый тент",
    # Service issue 39 is the three-car 1981 ZIL-115V/41044 parade phaeton:
    # short wheelbase, very broad low horizontal grille, light overcoat-grey
    # paint and orange parade interior with the central standing console.
    (
        "deagostini.car-in-service",
        "main:39",
    ): "ЗИЛ-41044 (115В) парадный двухдверный фаэтон 1981 года, светло-серый с оранжевым салоном",
    # Service issue 4 depicts the documented Rostov emergency-gas UAZ-3909:
    # red front door and service belt, issue-specific markings, a blue/white
    # lightbar and a roof rack carrying the long ladder.  Those details define
    # the service execution and are not interchangeable with a plain yellow van.
    (
        "deagostini.car-in-service",
        "main:4",
    ): "УАЗ-3909 аварийная газовая служба Ростовгоргаз, жёлто-красный с багажником и лестницей",
    # Service issue 58 is the early first-generation P71 supplied to Moscow's
    # road police, with the exact white/blue Militsiya/DPS markings and a
    # red/blue lightbar.  A blank civilian-looking Crown Victoria with one blue
    # stripe and an all-blue bar loses the identity of this catalogue release.
    (
        "deagostini.car-in-service",
        "main:58",
    ): "Ford Crown Victoria P71 ДПС ГАИ Москвы, ранняя серия 1992–1994, бело-синяя",
    # Service issue 31 is the 2008 Russian Post UAZ-3741: blind cargo sides,
    # exact blue/white/red postal markings and the single large lower mesh
    # intake.  Postal livery is identity-defining, and the extra invented grille
    # slots of a generic family rendering are a fascia error.
    (
        "deagostini.car-in-service",
        "main:31",
    ): "УАЗ-3741 цельнометаллический фургон Почта России (2008), синий с фирменной разметкой",
    # Issue 3 is the tankless PMG-20 fire pump: a GAZ-69 with its standard
    # canvas-covered rear body, roof ladders and pump equipment. It is not a
    # fire tanker with an exposed cylindrical tank; the matching TsPR-20 tank/
    # hose trailer was a separate vehicle supplied with the pump.
    (
        "deagostini.car-in-service",
        "main:3",
    ): "ГАЗ-69 ПМГ-20 пожарный автонасос АНП-20 под тентом (1954–1960-е)",
    # Service issue 52 is the pre-war PMG-1 fire-pump line truck: open crew
    # benches, light side rails, roof ladders and exposed rear equipment. A
    # fully enclosed hard cab with a generic pumper body changes the structure.
    (
        "deagostini.car-in-service",
        "main:52",
    ): "ГАЗ-АА ПМГ-1 пожарный автонасос-линейка с открытым расчётным кузовом (1932–1941)",
    # Service issue 61 is the serial 1978 RAF-22031 ambulance with rectangular
    # lamps, standard-wheelbase 2203 shell, two large right-side patient windows
    # and the identity-defining Soviet emergency markings and roof equipment.
    (
        "deagostini.car-in-service",
        "main:61",
    ): "РАФ-22031 Латвия скорая медицинская помощь, серийное исполнение 1978",
    # Service issue 62 is the Cherkessk 1ACh refrigerated body on GAZ-51A.
    # The release-specific execution has the broad high-mounted UF-3 equipment
    # enclosure and the identity-defining red МЯСО cargo marking; a blank modern
    # reefer box with a compact condenser is not the same configuration.
    (
        "deagostini.car-in-service",
        "main:62",
    ): "1АЧ на шасси ГАЗ-51А, рефрижератор «Мясо» с установкой УФ-3 (1963)",
    # Autolegends issue 185 is not a generic civilian Pobeda.  It is the early
    # M-20A taxi in the identity-defining two-tone grey/white livery with the
    # chequered service belt and the two-tier pre-1955 grille.
    (
        "deagostini.autolegends-ussr",
        "main:185",
    ): "ГАЗ-М20А «Победа» такси, серо-белая с шашечками (1946–1955)",
    (
        "deagostini.autolegends-ussr",
        "main:189",
    ): "ГАЗ-3110 «Волга» ранний седан (1997–2004), чёрный",
    (
        "deagostini.autolegends-ussr",
        "main:257",
    ): "ГАЗ-3110 «Волга» ранний седан (1997–2004), морская волна",
    # Issue 2 is the third-series Volga in the identity-defining Soviet GAI/
    # Militsiya execution. A taxi treatment is not a colour variation: its
    # markings and roof equipment describe a different service vehicle.
    (
        "deagostini.car-in-service",
        "main:2",
    ): "ГАЗ-М21Р Волга ГАИ СССР, жёлто-синяя милицейская (1965–1970)",
    # Issue 49 is the first-generation experimental medical Yunost with the
    # central lifting roof section carried on accordion bellows. That roof and
    # the early 118 glazing/front are structural, not generic ambulance trim.
    (
        "deagostini.car-in-service",
        "main:49",
    ): "ЗИЛ-118А Юность специализированная скорая с подъёмной крышей (1964)",
    # Service issue 50 is the 1966 4x2 UAZ-451D furniture-delivery conversion:
    # a compact tall rounded-roof body with three small high side windows and
    # the identity-defining Доставка грузов населению graphics.
    (
        "deagostini.car-in-service",
        "main:50",
    ): "УАЗ-451Д мебельный фургон «Доставка грузов населению» 1966 года, сине-белый высокий кузов с тремя малыми окнами",
    # The issue 25 release is explicitly RAF-22033, the GAI operational/accident-
    # investigation laboratory.  Its service livery and roof equipment make a
    # civilian RAF-2203 illustration an unsafe reuse even though the base shell matches.
    (
        "deagostini.car-in-service",
        "main:25",
    ): "РАФ-22033 оперативная лаборатория дежурной части ГАИ СССР",
    # New Era issue 8 depicts the second-generation 2194 station wagon, not the
    # visually distinct first-generation 1117 wagon covered by the broad Kalina family name.
    (
        "deagostini.new-era",
        "main:8",
    ): "LADA Kalina II универсал ВАЗ-2194 (2013–2018)",
    # The broad Moskvich-412 target was previously shared across seven releases.
    # Exact issue context separates the Moscow and Izhevsk civilian generations
    # from four identity-defining rally preparations.
    (
        "deagostini.autolegends-ussr",
        "main:46",
    ): "Москвич-412 АЗЛК гражданский, прямоугольные фары (1969–1976)",
    # Owner-approved prototype-representative reuse. Ordinary miniature paint
    # differences do not fork the real-vehicle illustration, while the stable
    # issue identity keeps VAZ-21011 and service conversions out of this target.
    (
        "deagostini.autolegends-ussr",
        "main:25",
    ): "ВАЗ-2101 Жигули гражданский седан (1970–1984)",
    (
        "deagostini.autolegends-ussr",
        "main:26",
    ): "РАФ-2203 Латвия ранний дорестайлинговый пассажирский микроавтобус",
    (
        "deagostini.autolegends-ussr",
        "main:71",
    ): "ГАЗ-24-02 Волга гражданский универсал (1972–1987)",
    (
        "deagostini.autolegends-ussr",
        "main:136",
    ): "ИЖ-412ИЭ гражданский, круглая оптика и ранняя ижевская решётка (1969–1982)",
    (
        "deagostini.autolegends-ussr",
        "main:85",
    ): "ИЖ-412-028 поздний гражданский седан с чёрной решёткой (1982–1997)",
    (
        "deagostini.autolegends-ussr",
        "main:212",
    ): "Москвич-412 ралли Лондон–Мехико 1970, экипаж №28",
    (
        "deagostini.autolegends-ussr",
        "special:sport:5",
    ): "ИЖ-412 ралли Тур Европы 1971, экипаж №51, белый с чёрным капотом",
    (
        "deagostini.autolegends-ussr",
        "special:sport:6",
    ): "ИЖ-412 ралли №48, жёлтый с чёрным капотом",
    (
        "deagostini.autolegends-ussr",
        "special:sport:8",
    ): "Москвич-412 ралли Лондон–Сидней 1968, экипаж №20",
    # Issue 158 is the early 1962 East German passenger minibus, in the
    # release's subdued blue-grey finish.  It retains the original B1000 flat
    # front, small horizontal grille and minibus side-window/door layout.
    (
        "deagostini.autolegends-ussr",
        "main:158",
    ): "Barkas B1000 ранний пассажирский микроавтобус 1962 года, серо-голубой",
    # Issue 152 is the first-series MR'78 Polonez 1500, sold by DeAgostini in
    # orange.  Its four round headlamps and solid broad C-pillars distinguish it
    # from later MR'86/Caro bodies with rectangular lamps and quarter windows.
    (
        "deagostini.autolegends-ussr",
        "main:152",
    ): "FSO Polonez 1500 MR'78 ранний 1978–1984 годов, оранжевый",
    # Issue 267 depicts the launch-year 2010 Business flatbed in its complete
    # release configuration: standard cab roof, grey dropside platform and a
    # high light-grey canvas tilt over the load bed.
    (
        "deagostini.autolegends-ussr",
        "main:267",
    ): "ГАЗ-3302-288 «ГАЗель-Бизнес» 2010 года, тёмно-красная кабина и серый тентованный бортовой кузов",
    # Issue 186 is the wartime Willys MB/standardised jeep, not a civilian CJ.
    # The recessed headlamps, nine-slot military grille, low tube-frame seats,
    # body tools and rear-mounted military equipment are identity-defining.
    (
        "deagostini.autolegends-ussr",
        "main:186",
    ): "Willys MB армейский джип образца 1942 года, хаки",
    # This imported special-release key is the Sochi TsARM open excursion bus
    # known as «Рица»: it retains the conventional GAZ-51A bonnet and cowl, but
    # replaces the closed cab/platform with a continuous open passenger body.
    (
        "deagostini.autolegends-ussr",
        "special:general:4",
    ): "ГАЗ-51А ЦАРМ «Рица» открытый курортный экскурсионный автобус 1954 года, морская волна/белый",
    # New Era issue 3 is the launch-year 23632 production pickup: an unmodified
    # five-seat four-door crew cab on the 3000-mm wheelbase with a separate
    # open load bed.  It is not the short two-door Cargo cab or an expedition build.
    (
        "deagostini.new-era",
        "main:3",
    ): "УАЗ-23632 Пикап первого исполнения 2008 года, четырёхдверная пятиместная кабина, золотисто-коричневый",
    # New Era issue 4 is the 2016 orange high-roof, long-wheelbase A32R32 Combi
    # all-metal van.  It must not resolve to a separate-cab chassis with a box.
    (
        "deagostini.new-era",
        "main:4",
    ): "ГАЗель NEXT A32R32 Комби грузопассажирский цельнометаллический фургон 2016 года, оранжевый",
    # New Era issue 19 is the first-generation VAZ-1119 Kalina Sport in the
    # release's grey-beige metallic finish.  The Sport bumpers, rear spoiler,
    # exhaust trim and original multi-spoke alloy wheels define the execution.
    (
        "deagostini.new-era",
        "main:19",
    ): "LADA Kalina Sport ВАЗ-1119 первого поколения, серо-бежевый металлик",
    # New Era issue 13 is the original pre-facelift 2012 R90 passenger estate,
    # not the panel van or later X-face facelift.
    (
        "deagostini.new-era",
        "main:13",
    ): "LADA Largus R90 пассажирский универсал 2012 года до рестайлинга, золотистый",
    # New Era issue 18 is the commercial F90 panel van despite the imported
    # "Wagon" title.  Its rear side glazing is replaced by blind cargo panels,
    # so the ordinary R90 passenger estate is not a safe family reuse.
    (
        "deagostini.new-era",
        "main:18",
    ): "LADA Largus F90 цельнометаллический двухместный фургон до рестайлинга (2012), серый",
    # New Era issue 33 is the original pre-facelift Largus Cross: raised ride
    # height, perimeter cladding, Cross bumpers/fog lamps and 16-inch alloys
    # distinguish it from the ordinary R90 estate.
    (
        "deagostini.new-era",
        "main:33",
    ): "LADA Largus Cross первого поколения до рестайлинга, синий",
    # New Era issue 11 depicts the original 2007-2013 VAZ-2170 sedan, before
    # the 2013 exterior refresh: simple mirrors/handles and the first-series
    # grille and bumper are configuration-defining.
    (
        "deagostini.new-era",
        "main:11",
    ): "LADA Priora ВАЗ-2170 седан до рестайлинга 2007–2013 годов, баклажан",
    # Launch issue 1 is the original pre-facelift Vesta sedan in the signature
    # Lime finish, with fog lamps, body-colour exterior trim and alloy wheels.
    (
        "deagostini.new-era",
        "main:1",
    ): "LADA Vesta седан первого поколения до рестайлинга, оснащённая версия, цвет Лайм",
    # Issue 34 is the original high-riding Vesta Cross sedan, not the SW Cross
    # estate and not the later NG facelift.
    (
        "deagostini.new-era",
        "main:34",
    ): "LADA Vesta Cross седан первого поколения до рестайлинга, синий",
    # New Era issue 38 is the Bronto VAZ-212180 Fora: the original three-door
    # Niva shell is stretched by 300 mm, with visibly longer front doors, a
    # shorter rear quarter window and the characteristic raised roof.  A
    # generic long rear-quarter Niva without that roof is not this release.
    (
        "deagostini.new-era",
        "main:38",
    ): "ВАЗ-212180 LADA 4×4 Fora Бронто, удлинённый на 300 мм трёхдверный кузов с высокой крышей (1996–2011), тёмно-зелёный",
    # Main-series issue 240 is the short-wheelbase base 2142 sedan.  It must
    # remain distinct from the stretched 2142R5 Knyaz Vladimir in issue 271.
    (
        "deagostini.autolegends-ussr",
        "main:240",
    ): "Москвич-2142 базовый короткобазный седан 1997–2002 годов, тёмно-серый",
    # Issue 162 is the early 521T Towos cargo-passenger body with the lower
    # 521 roof, not a later high-roof 522 ambulance or a plain panel van.
    (
        "deagostini.autolegends-ussr",
        "main:162",
    ): "Nysa 521T Towos грузопассажирский фургон 1969–1974 годов, бело-коричневый",
    # Issue 49 is the original pre-restyle 111 limousine.  Its single round
    # headlamp per side and Packard-derived nose must not drift into the later
    # quad-headlamp 111G or a generic late-1950s American limousine.
    (
        "deagostini.autolegends-ussr",
        "main:49",
    ): "ЗИЛ-111 правительственный лимузин первого исполнения 1958–1962 годов, чёрный",
    # Service issue 44 is the stepped-roof A21F box van in the identity-defining
    # school-meals execution: white cab/roof and diagonal service lettering.
    (
        "deagostini.car-in-service",
        "main:44",
    ): "AVIA A21F фургон «Школьные завтраки», синий с белой крышей и служебной надписью",
    # Trucks issue 13 is the food-grade G6-OTA-4.2 milk tanker: its white tank,
    # blue mounting frame and explicit MILK marking distinguish the release from
    # a generic stainless liquid tanker on the same GAZ-3307 chassis.
    (
        "deagostini.autolegends-trucks",
        "main:13",
    ): "ГАЗ-3307 Г6-ОТА-4,2 молоковоз (1989), белый с синим подрамником",
    # Trucks issue 4 uses the distinctive low, broad, near-rectangular/elliptical
    # two-cubic-metre AC-2-51A tank body, not a generic cylindrical tanker.
    (
        "deagostini.autolegends-trucks",
        "main:4",
    ): "ГАЗ-51А АЦ-2-51А топливозаправщик с низкой эллиптической цистерной (1955)",
    # Trucks issue 20 reproduces the first 1948 running prototype, with its
    # short forward-control cab and the tall louvred steam-plant compartment
    # immediately behind it.  Later rounded test vehicles are distinct.
    (
        "deagostini.autolegends-trucks",
        "main:20",
    ): "НАМИ-012 первый опытный паровой грузовик 1948 года с жалюзийным машинным отделением",
    # H961 is the early eight-cubic-metre petroleum tanker on the MAZ-500A
    # chassis.  The article number anchors its specific tank furniture and must
    # not collapse into a generic modern MAZ tanker.
    (
        "nash-avtoprom.catalogue",
        "article:H961",
    ): "МАЗ-500А АЦ-8 автоцистерна для нефтепродуктов (1970), хаки",
    # H556-XO/H557-XO are the standard-wheelbase 2013 A21R23 bread vans.  Their
    # compact plated box and low roof fairing must not expand into a generic
    # tall multi-door delivery body; the two articles differ principally by cab
    # colour.
    (
        "nash-avtoprom.catalogue",
        "article:H556 XO",
    ): "ГАЗель NEXT A21R23 хлебный фургон 2013 года с низким обтекателем, зелёная кабина/серый кузов",
    (
        "nash-avtoprom.catalogue",
        "article:H557 XO",
    ): "ГАЗель NEXT A21R23 хлебный фургон 2013 года с низким обтекателем, серебристый",
    # H556-X/H557-X are the no-fairing bread-body releases and must remain
    # distinct from H556-XO/H557-XO above.  The passenger side carries five
    # full-height compartment doors; a plain-wall generic cargo box is not the
    # represented bread-van configuration.
    (
        "nash-avtoprom.catalogue",
        "article:H556 X",
    ): "ГАЗель NEXT A21R23 хлебный фургон 2013 года без обтекателя, зелёная кабина/серый пятидверный кузов",
    (
        "nash-avtoprom.catalogue",
        "article:H557 X",
    ): "ГАЗель NEXT A21R23 хлебный фургон 2013 года без обтекателя, серебристый пятидверный кузов",
    # H558BO/H559BO use the long-wheelbase A21R33 chassis with a plain closed
    # cargo box and the release-specific simple wedge fairing, whose top meets
    # the box roof.  Do not substitute a tall sculpted aftermarket-style dome.
    (
        "nash-avtoprom.catalogue",
        "article:H558BO",
    ): "ГАЗель NEXT A21R33 промтоварный фургон 2013 года с простым клиновидным обтекателем, бордовый",
    (
        "nash-avtoprom.catalogue",
        "article:H559BO",
    ): "ГАЗель NEXT A21R33 промтоварный фургон 2013 года с простым клиновидным обтекателем, белый",
    # H560 TO/H561 TO are the short-platform A22R23 crew-cab releases.  Their
    # grey tilt is fronted by the same simple 2013 wedge fairing represented by
    # the miniature; a tall sculpted aftermarket-style roof dome is a material
    # configuration substitution, not a harmless styling variation.
    (
        "nash-avtoprom.catalogue",
        "article:H560 TO",
    ): "ГАЗель NEXT A22R23 короткобазный бортовой 2013 года с серым тентом и простым клиновидным обтекателем, белый",
    (
        "nash-avtoprom.catalogue",
        "article:H561 TO",
    ): "ГАЗель NEXT A22R23 короткобазный бортовой 2013 года с серым тентом и простым клиновидным обтекателем, бордовый",
    # H562 TO/H563 TO retain the A22R33 crew cab but use its approximately
    # three-metre platform.  As on the exact releases, the roof fairing is a
    # simple low wedge aligned with the tall grey tilt, not a sculpted dome.
    (
        "nash-avtoprom.catalogue",
        "article:H562 TO",
    ): "ГАЗель NEXT A22R33 длиннобазный бортовой 2013 года с серым тентом и простым клиновидным обтекателем, зелёный",
    (
        "nash-avtoprom.catalogue",
        "article:H563 TO",
    ): "ГАЗель NEXT A22R33 длиннобазный бортовой 2013 года с серым тентом и простым клиновидным обтекателем, серебристый",
    # H861/H862 are complete road trains, not generic flatbed semitrailer
    # pairings.  The MAZ-9380 is the characteristic long single-axle semitrailer;
    # a tandem- or tri-axle cargo trailer changes the represented model.
    (
        "nash-avtoprom.catalogue",
        "article:H861",
    ): "МАЗ-504 (база 3200 мм) с одноосным полуприцепом МАЗ-9380, исполнение 1986 года, голубой/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H862",
    ): "МАЗ-504 (база 3200 мм) с одноосным полуприцепом МАЗ-9380, исполнение 1981 года, красный/синий",
    # H911 is the early pump-less municipal ASM configuration.  Its large rear
    # suction-hose loop, side pipework, top gas/vacuum pipe and gauge are the
    # visible functional identity; a bare generic cylindrical tank is not ASM.
    (
        "nash-avtoprom.catalogue",
        "article:H911",
    ): "ЗИС-5 АСМ безнасосная ассенизационная машина с задней всасывающей петлёй и газовакуумной арматурой, серая",
    # H989 is the limited UN execution of the AC-8 on a MAZ-5334 chassis.  Its
    # plain cylindrical tank, side ladder, cab-back spare wheel and exact UN /
    # INFLAMMABLE scheme are identity-defining; do not substitute a modern
    # manifold-and-cabinet tanker or generic peacekeeping graphics.
    (
        "nash-avtoprom.catalogue",
        "article:H989",
    ): "МАЗ-5334 АЦ-8 миротворческих сил ООН, полностью белый, с UN на кабине и INFLAMMABLE на цистерне",
    # H562-X/H563-X are long-wheelbase crew-cab bread vans without a fairing.
    # Their driver's side is plain; the three compartment doors belong on the
    # passenger side, so a mirrored door layout is a material body error.
    (
        "nash-avtoprom.catalogue",
        "article:H562 X",
    ): "ГАЗель NEXT A22R33 хлебный фургон 2013 года, двойная кабина, три секционные двери справа, зелёный/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H563 X",
    ): "ГАЗель NEXT A22R33 хлебный фургон 2013 года, двойная кабина, три секционные двери справа, серебристый",
    (
        "nash-avtoprom.catalogue",
        "article:H662",
    ): "ГАЗель NEXT A31R22 цельнометаллический грузовой фургон 2016 года, белый",
    (
        "nash-avtoprom.catalogue",
        "article:H663",
    ): "ГАЗель NEXT A31R22 цельнометаллический грузовой фургон 2016 года, серый",
    (
        "nash-avtoprom.catalogue",
        "article:H656",
    ): "ГАЗель NEXT A31R32 длиннобазный цельнометаллический фургон 2016 года, белый",
    (
        "nash-avtoprom.catalogue",
        "article:H657",
    ): "ГАЗель NEXT A31R32 длиннобазный цельнометаллический фургон 2016 года, синий",
    (
        "nash-avtoprom.catalogue",
        "article:H2050",
    ): "КрАЗ-250 поздний бортовой 6×4 (1985–1995), бежевая кабина/светлая платформа",
    (
        "nash-avtoprom.catalogue",
        "article:H2051",
    ): "КрАЗ-250 поздний бортовой 6×4 (1985–1995), серый",
    # NAP's H290 releases are sold as 1979 vehicles, but the miniature tooling
    # visibly carries the smaller simplified wings and related late fascia used
    # on full-size KrAZ-260 trucks from 1989.  Contemporary model criticism also
    # identifies this catalogue-year/tooling conflict.  Preserve the release
    # label for traceability while resolving the visible configuration rather
    # than silently turning it into an early, large-wing 1979 truck.
    (
        "nash-avtoprom.catalogue",
        "article:H2902",
    ): "КрАЗ-260 бортовой с тентом, позднее упрощённое оперение (релиз заявлен как 1979), оранжевый",
    (
        "nash-avtoprom.catalogue",
        "article:H290A",
    ): "КрАЗ-260 бортовой с тентом, позднее упрощённое оперение (релиз заявлен как 1979), зелёный",
    (
        "nash-avtoprom.catalogue",
        "article:H290B",
    ): "КрАЗ-260 бортовой с тентом, позднее упрощённое оперение (релиз заявлен как 1979), зелёный матовый",
    (
        "nash-avtoprom.catalogue",
        "article:H2911",
    ): "КрАЗ-260 бортовой с тентом, позднее упрощённое оперение (1989), песочный",
    (
        "nash-avtoprom.catalogue",
        "article:H291B",
    ): "КрАЗ-260 бортовой с тентом, позднее упрощённое оперение (1989), тёмно-зелёный",
    # Service issue 67 is the 1936 BA-6 on the GAZ-AAA 6x4 chassis, with the
    # characteristic mid-body spare wheels and the compact T-26-type turret.
    (
        "deagostini.car-in-service",
        "main:24",
    ): "ГАЗ-55 военный санитарный автомобиль на шасси ГАЗ-ММ с закрытым специализированным кузовом (1938)",
    # Service issue 24 uses PCT's dedicated GAZ-55 tooling: a long closed
    # ambulance body with near-vertical sides, a high rounded roof and one
    # small side window per side. It is not a generic multi-window plank van.
    (
        "deagostini.car-in-service",
        "main:67",
    ): "БА-6 средний пушечный бронеавтомобиль на шасси ГАЗ-ААА (1936)",
    # Trucks issue 10 represents the late Spectr-Avto 27901 bread body: one
    # row of four/five full-height right-side doors and the large ХЛЕБ marking,
    # not a generic two-tier ten-door bakery box.
    (
        "deagostini.autolegends-trucks",
        "main:2",
    ): "ЗИС-151 БМ-13НН послевоенная реактивная установка с шестнадцатью направляющими (1949)",
    # Trucks issue 2 is the post-war BM-13NN on the 6x6 ZIS-151. Its launcher
    # uses eight paired, narrow rail guides and the release-specific cab/crew
    # protection; giant perforated box beams describe a different mechanism.
    (
        "deagostini.autolegends-trucks",
        "main:10",
    ): "ГАЗ-3307 Спектр-Авто 27901 хлебный фургон с пятью правыми боковыми дверями (около 2010)",
    # Trucks issue 31 is specifically the first-series 1988 MAZ-5551.  Its
    # low, horizontally ribbed rounded dump body and early fine-mesh fascia
    # cannot be replaced by a later generic square-rib tipper merely because
    # both vehicles carry the broad 5551 family name.
    (
        "deagostini.autolegends-trucks",
        "main:31",
    ): "МАЗ-5551 ранний самосвал (1988), красная кабина/хаки, низкий округло-рёберный кузов",
    # H960 is sold under NAP's "Минский-500Б" label but visibly represents the
    # early MAZ-500-pattern AC-8 installation. Keep the release label in the
    # identity while recording the historical nomenclature conflict in its dossier.
    (
        "nash-avtoprom.catalogue",
        "article:H960",
    ): "МАЗ-500 ранний АЦ-8 автоцистерна (релиз «Минский-500Б»), зелёный/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H962",
    ): "МАЗ-5334 АЦ-8 автоцистерна для нефтепродуктов (1979), синий/оранжевый",
    # NAP H906 depicts the wartime ZIS-5V fuel-service installation with a low,
    # broad rounded-end tank, can/oil shelves, exposed plumbing and rear service
    # access. It must not collapse into a generic tall circular tanker body.
    (
        "nash-avtoprom.catalogue",
        "article:H906",
    ): "ЗИС-5В БЗ военный бензозаправщик с низкой широкопрофильной цистерной (1942–1945)",
    # H909 is a water/oil heater and dispenser. Its tanks and furnace are hidden
    # inside a tall enclosed rectangular service body; a bare cylindrical tanker
    # is a different vehicle despite sharing the ZIS-5V chassis.
    (
        "nash-avtoprom.catalogue",
        "article:H909",
    ): "ЗИС-5В ВМЗ-43А водомаслозаправщик с закрытым прямоугольным кузовом (1941–1948)",
    # H7630 is explicitly the red/yellow municipal-style dropside truck. It does
    # not carry the later enclosed workshop/utility body suggested by the broad
    # phrase "аварийная служба".
    (
        "nash-avtoprom.catalogue",
        "article:H7630",
    ): "КрАЗ-214Б бортовой аварийный, красно-жёлтый (1963–1967)",
    # H945 represents one of the Bucharest SIAS heavy recovery tractors: white
    # and blue, with a massive front push/tow frame and low rear towing deck.
    # It is not a military olive boom-crane wrecker.
    (
        "nash-avtoprom.catalogue",
        "article:H945",
    ): "КрАЗ-255Б БРО-200 тяжёлый буксировщик SIAS, бело-синий (1969)",
    # H741 carries the early EO/EOV-4421 installation with its small open-sided
    # operator shelter and simple yellow rear housing. A modern glazed excavator
    # cab and contemporary boom geometry are not safe substitutes.
    (
        "nash-avtoprom.catalogue",
        "article:H741",
    ): "КрАЗ-255Б ЭО-4421 гидравлический экскаватор, ранняя установка хаки/жёлтая",
    (
        "nash-avtoprom.catalogue",
        "article:H740",
    ): "КрАЗ-255Б ЭОВ-4421 войсковой экскаватор, бежевый",
    (
        "nash-avtoprom.catalogue",
        "article:H739",
    ): "КрАЗ-255Б1 ЭОВ-4421 войсковой экскаватор, хаки",
    (
        "nash-avtoprom.catalogue",
        "article:H7640",
    ): "КрАЗ-260 бортовой аварийный Мосгортранс, жёлто-красный (1989–1994)",
    # H750 is the historically supported KrAZ-260/EOV-4422 pairing. The release
    # shows the compact period military excavator installation in beige on a red
    # chassis; a tall contemporary panoramic excavator cab is not interchangeable.
    (
        "nash-avtoprom.catalogue",
        "article:H750",
    ): "КрАЗ-260 ЭОВ-4422 войсковой экскаватор, красно-бежевый",
    # H947 is the white/blue SIAS cargo-recovery execution with its low enclosed
    # service body, horizontal spare wheel and rear towing yoke. It has no crane
    # boom and must not resolve to a generic military rotator wrecker.
    (
        "nash-avtoprom.catalogue",
        "article:H947",
    ): "КрАЗ-6322 БРО-200 эвакуатор SIAS, бело-синий",
    # N0051/N0052 are colour executions of the same 19 m³ coal-body derivative
    # of the BelAZ-540A.  Its low narrow cab, service deck, horizontal slatted
    # radiator and period high-volume body must not be replaced by a generic
    # later-looking mine truck even when the yellow/orange paint is similar.
    (
        "nash-avtoprom.catalogue",
        "article:Н0051",
    ): "БелАЗ-7510 самосвал-углевоз 19 м³, красная кабина/оранжевый кузов",
    (
        "nash-avtoprom.catalogue",
        "article:Н0052",
    ): "БелАЗ-7510 самосвал-углевоз 19 м³, жёлтая кабина/оранжевый кузов",
    # H0031/H0032 are standard-body 30-ton BelAZ-7522 colour executions.  They
    # retain the compact 540A-family cab/deck architecture and short quarry
    # body; the release cannot be represented by a tall generic modern cab and
    # an elongated high-volume coal body.
    (
        "nash-avtoprom.catalogue",
        "article:H0031",
    ): "БелАЗ-7522 30-тонный карьерный самосвал, красная кабина/зелёный кузов",
    (
        "nash-avtoprom.catalogue",
        "article:H0032",
    ): "БелАЗ-7522 30-тонный карьерный самосвал, жёлтая кабина/зелёный кузов",
    # H213 is the 500A-family special chassis carrying the release's universal
    # platform with tall slotted extension boards.  A conventional low-sided
    # civilian flatbed loses the configuration named by the catalogue item.
    (
        "nash-avtoprom.catalogue",
        "article:H213",
    ): "МАЗ-500АШ шасси с бортовой универсальной платформой и высокими решётчатыми надставками (1970)",
    # H212 is the early military-order 500V with the pre-500A narrow vertical
    # grille, all-metal platform and low removable canvas.  A later horizontal-
    # grille cab and a tall generic cargo canopy describe a different variant.
    (
        "nash-avtoprom.catalogue",
        "article:H212",
    ): "МАЗ-500В военный бортовой с цельнометаллической платформой и съёмным тентом, ранняя кабина",
    # H214 is the 1977 5334 military chassis in the release-specific cargo
    # execution: silver square-mesh fascia, black bumper with round auxiliary
    # lamps and a low taut canvas covering the universal platform.
    (
        "nash-avtoprom.catalogue",
        "article:H214",
    ): "МАЗ-5334 военный с бортовой универсальной платформой и низким тентом (1977)",
    # The four H552 catalogue records are colour releases of the same serial
    # M415 pickup.  Its separated cargo body has fixed front/side boards,
    # distinctive tubular upper rails and longitudinal folding passenger
    # benches.  A tall closed plank box without those features is not an exact
    # representation of the release or the full-size prototype.
    (
        "nash-avtoprom.catalogue",
        "article:H5520b",
    ): "ГАЗ-М415 серийный пикап с трубчатыми поручнями и откидными лавками, белый (1939–1941)",
    (
        "nash-avtoprom.catalogue",
        "article:H5520c",
    ): "ГАЗ-М415 серийный пикап с трубчатыми поручнями и откидными лавками, коричневый (1939–1941)",
    (
        "nash-avtoprom.catalogue",
        "article:H5521",
    ): "ГАЗ-М415 серийный пикап с трубчатыми поручнями и откидными лавками, чёрный (1939–1941)",
    (
        "nash-avtoprom.catalogue",
        "article:H552B",
    ): "ГАЗ-М415 серийный пикап с трубчатыми поручнями и откидными лавками, зелёный (1939–1941)",
    # The historical GAZ-24 family asset had been reused across bodies, model
    # generations and identity-defining service executions.  Keep each exact
    # DeAgostini release split so later R4 replacements cannot collapse a
    # wagon, 4x4, taxi or police car back into a generic civilian sedan.
    (
        "deagostini.autolegends-ussr",
        "main:150",
    ): "ГАЗ-24-12 Волга универсал, белый (1987–1992)",
    (
        "deagostini.autolegends-ussr",
        "main:207",
    ): "ГАЗ-24-13 Волга санитарный универсал, белый с медицинской разметкой (1987–1992)",
    (
        "deagostini.autolegends-ussr",
        "main:48",
    ): "ГАЗ-24-10 Волга рестайлинг, белый (1985–1992)",
    (
        "deagostini.autolegends-ussr",
        "main:83",
    ): "ГАЗ-24-95 Волга опытная полноприводная 4×4, зелёная (1974)",
    (
        "deagostini.autolegends-ussr",
        "main:9",
    ): "ГАЗ-24 Волга серийный седан, белый (1970–1984)",
    (
        "deagostini.autolegends-ussr",
        "special:police:1",
    ): "ГАЗ-24 Волга ГАИ СССР, жёлто-синяя с синим маяком",
    (
        "deagostini.autolegends-ussr",
        "special:police:7",
    ): "ГАЗ-24 Волга милиция Олимпиада-80, бело-золотая с красно-синими маяками",
    (
        "deagostini.autolegends-ussr",
        "special:police:9",
    ): "ГАЗ-24-10 Волга милиция СССР, тёмно-синяя с голубой полосой",
    (
        "deagostini.autolegends-ussr",
        "special:taxi:3",
    ): "ГАЗ-24-01 Волга такси, лимонно-жёлтая с шашечным поясом",
    # The two SPM-2 releases share the armoured body but represent materially
    # different, identity-defining service executions.  Keep the military
    # camouflage and police emergency equipment explicit so a generic solid-
    # olive Tigre cannot be silently reused for either exact release.
    (
        "deagostini.autolegends-ussr",
        "special:general:3",
    ): "ГАЗ-233036 «Тигр» СПМ-2, двухцветный камуфляж хаки",
    (
        "deagostini.autolegends-ussr",
        "special:police:10",
    ): "ГАЗ-233036 «Тигр» СПМ-2 милиции, бело-сине-серый камуфляж с проблесковыми маяками",
    (
        "deagostini.autolegends-ussr",
        "main:196",
    ): "ГАЗ-27527 «Соболь-Бизнес» полноприводный грузопассажирский фургон, светло-зелёный (2010–2016)",
    (
        "deagostini.autolegends-ussr",
        "main:258",
    ): "ГАЗ-27527 «Соболь-Бизнес» полноприводный грузопассажирский фургон, тёмно-синий (2010–2016)",
    (
        "deagostini.autolegends-ussr",
        "main:211",
    ): "ГАЗ-31105 «Волга» седан 2005 года, тёмно-синий",
    (
        "deagostini.autolegends-ussr",
        "main:270",
    ): "ГАЗ-31105 «Волга» седан 2004 года, бежевый металлик",
    # DeAgostini reused the GAZ-62 index for two unrelated development stages:
    # issue 109 is the compact cab-over third generation, while issue 229 is
    # the earlier bonneted second-generation prototype shown at VDNKh in 1958.
    (
        "deagostini.autolegends-ussr",
        "main:109",
    ): "ГАЗ-62 третьего поколения, бескапотный десантный грузовик (1959–1962)",
    (
        "deagostini.autolegends-ussr",
        "main:229",
    ): "ГАЗ-62 второго поколения, капотный опытный вездеход (1952–1958)",
    (
        "deagostini.autolegends-ussr",
        "main:79",
    ): "ГАЗ-АА довоенный бортовой грузовик, зелёный с чёрными крыльями",
    (
        "deagostini.autolegends-ussr",
        "main:34",
    ): "ГАЗ-М1 «Эмка» серийный четырёхдверный седан, чёрный (1936–1942)",
    (
        "deagostini.autolegends-ussr",
        "main:261",
    ): "ГАЗ-М1 «Эмка» серийный четырёхдверный седан, бирюзовый (1936–1942)",
    (
        "deagostini.autolegends-ussr",
        "main:2",
    ): "ГАЗ-М20В «Победа» седан третьей серии с трёхэтажной решёткой, бежевый (1955–1958)",
    (
        "deagostini.autolegends-ussr",
        "main:23",
    ): "ГАЗ-М20Б «Победа» кабриолет второй серии со сложенным верхом, серый (1949–1953)",
    (
        "deagostini.autolegends-ussr",
        "main:282",
    ): "LADA XRAY серийный пятидверный хэтчбек без обвеса Cross, светло-бежево-зелёный (2015)",
    (
        "deagostini.new-era",
        "main:32",
    ): "LADA XRAY серийный пятидверный хэтчбек без обвеса Cross, чёрный",
    (
        "deagostini.autolegends-ussr",
        "main:32",
    ): "Москвич-403 базовый седан с поздней решёткой типа 407, белый (1962–1965)",
    (
        "deagostini.autolegends-ussr",
        "main:263",
    ): "Москвич-403ИЭ экспортный седан с широкой прямоугольной решёткой, синий (1962–1965)",
    (
        "deagostini.autolegends-ussr",
        "main:259",
    ): "УАЗ-3163 Patriot дорестайлинговый внедорожник, вишнёвый металлик (2005–2014)",
    (
        "deagostini.autolegends-ussr",
        "main:283",
    ): "УАЗ-3163 Patriot после рестайлинга 2014 года, тёмно-зелёный металлик",
    (
        "deagostini.autolegends-ussr",
        "main:213",
    ): "ВАЗ-21213 «Нива» модернизированный трёхдверный внедорожник, вишнёвый (1994–2007)",
    (
        "deagostini.autolegends-ussr",
        "main:279",
    ): "ВАЗ-21213 «Нива» модернизированный трёхдверный внедорожник, светло-зелёный (1994–2007)",
    (
        "deagostini.autolegends-ussr",
        "main:108",
    ): "ЗИС-110Б четырёхдверный парадный фаэтон со сложенным мягким верхом, серый (1949–1957)",
    (
        "deagostini.autolegends-ussr",
        "main:256",
    ): "ЗИС-110Б четырёхдверный парадный фаэтон со сложенным мягким верхом, чёрный (1949–1957)",
    (
        "nash-avtoprom.catalogue",
        "article:H155A",
    ): "Л-1 «Ленинград-1» семиместный лимузин с двумя запасными колёсами в передних крыльях, зелёный (1933)",
    (
        "nash-avtoprom.catalogue",
        "article:H155B",
    ): "Л-1 «Ленинград-1» семиместный лимузин с двумя запасными колёсами в передних крыльях, чёрный (1933)",
    (
        "nash-avtoprom.catalogue",
        "article:H2631",
    ): "АМО-2 двухосный бортовой грузовик с вертикальной эмблемой АМО, серый (1930–1931)",
    (
        "nash-avtoprom.catalogue",
        "article:Н-2630",
    ): "АМО-2 двухосный бортовой грузовик с вертикальной эмблемой АМО, коричневый (1930–1931)",
    (
        "nash-avtoprom.catalogue",
        "article:H2640",
    ): "АМО-3 двухосный бортовой грузовик с овальной эмблемой АМО, голубой (1931–1933)",
    (
        "nash-avtoprom.catalogue",
        "article:H2641",
    ): "АМО-3 двухосный бортовой грузовик с овальной эмблемой АМО, тёмно-зелёный (1931–1933)",
    (
        "deagostini.autolegends-ussr",
        "main:50",
    ): "ВАЗ-2106 «Жигули» стандартный советский седан со штатными тонкими бамперами, охра (1976–2006)",
    (
        "deagostini.autolegends-ussr",
        "main:266",
    ): "ВАЗ-2106 «Жигули» стандартный советский седан со штатными тонкими бамперами, вишнёвый (1976–2006)",
    (
        "deagostini.autolegends-ussr",
        "main:31",
    ): "ВАЗ-2107 «Жигули» серийный седан с высокой хромированной решёткой, тёмно-синий (1982–2012)",
    (
        "deagostini.autolegends-ussr",
        "main:262",
    ): "ВАЗ-2107 «Жигули» серийный седан с высокой хромированной решёткой, красный (1982–2012)",
    (
        "deagostini.autolegends-ussr",
        "main:183",
    ): "ВАЗ-2112 гражданский пятидверный хэтчбек, вишнёвый (1999–2008)",
    (
        "deagostini.car-in-service",
        "main:10",
    ): "ВАЗ-2112 ДПС Москвы, серебристый с синей цветографической схемой и проблесковой балкой",
    (
        "nash-avtoprom.catalogue",
        "article:H1591",
    ): "ГАЗ-11-40 открытый четырёхдверный фаэтон со сложенным тентом, белый (1938–1940)",
    (
        "nash-avtoprom.catalogue",
        "article:H159B",
    ): "ГАЗ-11-40 открытый четырёхдверный фаэтон со сложенным тентом, серо-голубой (1938–1940)",
    (
        "nash-avtoprom.catalogue",
        "article:P104A",
    ): "ЗАЗ-965Э «Ялта» экспортный двухдверный седан с левым крыльевым зеркалом, боковыми молдингами и выпуклой передней панелью, ярко-белый (1963–1968)",
    (
        "nash-avtoprom.catalogue",
        "article:P104B",
    ): "ЗАЗ-965Э «Ялта» экспортный двухдверный седан с левым крыльевым зеркалом, боковыми молдингами и выпуклой передней панелью, голубой (1963–1968)",
    (
        "deagostini.autolegends-ussr",
        "main:61",
    ): "ЗИЛ-117 короткобазный пятиместный четырёхдверный седан, чёрный (1971–1978)",
    (
        "deagostini.autolegends-ussr",
        "main:129",
    ): "ЗИЛ-117В двухдверный парадный фаэтон со сложенным тентом, серый (1972–1978)",
    (
        "nash-avtoprom.catalogue",
        "article:H4522",
    ): "ЗИС-101А-Спорт опытный двухместный открытый родстер, синий (1939)",
    (
        "nash-avtoprom.catalogue",
        "article:H452c",
    ): "ЗИС-101А-Спорт опытный двухместный открытый родстер, чёрный (1939)",
    (
        "nash-avtoprom.catalogue",
        "article:H2690",
    ): "ЗИС-32 малосерийный двухосный полноприводный бортовой грузовик 4×4, зелёный (1941)",
    (
        "nash-avtoprom.catalogue",
        "article:H2691",
    ): "ЗИС-32 малосерийный двухосный полноприводный бортовой грузовик 4×4, белый (1941)",
    (
        "nash-avtoprom.catalogue",
        "article:H2700",
    ): "ЗИС-36 опытный трёхосный полноприводный бортовой грузовик 6×6, белый (1940)",
    (
        "nash-avtoprom.catalogue",
        "article:H2701",
    ): "ЗИС-36 опытный трёхосный полноприводный бортовой грузовик 6×6, зелёный (1940)",
    (
        "nash-avtoprom.catalogue",
        "article:H7730",
    ): "КрАЗ-256Б1 трёхосный самосвал 6×4 со штатным низким ковшовым кузовом задней разгрузки, бежевый/серый (1987–1995)",
    (
        "nash-avtoprom.catalogue",
        "article:H7731",
    ): "КрАЗ-256Б1 трёхосный самосвал 6×4 со штатным низким ковшовым кузовом задней разгрузки, хаки/зелёный (1987–1995)",
    (
        "deagostini.autolegends-ussr",
        "main:27",
    ): "Москвич-2140 базовый четырёхдверный седан с хромированными бамперами и передними форточками, зелёный (1976–1988)",
    (
        "deagostini.autolegends-ussr",
        "main:67",
    ): "Москвич-2140SL (2140-117) люксовый седан с широкими пластиковыми бамперами, иной решёткой и задними фонарями, серебристый металлик (1981–1987)",
    (
        "deagostini.autolegends-ussr",
        "main:39",
    ): "Москвич-2141 серийный переднеприводный пятидверный хэтчбек, бежевый (1986–2002)",
    (
        "deagostini.autolegends-ussr",
        "main:242",
    ): "Москвич-2141КР (Aleko-141CR) среднемоторный раллийный прототип А5 с расширенным кузовом и развитым аэродинамическим обвесом, белый №10 (1988)",
    (
        "deagostini.autolegends-ussr",
        "main:166",
    ): "ARO 240 короткобазный двухдверный внедорожник 4×4 с открытым задним кузовом и мягким тентом, зелёный",
    (
        "deagostini.new-era",
        "main:2",
    ): "AURUS Senat серийный длиннобазный представительский седан S600 с фирменной вертикальной решёткой и тонкими светодиодными фарами, вишнёвый",
    (
        "deagostini.autolegends-ussr",
        "main:247",
    ): "БА-27М средний пушечный бронеавтомобиль на укороченном трёхосном шасси ГАЗ-ААА 6×4, защитно-зелёный (1937–1938)",
    (
        "deagostini.autolegends-ussr",
        "main:232",
    ): "БРДМ-2 серийная бронированная разведывательно-дозорная машина с малой закрытой конической башней БПУ-1 и четырьмя выдвижными колёсами, защитно-зелёная (1964–1989)",
    (
        "deagostini.autolegends-ussr",
        "main:164",
    ): "Dacia 1300 ранний четырёхдверный седан румынской лицензионной версии Renault 12 с двухфарной передней панелью, красный (1969–1979)",
    (
        "deagostini.autolegends-ussr",
        "main:176",
    ): "EMW 340-2 крупный четырёхдверный седан с раздельным ветровым стеклом и широкой горизонтальной решёткой, чёрный (1952–1955)",
    (
        "deagostini.autolegends-ussr",
        "main:165",
    ): "Polski Fiat 125p ранний четырёхдверный седан с дорестайлинговой хромированной отделкой, вертикальными передними указателями и бамперами с клыками, белый (1967–1973)",
    (
        "deagostini.autolegends-ussr",
        "main:190",
    ): "Ford GPA лёгкий плавающий армейский автомобиль 4×4 с лодочным корпусом, откидным ветровым стеклом и советской ленд-лизовской маркировкой, защитно-зелёный (1942–1943)",
    (
        "deagostini.autolegends-ussr",
        "main:116",
    ): "ГАЗ-ГЛ-1 второй рекордный вариант с закрытым асимметричным фонарём одноместной кабины, узкими гоночными колёсами и надписью «ГЛ-1», серебристый (1940)",
    (
        "deagostini.autolegends-ussr",
        "main:104",
    ): "ГАЗ-31029 Волга серийный четырёхдверный седан с прямоугольной оптикой, чёрной решёткой и пластиковыми бамперами, вишнёвый (1992–1997)",
    (
        "deagostini.autolegends-ussr",
        "main:98",
    ): "ГАЗ-3105 Волга мелкосерийный полноприводный представительский седан с вертикальной хромированной решёткой и широкими чёрными боковыми накладками, бордовый (1992–1996)",
    (
        "deagostini.autolegends-ussr",
        "main:223",
    ): "ГАЗ-3111 Волга мелкосерийный неоретро-седан с овальными фарами, раздвоенной решёткой и гладким передним бампером без вертикальных клыков, красный (2000–2004)",
    (
        "deagostini.autolegends-ussr",
        "main:194",
    ): "ГАЗ-3221 ГАЗель пассажирский микроавтобус первого рестайлинга с крупными каплевидными блок-фарами и обновлённой передней маской, тёмно-фиолетовый (2003–2010)",
    (
        "deagostini.autolegends-ussr",
        "main:100",
    ): "ГАЗ-46 МАВ лёгкий четырёхколёсный плавающий автомобиль с лодочным корпусом, поднятым ветровым стеклом и чёрным тентом, хаки (1953–1958)",
    (
        "deagostini.autolegends-ussr",
        "main:30",
    ): "ГАЗ-67Б поздний командирский автомобиль 4×4 со штампованной семищелевой решёткой и поднятым брезентовым тентом, хаки (1948–1953)",
    (
        "deagostini.new-era",
        "main:21",
    ): "ИЖ-2126 Ода серийный пятидверный заднеприводный хэтчбек с прямоугольными блок-фарами и чёрными пластиковыми бамперами, жёлтый (2001–2005)",
    (
        "deagostini.new-era",
        "main:16",
    ): "LADA Vesta SW дорестайлинговый пятидверный универсал стандартной дорожной версии без кросс-обвеса, коричневый металлик (2017–2022)",
    (
        "deagostini.new-era",
        "main:7",
    ): "LADA Vesta SW Cross дорестайлинговый приподнятый универсал с чёрным защитным обвесом и 17-дюймовыми колёсами, оранжевый «Марс» (2017–2022)",
    (
        "deagostini.autolegends-ussr",
        "main:278",
    ): "LADA Samara Baltic GL (ВАЗ-21093-22) финской сборки Valmet, пятидверный хэтчбек с кузовными бамперами, особой решёткой, спойлером и легкосплавными колёсами, голубой металлик (1996–1998)",
    (
        "deagostini.new-era",
        "main:22",
    ): "LADA Vesta Sport дорестайлинговый спортивный седан с заниженной подвеской, особыми бамперами, красным нижним акцентом и 17-дюймовыми двухцветными колёсами, серебристый (2018–2022)",
    (
        "deagostini.autolegends-ussr",
        "main:133",
    ): "Москвич-2137 пятидверный универсал на базе 2140 с тёмной передней панелью, прямоугольными фарами и цельной верхнеподвесной задней дверью, лимонный (1976–1985)",
    (
        "deagostini.autolegends-ussr",
        "main:105",
    ): "Москвич-2335 ранний переднеприводный двухместный пикап с передком 2141, удлинённой базой, открытой платформой и защитной решёткой за кабиной, тёмно-синий (1994–1998)",
    (
        "deagostini.autolegends-ussr",
        "main:137",
    ): "Москвич-2734 трёхдверный цельнометаллический фургон на базе семейства 2140/2137 с тёмной передней панелью, прямоугольными фарами, глухими рифлёными задними боковинами и задней грузовой дверью, белый (1976–1981)",
    (
        "deagostini.autolegends-ussr",
        "main:77",
    ): "Москвич-400-422 компактный двухдверный развозной фургон с передней частью Москвича-400, деревянным каркасом грузового кузова, глухими фанерными боковинами и двустворчатой задней дверью, светло-бежевый (1948–1956)",
    (
        "deagostini.autolegends-ussr",
        "main:112",
    ): "Москвич-415 опытный короткобазный рамный внедорожник третьей серии с открытым двухдверным кузовом, узкой вертикальной решёткой, откидным лобовым стеклом и голубым брезентовым тентом, бежевый (1959)",
    (
        "deagostini.autolegends-ussr",
        "special:general:1",
    ): "ПАЗ-672М серийный автобус малой вместимости с округлым вагонным кузовом, двумя пассажирскими дверями, четырьмя круглыми фарами, штампованной передней панелью и верхними скатными окнами, оранжевый (1983)",
    (
        "deagostini.autolegends-ussr",
        "main:173",
    ): "Trabant P50 Limousine de Luxe ранний двухдверный седан с округлым кузовом, малыми вентиляционными прорезями под фарами, эмблемой Sachsenring и двухцветной коричнево-белой окраской (1960)",
    (
        "deagostini.autolegends-ussr",
        "main:151",
    ): "Trabant 601 Limousine серийный двухдверный седан с угловатым кузовом, плоской решёткой, круглыми фарами, большим лобовым и задним стеклом, бежевый (1964–1989)",
    (
        "deagostini.autolegends-ussr",
        "main:280",
    ): "UAZ Hunter УАЗ-315195 пятидверный рамный внедорожник с металлической крышей, пластиковой решёткой и бамперами, цельным лобовым стеклом, синим кузовом и чёрными оконными рамами (с 2003)",
    (
        "deagostini.autolegends-ussr",
        "main:228",
    ): "УАЗ-3160 короткобазный пятидверный рамный внедорожник с высокой короткой кабиной, узкими задними дверями, почти вертикальной кормой, прямоугольными фарами и чёрным пластиковым обвесом, бежевый (1997–2004)",
    (
        "deagostini.autolegends-ussr",
        "main:224",
    ): "УАЗ-3162 Симбир длиннобазный пятидверный рамный внедорожник с базой 2760 мм, удлинёнными задними дверями, почти вертикальной кормой, штатным гладким капотом без воздухозаборника и чёрным пластиковым обвесом, зелёный (2000–2005)",
    (
        "deagostini.autolegends-ussr",
        "main:182",
    ): "УАЗ-3163 Patriot первого поколения до рестайлинга 2014 года, пятидверный рамный внедорожник с ранними крупными блок-фарами, узкой решёткой и раздельным чёрным нижним бампером, тёмно-зелёный (2005–2014)",
    (
        "deagostini.autolegends-ussr",
        "main:197",
    ): "УАЗ-3741 цельнометаллический полноприводный грузовой фургон вагонной компоновки с двухместной кабиной, глухими боковинами грузового отсека, правой боковой грузовой дверью и поздним передком семейства СГР, белый (1985–2016)",
    (
        "deagostini.new-era",
        "main:36",
    ): "ВАЗ-2113 LADA Samara-2 серийный трёхдверный переднеприводный хэтчбек с длинными боковыми дверями, модернизированным передком семейства 2113–2115 и сохранённой кормой ВАЗ-2108, серебристый (2004–2013)",
    (
        "deagostini.new-era",
        "main:6",
    ): "ВАЗ-2131 LADA 4×4 5D длиннобазный пятидверный внедорожник семейства Нива с базой 2700 мм, дополнительной парой задних дверей, длинным центральным пролётом и классическим передком 21213/21214, серебристый",
    (
        "deagostini.new-era",
        "main:26",
    ): "ВИС-2349 развозной автомобиль-рефрижератор на базе рестайлинговой LADA Granta с двухместной двухдверной кабиной, отдельной рамной задней частью, высоким изотермическим фургоном и фронтальным холодильным агрегатом, серебристая кабина с белым фургоном",
    (
        "deagostini.autolegends-ussr",
        "main:253",
    ): "ВИС-294611 пожарно-спасательный автомобиль на полноприводном шасси семейства ВАЗ-21214 с удлинённой кабиной, компактным секционным кузовом оборудования, прожектором, красно-синей световой балкой и красно-белой разметкой ДПК «Служба спасения» (1999)",
    (
        "deagostini.autolegends-ussr",
        "main:172",
    ): "Wartburg 1000 Typ 312 Limousine de Luxe переходной серии 1965–1967, четырёхдверный трёхобъёмный седан в кузове 311 с округлой отдельной кормой, боковыми молдингами и двухцветной голубо-белой окраской",
    (
        "deagostini.autolegends-ussr",
        "main:156",
    ): "Wartburg 353W Limousine позднего исполнения 1985–1988 с четырёхдверным трёхобъёмным кузовом, передним радиатором, прямоугольными слегка скошенными фарами, горизонтальной решёткой в окрашенной носовой панели и чёрными бамперами, бежевый",
    (
        "deagostini.autolegends-ussr",
        "main:243",
    ): "ЗАЗ-1105 Дана серийный пятидверный переднеприводный универсал на базе Таврии с округлённым капотом, удлинённой двухобъёмной кормой, отдельными задними боковыми дверями, большим задним боковым остеклением и вертикальными задними фонарями, голубой (1994–1997)",
    (
        "deagostini.autolegends-ussr",
        "main:131",
    ): "ЗАЗ-965 Запорожец самого раннего исполнения 1960 года с подфарниками на верхушках передних крыльев, боковыми воздухозаборниками с отверстиями в клеточку, вентиляционными прорезями крышки моторного отсека, без бокового молдинга и без решётки звукового сигнала на передке, тусклый голубовато-зелёный",
    (
        "deagostini.autolegends-ussr",
        "main:36",
    ): "ЗАЗ-966 Запорожец серийного исполнения 1967–1971 с двухдверным трёхобъёмным кузовом, крупными боковыми воздухозаборниками-ушами, широкой декоративной решёткой передка и объединёнными белыми подфарниками-поворотниками на её концах, без отдельных круглых указателей под фарами, голубой",
    (
        "deagostini.autolegends-ussr",
        "main:193",
    ): "ЗИЛ-111Д парадный четырёхдверный кабриолет 1963–1967 на базе ЗИЛ-111Г с полностью открывающимся кузовом, четырёхфарным передком и широкой хромированной решёткой, опущенным чёрным мягким верхом, чёрным кузовом и светлым салоном",
    (
        "deagostini.autolegends-ussr",
        "main:58",
    ): "ЗИЛ-4104 ранний правительственный семиместный лимузин 1978–1983 с четырьмя круглыми фарами, раздельными нижними прямоугольными указателями, высокой хромированной решёткой, хромированными накладками колёсных арок и низко расположенным боковым молдингом, чёрный",
    (
        "deagostini.autolegends-ussr",
        "main:135",
    ): "ЗИЛ-41045 правительственный семиместный лимузин 1983–1985 с четырьмя круглыми фарами, объединёнными с прямоугольными указателями в общие блоки, обновлённой широкой решёткой, без хромированных накладок колёсных арок и с молдингом, перенесённым выше на двери, чёрный",
    (
        "deagostini.autolegends-ussr",
        "main:44",
    ): "ЗИЛ-41047 правительственный семиместный лимузин позднего исполнения с четырьмя прямоугольными фарами, указателями поворота на торцах передних крыльев, обновлённой решёткой, цельными стёклами передних дверей без поворотных форточек и прямоугольными наружными зеркалами, чёрный (1985–2002)",
    (
        "deagostini.autolegends-ussr",
        "main:206",
    ): "ГАЗ-12 ЗИМ серийный шестиоконный длиннобазный представительский седан 1950–1959 с тремя боковыми окнами на сторону, задними дверями на передних петлях, вынесенными задними крыльями, широкой хромированной клетчатой решёткой и богатым боковым декором, бордовый с белой крышей",
    (
        "deagostini.autolegends-ussr",
        "special:taxi:1",
    ): "ГАЗ-12А ЗИМ такси раннего светло-серого исполнения с белой полосой шашечек вдоль борта, шестиоконным длиннобазным кузовом, упрощённой служебной отделкой и таксометром, без поздней крупной эмблемы Т в круге на дверях",
    (
        "deagostini.autolegends-ussr",
        "main:84",
    ): "ЗИС-101 серийный семиместный лимузин 1936–1940 раннего исполнения с высокой узкой хромированной решёткой из горизонтальных планок, отдельными круглыми фарами, запасными колёсами в нишах передних крыльев, длинным шестиоконным кузовом и выступающими подножками, чёрный",
    (
        "deagostini.car-in-service",
        "main:30",
    ): "ГАЗ-24-01 Волга такси, лимонно-жёлтая с зелёным сигнальным огнём",
    (
        "deagostini.car-in-service",
        "main:35",
    ): "ГАЗ-24 Волга военная комендатура, зелёная с красно-жёлтой разметкой",
    # Issues 4 and 53 are two visually distinct Zaporozhets generations.  The
    # 968A retains the large projecting rear-fender air scoops, while the 968M
    # has small flush louvres, a convex nose, rectangular indicators and the
    # black 968M front strip.
    (
        "deagostini.autolegends-ussr",
        "main:4",
    ): "ЗАЗ-968А Запорожец с боковыми воздухозаборниками-«ушами», оранжевый (1974–1980)",
    (
        "deagostini.autolegends-ussr",
        "main:53",
    ): "ЗАЗ-968М Запорожец без «ушей», коралловый (1979–1994)",
    # Both later-series IZH-2715 releases represent the 1982-onward 2715-01
    # body.  It has the Izhevsk black grille with round lamps, a new bonnet,
    # recessed handles and later cab pressings rather than the early chrome
    # Moskvich-derived fascia.
    (
        "deagostini.autolegends-ussr",
        "main:187",
    ): "ИЖ-2715-01 цельнометаллический фургон после рестайлинга 1982 года, зелёный",
    (
        "deagostini.autolegends-ussr",
        "main:252",
    ): "ИЖ-2715-01 цельнометаллический фургон после рестайлинга 1982 года, жёлтый",
    # Issue 12 is the red domestic-style two-headlamp 408, while issue 277 is
    # the blue pre-1969 four-headlamp execution.  Both are real 408 variants,
    # but the front masks are not safely interchangeable at exact-release level.
    (
        "deagostini.autolegends-ussr",
        "main:12",
    ): "Москвич-408 ранний двухфарный, вишнёво-красный (1964–1969)",
    (
        "deagostini.autolegends-ussr",
        "main:277",
    ): "Москвич-408 ранний четырёхфарный, синий (1964–1969)",
    # Issue 54 is the original 1973–1982 IZH-2125 Kombi, whose fastback body
    # has a solid sloping rear quarter between the rear door and hatch.  It is
    # not a conventional estate with a third side window.
    (
        "deagostini.autolegends-ussr",
        "main:54",
    ): "ИЖ-2125 «Комби» ранний пятидверный фастбэк 1973–1982 годов с глухой задней стойкой, охра",
    # Н0021/Н0022 are colour executions of the classic 27-ton 540A: a compact
    # short-wheelbase quarry truck with an offset one-seat cab, negative-slope
    # windscreen, broad low engine deck and 15 m³ bucket body.
    (
        "nash-avtoprom.catalogue",
        "article:Н0021",
    ): "БелАЗ-540А 27-тонный карьерный самосвал с ковшовым кузовом 15 м³, жёлтый",
    (
        "nash-avtoprom.catalogue",
        "article:Н0022",
    ): "БелАЗ-540А 27-тонный карьерный самосвал с ковшовым кузовом 15 м³, красная кабина/жёлтый кузов",
    # Н001о is the earlier 540 release in red/white.  Like the 540A it uses an
    # offset one-seat cab beside a low engine deck, never a conventional bonnet.
    (
        "nash-avtoprom.catalogue",
        "article:Н001о",
    ): "БелАЗ-540 27-тонный карьерный самосвал с боковой кабиной и ковшовым кузовом, красный/белый",
    # Н007о is the original 40-ton 548 release.  The full-scale truck retains
    # the low asymmetric 540-family layout: narrow offset cab, low engine deck
    # and 21 m³ quarry bucket, not a tall full-width modern mining-truck cab.
    (
        "nash-avtoprom.catalogue",
        "article:Н007о",
    ): "БелАЗ-548 40-тонный карьерный самосвал с боковой кабиной и ковшовым кузовом 21 м³, красный/белый",
    # H772 is the 1969–1977 6x4 KrAZ-256B dump truck, not the later 256B1.
    (
        "nash-avtoprom.catalogue",
        "article:H772",
    ): "КрАЗ-256Б ранний 6×4 самосвал 1969–1977 годов, зелёный",
    # The shared 503A family spans two visibly different release generations.
    # 1970 keeps the early one-round-headlamp-per-side MAZ-500A fascia; 1975
    # uses the later four-headlamp mask.  They must not share one exact asset.
    (
        "nash-avtoprom.catalogue",
        "article:H7570",
    ): "МАЗ-503А самосвал 1970 года с ранней однофарной кабиной, красный",
    (
        "nash-avtoprom.catalogue",
        "article:H7571",
    ): "МАЗ-503А самосвал 1970 года с ранней однофарной кабиной, голубой/зелёный",
    (
        "nash-avtoprom.catalogue",
        "article:H957",
    ): "МАЗ-503А самосвал 1970 года с ранней однофарной кабиной",
    (
        "nash-avtoprom.catalogue",
        "article:H7580",
    ): "МАЗ-503А самосвал 1975 года с поздней четырёхфарной кабиной, синий",
    (
        "nash-avtoprom.catalogue",
        "article:H758B",
    ): "МАЗ-503А самосвал 1975 года с поздней четырёхфарной кабиной, тёмно-зелёный/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H958",
    ): "МАЗ-503А самосвал 1975 года с поздней четырёхфарной кабиной",
    # H0081/H0082 are the 40-ton 548A, sharing the characteristic low offset
    # 540-family cab/deck but using the longer 4200-mm wheelbase, much larger
    # tyres and a 21 m³ bucket body.
    (
        "nash-avtoprom.catalogue",
        "article:H0081",
    ): "БелАЗ-548А 40-тонный карьерный самосвал с ковшовым кузовом 21 м³, жёлтая кабина/зелёный кузов",
    (
        "nash-avtoprom.catalogue",
        "article:H0082",
    ): "БелАЗ-548А 40-тонный карьерный самосвал с ковшовым кузовом 21 м³, синяя кабина/зелёный кузов",
    # H0091/H0092 are colour executions of the 42-ton successor to the 548A.
    # It retains the low offset one-seat cab and 4200-mm wheelbase rather than
    # the tall central cab and full-width rectangular radiator of a modern
    # generic mining truck.
    (
        "nash-avtoprom.catalogue",
        "article:H0091",
    ): "БелАЗ-7523 42-тонный карьерный самосвал с ковшовым кузовом 21 м³, синяя кабина/оранжевый кузов",
    (
        "nash-avtoprom.catalogue",
        "article:H0092",
    ): "БелАЗ-7523 42-тонный карьерный самосвал с ковшовым кузовом 21 м³, жёлтая кабина/оранжевый кузов",
    # H0111/H0112 are the low-density-coal 548A derivative. Its distinctive
    # 27.3 m³ body is taller than the 548A bucket, but it retains the same low,
    # offset period cab/deck architecture.
    (
        "nash-avtoprom.catalogue",
        "article:H0111",
    ): "БелАЗ-7525 42-тонный самосвал-углевоз с увеличенным кузовом 27,3 м³, жёлтый/оранжевый",
    (
        "nash-avtoprom.catalogue",
        "article:H0112",
    ): "БелАЗ-7525 42-тонный самосвал-углевоз с увеличенным кузовом 27,3 м³, синий/оранжевый",
    # H0061/H0062 use the 7522-generation 30-ton chassis with the 18 m³
    # rear-board coal body. The split trapezoidal glazing and two-tier front
    # mask are visible exact-release identifiers.
    (
        "nash-avtoprom.catalogue",
        "article:H0061",
    ): "БелАЗ-7526 30-тонный самосвал-углевоз с кузовом 18 м³ и задним бортом, жёлтый",
    (
        "nash-avtoprom.catalogue",
        "article:H0062",
    ): "БелАЗ-7526 30-тонный самосвал-углевоз с кузовом 18 м³ и задним бортом, красный/жёлтый",
    # H0121/H0122 are the coal-body derivative of the 42-ton 7523. They keep
    # that model's low offset cab/deck while using the visibly enlarged
    # low-density-material body.
    (
        "nash-avtoprom.catalogue",
        "article:H0121",
    ): "БелАЗ-7527 42-тонный самосвал-углевоз на базе БелАЗ-7523, синяя кабина/жёлтый кузов",
    (
        "nash-avtoprom.catalogue",
        "article:H0122",
    ): "БелАЗ-7527 42-тонный самосвал-углевоз на базе БелАЗ-7523, жёлтый",
    # H0041/H0042 depict the early 30-ton 7540 with the compact 15.1 m³ rock
    # body, low split-glass cab and framed two-tier grille. They are not the
    # later tall-cab modern 7540-series appearance.
    (
        "nash-avtoprom.catalogue",
        "article:H0041",
    ): "БелАЗ-7540 ранний 30-тонный карьерный самосвал с кузовом 15,1 м³, жёлтая кабина/серый кузов",
    (
        "nash-avtoprom.catalogue",
        "article:H0042",
    ): "БелАЗ-7540 ранний 30-тонный карьерный самосвал с кузовом 15,1 м³, красная кабина/серый кузов",
    # H0101/H0102 represent the pre-1995 42-ton 7548, externally retaining the
    # low offset 7523-style cab and framed two-tier front mask. Later tall-cab
    # 7548 appearances are not interchangeable with this release.
    (
        "nash-avtoprom.catalogue",
        "article:H0101",
    ): "БелАЗ-7548 ранний 42-тонный карьерный самосвал до 1995 года, жёлтый",
    (
        "nash-avtoprom.catalogue",
        "article:H0102",
    ): "БелАЗ-7548 ранний 42-тонный карьерный самосвал до 1995 года, синяя кабина/жёлтый кузов",
    # Service issue 41 is the post-2003 high-roof GAZ-2705-AZ prisoner transport.
    # Its light-green FSIN livery, white agency band and guarded-compartment
    # apertures are identity-defining service equipment, not cosmetic options.
    (
        "deagostini.car-in-service",
        "main:41",
    ): "ГАЗ-2705-АЗ ФСИН автозак после рестайлинга 2003 года, светло-зелёный с белой полосой",
    # Service issue 68 is the Sochi TsARM open excursion bus on GAZ-51 running
    # gear.  Its low continuous torpedo body includes the open driver's area;
    # it is not a retained closed truck cab followed by an open platform.
    (
        "deagostini.car-in-service",
        "main:68",
    ): "ЦАРМ «Торпедо» открытый курортный автобус на шасси ГАЗ-51 с цельным низким кузовом, бирюзовый/белый",
    # Service issue 26 is the certified 2008/2009 school execution marketed as
    # «Дети».  Its red ДЕТИ inscriptions, child-warning signs and amber beacon
    # are identity-defining safety equipment rather than a generic yellow-bus
    # decoration.
    (
        "deagostini.car-in-service",
        "main:26",
    ): "ГАЗ-322121 ГАЗель школьный автобус «Дети» 2009 года, жёлтый с красными надписями и детскими знаками",
    # Trucks issue 26 is the olive-drab military-style cargo Sadko with a
    # conventional drop-side platform and tan canvas tilt.  A closed service
    # box on the same 4x4 chassis is a different configuration.
    (
        "deagostini.autolegends-trucks",
        "main:26",
    ): "ГАЗ-3308 «Садко» 4×4 бортовой грузовик с тентом, хаки",
    # Trucks issue 48 is the late 53-12 with the release's low pressed-steel
    # drop-side platform.  A tall plank-sided agricultural body is visibly a
    # different cargo-body execution even when the cab is otherwise correct.
    (
        "deagostini.autolegends-trucks",
        "main:48",
    ): "ГАЗ-53-12 поздний бортовой грузовик с низким штампованным металлическим кузовом, голубой/зелёный",
    # Trucks issue 39 is the LPG-fuelled ZIL-138: the cylindrical gas reservoir
    # is mounted transversely beneath an ordinary drop-side platform.  It is not
    # a liquid tanker body on a generic ZIL-130 chassis.
    (
        "deagostini.autolegends-trucks",
        "main:39",
    ): "ЗИЛ-138 газобаллонный бортовой грузовик с поперечным красным баллоном под платформой, голубой/зелёный",
    # Issue 69 is consistently identified by the publisher/dealer release as the
    # later 53215/NEFAZ petroleum tanker. The imported title's generic 5320 label
    # would otherwise select the visibly different early four-round-headlamp cab.
    (
        "deagostini.car-in-service",
        "main:69",
    ): "КАМАЗ-53215 НефАЗ-6606 автоцистерна для нефтепродуктов",
    # Service issue 72 is the late East German LD 3001 two-wheel-drive box
    # truck in a Soviet retail-goods execution: rounded forward-control Robur
    # cab, yellow/orange paint and a ribbed cream box marked Промтовары.
    (
        "deagostini.car-in-service",
        "main:72",
    ): "Robur LD 3001 промтоварный фургон, жёлто-оранжевая кабина и кремовая рифлёная будка «Промтовары»",
    (
        "deagostini.autolegends-ussr",
        "special:police:5",
    ): "ВАЗ-2101 Милиция СССР голубая служебная",
    # Police special issue 8 is the early Moscow ORUD-GAI duty wagon: a dark-blue
    # 1962 GAZ-M22 with a red door band and roof loudspeaker array.  It is not the
    # later yellow/blue nationwide GAI execution used by the broad family target.
    (
        "deagostini.autolegends-ussr",
        "special:police:8",
    ): "ГАЗ-М22 Волга дежурный ОРУД-ГАИ (1962), тёмно-синий с красной полосой",
    (
        "deagostini.car-in-service",
        "main:18",
    ): "ВАЗ-2101 ГАИ СССР жёлто-синяя служебная",
    (
        "deagostini.car-in-service",
        "main:21",
    ): "ГАЗ-24-02 Аэрофлот-Эскорт аэродромный",
    (
        "deagostini.car-in-service",
        "main:65",
    ): "ГАЗ-22Б Волга скорая медицинская помощь (1962)",
    # One generic olive hard-top must not collapse the UAZ-469 family releases.
    # Issue 8 is the original 1972–1985 soft-top 469/469B, while the police,
    # PPS, commandant and VAI issues use identity-defining roofs, markings and
    # auxiliary equipment. All retain the period vertical-slot UAZ fascia.
    (
        "deagostini.autolegends-ussr",
        "main:8",
    ): "УАЗ-469/469Б серийный внедорожник с мягким тентом (1972–1985), хаки",
    (
        "deagostini.autolegends-ussr",
        "special:police:4",
    ): "УАЗ-469 Милиция СССР с жёсткой крышей, серо-синий, с синим маяком",
    (
        "deagostini.car-in-service",
        "main:48",
    ): "УАЗ-469/31512-УМ ППС с жёсткой крышей, жёлто-синий с синим маяком",
    (
        "deagostini.car-in-service",
        "main:57",
    ): "УАЗ-469 войсковая комендатура с тентом, полосой, знаком «К» и громкоговорителем",
    (
        "deagostini.car-in-service",
        "main:8",
    ): "УАЗ-469 ВАИ с тентом, красно-белой служебной полосой и синим маяком",
    # DeAgostini reused the printed NATI-2 name for two unrelated prototypes.
    # Exact issue context must keep the 1932 small passenger car (NATI-II)
    # separate from the 1932 Ford-AA-based half-track (NATI-2).
    ("deagostini.autolegends-ussr", "main:139"): "НАТИ-II легковой фаэтон",
    ("deagostini.autolegends-ussr", "main:219"): "ГАЗ-ММ-В военного времени",
    ("deagostini.autolegends-ussr", "main:233"): "НАТИ-2 полугусеничный вездеход",
    (
        "deagostini.autolegends-ussr",
        "main:273",
    ): "ГАЗ-03-30 служебный автобус, хаки (1933–1950)",
    # Issue 269's cover shortens the name to GAZ-61, but the miniature is the
    # open early GAZ-61-40 phaeton with its raised soft top, not the common
    # closed GAZ-61-73 sedan.
    (
        "deagostini.autolegends-ussr",
        "main:269",
    ): "ГАЗ-61-40 ранний полноприводный фаэтон с поднятым тентом (1939)",
    ("nash-avtoprom.catalogue", "article:H215"): "МАЗ-500Г длиннобазный бортовой",
    ("nash-avtoprom.catalogue", "article:H210"): "МАЗ-505 (1962) полноприводный грузовик с тентом",
    ("nash-avtoprom.catalogue", "article:H211"): "МАЗ-505 (1963) полноприводный грузовик",
    ("nash-avtoprom.catalogue", "article:H713"): "МАЗ-509 лесовоз (1966-1969)",
    ("nash-avtoprom.catalogue", "article:H714"): "МАЗ-509А лесовоз с роспуском (1970-1977)",
    ("nash-avtoprom.catalogue", "article:H715"): "МАЗ-509А лесовоз с роспуском (1978-1990)",
    ("nash-avtoprom.catalogue", "article:500A.05"): "МАЗ-500 ранний бортовой, зелёный",
    (
        "nash-avtoprom.catalogue",
        "article:500A.06",
    ): "МАЗ-500 ранний бортовой, светло-зелёный",
    ("nash-avtoprom.catalogue", "article:H2830"): "МАЗ-500 ранний бортовой, светло-зелёный",
    ("nash-avtoprom.catalogue", "article:H2831"): "МАЗ-500 ранний бортовой, тёмно-зелёный",
    # These releases all use the 1970–1977 500A flatbed: the facelifted broad
    # two-row/eight-cell grille and standard dropside platform are material.
    # A generic many-slot fascia is an early-500/fictitious hybrid, even when
    # the overall cab-over silhouette is recognisable.
    (
        "nash-avtoprom.catalogue",
        "article:500A.01",
    ): "МАЗ-500А бортовой с восьмиячеистой решёткой (1970–1977), голубой/серый",
    ("nash-avtoprom.catalogue", "article:500A.02"): "МАЗ-500А бортовой Автоэкспорт",
    (
        "nash-avtoprom.catalogue",
        "article:500A.03",
    ): "МАЗ-500А бортовой с восьмиячеистой решёткой (1970–1977), бежевый",
    (
        "nash-avtoprom.catalogue",
        "article:500A.04",
    ): "МАЗ-500А бортовой с восьмиячеистой решёткой (1970–1977), красный",
    ("nash-avtoprom.catalogue", "article:H2841"): "МАЗ-500А бортовой Автоэкспорт",
    (
        "nash-avtoprom.catalogue",
        "article:H2850",
    ): "МАЗ-500А бортовой с восьмиячеистой решёткой (1970–1977), песочный",
    (
        "nash-avtoprom.catalogue",
        "article:H2851",
    ): "МАЗ-500А бортовой с восьмиячеистой решёткой (1970–1977), красный",
    ("nash-avtoprom.catalogue", "article:H7560"): "МАЗ-503Б самосвал",
    ("nash-avtoprom.catalogue", "article:H7561"): "МАЗ-503Б самосвал",
    ("nash-avtoprom.catalogue", "article:H1530"): "ГАЗ-11-73 седан",
    ("nash-avtoprom.catalogue", "article:H153A"): "ГАЗ-11-73 седан",
    ("nash-avtoprom.catalogue", "article:H153B"): "ГАЗ-11-73 седан",
    ("nash-avtoprom.catalogue", "article:H153D"): "ГАЗ-11-73 седан",
    ("nash-avtoprom.catalogue", "article:H154A"): "ГАЗ-М1 седан",
    ("nash-avtoprom.catalogue", "article:H154B"): "ГАЗ-М1 седан",
    ("nash-avtoprom.catalogue", "article:H156A"): "ГАЗ-6 «Пионер» седан",
    ("nash-avtoprom.catalogue", "article:H156B"): "ГАЗ-6 «Пионер» седан",
    ("nash-avtoprom.catalogue", "article:H157A"): "ГАЗ-11-40 третий опытный фаэтон открытый",
    ("nash-avtoprom.catalogue", "article:H157B"): "ГАЗ-11-40 третий опытный фаэтон открытый",
    ("nash-avtoprom.catalogue", "article:H158B"): "ГАЗ-11-40 третий опытный фаэтон с тентом",
    ("nash-avtoprom.catalogue", "article:H160A"): "ГАЗ-11-40 фаэтон с тентом",
    ("nash-avtoprom.catalogue", "article:H160B"): "ГАЗ-11-40 фаэтон с тентом",
    ("nash-avtoprom.catalogue", "article:H1601"): "ГАЗ-11-40 фаэтон с тентом",
    # UralAZ explicitly says factory fire equipment was not fitted to the 355.
    # H925 instead represents a civilian tank truck adapted locally for firefighting.
    (
        "nash-avtoprom.catalogue",
        "article:H925",
    ): "УралЗИС-355 АЦ, автоцистерна местного переоборудования для пожаротушения (1958)",
    ("nash-avtoprom.catalogue", "article:H230"): "УралЗИС-355 бортовой",
    ("nash-avtoprom.catalogue", "article:H2650"): "ЗИС-5 бортовой",
    ("nash-avtoprom.catalogue", "article:H2651"): "ЗИС-5 бортовой",
    ("nash-avtoprom.catalogue", "article:Н-2651"): "ЗИС-5 бортовой",
    ("nash-avtoprom.catalogue", "article:H2550"): "ГАЗ-51А бортовой",
    ("nash-avtoprom.catalogue", "article:H255A"): "ГАЗ-51А бортовой",
    ("nash-avtoprom.catalogue", "article:H255B"): "ГАЗ-51А бортовой",
    ("nash-avtoprom.catalogue", "article:H2561"): "ГАЗ-51Т высокий борт",
    ("nash-avtoprom.catalogue", "article:H256A"): "ГАЗ-51Т высокий борт",
    ("nash-avtoprom.catalogue", "article:H256B"): "ГАЗ-51Т высокий борт",
    ("nash-avtoprom.catalogue", "article:H2571"): "ГАЗ-52-04 бортовой",
    (
        "nash-avtoprom.catalogue",
        "article:H249",
    ): "ГАЗ-52-05 грузовое такси с высокой бортовой платформой",
    (
        "nash-avtoprom.catalogue",
        "article:H250",
    ): "ГАЗ-52-05 грузовое такси с высокой бортовой платформой",
    ("nash-avtoprom.catalogue", "article:H258B"): "ГАЗ-52-84 «Автоэкспорт» бортовой (1984)",
    ("nash-avtoprom.catalogue", "article:H2600"): "ГАЗ-53-12 бортовой",
    ("nash-avtoprom.catalogue", "article:H261a"): "ГАЗ-63 бортовой",
    ("nash-avtoprom.catalogue", "article:H2621"): "ГАЗ-63А высокий борт",
    ("nash-avtoprom.catalogue", "article:H262A"): "ГАЗ-63А высокий борт",
    ("nash-avtoprom.catalogue", "article:H262B"): "ГАЗ-63А высокий борт",
    ("nash-avtoprom.catalogue", "article:H227"): "ЗИС-5В бортовой",
    ("nash-avtoprom.catalogue", "article:H2660"): "ЗИС-5В бортовой",
    ("nash-avtoprom.catalogue", "article:H2661"): "ЗИС-5В бортовой",
    ("nash-avtoprom.catalogue", "article:H2670"): "УралЗИС-5В бортовой",
    ("nash-avtoprom.catalogue", "article:H2671"): "УралЗИС-5В бортовой",
    ("nash-avtoprom.catalogue", "article:H2680"): "ЗИС-6 бортовой",
    ("nash-avtoprom.catalogue", "article:H2681"): "ЗИС-6 бортовой",
    ("nash-avtoprom.catalogue", "article:Н-2681"): "ЗИС-6 бортовой",
    ("nash-avtoprom.catalogue", "article:H281A"): "ГАЗ-ММ 1941 бортовой",
    ("nash-avtoprom.catalogue", "article:H281B"): "ГАЗ-ММ 1941 бортовой",
    ("nash-avtoprom.catalogue", "article:H282A"): "ГАЗ-ААА 1943 военного времени",
    ("nash-avtoprom.catalogue", "article:H282B"): "ГАЗ-ААА 1943 военного времени",
    ("nash-avtoprom.catalogue", "article:H2800"): "ЯГ-10 бортовой",
    ("nash-avtoprom.catalogue", "article:H2801"): "ЯГ-10 бортовой",
    ("nash-avtoprom.catalogue", "article:H2802"): "ЯГ-10 бортовой",
    ("nash-avtoprom.catalogue", "article:H2882"): "КрАЗ-255Б бортовой с тентом",
    ("nash-avtoprom.catalogue", "article:H288B"): "КрАЗ-255Б бортовой с тентом",
    ("nash-avtoprom.catalogue", "article:H288C"): "КрАЗ-255Б бортовой с тентом",
    (
        "nash-avtoprom.catalogue",
        "article:H2892",
    ): "КрАЗ-255Б поздний бортовой с тентом и коробчатой светотехникой",
    (
        "nash-avtoprom.catalogue",
        "article:H289B",
    ): "КрАЗ-255Б поздний бортовой с тентом и коробчатой светотехникой",
    (
        "nash-avtoprom.catalogue",
        "article:H289C",
    ): "КрАЗ-255Б поздний бортовой с тентом и коробчатой светотехникой",
    (
        "nash-avtoprom.catalogue",
        "article:H6510a",
    ): "ГАЗ-03-30 гражданский автобус, жёлто-зелёный",
    (
        "nash-avtoprom.catalogue",
        "article:H6510b",
    ): "ГАЗ-03-30 гражданский автобус, жёлто-красный",
    (
        "nash-avtoprom.catalogue",
        "article:H6510c",
    ): "ГАЗ-03-30 гражданский автобус, жёлто-синий",
    (
        "nash-avtoprom.catalogue",
        "article:H2421To",
    ): "ГАЗон NEXT C41R13 короткобазный бортовой с серым тентом и обтекателем, бордовый",
    (
        "nash-avtoprom.catalogue",
        "article:H2422TO",
    ): "ГАЗон NEXT C41R13 короткобазный бортовой с серым тентом и обтекателем, зелёный",
    (
        "nash-avtoprom.catalogue",
        "article:H2431TO",
    ): "ГАЗон NEXT C41R33 длиннобазный бортовой с серым тентом и обтекателем, зелёный",
    (
        "nash-avtoprom.catalogue",
        "article:H2432To",
    ): "ГАЗон NEXT C41R33 длиннобазный бортовой с серым тентом и обтекателем, голубой",
    # Preserve the H952 release configuration literally at identity-resolution
    # time.  Historical review must separately reconcile NAP's 255V label and
    # white tilt with photographs of the red Aeroflot ballast conversion.
    (
        "nash-avtoprom.catalogue",
        "article:H952",
    ): "КрАЗ-255В (релиз Н952) «Аэрофлот», красный балластный тягач с белым тентом",
    (
        "nash-avtoprom.catalogue",
        "article:H2311",
    ): "ГАЗон NEXT C42R31 семиместный бортовой с тентом, серебристый/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H2312",
    ): "ГАЗон NEXT C42R31 семиместный бортовой с тентом, чёрный/серый",
    (
        "nash-avtoprom.catalogue",
        "article:H2412T",
    ): "ГАЗон NEXT C42R31 семиместный бортовой с тентом, тёмно-серый/серый",
    ("nash-avtoprom.catalogue", "article:H6511d"): "ГАЗ-03-30 военный автобус",
    ("nash-avtoprom.catalogue", "article:H6511e"): "ГАЗ-03-30 военный автобус",
    ("nash-avtoprom.catalogue", "article:H2860"): "МАЗ-5335 бортовой Автоэкспорт",
    ("nash-avtoprom.catalogue", "article:H2861"): "МАЗ-5335 бортовой",
    ("nash-avtoprom.catalogue", "article:5335.01"): "МАЗ-5335 бортовой Автоэкспорт",
    ("nash-avtoprom.catalogue", "article:5335.02"): "МАЗ-5335 бортовой",
    ("nash-avtoprom.catalogue", "article:H2060"): "МАЗ-5337 бортовой",
    ("nash-avtoprom.catalogue", "article:H2070"): "МАЗ-5337 бортовой",
    ("nash-avtoprom.catalogue", "article:H2080"): "МАЗ-5337 бортовой",
    ("nash-avtoprom.catalogue", "article:H2090"): "МАЗ-5337 бортовой",
    ("nash-avtoprom.catalogue", "article:H2920"): "МАЗ-516 бортовой 6×2 с подъёмной осью",
    ("nash-avtoprom.catalogue", "article:H2930"): "МАЗ-516А бортовой 6×2 с подъёмной осью",
    ("nash-avtoprom.catalogue", "article:H294"): "МАЗ-516Б бортовой 6×2 с подъёмной осью и тентом",
    ("nash-avtoprom.catalogue", "article:H295"): "МАЗ-516Б бортовой 6×2 с подъёмной осью и тентом",
    ("nash-avtoprom.catalogue", "article:H2960"): "МАЗ-53352 длиннобазный бортовой с тентом",
    ("nash-avtoprom.catalogue", "article:H2970"): "МАЗ-53352 длиннобазный бортовой с тентом",
    ("nash-avtoprom.catalogue", "article:H2980"): "МАЗ-514 бортовой 6×4",
    ("nash-avtoprom.catalogue", "article:H2990"): "МАЗ-514 бортовой 6×4",
    (
        "nash-avtoprom.catalogue",
        "article:H7030",
    ): "МАЗ-5551 ранний самосвал (1985–1993), красная кабина/синий округло-рёберный кузов",
    (
        "nash-avtoprom.catalogue",
        "article:H7040",
    ): "МАЗ-5551 самосвал (1991–1997), серая кабина/жёлтый округло-рёберный кузов",
    ("nash-avtoprom.catalogue", "article:H956"): "МАЗ-503Б самосвал",
    ("nash-avtoprom.catalogue", "article:H7590"): "МАЗ-5549 самосвал",
    ("nash-avtoprom.catalogue", "article:H759B"): "МАЗ-5549 самосвал",
    ("nash-avtoprom.catalogue", "article:H959"): "МАЗ-5549 самосвал",
    ("nash-avtoprom.catalogue", "article:H7920"): "МАЗ-5432",
    (
        "nash-avtoprom.catalogue",
        "article:H251A",
    ): "ГАЗ-АА довоенный бортовой грузовик, чёрный с хромированной облицовкой радиатора",
    ("nash-avtoprom.catalogue", "article:H253A"): "ГАЗ-ММ 1946 послевоенный бортовой",
    ("nash-avtoprom.catalogue", "article:H253B"): "ГАЗ-ММ 1946 послевоенный бортовой",
    ("nash-avtoprom.catalogue", "article:H363A"): "ГАЗ-61-40 фаэтон 4×4 с поднятым тентом",
    ("nash-avtoprom.catalogue", "article:H363B"): "ГАЗ-61-40 фаэтон 4×4 с поднятым тентом",
    (
        "nash-avtoprom.catalogue",
        "article:H361a",
    ): "ГАЗ-61-73 полноприводный закрытый седан, зелёный матовый",
    ("nash-avtoprom.catalogue", "article:H553A"): "ГАЗ-4 пикап",
    ("nash-avtoprom.catalogue", "article:H553B"): "ГАЗ-4 пикап",
    ("nash-avtoprom.catalogue", "article:H551A"): "ГАЗ-11-415 пикап",
    ("nash-avtoprom.catalogue", "article:H551B"): "ГАЗ-11-415 пикап",
    ("nash-avtoprom.catalogue", "article:H554A"): "ГАЗ-4 пикап с тентом",
    ("nash-avtoprom.catalogue", "article:H554B"): "ГАЗ-4 пикап с тентом",
    ("nash-avtoprom.catalogue", "article:H7000"): "МАЗ-5428 седельный тягач",
    ("nash-avtoprom.catalogue", "article:H7001"): "МАЗ-5428 седельный тягач",
    ("nash-avtoprom.catalogue", "article:H7060"): "МАЗ-555102 самосвал",
    ("nash-avtoprom.catalogue", "article:H7620"): "МАЗ-5429 седельный тягач",
    ("nash-avtoprom.catalogue", "article:H7621"): "МАЗ-5429 седельный тягач",
    ("nash-avtoprom.catalogue", "article:H7600"): "МАЗ-504Б седельный тягач",
    ("nash-avtoprom.catalogue", "article:H7601"): "МАЗ-504Б седельный тягач",
    ("nash-avtoprom.catalogue", "article:H7610"): "МАЗ-504А седельный тягач",
    ("nash-avtoprom.catalogue", "article:H7611"): "МАЗ-504А седельный тягач",
    ("nash-avtoprom.catalogue", "article:H7900"): "МАЗ-5433 седельный тягач (1987-1993)",
    ("nash-avtoprom.catalogue", "article:H7901"): "МАЗ-5433 седельный тягач (1987-1993)",
    ("nash-avtoprom.catalogue", "article:H7910"): "МАЗ-5433 седельный тягач (1991-1997)",
    ("nash-avtoprom.catalogue", "article:H7911"): "МАЗ-5433 седельный тягач (1991-1997)",
    ("nash-avtoprom.catalogue", "article:H717"): "МАЗ-508В полноприводный седельный тягач (1962)",
    (
        "nash-avtoprom.catalogue",
        "article:H717-DIS",
    ): "МАЗ-508В полноприводный седельный тягач (1962)",
    ("nash-avtoprom.catalogue", "article:H7010"): "МАЗ-515А опытный седельный тягач (1974)",
    ("nash-avtoprom.catalogue", "article:H7011"): "МАЗ-515А опытный седельный тягач (1974)",
    ("nash-avtoprom.catalogue", "article:H7020"): "МАЗ-515Б опытный седельный тягач (1977)",
    ("nash-avtoprom.catalogue", "article:H7021"): "МАЗ-515Б опытный седельный тягач (1977)",
    ("nash-avtoprom.catalogue", "article:H7090"): "МАЗ-54326 седельный тягач (1988-1993)",
    ("nash-avtoprom.catalogue", "article:H710"): "МАЗ-64226 седельный тягач (1989-1993)",
    ("nash-avtoprom.catalogue", "article:H711"): "МАЗ-5516 самосвал (1995)",
    # H712/H7120 is the short-cab 551603 sub-index, but its release-visible geometry is
    # the same early 1995 short-cab rear-tipping configuration already represented by H711.
    ("nash-avtoprom.catalogue", "article:H712"): "МАЗ-5516 самосвал (1995)",
    ("nash-avtoprom.catalogue", "article:H8510"): "МАЗ-5205 двухосный бортовой полуприцеп с тентом",
    # The exact H8520 release is labelled 93801/2 by the publisher/dealer imagery;
    # the shortened imported title incorrectly calls it 5205.
    (
        "nash-avtoprom.catalogue",
        "article:H8520",
    ): "МАЗ-93801/2 одноосный бортовой полуприцеп с тентом",
    ("nash-avtoprom.catalogue", "article:H853"): "МАЗ-5205А двухосный бортовой полуприцеп с тентом",
    (
        "nash-avtoprom.catalogue",
        "article:H854",
    ): "МАЗ-9380-2 одноосный бортовой полуприцеп с тентом",
    ("nash-avtoprom.catalogue", "article:H8550"): "МАЗ-5205 двухосный бортовой полуприцеп",
    ("nash-avtoprom.catalogue", "article:H8560"): "МАЗ-5205А двухосный бортовой полуприцеп",
    (
        "nash-avtoprom.catalogue",
        "article:H785",
    ): "МАЗ-504В с двухосным полуприцепом МАЗ-5205А «Совтрансавто», голубой",
    (
        "nash-avtoprom.catalogue",
        "article:H789",
    ): "МАЗ-504В с двухосным полуприцепом МАЗ-5205А «Совтрансавто», белый",
    ("nash-avtoprom.catalogue", "article:H8570"): "МАЗ-93801/2 одноосный бортовой полуприцеп",
    ("nash-avtoprom.catalogue", "article:H8580"): "МАЗ-9380-2 одноосный бортовой полуприцеп",
    ("nash-avtoprom.catalogue", "article:H863"): "МАЗ-5205 двухосный бортовой полуприцеп",
    # The two dated releases show the same material full-size 9380 configuration;
    # their paint and release year captions are not structural identity differences.
    (
        "nash-avtoprom.catalogue",
        "article:H864",
    ): "МАЗ-9380 одноосный бортовой полуприцеп (1981-1986)",
    (
        "nash-avtoprom.catalogue",
        "article:H865",
    ): "МАЗ-9380 одноосный бортовой полуприцеп (1981-1986)",
    ("nash-avtoprom.catalogue", "article:H7830"): "МАЗ-504В седельный тягач (1970-1977)",
    ("nash-avtoprom.catalogue", "article:H7840"): "МАЗ-504В седельный тягач (1977-1982)",
    ("nash-avtoprom.catalogue", "article:H7930"): "МАЗ-54322 седельный тягач (1985-1988)",
    ("nash-avtoprom.catalogue", "article:H7940"): "МАЗ-54321 седельный тягач (1988-1991)",
    ("nash-avtoprom.catalogue", "article:H7950"): "МАЗ-54327 седельный тягач (1988-1999)",
    ("nash-avtoprom.catalogue", "article:H796"): "МАЗ-6422 седельный тягач (1981-1985)",
    ("nash-avtoprom.catalogue", "article:H7970"): "МАЗ-64227 седельный тягач (1985-1988)",
    ("nash-avtoprom.catalogue", "article:H7980"): "МАЗ-64221 седельный тягач (1989-1991)",
    ("nash-avtoprom.catalogue", "article:H7990"): "МАЗ-64224 седельный тягач (с 1989)",
    (
        "nash-avtoprom.catalogue",
        "article:H975",
    ): "МАЗ-511 опытный самосвал с двусторонней боковой разгрузкой (1962)",
    (
        "nash-avtoprom.catalogue",
        "article:H976",
    ): "МАЗ-511Б опытный самосвал с двусторонней боковой разгрузкой",
    (
        "nash-avtoprom.catalogue",
        "article:H977",
    ): "МАЗ-511А опытный самосвал с двусторонней боковой разгрузкой (1970)",
    (
        "nash-avtoprom.catalogue",
        "article:H978",
    ): "МАЗ-5111 опытный самосвал с двусторонней боковой разгрузкой",
    ("nash-avtoprom.catalogue", "article:H990"): "МАЗ-515 опытный седельный тягач 6×4 (1965)",
    ("nash-avtoprom.catalogue", "article:H991"): "МАЗ-504 опытный седельный тягач (1963)",
    (
        "nash-avtoprom.catalogue",
        "article:H980",
    ): "МАЗ-503Б опытный самосвал с прямобортным кузовом (1963)",
    (
        "nash-avtoprom.catalogue",
        "article:H981",
    ): "МАЗ-503 опытный самосвал с ковшовым кузовом (1963)",
    ("nash-avtoprom.catalogue", "article:H982"): "МАЗ-510 опытный одноместный самосвал (1962)",
    ("nash-avtoprom.catalogue", "article:H983"): "МАЗ-510Б опытный одноместный самосвал (1962)",
    ("nash-avtoprom.catalogue", "article:H716"): "МАЗ-509П полноприводный лесовоз (1965-1969)",
    ("nash-avtoprom.catalogue", "article:H719"): "МАЗ-5431 полноприводный седельный тягач 4×4",
    (
        "nash-avtoprom.catalogue",
        "article:H720",
    ): "МАЗ-520 опытный седельный тягач 6×2 с двумя управляемыми осями (1965)",
    ("nash-avtoprom.catalogue", "article:H969"): "МАЗ-500Ш АЦПТ-5,6 молоковоз (1965-1970)",
    (
        "nash-avtoprom.catalogue",
        "article:H970",
    ): "МАЗ-500А АЦПТ-5,6 молоковоз, переходное исполнение",
    # P101B is explicitly the second-series GAZ-21I. A third-series 37-bar
    # "whalebone" grille is not interchangeable with its 16-slot fascia.
    (
        "nash-avtoprom.catalogue",
        "article:P101B",
    ): "ГАЗ-21И Волга второй серии с решёткой «акулья пасть» (1958–1962), светло-зелёная",
    ("nash-avtoprom.catalogue", "article:H151A"): "КИМ-10-50 двухдверный седан, белый",
    ("nash-avtoprom.catalogue", "article:H151B"): "КИМ-10-50 двухдверный седан, серый",
    ("nash-avtoprom.catalogue", "article:H151C"): "КИМ-10-50 двухдверный седан, голубой",
    ("nash-avtoprom.catalogue", "article:H151D"): "КИМ-10-50 двухдверный седан, красный",
    (
        "nash-avtoprom.catalogue",
        "article:H152A",
    ): "КИМ-10-51 двухдверный открытый фаэтон со сложенным тентом, серый",
    (
        "nash-avtoprom.catalogue",
        "article:H152B",
    ): "КИМ-10-51 двухдверный открытый фаэтон со сложенным тентом, голубой",
    (
        "nash-avtoprom.catalogue",
        "article:H152C",
    ): "КИМ-10-51 двухдверный открытый фаэтон со сложенным тентом, красный",
    (
        "nash-avtoprom.catalogue",
        "article:H152D",
    ): "КИМ-10-51 двухдверный открытый фаэтон со сложенным тентом, горчичный",
    # H365 is visibly an open four-door phaeton with the hood folded behind the
    # rear seat. It must not collapse into a closed GAZ-61 sedan family asset.
    (
        "nash-avtoprom.catalogue",
        "article:H365",
    ): "ГАЗ-61 ранний полноприводный открытый фаэтон 4×4, зелёный",
    # NAP labels H362b as GAZ-61-72. The exact miniature is a distinct closed
    # sedan with an external spare on the left front wing. The historical
    # designation remains insufficiently corroborated, so preserve the release
    # identity rather than silently merging it with GAZ-61-73.
    (
        "nash-avtoprom.catalogue",
        "article:H362b",
    ): "ГАЗ-61-72 закрытый седан с запасным колесом на переднем крыле, чёрный",
    # NAP prints these suffixes without a separator.  Preserve their dated
    # 4020/4023 release identities because fascia details evolved during the
    # 1990s even though the short 4x2 chassis and tipper family stayed related.
    (
        "nash-avtoprom.catalogue",
        "article:H7070",
    ): "МАЗ-5551-4020 самосвал (1996–1999), серая кабина/синий округло-рёберный кузов",
    (
        "nash-avtoprom.catalogue",
        "article:H708",
    ): "МАЗ-5551-4023 самосвал (1997–1999), красная кабина/оранжевый округло-рёберный кузов",
    # H364b is the exact black/canvas execution of the two-example 1940
    # all-wheel-drive experimental pickup, not the rear-wheel-drive GAZ-11-415.
    ("nash-avtoprom.catalogue", "article:H364b"): "ГАЗ-61-415 опытный пикап 4×4 с тентом (1940)",
    # H751A represents the documented purpose-built M1 taxi prototype with a
    # TAXI roof lamp, left-front-fender spare and rear luggage rack.
    ("nash-avtoprom.catalogue", "article:H751A"): "ГАЗ-М1 опытный такси (1936)",
    # H765 is the red, race-marked MAZ-516 used in the 1971 film «Мировой
    # парень» and represented by NAP as its Leipziger Messe/Sovtransavto
    # exhibition execution. The markings are identity-defining here.
    ("nash-avtoprom.catalogue", "article:H765"): "МАЗ-516 «Мировой парень» Leipziger Messe (1971)",
    # H718 is the same 1962 all-wheel-drive hydraulic tractor represented by
    # H717.  The slash title records its functional relationship with the
    # later 504G dump-semitrailer tractor; the release still depicts the
    # long-wheelbase 4x4 508V with the hydraulic oil tank behind the cab.
    ("nash-avtoprom.catalogue", "article:H718"): "МАЗ-508В полноприводный седельный тягач (1962)",
    # The two H752 colourways depict the same closed GAZ-A-based specialised
    # taxi.  Contemporary naming alternates between Model 3 and Model 6; the
    # taxi-specific historical designation is retained instead of resolving
    # the paint variants as a generic GAZ-A.
    ("nash-avtoprom.catalogue", "article:H752A"): "ГАЗ-3 специализированное такси",
    ("nash-avtoprom.catalogue", "article:H752B"): "ГАЗ-3 специализированное такси",
    # The exact H753 miniature exaggerates the cargo canopy.  Period accounts
    # and photographs identify the intended vehicle as one of the two 1933
    # experimental GAZ-AAA trucks in the Moscow-Karakum-Moscow run.
    (
        "nash-avtoprom.catalogue",
        "article:H753",
    ): "ГАЗ-ААА опытный участник Каракумского пробега (1933)",
    # H7660 differs from the already published H2930 only by an uncorroborated
    # exhibition/export paint treatment.  Avtoexport paint is non-structural,
    # so the historically valid 516A prototype is reused without copying the
    # miniature livery.
    ("nash-avtoprom.catalogue", "article:H7660"): "МАЗ-516А бортовой 6×2 с подъёмной осью",
    # NAP H748 is printed as EOV-4422, but the exact release geometry and
    # independent full-size records correspond to EOV-4421MU on KrAZ-6322.
    # Preserve the catalogue discrepancy in the dossier rather than inventing
    # an unsupported 4422/6322 combination.
    ("nash-avtoprom.catalogue", "article:H748"): "КрАЗ-6322 экскаватор ЭОВ-4421МУ",
    # The 6.2 m³ food tanker is historically documented on MAZ-5335.  NAP uses
    # the special-chassis index 5334, while its miniature shows the same 5335-
    # generation cab.  Resolve to the supportable full-size vehicle.
    ("nash-avtoprom.catalogue", "article:H974"): "МАЗ-5335 АЦПТ-6,2 молоковоз",
    # Final owner-assisted closure keeps the source-release captions in
    # provenance while attaching each item to the strongest supportable real
    # prototype.  H721/H722/H916/H986 are deliberately family fallbacks;
    # they must not be presented as exact proof of the miniature's caption.
    ("nash-avtoprom.catalogue", "article:H7050"): "МАЗ-555102 самосвал",
    (
        "nash-avtoprom.catalogue",
        "article:H721",
    ): "МАЗ-503 опытный самосвал с ковшовым кузовом (1963)",
    (
        "nash-avtoprom.catalogue",
        "article:H722",
    ): "МАЗ-503Б опытный самосвал с прямобортным кузовом (1963)",
    ("nash-avtoprom.catalogue", "article:H916"): "ЗиС-5 АЦ «Молоко»",
    ("nash-avtoprom.catalogue", "article:H971"): "МАЗ-500Ш АЦПТ-5,6 молоковоз (1965-1970)",
    ("nash-avtoprom.catalogue", "article:H972"): "АЦПТ-6",
    (
        "nash-avtoprom.catalogue",
        "article:H986",
    ): "МАЗ-503 опытный самосвал с ковшовым кузовом (1963)",
    ("nash-avtoprom.catalogue", "article:H200"): "МАЗ-514Б бортовой с тентом (1974)",
    ("nash-avtoprom.catalogue", "article:H216"): "МАЗ-514Б бортовой с тентом, релиз «Совтрансавто»",
    ("nash-avtoprom.catalogue", "article:H229"): "УралЗИС-5М бортовой",
    (
        "nash-avtoprom.catalogue",
        "article:P103A",
    ): "ГАЗ-22 «Волга» грузопассажирский универсал третьей серии, слоновая кость",
    (
        "nash-avtoprom.catalogue",
        "article:P109A",
    ): "ГАЗ-М20 «Победа» гражданский седан, бежевый",
    (
        "nash-avtoprom.catalogue",
        "article:P109B",
    ): "ГАЗ-М20 «Победа» гражданский седан, тёмно-синий",
    (
        "nash-avtoprom.catalogue",
        "article:P102B",
    ): "ГАЗ-3110 «Волга» ранний седан, синий",
    ("nash-avtoprom.catalogue", "article:H351A"): "ГАЗ-64",
    ("nash-avtoprom.catalogue", "article:H351B"): "ГАЗ-64",
    ("nash-avtoprom.catalogue", "article:H351C"): "ГАЗ-64",
    ("nash-avtoprom.catalogue", "article:H3520"): "ГАЗ-64 военный",
    ("nash-avtoprom.catalogue", "article:H3521"): "ГАЗ-64 военный",
    ("nash-avtoprom.catalogue", "article:H358A"): "ГАЗ-61-40 с тентом",
    ("nash-avtoprom.catalogue", "article:H358B"): "ГАЗ-61-40 с тентом",
    ("nash-avtoprom.catalogue", "article:H359"): "ГАЗ-61-417 без тента",
}

# These keys are the already materialized illustration targets selected by the
# closed factory. Exact release identity now protects them from the legacy
# title-only resolver without scheduling replacement media work.
_VERIFIED_SOURCE_RELEASE_TARGET_KEYS: dict[tuple[str, str], str] = {
    # Prototype-representative owner decisions deliberately ignore ordinary
    # miniature paint and manufacturer differences. The bounded target keys
    # still prevent rally, later-fascia and service releases from joining.
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A2",
    ): "resolved:moskvich-412-civilian-a2-al46:owner-v1",
    (
        "deagostini.autolegends-ussr",
        "main:46",
    ): "resolved:moskvich-412-civilian-a2-al46:owner-v1",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A3",
    ): "resolved:saratov-moskvich-426-a3:owner-v1",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A4",
    ): "resolved:saratov-moskvich-427-a4:owner-v1",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A5",
    ): "resolved:saratov-moskvich-433-a5:owner-v1",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A6",
    ): "resolved:saratov-moskvich-434-a6:owner-v1",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A7",
    ): "resolved:saratov-moskvich-403-a7:owner-v1",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A8",
    ): "resolved:moskvich-412-patrulnyi-avtomobil-gai-sssr:7815ab456c",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A9",
    ): "resolved:vaz-2101-civilian-a9-al25:owner-v1",
    (
        "deagostini.autolegends-ussr",
        "main:25",
    ): "resolved:vaz-2101-civilian-a9-al25:owner-v1",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A11",
    ): "resolved:saratov-vaz-2102-a11:owner-v1",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A12",
    ): "resolved:saratov-izh-2125-a12:owner-v1",
    ("saratov.project-curated-workbook", "saratov:numbered:A13"): "gaz-24-02",
    ("deagostini.autolegends-ussr", "main:71"): "gaz-24-02",
    ("saratov.project-curated-workbook", "saratov:numbered:A14"): "gaz-24",
    ("deagostini.autolegends-ussr", "main:9"): "gaz-24",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A15",
    ): "resolved:saratov-gaz-13-a15:owner-v1",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A17",
    ): "resolved:vaz-2101-patrulnyi-avtomobil-gai-sssr:8217e77b1f",
    (
        "deagostini.car-in-service",
        "main:18",
    ): "resolved:vaz-2101-patrulnyi-avtomobil-gai-sssr:8217e77b1f",
    ("saratov.project-curated-workbook", "saratov:numbered:A18"): "raf-2203",
    ("deagostini.autolegends-ussr", "main:26"): "raf-2203",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A20",
    ): "resolved:saratov-vaz-2121-a20:owner-v1",
    # These Saratov releases and their DeAgostini Cars in Service
    # counterparts already share one exact, release-specific closed-factory
    # target. Pin the materialized identity so a future bounded planner does
    # not fork the append-only history merely because the curated wording is
    # more detailed.
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A21",
    ): "resolved:raf-2907-soprovozhdenie-olimpiiskogo-ognya:795800f93f",
    (
        "deagostini.car-in-service",
        "main:33",
    ): "resolved:raf-2907-soprovozhdenie-olimpiiskogo-ognya:795800f93f",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A23",
    ): "resolved:gaz-24-02-aeroflot-eskort-aerodromnyi:cd43890109",
    (
        "deagostini.car-in-service",
        "main:21",
    ): "resolved:gaz-24-02-aeroflot-eskort-aerodromnyi:cd43890109",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A24",
    ): "resolved:gaz-2403-skoraya-pomoshch:9c16a449ab",
    (
        "deagostini.car-in-service",
        "main:15",
    ): "resolved:gaz-2403-skoraya-pomoshch:9c16a449ab",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A26",
    ): "resolved:gaz-24-patrulnyi-avtomobil-gai-sssr:701748b6f7",
    (
        "deagostini.autolegends-ussr",
        "special:police:1",
    ): "resolved:gaz-24-patrulnyi-avtomobil-gai-sssr:701748b6f7",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A27",
    ): "resolved:raf-22031-skoraya-pomoshch:bec770ada6",
    (
        "deagostini.car-in-service",
        "main:61",
    ): "resolved:raf-22031-skoraya-pomoshch:bec770ada6",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A25",
    ): "resolved:p1-raf22033-gai:00423b2733",
    (
        "deagostini.car-in-service",
        "main:25",
    ): "resolved:p1-raf22033-gai:00423b2733",
    # The key is an opaque, already-materialized closed-factory identity.  Its
    # historical ``s24-40`` slug is retained so the factual C24/35 correction
    # does not fork the append-only job/media history for A32.
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A32",
    ): "resolved:russo-balt-s24-40-limuzin:6281a1eee8",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A31",
    ): "resolved:saratov-zil-117-a31:owner-v1",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A34",
    ): "resolved:saratov-uaz-469-a34:owner-v1",
    # Preserve already materialized closed-factory targets where the legacy
    # key is still exact for this source release. Other wave-2 identities use
    # fresh source-release-derived keys so civilian, service and body variants
    # cannot silently collapse back together.
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A42",
    ): "resolved:zil-115-zil-4104-seriinyi-limuzin:ba5ad6c729",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:vaz-2108",
    ): "resolved:saratov-vaz-2108-unnumbered:owner-v1",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:vaz-2109",
    ): "resolved:saratov-vaz-2109-unnumbered:owner-v1",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:vaz-21213",
    ): "resolved:saratov-vaz-21213-unnumbered:owner-v1",
    # Remaining checksum-pinned members of the completed 52-record Saratov
    # cohort. Keeping every source identity explicit prevents a later planner
    # from folding the historical lineage back into generic targets.
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A1",
    ): "resolved:moskvich-408-rannii-dvukhfarnyi-vishnevo-krasnyi-1964-1969:2ca5a8b72d",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A10",
    ): "resolved:izh-moskvich-412-s-izhevskoi-perednei-oblitsovkoi:bc228713a1",
    ("saratov.project-curated-workbook", "saratov:numbered:A16"): "zaz-968",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A19",
    ): "resolved:moskvich-pikap-saratovskoi-konfiguratsii:72d0624825",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A22",
    ): "resolved:russo-balt-s24-40-torpedo:c7dfe4bb8d",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A35",
    ): "resolved:russo-balt-s24-30-landole:72b06030d8",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A36",
    ): "resolved:russo-balt-s24-30-dubl-faeton:2da6b6406f",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A37",
    ): "resolved:russo-balt-s24-40-limuzin-berlin:5eac9ca8ad",
    ("saratov.project-curated-workbook", "saratov:numbered:A38"): "gaz-3102",
    ("saratov.project-curated-workbook", "saratov:numbered:A39"): "vaz-2105",
    ("saratov.project-curated-workbook", "saratov:numbered:A40"): "vaz-2107",
    (
        "saratov.project-curated-workbook",
        "saratov:numbered:A41",
    ): "resolved:uaz-452v-rannii-passazhirskii-mikroavtobus:eec0970539",
    ("saratov.project-curated-workbook", "saratov:unnumbered:vaz-21099"): "vaz-21099",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:vaz-2110",
    ): "resolved:vaz-2110-seriinyi-sedan:0236ee59d0",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:moskvich-2141",
    ): "moskvich-2141",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:gaz-a",
    ): "resolved:gaz-a-seriinyi-faeton:ac9e16867b",
    ("saratov.project-curated-workbook", "saratov:unnumbered:vaz-2112"): "vaz-2112",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:fvk-2302-bizon",
    ): "resolved:fvk-2302-bizon-pikap:96ce07b4a8",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:gaz-32213",
    ): "resolved:gaz-32213-gazel-rannego-vypuska-passazhirskii-mikroavtobus:d98e7358ef",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:gaz-32214-ambulance",
    ): "resolved:gaz-32214-gazel-rannego-vypuska-skoraya-pomoshch:a6b27f7d3e",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:gaz-2705-van",
    ): "resolved:gaz-2705-gazelle:2a1bcf3788",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:gaz-3302-combi",
    ): "resolved:gaz-3302-gazel-kombi-rannego-vypuska:b6b80959ef",
    (
        "saratov.project-curated-workbook",
        "saratov:unnumbered:disa-2952-01-bastion",
    ): "resolved:disa-2952-01-bastion-bronirovannyi-avtomobil:6f74a11d15",
}

_VERIFIED_SOURCE_RELEASE_GRANULARITIES: dict[tuple[str, str], str] = {
    # Owner-authorized, historically honest fallback decisions. These values
    # are item-plan granularity, not claims that the source caption is exact.
    ("nash-avtoprom.catalogue", "article:H721"): "vehicle_family",
    ("nash-avtoprom.catalogue", "article:H722"): "vehicle_family",
    ("nash-avtoprom.catalogue", "article:H916"): "vehicle_family",
    ("nash-avtoprom.catalogue", "article:H971"): "base_vehicle",
    ("nash-avtoprom.catalogue", "article:H986"): "vehicle_family",
    ("saratov.project-curated-workbook", "saratov:numbered:A2"): "base_vehicle",
    ("saratov.project-curated-workbook", "saratov:numbered:A13"): "vehicle_family",
}

_COUNTRY_OR_PERIOD = re.compile(
    r"(?:19|20)\d{2}|(?:19|20)\d{2}\s*[-–—]\s*(?:19|20)?\d{2}|"
    r"alemania|checoslovaquia|polonia|rumania|yugoslavia|usa|ussr|urss|rusia|"
    r"ссср|россия|германия|польша|румыния|чехословакия|югославия",
    re.IGNORECASE,
)
_TERMINAL_PARENTHETICAL = re.compile(r"\s*\(([^()]*)\)\s*$")
_EDITION_SUFFIX = re.compile(r"\s*\((?:l\.?e\.?|лимит)[^)]*\)\s*$", re.IGNORECASE)
_TRAILING_YEAR = re.compile(
    r"(?:\s*[,;]\s*|\s+)\[?(?:19|20)\d{2}\s*(?:г\.?\s*(?:в\.?)?)?\]?\.?\s*$",
    re.IGNORECASE,
)
_COLOUR_WORDS = (
    "бел",
    "ч[её]рн",
    "красн",
    "син",
    "зел[её]н",
    "ж[её]лт",
    "голуб",
    "сер",
    "беж",
    "хаки",
    "оранж",
    "бирюз",
    "коричнев",
    "серебрист",
    "золотист",
    "слоновая кость",
    "песочн",
    "бордов",
    "вишн[её]в",
    "горчичн",
    "оливков",
    "салатов",
    "молочн",
    "кремов",
)
_COLOUR_SUFFIX = re.compile(
    rf"(?:\s+[-–—;/]\s*|,\s*|\s+\bцвет\b\s*)"
    rf"(?=[^\n]*(?:{'|'.join(_COLOUR_WORDS)}))[^\n]*$",
    re.IGNORECASE,
)
_NON_IDENTITY_SCALE = re.compile(r"\s*\(?\s*1\s*:\s*4[23]\s*\)?\s*$", re.IGNORECASE)
_LOW_INFORMATION = re.compile(
    r"^(?:модель|model|самосвал|седельный тягач|cедельный тягач|автоцистерна|"
    r"прицеп|п/прицеп|полуприцеп|шасси)\b",
    re.IGNORECASE,
)
_MODEL_TOKEN = re.compile(
    r"(?<!\w)[A-Za-zА-Яа-яЁёŠšŽžČč][\wА-Яа-яЁёŠšŽžČč.-]*[ -]?\d",
    re.IGNORECASE,
)
_NAMED_MAKE = re.compile(
    r"^(?:lada|audi|bmw|fiat|fso|ford|jeep|mercedes|multicar|opel|rocar|saab|"
    r"skoda|škoda|tarpan|tatra|trabant|wartburg|warszawa|zastava|zaz|zastawa|zuk|"
    r"aro|амо|белаз|газ|ваз|заз|иж|каз|кавз|камаз|ким|краз|лаз|лиаз|маз|ммз|"
    r"моаз|москвич|нефаз|паз|раф|саз|уаз|урал|яаз|зил|зис)\b",
    re.IGNORECASE,
)

_MAKER_ALIASES = (
    (re.compile(r"\b(?:moskvich|moskvitch|москвич|азлк)\b", re.IGNORECASE), "moskvich"),
    (re.compile(r"\b(?:izh|иж)\b", re.IGNORECASE), "izh"),
    (re.compile(r"\b(?:vaz|lada|ваз|лада)\b", re.IGNORECASE), "vaz"),
    (re.compile(r"\b(?:gaz|газ)\b", re.IGNORECASE), "gaz"),
    (re.compile(r"\b(?:zil|зил)\b", re.IGNORECASE), "zil"),
    (re.compile(r"\b(?:zis|зис)\b", re.IGNORECASE), "zis"),
    (re.compile(r"\b(?:uaz|уаз)\b", re.IGNORECASE), "uaz"),
    (re.compile(r"\b(?:raf|раф)\b", re.IGNORECASE), "raf"),
    (re.compile(r"\b(?:zaz|заз)\b", re.IGNORECASE), "zaz"),
    (re.compile(r"\b(?:kamaz|камаз)\b", re.IGNORECASE), "kamaz"),
    (re.compile(r"\b(?:kraz|краз)\b", re.IGNORECASE), "kraz"),
    (re.compile(r"\b(?:maz|маз)\b", re.IGNORECASE), "maz"),
)

_TRANSLITERATION = str.maketrans(
    {
        "а": "a",
        "б": "b",
        "в": "v",
        "г": "g",
        "д": "d",
        "е": "e",
        "ё": "e",
        "ж": "zh",
        "з": "z",
        "и": "i",
        "й": "i",
        "к": "k",
        "л": "l",
        "м": "m",
        "н": "n",
        "о": "o",
        "п": "p",
        "р": "r",
        "с": "s",
        "т": "t",
        "у": "u",
        "ф": "f",
        "х": "kh",
        "ц": "ts",
        "ч": "ch",
        "ш": "sh",
        "щ": "shch",
        "ъ": "",
        "ы": "y",
        "ь": "",
        "э": "e",
        "ю": "yu",
        "я": "ya",
    }
)


@dataclass(frozen=True)
class PrototypeResolution:
    prototype_key: str | None
    canonical_name: str | None
    identity_confidence: str | None
    granularity: str | None
    aliases: tuple[str, ...]
    production_period: str | None
    manufacturer: str | None
    model: str | None
    body_type: str | None
    unresolved_reason: str | None
    parser: str


def _display_text(value: str) -> str:
    text = unicodedata.normalize("NFKC", value)
    text = text.replace("–", "-").replace("—", "-")
    text = re.sub(r"\s+", " ", text).strip(" \t\r\n,;.")
    return text


def _strip_context(value: str, *, source_key: str) -> tuple[str, str | None]:
    text = _display_text(value)
    periods: list[str] = []
    while match := _TERMINAL_PARENTHETICAL.search(text):
        context = match.group(1).strip()
        if not _COUNTRY_OR_PERIOD.search(context):
            break
        if re.search(r"(?:19|20)\d{2}", context):
            periods.append(context)
        text = text[: match.start()].rstrip()
    text = _EDITION_SUFFIX.sub("", text).strip()
    text = _NON_IDENTITY_SCALE.sub("", text).strip()
    if match := _TRAILING_YEAR.search(text):
        periods.append(match.group(0).strip(" ,;[]."))
        text = text[: match.start()].rstrip(" ,;.-")
    if source_key == "nash-avtoprom.catalogue":
        text = _COLOUR_SUFFIX.sub("", text).rstrip(" ,;.-")
    return _display_text(text), "; ".join(reversed(periods)) or None


def _identity_signature(value: str) -> str:
    signature = unicodedata.normalize("NFKC", value).casefold().replace("ё", "е")
    for pattern, replacement in _MAKER_ALIASES:
        signature = pattern.sub(replacement, signature)
    signature = signature.translate(_TRANSLITERATION)
    signature = re.sub(r"[\"'«»“”„]", " ", signature)
    signature = re.sub(r"(?<=\w)[ _]+(?=\d)", "-", signature)
    signature = re.sub(r"[^a-z0-9]+", "-", signature)
    signature = re.sub(r"^m-21(?=-|$)", "gaz-21", signature)
    signature = re.sub(r"^gaz-m21(?=-|$)", "gaz-21", signature)
    # A factory/model identity does not change merely because the well-known
    # model-family name is present. Keep subsequent execution terms (for
    # example, "rally") so genuinely different represented prototypes remain
    # distinct.
    signature = re.sub(r"^(gaz-\d+)-volga(?=-|$)", r"\1", signature)
    return signature.strip("-")


def _stable_key(canonical_name: str) -> str:
    signature = _identity_signature(canonical_name)
    digest = hashlib.sha256(signature.encode("utf-8")).hexdigest()[:10]
    readable = signature[:138].rstrip("-") or "vehicle"
    return f"resolved:{readable}:{digest}"


def _aliases(original: str, canonical: str) -> tuple[str, ...]:
    values = [original, canonical]
    punctuation = re.sub(r"(?<=\w)[ -](?=\d)", "-", canonical)
    values.extend([punctuation, punctuation.replace("-", " ")])
    transliterated = _identity_signature(canonical).replace("-", " ")
    if transliterated:
        values.append(transliterated)
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        clean = _display_text(value)
        normalized = normalize_catalogue_name(clean, maximum_length=500)[1]
        if clean and normalized not in seen:
            seen.add(normalized)
            result.append(clean)
    return tuple(result)


def _decompose(canonical: str) -> tuple[str, str, str]:
    first = re.split(r"[\s-]", canonical, maxsplit=1)[0]
    model_match = _MODEL_TOKEN.search(canonical)
    model = model_match.group(0) if model_match else canonical
    body_terms = (
        ("самосвал", "dump truck"),
        ("тягач", "tractor truck"),
        ("автоцистерн", "tank truck"),
        ("цистерн", "tank truck"),
        ("пожар", "fire appliance"),
        ("скор", "ambulance"),
        ("санитар", "ambulance"),
        ("фургон", "van"),
        ("пикап", "pickup"),
        ("pick-up", "pickup"),
        ("бортов", "flatbed truck"),
        ("автобус", "bus"),
        ("троллейбус", "trolleybus"),
        ("универсал", "station wagon"),
        ("кабриолет", "convertible"),
        ("фаэтон", "phaeton"),
        ("купе", "coupe"),
    )
    normalized = canonical.casefold().replace("ё", "е")
    body_type = next(
        (label for token, label in body_terms if token in normalized), "vehicle exterior"
    )
    return first[:120], model[:80], body_type


def resolve_source_title(
    *,
    source_key: str | None,
    name: str,
    prototype_model: str | None = None,
    source_record_key: str | None = None,
) -> PrototypeResolution:
    """Resolve only an explicit vehicle identity retained by a supported source."""

    parser = f"source-title-v1:{source_key or 'missing'}"
    if source_key not in SUPPORTED_SOURCE_KEYS:
        return PrototypeResolution(
            prototype_key=None,
            canonical_name=None,
            identity_confidence=None,
            granularity=None,
            aliases=(),
            production_period=None,
            manufacturer=None,
            model=None,
            body_type=None,
            unresolved_reason="unsupported_source_family",
            parser=parser,
        )
    release_identity = _VERIFIED_SOURCE_RELEASE_IDENTITIES.get(
        (source_key, source_record_key or "")
    )
    if release_identity is not None:
        original = _display_text(" ".join(filter(None, [name, prototype_model])))
        manufacturer, model, body_type = _decompose(release_identity)
        release_granularity = _VERIFIED_SOURCE_RELEASE_GRANULARITIES.get(
            (source_key, source_record_key or ""), "exact_modification"
        )
        return PrototypeResolution(
            prototype_key=_VERIFIED_SOURCE_RELEASE_TARGET_KEYS.get(
                (source_key, source_record_key or ""), _stable_key(release_identity)
            ),
            canonical_name=release_identity,
            identity_confidence="high",
            granularity=release_granularity,
            aliases=_aliases(original, release_identity),
            production_period=None,
            manufacturer=manufacturer,
            model=model,
            body_type=body_type,
            unresolved_reason=None,
            parser=f"source-release-index-v1:{source_key}",
        )
    original = _display_text(" ".join(filter(None, [name, prototype_model])))
    canonical, period = _strip_context(original, source_key=source_key)
    if len(canonical) < 3 or not re.search(r"[A-Za-zА-Яа-яЁёŠšŽžČč]", canonical):
        reason = "source_title_lacks_prototype_detail"
    elif source_key == "nash-avtoprom.catalogue" and _LOW_INFORMATION.match(canonical):
        reason = "ambiguous_chassis_or_body_designation"
    elif source_key == "nash-avtoprom.catalogue" and not (
        _MODEL_TOKEN.search(canonical) or _NAMED_MAKE.search(canonical)
    ):
        reason = "source_title_lacks_explicit_manufacturer_or_model"
    else:
        reason = None
    if reason is not None:
        return PrototypeResolution(
            prototype_key=None,
            canonical_name=canonical or None,
            identity_confidence=None,
            granularity=None,
            aliases=(),
            production_period=period,
            manufacturer=None,
            model=None,
            body_type=None,
            unresolved_reason=reason,
            parser=parser,
        )
    manufacturer, model, body_type = _decompose(canonical)
    return PrototypeResolution(
        prototype_key=_stable_key(canonical),
        canonical_name=canonical,
        identity_confidence="high",
        granularity="exact_modification",
        aliases=_aliases(original, canonical),
        production_period=period,
        manufacturer=manufacturer,
        model=model,
        body_type=body_type,
        unresolved_reason=None,
        parser=parser,
    )
