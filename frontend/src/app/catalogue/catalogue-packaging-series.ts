import type { BoxEdition } from './catalogue-packaging-data';

import { saratovPackagingIds } from './catalogue-packaging-ids';

export { saratovPackagingIds };

type Key = keyof typeof saratovPackagingIds;
type Text = readonly [string, string];
interface Variant {
  label: Text;
  key: string;
  frontOnly?: boolean;
  secondCaption?: Text;
  back?: string;
}
interface Chapter {
  period: string | Text;
  title: Text;
  body: Text;
  pictures: Variant[];
  caption?: Text;
  artCaption?: Text;
  windowFirst?: boolean;
}
const box = (key: string, label: Text = ['', ''], back?: string): Variant => ({ key, label, back });
const front = (key: string, label: Text = ['', '']): Variant => ({ key, label, frontOnly: true });
function chapter(period: string | Text, title: Text, body: Text, ...pictures: Variant[]): Chapter {
  return { period, title, body, pictures };
}
const early = ['1976 — весна 1977 года', '1976 – spring 1977'] as const;
const late = ['С конца 1970-х годов', 'From the late 1970s'] as const;
const russia = ['Российские выпуски', 'Russian production'] as const;
const neo = chapter(
  ['С весны 1977 года', 'From spring 1977'],
  ['Красная коробка NOVOEXPORT', 'The red NOVOEXPORT box'],
  [
    'На обороте две фотографии. Слева — красный универсал у реки, справа — женщина в платье с кружевным воротником за столом с моделями. На торцах перечислены разные «Москвичи» и «Ижи». Какую модель упаковали в коробку, подсказывает штамп на клапане.',
    'Two photographs fill the back. A red estate by the river is on the left. On the right, a woman in a lace-collared dress sits at a table covered with model cars. The ends list several Moskvich and Izh models. A stamp on the flap identifies the one inside.',
  ],
  box('novoexport'),
);
export const jubilee = chapter(
  '1977–1978',
  ['60 лет Октябрьской революции', '60 years since the October Revolution'],
  [
    'На одном торце юбилейной коробки стоит 1917, на другом — 1977. Под окном на оранжевом фоне напечатано «Автомобили СССР». На обороте рядом со старинным открытым автомобилем нарисованы «Победа» и красные «Жигули».',
    'The anniversary carton has 1917 on one end and 1977 on the other. The orange panel below the window reads “Автомобили СССР”. On the back, an early open car appears alongside a Pobeda and a red Zhiguli.',
  ],
  box('jubilee'),
);
export const elers: Chapter = {
  ...chapter(
    ['1982 и 1988–1989 годы', '1982 and 1988–1989'],
    ['Экспортный блистер ELERS', 'The ELERS export blister'],
    [
      'У блистера голубая картонная основа с тремя прорезями для подвеса. Под крупной надписью LADA · ELITE VOLGA модель закрепляли в прозрачном футляре. У сохранившихся блистеров оборот светлый, без рисунка. Две скобы стоят вертикально по бокам, третья — внизу поперёк. Дату и клеймо ставили внутри сгиба.',
      'The blue backing card has three hanging slots. A clear plastic case held the model below the large LADA · ELITE VOLGA lettering. Surviving packs have plain light backs with two vertical staples at the sides and one horizontal staple at the bottom. The date and inspection stamp are inside the fold.',
    ],
    box('elers'),
  ),
  windowFirst: true,
  artCaption: ['Картонный задник и скобы', 'Card backing and staples'],
  caption: ['Блистер со стороны футляра', 'Front of the blister pack'],
};
const rainbow = chapter(
  late,
  ['«Радуга»', 'The “Rainbow” box'],
  [
    'Цветные полосы огибают окно и надпись MOSKVITCH. На обороте соседствуют зимний и летний пейзажи. В «Радугу» укладывали и седаны, и универсалы, и фургоны. На клапане у обычных моделей встречается артикул 51Д, у машин с тампопечатью — 96Д.',
    'Coloured stripes frame the window and the MOSKVITCH name. Winter and summer scenes share the back. The Rainbow carton housed saloons, estates and vans. Flaps often carry 51Д for standard models and 96Д for pad-printed ones.',
  ],
  box('rainbow'),
);
const games = chapter(
  ['Около 1978–1981 годов', 'Around 1978–1981'],
  ['К московской Олимпиаде', 'The Moscow Olympics'],
  [
    'За окном оранжево-белой коробки виден жёлтый вкладыш. Под окном на чёрной полосе напечатано «Автомобили СССР», на торце — эмблема московской Олимпиады. В таких коробках продавали и седаны, и универсалы.',
    'A yellow insert shows through the window of the orange and white carton. A black band below the window reads “Автомобили СССР”, and the Moscow Olympics emblem appears on the end. Saloons and estates shared this design.',
  ],
  box('olympic'),
);
function punched(n: string, place: Text): Chapter {
  return {
    ...chapter(
      ['Около 1975–1976 годов', 'Around 1975–1976'],
      ['«Дырчатая» коробка', 'The punched carton'],
      [
        'На рисунке перед заводом стоят три машины. На основании перечислены все шесть моделей семейства. При упаковке нужный номер отмечали дыроколом. ' +
          place[0],
        'Three cars appear outside the factory. The underside lists all six family members. The packer punched a hole by the model number. ' +
          place[1],
      ],
      box('six-' + n, ['', ''], 'six'),
    ),
    caption: ['Пробивка у номера ' + n, 'Punch mark by ' + n],
  };
}
const ladaNeo = chapter(
  ['С весны 1977 года', 'From spring 1977'],
  ['Голубая NOVOEXPORT', 'The blue NOVOEXPORT carton'],
  [
    'Седан и универсал получили общую голубую коробку. На обороте под каждой фотографией стоит свой индекс, а под окном белыми буквами на красной полосе напечатано NOVOEXPORT.',
    'The saloon and estate came to share a blue box. Each photograph on the back has its own model number. White NOVOEXPORT lettering fills the red band below the window.',
  ],
  box('lada-neo'),
);
const lada = chapter(
  late,
  ['Ладьи вокруг окна', 'Lada badges around the window'],
  [
    'На жёлто-синей коробке надпись LADA чередуется с красными ладьями. На обороте крупнее показан жёлтый универсал, сбоку от него — красный седан. В такой упаковке встречаются и гражданские, и служебные «Жигули».',
    'Red boat badges alternate with the LADA name around the blue and yellow window. A yellow estate and a smaller red saloon appear on the back. Both civilian and service cars came in this design.',
  ],
  box('lada'),
);
const skif = chapter(
  ['С начала 1980-х годов', 'From the early 1980s'],
  ['«Нива» со «Скифом»', 'The Niva and Skif set'],
  [
    'В длинной жёлтой коробке у «Нивы» и прицепа общее окно. В экспортных комплектах над капотом иногда видна поролоновая вставка, а над крышкой «Скифа» — картонная с треугольником из красных точек. У коробки с надписью «Лада 2121» слева стоит флаг СССР. На клапанах двух таких коробок читаются штампы «МАР 1991» и «МАР 1992». По одному флажку датировать комплект нельзя. У другого варианта над окном осталось короткое «Лада», слева стоит «Сделано в России». На тёмном обороте в две строки набраны названия «Нива» и «Скиф».',
    'One long window frames both the Niva and the trailer. Some export sets have a foam pad above the bonnet and a card spacer with a triangle of red dots above the trailer lid. The “Лада 2121” box has a Soviet flag on the left. Two examples have flaps stamped March 1991 and March 1992. The flag alone cannot date a set. Another version reads “Лада” above the window and “Сделано в России” to its left. The names “Нива” and “Скиф” fill the dark back panel in two lines.',
  ],
  box('skif', ['Лада 2121', 'Lada 2121']),
  box('skif-ru', ['Лада', 'Lada']),
);
const volgaEarly = chapter(
  ['Около 1978–1979 годов', 'Around 1978–1979'],
  ['Первые «Волги»', 'Early Volga boxes'],
  [
    'Под окном ранней красной коробки крупно напечатано NOVOEXPORT. На обороте две осенние фотографии — с синим универсалом и оранжевым седаном. Такую коробку использовали для обеих «Волг».',
    'The red carton has large NOVOEXPORT lettering beneath the window. Two autumn photographs on the back show a blue estate and an orange saloon. Both Volgas shared this design.',
  ],
  box('volga-neo'),
);
const volga = chapter(
  ['С конца 1970-х годов', 'From the late 1970s'],
  ['«Волга» на чёрной полосе', 'The Volga name on a black band'],
  [
    'У ранней коробки чёрная полоса под окном обведена золотом. На обороте под фотографией универсала напечатано GAZ-24-02, над седаном — GAZ-24. Рядом стоят номера А13 и А14. В середине 1980-х золотая отделка, индексы и номера стали исчезать, а фотографии остались прежними.',
    'A gold line edges the black band on the early box. The back reads GAZ-24-02 below the estate and GAZ-24 above the saloon, with the numbers A13 and A14. From the mid-1980s the gold trim, model names and numbers began to disappear. The two photographs stayed.',
  ],
  box('volga', ['С золотой отделкой', 'Gold trim']),
  box('volga-white', ['Без отделки', 'Plain']),
);
const volgaSlots = chapter(
  ['С начала 1980-х годов', 'From the early 1980s'],
  ['Вкладыш с прорезями', 'The slotted insert'],
  [
    'В картонном вкладыше сделали четыре прорези под колёса. Такой вкладыш встречается и в коробках с золотой отделкой, и в более поздних без неё. У российских выпусков сверху вместо MADE IN U.S.S.R. появилась надпись «Сделано в России».',
    'Four slots in the cardboard insert held the wheels in place. Both the gold-trimmed and later plain cartons came with this insert. Russian printings replaced MADE IN U.S.S.R. on the top with «Сделано в России».',
  ],
  box('volga-slots', ['С золотой отделкой', 'Gold trim'], 'volga'),
  box('volga-slots-white', ['Без отделки', 'Plain'], 'volga-white'),
  box('volga-slots-russia', ['Сделано в России', 'Made in Russia'], 'volga-white'),
);
const volgaRu = chapter(
  ['Около 1993–1994 годов', 'Around 1993–1994'],
  ['«Автомобили России»', '“Cars of Russia”'],
  [
    'Известны красная, синяя и сине-фиолетовая коробки. Последние две легче различить, если поставить их рядом. Под окном написано «Автомобили России». Вместо эмблемы ГАЗа на торце перечислены VOLGA, LADA и MOSKVICH. На обороте три фотографии в белых рамках, средняя лежит наискосок.',
    'Red, blue and blue-violet examples are known. The latter two are easiest to tell apart side by side. “Автомобили России” runs below the window. VOLGA, LADA and MOSKVICH replace the GAZ emblem on the end panel. The middle of three white-bordered photographs on the back is set at an angle.',
  ],
  box('volga-ru', ['Красная', 'Red']),
  box('volga-ru-blue', ['Синяя', 'Blue']),
  box('volga-ru-violet', ['Сине-фиолетовая', 'Blue-violet']),
);
const raf = chapter(
  ['1980-е годы', '1980s'],
  ['Полосатая коробка RAF', 'The striped RAF box'],
  [
    'На жёлтых торцах издалека видны три белые буквы RAF на чёрном поле. Разноцветные полосы переходят с торца на длинные стороны. На обороте слева помещена фотография жёлто-белого микроавтобуса, справа — крупная надпись RAF и обозначение масштаба 1:43. В этой узкой коробке уже нет глубокого ложемента ранних выпусков.',
    'Bold white RAF lettering stands out on black panels at the ends. Stripes wrap around the yellow carton. On the back, a photograph of a yellow and white minibus appears on the left, with the RAF logo and 1:43 scale on the right. This narrower box dispenses with the deep tray used on early releases.',
  ],
  box('raf'),
);
const rbRed = chapter(
  ['1978 — примерно середина 1983 года', '1978 – about mid-1983'],
  ['Красная коробка с портретом', 'The red portrait box'],
  [
    'Слева на обороте девушка рассматривает миниатюру. Справа под лентой с названием Русско-Балтийского завода изображён автомобиль с поднятым тентом. На рисунке стоит С24/40, а под ним латиницей напечатано RUSSOBALT S24/40. На вкладыше «Сувенир» указан артикул С-СО-126Д и цена 8 рублей.',
    'On the back, a young woman examines a miniature. Beside her, a car with its hood raised sits beneath a scroll bearing the factory name. The illustration carries the Cyrillic С24/40, repeated below in Latin letters as RUSSOBALT S24/40. The Souvenir insert lists article С-СО-126Д and a price of eight roubles.',
  ],
  box('rb-red'),
);
const rbBlue = chapter(
  ['Примерно с 1982 года', 'From about 1982'],
  ['Синяя коробка на три кузова', 'The blue box for three body styles'],
  [
    'Вдоль окна тянется золотистая буква «Р». За ней виден чёрно-белый снимок заводского цеха. На обороте три рисунка перекрывают друг друга, словно страницы альбома. Внутри помещается одна модель. Первое время для «Торпедо» встречались обе коробки, красная и синяя.',
    'A tall gold Cyrillic Р runs up the side of the window. A black-and-white factory scene is visible inside. Three drawings overlap like album pages on the back. The carton holds one car. Red and blue cartons overlapped for the Torpedo.',
  ],
  box('rb-blue'),
);
const rbBlueList: Chapter = {
  ...chapter(
    ['Маркировка', 'Markings'],
    ['Цифры над рисунками', 'Numbers above the drawings'],
    [
      'На основании расшифрованы номера рисунков. Под первым номером идёт «Торпедо», под вторым — «Лимузин-Берлин», под третьим — «Лимузин». Рядом с каждым кузовом указан год выпуска настоящего автомобиля.',
      'The underside identifies each drawing. The Torpedo is number 1, the Limousine Berlin number 2 and the Limousine number 3. The years refer to the full-size cars.',
    ],
    box('rb-blue-list', ['', ''], 'rb-blue'),
  ),
  caption: ['Перечень трёх кузовов', 'List of three body styles'],
  artCaption: ['Номера на рисунках', 'Numbers on the drawings'],
  windowFirst: true,
};
const rbBrown = chapter(
  ['Советские и российские выпуски', 'Soviet and Russian production'],
  ['Коричневая коробка на два кузова', 'The brown box for two body styles'],
  [
    'На обороте открытый «Дубль-фаэтон» уезжает влево, а на переднем плане виден «Ландоле» с шофёром. Названия кузовов вписаны в ленты. В левом верхнем углу у советской коробки стоит MADE IN USSR, у российской — «Сделано в России».',
    'The open Double Phaeton drives away on the left. A chauffeur sits at the wheel of the Landaulet in the foreground. Scrolls give the body names. The upper left corner reads MADE IN USSR on the Soviet printing and «Сделано в России» on the Russian one.',
  ],
  box('rb-brown', ['СССР', 'USSR']),
  box('rb-brown', ['Россия', 'Russia'], 'rb-brown-ru'),
);
const rbBrownList: Chapter = {
  ...chapter(
    ['Маркировка', 'Markings'],
    ['Два варианта С24/30', 'Two versions of the S24/30'],
    [
      'Первым в списке на основании стоит «Ландоле» 1910 года, вторым — «Дубль-фаэтон» 1909 года. В последней строке упомянут Русско-Балтийский завод в Риге.',
      'The underside lists the 1910 Landaulet first and the 1909 Double Phaeton second. The last line names the place where the cars were built, the Russo-Baltic Works in Riga.',
    ],
    box('rb-brown-list', ['', ''], 'rb-brown'),
  ),
  caption: ['Перечень двух кузовов', 'List of two body styles'],
  artCaption: ['Рисунок на советской коробке', 'Soviet box illustration'],
  windowFirst: true,
};
const vaz57 = chapter(
  ['С середины 1980-х годов', 'From the mid-1980s'],
  ['Две красные машины', 'Two red cars'],
  [
    'На синей коробке крупно написано «Жигули». На обороте две фотографии. Под одной стоит VAZ-2105, под другой — VAZ-2107. Обозначение LADA между ними объединяет обе модели.',
    'The blue carton reads “Жигули”. Two photographs on the reverse are captioned VAZ-2105 and VAZ-2107. The LADA name sits between them.',
  ],
  box('lada57'),
);
const vazRu = chapter(
  ['Примерно с 1993–1994 годов', 'Around 1993–1994 onwards'],
  ['Общая коробка ВАЗ', 'A shared VAZ carton'],
  [
    'Фотографии двух красных седанов сохранились и на российской коробке. Под ними осталась одна надпись LADA. Сверху вместо советского флажка появилось «Сделано в России». В эту коробку укладывали и «классику», и «Самары».',
    'The two red saloons remained on the Russian carton, with only LADA below. “Сделано в России” replaced the Soviet flag on top. The design served both the classic saloons and the Samara family.',
  ],
  box('lada-ru'),
);
const roadSet = chapter(
  russia,
  ['УАЗ с прицепом', 'UAZ and trailer set'],
  [
    'В длинной коробке под общим окном видно и тягач, и одноосный прицеп. Встречается синее оформление с триколором, надписями TANTAL, SARATOV и MADE IN RUSSIA. На сохранившихся комплектах у прицепа есть съёмный верх.',
    'A single long window shows the tow car and its single-axle trailer. A blue version carries the tricolour, TANTAL, SARATOV and MADE IN RUSSIA. Surviving sets include a removable trailer cover.',
  ],
  front('uazset'),
);
const samara = chapter(
  ['С 1990 года', 'From 1990'],
  ['Без индексов под снимками', 'The numbers disappear'],
  [
    'На следующем тираже коробок для «Самары» фотографии седанов оставили, а место под ними освободили ещё в типографии. Теперь на ровной чёрной полосе читалось одно слово LADA.',
    'The next Samara print run kept both pictures but omitted the captions at the printing stage. Only LADA remained on a plain black strip.',
  ],
  box('samara'),
);
function gazelle(body: Text): Chapter {
  return {
    ...chapter(
      ['2000-е — начало 2010-х', '2000s – early 2010s'],
      ['Большая серебристая коробка', 'Large silver carton'],
      [
        'Для «ГАЗелей» у «Агата» и «Инкотекса» была увеличенная версия серебристой коробки с окном. ' +
          body[0],
        'Agat and Incotex used a larger version of the silver window carton for the GAZelle. ' +
          body[1],
      ],
      box('gazelle'),
    ),
    artCaption: ['Перечень моделей', 'Model list'],
  };
}

const trailerArtwork: Chapter = chapter(
  ['Российские выпуски', 'Russian production'],
  ['УАЗ-469 с прицепом на переправе', 'UAZ-469 and trailer fording a stream'],
  [
    'У длинной синей коробки ступенчатое окно. Над ним напечатано «Автомобиль с прицепом». На обороте оранжевый УАЗ тянет за собой крытый прицеп. Такое оформление встречается и у набора с полевой кухней. Узнать состав комплекта помогает само окно.',
    'A stepped window runs below the words “Автомобиль с прицепом”. On the back an orange UAZ pulls a covered trailer through water. The same carton is reported with the field kitchen, so check the contents through the window.',
  ],
  box('uaz-river'),
);

const smallCase: Chapter = {
  ...chapter(
    ['Семейство LADA', 'LADA family'],
    ['Прозрачный бокс и обечайка «Агата»', 'Clear display case and Agat sleeve'],
    [
      'На скошенном чёрном подиуме видны два штырька и гнездо крепления. Поверх прозрачного колпака надевали серебристую картонную обечайку. На обороте этого варианта изображён красный хетчбэк, на нижней панели — характеристики шести машин от LADA 2105 до LADA 112 «Ралли».',
      'Two locating pins and a mounting socket sit on the sloping black plinth. A silver cardboard sleeve slips over the clear cover. This print shows a red hatchback on the back and specifications for six cars from the LADA 2105 to the LADA 112 Rally on the bottom.',
    ],
    {
      ...box('lada-case', ['Бокс без обечайки', 'Case alone']),
      secondCaption: ['Подиум и крепление', 'Plinth and fastener'],
    },
    box('lada-sleeve', ['Обечайка', 'Sleeve']),
    {
      ...box('lada-spec-list', ['Таблица характеристик', 'Specifications']),
      secondCaption: ['Развёртка обечайки', 'Unfolded sleeve'],
    },
  ),
  caption: ['Вид комплекта', 'Set detail'],
  windowFirst: true,
  artCaption: ['Оборот обечайки', 'Sleeve back'],
};

const marbleFamily: Chapter = chapter(
  ['АО «Аргон», Маркс', 'Argon, Marks'],
  ['Две «мраморные» коробки семейства LADA', 'Two marbled LADA family cartons'],
  [
    'На светлом торце перечислены LADA 110, 111 и 112. У одного экземпляра с винно-фиолетовым рисунком ладья стоит над окном, у серо-синего — под ним. На обороте обоих напечатана одна и та же серебристо-голубая «десятка». По одному цвету картона определить выпуск нельзя.',
    'The light end panel lists the LADA 110, 111 and 112. One plum carton has the emblem above the window, while a grey-blue example has it below. Both backs show the same silver-blue 2110. Colour alone cannot date a carton.',
  ],
  box('marble-plum', ['Ладья сверху', 'Emblem above']),
  box('marble-slate', ['Ладья снизу', 'Emblem below']),
);

const histories: Record<Key, Chapter[]> = {
  a3: [
    punched('426', [
      'У 426-го отверстие третье слева, сразу за двумя седанами.',
      'The 426 is third from the left, after the two saloons.',
    ]),
    chapter(
      early,
      ['Универсал в поле', 'The estate in a field'],
      [
        'По просёлочной дороге едет красный универсал. На горизонте видна одинокая роща. Рамка вокруг рисунка бывает бирюзово-зелёной или фиолетовой. На фиолетовой коробке первую цифру «426» напечатали голубой краской, две другие — красной.',
        'A red estate follows a country road past a distant clump of trees. The 426 appears with teal and purple surrounds. On the purple box the 4 is blue and the 26 red.',
      ],
      box('426-green', ['Бирюзовая', 'Teal']),
      box('426-purple', ['Фиолетовая', 'Purple']),
    ),
    neo,
    jubilee,
    games,
    rainbow,
    elers,
  ],
  a4: [
    punched('427', [
      'У 427-го отметка четвёртая слева, перед парой фургонов.',
      'The fourth position belongs to the 427, just before the two vans.',
    ]),
    chapter(
      early,
      ['Универсал в жёлтой рамке', 'A yellow frame for the estate'],
      [
        'Та же полевая дорога и тот же красный универсал, что на коробке 426-го. У 427-го рамка жёлтая, а последние две цифры над рисунком красные. Большой номер на торце позволяет различить обе коробки даже на полке.',
        'The red estate and the country road also appear on the 426 carton. The 427 has a yellow surround and two red final digits above the picture. The large number on the end makes the boxes easy to tell apart on a shelf.',
      ],
      box('427'),
    ),
    neo,
    jubilee,
    games,
    rainbow,
    {
      ...elers,
      body: [
        'В прозрачном футляре на голубом картоне встречаются универсалы «Аэрофлот» и «Ралли-сервис». Над футляром крупно напечатано LADA · ELITE VOLGA, а в левом верхнем углу — ELERS.',
        'Both Aeroflot and Rally Service estates have been seen in clear cases on blue cards. The large lettering above the case reads LADA · ELITE VOLGA, with ELERS in the upper left corner.',
      ],
    },
  ],
  a5: [
    punched('433', [
      'У 433-го отверстие под предпоследним номером.',
      'The mark for the 433 is second from the right.',
    ]),
    chapter(
      early,
      ['Жёлтый фургон у витрины', 'A yellow van by a shop window'],
      [
        'Перед витриной остановился жёлтый фургон, у входа стоит человек с сумками. У 433-го рисунок обрамляли зелёным или красным. На красной коробке под окном хорошо заметны светлая плашка, контурные буквы и синяя надпись «СССР».',
        'A yellow van stands by a shop window, with a man carrying bags at the entrance. The picture came in green and red surrounds. On the red carton a pale panel under the window carries outlined lettering and a blue “СССР”.',
      ],
      box('433-green', ['Зелёная', 'Green']),
      box('433-red', ['Красная', 'Red']),
    ),
    neo,
    jubilee,
    rainbow,
    elers,
  ],
  a6: [
    punched('434', [
      'Число 434 замыкает ряд, и отверстие приходится на правый край.',
      'The 434 is last in the row, so the hole is at the far right.',
    ]),
    chapter(
      early,
      ['Фургон в голубой рамке', 'The blue van carton'],
      [
        'Жёлтый фургон у магазина знаком по упаковке 433-го. У 434-го рамка голубая, а справа над витриной напечатано «434». На стороне с окном сочетание цветов меняется — последние четыре буквы в надписи «Автомобили СССР» красные.',
        'The shopfront and yellow van are shared with the 433. The 434 has a blue surround and its number above the picture on the right. On the window side, the final four letters of “Автомобили СССР” are red.',
      ],
      box('434'),
    ),
    neo,
    jubilee,
    rainbow,
    elers,
  ],
  a7: [
    chapter(
      early,
      ['Зелёная коробка А7', 'The green A7 carton'],
      [
        'У «Москвича-403» была своя зелёная коробка. Под окном на красной полосе написано «Автомобили СССР». На обороте седан едет вдоль телеграфной линии. Над рисунком слева стоит А7, а на торцах крупно напечатан номер 403.',
        'The Moskvich 403 came in a green box of its own. A red strip below the window reads “Автомобили СССР”. On the back, the saloon passes a line of telegraph poles. A7 appears above the drawing on the left, and large 403 numerals fill the ends.',
      ],
      box('403'),
    ),
    {
      ...neo,
      body: [
        'Весной 1977 года 403-й стали упаковывать вместе с остальными «Москвичами» в красную NOVOEXPORT. Его номер открывает перечень на торце. Первую серию 403-го закончили в 1978 году, ещё до массового появления «Радуги».',
        'From spring 1977 the 403 shared the red NOVOEXPORT carton with the other Moskviches. It heads the list on the end. The first run ended in 1978, before the Rainbow box came into widespread use.',
      ],
    },
    chapter(
      ['Около 2010 года', 'Around 2010'],
      ['«Сувенир ретро»', 'Retro Souvenir'],
      [
        'Для юбилейного 403-го в Марксе вернулись к оформлению времён московской Олимпиады. Окно с жёлтым вкладышем обведено тёмно-синей рамкой. Справа на светлом поле читается «Сувенир ретро». Переверните коробку. На обороте вместо «Москвича» изображена «копейка». На капоте ВАЗ-2101 написано «Москва-80», а перед решёткой радиатора нарисованы пять олимпийских колец. На узкой оранжевой полосе справа повторяется надпись «Сувенир ретро». Ещё одна примета поздней печати — знак «Инкотекса». Белый 403-й с Мишкой встречается и в серебристой коробке «Инкотекса».',
        'For the anniversary 403, the factory in Marks revisited a design from the Moscow Olympics. A navy frame surrounds the window and yellow insert. The pale strip on the right reads «Сувенир ретро». Turn the box over and a VAZ-2101 comes into view. Its bonnet reads Москва-80 and five Olympic rings cover the grille. The narrow orange strip on the right repeats the «Сувенир ретро» lettering. An Incotex mark also identifies the reprint. The white 403 with the bear is also known in a silver Incotex carton.',
      ],
      box('incotex-retro'),
    ),
  ],
  a8: [
    chapter(
      '1976–1978',
      ['Две патрульные коробки', 'Two patrol cartons'],
      [
        'У первой патрульной коробки красный и синий торцы со знаком «Новоэкспорта». Под окном слева стоит А8, рядом — «Автомобили СССР». На обороте над жёлтым седаном с синим маячком напечатано «Патрульная». В 1978 году появилась жёлтая коробка с надписью PATROL CAR на синей полосе.',
        'The first patrol carton has one red end and one blue end, both with the Novoexport emblem. Below the window, А8 sits to the left of “Автомобили СССР”. On the back, “Патрульная” appears above a yellow saloon with a blue beacon. A yellow box with PATROL CAR on a blue band appeared in 1978.',
      ],
      box('patrol-ru', ['Патрульная', 'Патрульная']),
      box('patrol-en', ['Patrol Car', 'Patrol Car']),
    ),
    jubilee,
    {
      ...rainbow,
      body: [
        'С 1979 года жёлтые патрульные седаны стали попадаться и в «Радуге». У такого 412-го на коробке уже нет рисунка милицейской машины. О служебном оформлении напоминает штамп 96Д, общий для нескольких вариантов с тамповкой.',
        'From 1979 the yellow patrol car also came in a Rainbow carton. The police car disappeared from the illustration. The 96Д stamp was shared with several other pad-printed releases.',
      ],
    },
    elers,
  ],
  a10: [
    chapter(
      early,
      ['Декаль «ИЖ»', 'The ИЖ transfer'],
      [
        'Ижевскому «Москвичу» достался тот же зимний пейзаж с голубым седаном, что и московскому 412-му. Справа от красной точки поверх номера нанесли жёлтую декаль с чёрной «И» и красной «Ж».',
        'The Izhevsk car shares the blue saloon and winter road with the Moscow 412. A yellow transfer over the number to the right of the red dot has a black И and a red Ж.',
      ],
      box('412-red', ['', ''], 'izh-winter'),
    ),
    neo,
    jubilee,
  ],
  a12: [
    {
      ...neo,
      body: [
        'С 1977 года «Комби» упаковывали в общую красную коробку NOVOEXPORT. На обороте снят красный универсал. Сам «Комби» обозначен на торце в две строки — IZh-1500 и COMBI.',
        'From 1977 the Kombi came in the shared red NOVOEXPORT box. A red estate appears on the back. The Kombi is listed on the end panel across two lines as IZh-1500 and COMBI.',
      ],
    },
    rainbow,
  ],
  a19: [
    {
      ...elers,
      period: ['Декабрь 1981 года · по штампу', 'December 1981 · date on the card'],
      body: [
        'Известен пикап А19 в голубом блистере ELERS. Сквозь пластик читается номер на днище. На внутренней стороне картона стоит штамп за декабрь 1981 года. Первоначальную комплектность этой упаковки ещё предстоит установить.',
        'An A19 pickup has been photographed in a blue ELERS blister. Its base number shows through the plastic. The inside of the card is stamped December 1981. Whether the two originally left the factory together remains uncertain.',
      ],
    },
    {
      ...rainbow,
      body: [
        'Пикап появился, когда разные «Москвичи» уже делили одну «Радугу». Его название добавили в общий перечень на коробке. Наряду с артикулом 51Д на клапанах встречается собственный артикул пикапа — 98Д.',
        'The pickup joined the list on the Rainbow carton already shared by several Moskviches. The flaps can carry either the common 51Д or the pickup’s own 98Д code.',
      ],
    },
  ],
  m2141: [
    chapter(
      ['Конец 1980-х годов', 'Late 1980s'],
      ['На коробке раньше, чем внутри', 'On the box before it was inside'],
      [
        'Красный «Москвич-2141» появился на коробке ещё до выхода самой миниатюры. В такие коробки поначалу укладывали и прежние седаны — 408-й и 412-й.',
        'A red Moskvich 2141 appeared on the carton before the miniature went on sale. Early boxes with this design also held the older 408 and 412 saloons.',
      ],
      box('late'),
    ),
    chapter(
      ['Серийные выпуски', 'Production models'],
      ['От «Радуги» до «Агата»', 'From Rainbow to Agat'],
      [
        'У пятидверного «Москвича» встречаются «Радуга» с цветными полосами вокруг надписи MOSKVITCH и серая коробка с оранжевыми углами. У серой слева под окном стоит METAL, справа — MOSKVICH. Известна и универсальная белая коробка «Агата». На более поздних коробках под окном печатали полное название модели — «Москвич-2141».',
        'The five-door Moskvich came in the Rainbow box with coloured bands around MOSKVITCH and in a grey carton with orange corners. The grey version reads METAL on the left and MOSKVICH on the right below the window. Agat also used its standard white carton. Later cartons carried the full Moskvich 2141 name below the window.',
      ],
      box('rainbow', ['Радуга', 'Rainbow']),
      front('moskvich-metal', ['Серая с надписью METAL', 'Grey METAL carton']),
      front('silver-2141', ['Агат', 'Agat']),
    ),
  ],
  a9: [
    chapter(
      early,
      ['Зелёная «Лада-2101»', 'The green Lada 2101 box'],
      [
        'На обороте ранней коробки седан нарисован коричневой тушью. Рядом отдельное светлое поле с ладьёй. На лицевой стороне под окном проходит чёрная полоса с золотистой надписью NOVOEXPORT.',
        'A brown ink drawing of the saloon occupies the back. A boat badge has its own pale panel. Gold NOVOEXPORT lettering runs along a black strip below the window.',
      ],
      box('lada01'),
    ),
    ladaNeo,
    jubilee,
    lada,
    elers,
  ],
  a11: [
    chapter(
      early,
      ['Своя коробка для универсала', 'A box for the estate'],
      [
        'На обороте красной коробки А11 рядом с эмблемой ВАЗа нарисован красный универсал. Над ним — «ЛАДА-2102». Под окном напечатано NOVOEXPORT, справа от надписи — знак экспортного объединения.',
        'The back of the red А11 box shows a red estate beside the VAZ badge, with “ЛАДА-2102” above it. The exporter’s emblem sits to the right of NOVOEXPORT below the window.',
      ],
      box('lada02'),
    ),
    ladaNeo,
    jubilee,
    lada,
    elers,
  ],
  a17: [
    chapter(
      ['С 1977 года', 'From 1977'],
      ['Патрульная «копейка»', 'The 2101 patrol car'],
      [
        'У патрульной машины собственный рисунок. На жёлтом поле крупно написано «ГАИ», рядом изображён седан с синей полосой. Со стороны окна видны только LADA и 2101. В девяностые такая коробка встречалась вновь.',
        'A large ГАИ badge on yellow sits beside the blue-striped patrol car. The window side gives only LADA and 2101. This packaging returned in the 1990s.',
      ],
      box('lada-gai'),
    ),
    lada,
  ],
  a20: [
    chapter(
      ['С 1980 года', 'From 1980'],
      ['Зелёная LADA 2121', 'The green LADA 2121 box'],
      [
        'У короткой зелёной коробки окно доходит до самого низа. Над ним слева написано LADA 2121, а в нижнем правом углу — «Нива». Через окно виден и вкладыш. У разных выпусков он бывает синим, зелёным, белым или тёмным.',
        'The window extends to the bottom of the short green carton. LADA 2121 sits above it on the left and Нива at lower right. The visible insert can be blue, green, white or dark.',
      ],
      box('niva'),
    ),
    skif,
  ],
  skif: [
    {
      ...skif,
      body: [
        'В комплекте «Скиф-М» занимал правую часть длинной коробки. Над крышкой прицепа виднелась картонная вставка с треугольником из красных точек. Слева стояла «Нива». В некоторых экспортных комплектах её удерживал кусочек поролона над капотом. На клапанах двух коробок с надписью «Лада 2121» видны штампы «МАР 1991» и «МАР 1992». У другого варианта над окном написано просто «Лада».',
        'The Skif-M sits on the right of the long carton, the Niva on the left. A card spacer with a triangle of red dots sits above the trailer lid. In some export sets a foam pad above the bonnet holds the Niva in place. The flaps on two boxes marked “Лада 2121” bear stamps from March 1991 and March 1992. Another version reads simply “Лада” above the window.',
      ],
    },
  ],
  a13: [
    {
      ...volgaEarly,
      body: [
        'Первые универсалы ГАЗ-24-02 упаковывали в красную коробку с надписью NOVOEXPORT под окном. На обороте слева изображён синий универсал, справа — оранжевый седан. Позже место экспортной надписи заняло название «Волга».',
        'Early GAZ-24-02 estates came in a red carton with NOVOEXPORT below the window. The back shows a blue estate on the left and an orange saloon on the right. The Volga name later replaced the export lettering.',
      ],
    },
    volga,
    volgaRu,
  ],
  a14: [volgaEarly, volga, volgaRu],
  a15: [
    chapter(
      ['С конца 1970-х годов', 'From the late 1970s'],
      ['Красная «Чайка»', 'The red Chaika box'],
      [
        'Под длинным окном название «Чайка» стоит слева, а ГАЗ-13 — справа. На обороте чёрный автомобиль изображён на светлом фоне. Артикул печатали на длинном картонном вкладыше. У олимпийских машин встречается отдельный штамп.',
        'The name Чайка sits below the long window on the left and ГАЗ-13 on the right. A black car on a pale background fills the back. A long card insert carried the product code. Olympic cars can have a separate stamp.',
      ],
      box('chaika'),
    ),
    chapter(
      ['1980-е годы', '1980s'],
      ['Синяя коробка', 'The blue carton'],
      [
        'Синюю коробку с цветной окантовкой окна сначала выпускали для модели с работающими фарами. Позже в неё укладывали и обычные ГАЗ-13 с артикулом 100Д.',
        'The blue carton with coloured stripes around the window was designed for the model with working lights. It later housed standard GAZ-13s with product code 100Д as well.',
      ],
      box('chaika-blue'),
    ),
  ],
  'a15-electric': [
    chapter(
      ['Начало 1980-х годов', 'Early 1980s'],
      ['«Чайка» с подсветкой', 'The light-up Chaika'],
      [
        'На синей коробке белая, голубая и золотистая полосы огибают окно и продолжаются на обороте за чёрным автомобилем. Под названием «Чайка» мелко напечатано «электрифицированная».',
        'White, blue and gold stripes frame the window of the blue carton and trail behind a black car on the back. Small lettering below Чайка reads “электрифицированная”.',
      ],
      box('chaika-blue'),
    ),
    chapter(
      ['Вторая половина 1980-х', 'Late 1980s'],
      ['Одна коробка для двух версий', 'One carton for two versions'],
      [
        'Позже в синие коробки укладывали и обычные «Чайки». Разобраться в комплектации помогают артикулы на вкладышах. У модели с работающими фарами это 169Д, у обычной — 100Д.',
        'The blue carton later housed standard Chaikas as well. The inserts distinguish the versions. Code 169Д identifies the car with working lights and 100Д the standard model.',
      ],
    ),
  ],
  a16: [
    chapter(
      ['1977 год', '1977'],
      ['Рисованный «Запорожец»', 'The illustrated Zaporozhets'],
      [
        'У первой синей коробки крупный номер «ЗАЗ-968» стоит над жёлтым автомобилем. Позади него расходятся цветные полосы, а под окном видна экспортная надпись. Эту упаковку вскоре сменила зелёная.',
        'The blue carton shows a yellow car below the large ЗАЗ-968 lettering. Coloured bands radiate behind it. The green carton followed soon afterwards.',
      ],
      box('zaz-blue'),
    ),
    chapter(
      ['С рубежа 1977–1978 годов', 'From around 1977–1978'],
      ['Зелёная коробка А16', 'The green A16 carton'],
      [
        'У зелёной коробки справа от окна осталось широкое светлое поле с названием машины и номером А16. На обороте рисунок сменился фотографией. Запасов такой упаковки хватило надолго. В ней встречаются даже «Запорожцы» двухтысячных годов.',
        'A pale panel to the right of the window carries the name and A16. A photograph replaced the drawing on the back. Stocks lasted long enough for some 2000s cars to appear in this carton.',
      ],
      box('zaz-green'),
    ),
  ],
  a18: [
    chapter(
      ['Конец 1970-х — начало 1980-х', 'Late 1970s – early 1980s'],
      ['Широкая коробка с ложементом', 'The wide tray box'],
      [
        'Ранние РАФ-2203 укладывали в глубокий светлый ложемент, который коллекционеры называют «корытом». Под окном идёт надпись «Latvija · Латвия», а на обороте жёлтый микроавтобус едет по лесной дороге. Обычной модели соответствовал артикул 133Д, версии с переводной полосой — 134Д. В такой коробке известен и синий РАФ с белой декалью «Аэрофлот».',
        'Early RAF-2203 minibuses sat in a deep, pale moulded tray. “Latvija · Латвия” runs below the window. The back shows a yellow minibus on a forest road. The standard version carried code 133Д and the version with a transfer stripe 134Д. A blue RAF with a white Aeroflot transfer is also known in this carton.',
      ],
      box('raf-tray'),
    ),
    {
      ...chapter(
        ['Около 1980 года', 'Around 1980'],
        ['Текст на основании', 'The text on the underside'],
        [
          'Две версии широкой коробки легко различить по глаголам. На ранней микроавтобусы «будут обеспечивать» Игры, а специальный РАФ «доставит» олимпийский огонь в Москву. На поздней уже напечатано «обеспечивали» и «доставил». У одного из таких комплектов на обороте жёлтый микроавтобус с белой полосой едет по лесной дороге.',
          'Two verbs distinguish the printings. The early text says the minibuses “будут обеспечивать” (will serve) the Games and a special RAF “доставит” (will deliver) the Olympic flame. The later text uses the past tense, “обеспечивали” and “доставил”. The reverse of one such carton shows a yellow minibus with a white stripe on a forest road.',
        ],
        front('raf-bottom-early', ['Ранняя', 'Early']),
        {
          ...box('raf-bottom', ['Поздняя', 'Later']),
          secondCaption: ['Жёлтый РАФ на лесной дороге', 'Yellow RAF on a forest road'],
        },
      ),
      caption: ['Основание коробки', 'Underside of the box'],
    },
    raf,
    {
      ...chapter(
        ['РАФ-2203', 'RAF-2203'],
        ['«Сопровождал в Москву»', '“Escorted to Moscow”'],
        [
          'На этой коробке надпись Latvija идёт по диагонали справа от окна. На обороте слева расположен снимок жёлтого микроавтобуса, справа — крупный знак RAF. На зелёном основании чёрным шрифтом напечатано, что специально оборудованный РАФ «сопровождал в Москву олимпийский огонь».',
          'The word Latvija runs diagonally beside the window. A photograph of a yellow minibus occupies the left of the back panel, with one large RAF logo on the right. Black text on the green underside says that a specially equipped RAF “escorted the Olympic flame to Moscow”.',
        ],
        box('raf-bottom-escort', ['', ''], 'raf-escort'),
      ),
      windowFirst: true,
      caption: ['Текст на основании', 'Underside text'],
      artCaption: ['Один знак RAF справа', 'Single RAF logo on the right'],
    },
  ],

  a21: [
    chapter(
      ['1980 год', '1980'],
      ['Олимпийский РАФ', 'The Olympic RAF'],
      [
        'РАФ-2907 укладывали в такую же широкую коробку, как ранний РАФ-2203. На клапане стоит артикул 134Д-ОЛ. На белом ложементе показано, как снять с него модель.',
        'The RAF-2907 shared the wide carton of the early RAF-2203. The flap bears code 134Д-ОЛ. A diagram on the white tray shows how to release the model.',
      ],
      box('raf-tray'),
    ),
    {
      ...chapter(
        ['Ранняя печать', 'Early printing'],
        ['«Будут обеспечивать»', 'Before the Games'],
        [
          'На зелёном основании об Олимпиаде говорят в будущем времени. Микроавтобусы «будут обеспечивать» Игры, а специально оборудованный РАФ «доставит в Москву олимпийский огонь».',
          'The green underside describes the Games in the future tense. The minibuses “будут обеспечивать” (will serve) the Games and a specially equipped RAF will carry the Olympic flame to Moscow.',
        ],
        front('raf-bottom-early'),
      ),
      caption: ['Основание ранней коробки', 'Underside of the early box'],
    },
  ],
  a22: [
    rbRed,
    rbBlue,
    rbBlueList,
    {
      ...chapter(
        ['Экспорт', 'Export'],
        ['Французская этикетка', 'French label'],
        [
          'На синей коробке бирюзового «Торпедо» с чёрным тентом белая наклейка заходит на рамку с перечнем кузовов. На ней приведены французские нормы NF S51 202 и 203 и предупреждение о возрасте до 36 месяцев.',
          'On the blue carton of a turquoise Torpedo with a black hood, a white sticker overlaps the frame around the body list. It cites French standards NF S51 202 and 203 and warns against use by children under 36 months.',
        ],
        front('rb-export-list'),
      ),
      caption: ['Основание с наклейкой', 'Base with sticker'],
    },
    {
      ...chapter(
        ['Коллекционное хранение', 'Collection display'],
        ['Витрина на несколько «Руссо-Балтов»', 'A display case for several Russo-Balts'],
        [
          'В длинной витрине с деревянными торцами модели стоят бок о бок. У каждой своя выдвижная площадка. Так можно достать один «Руссо-Балт», не сдвигая соседние. Кто сделал витрину и поставлял ли её завод вместе с моделями, пока неизвестно.',
          'The cars sit side by side in a long display case with wooden ends. Each rests on a sliding tray, so a single Russo-Balt can be taken out without moving the others. The maker of the case and whether it was supplied by the factory remain unknown.',
        ],
        box('rb-display-empty', ['', ''], 'rb-display-five'),
      ),
      windowFirst: true,
      caption: ['Пустая витрина', 'Empty display case'],
      artCaption: ['С моделями', 'With models'],
    },
  ],
  a32: [
    {
      ...chapter(
        ['Номерные выпуски', 'Numbered releases'],
        ['Именной бокс «РУССОБАЛТ Лимузин 1912»', 'The “РУССОБАЛТ Лимузин 1912” display case'],
        [
          'У прозрачного колпака скошены верхние углы. На светлой подставке с рельефной сеткой золотом выделено название лимузина. Год 1912 относится к настоящему автомобилю. Снизу на бумажной этикетке одного экземпляра читаются артикул С-СО-229д, цена 8 руб. 50 коп. и штамп «ОТК 890». Даты выпуска на ней нет.',
          'The clear cover has bevelled upper corners. Raised gold lettering identifies the limousine on a pale, grid-patterned base. The year 1912 refers to the full-size car. A surviving paper label underneath gives article С-СО-229д, a price of 8 roubles 50 kopecks and inspection stamp ОТК 890. It carries no production date.',
        ],
        box('rb-limousine'),
      ),
      windowFirst: true,
      caption: ['Именной бокс', 'Named display case'],
      artCaption: ['Этикетка на основании', 'Label underneath'],
    },
    rbBlue,
    {
      ...rbBlueList,
      body: [
        '«Лимузин» на рисунке справа идёт под номером 3. На основании ему соответствует автомобиль 1912 года, построенный по специальному заказу. На коробке у всех трёх кузовов указан индекс С24/40. В каталоге у А32 — С24/35.',
        'The Limousine on the right is number 3. The underside describes a car built to special order in 1912. The box lists all three bodies as С24/40, while the catalogue identifies the A32 as С24/35.',
      ],
    },
    chapter(
      ['Комплектация', 'Contents'],
      ['Бокс вместе с коробкой', 'Case and carton together'],
      [
        'Именной бокс относят к ранним выпускам. Известно и описание голубого номерного А32, у которого сохранились бокс и картонная коробка. По этому комплекту нельзя установить ни порядок смены упаковки, ни дату окончания выпуска боксов.',
        'Collectors associate the named case with early production. A light blue numbered A32 has also been described with both a case and a carton. This set cannot tell us when the case disappeared or how regularly the two were supplied together.',
      ],
    ),
  ],
  a35: [rbBrown, rbBrownList],
  a36: [
    chapter(
      ['Раннее оформление', 'Early design'],
      ['Красная RUSSOBALT', 'The red RUSSOBALT box'],
      [
        'У красной коробки справа от окна вертикально набрано Metal. Внизу рядом с золотистыми буквами RUSSOBALT напечатаны масштаб 1:43 и надпись MADE IN U.S.S.R.',
        'On the red box, Metal runs vertically beside the window. The 1:43 scale and MADE IN U.S.S.R. appear next to the gold RUSSOBALT lettering.',
      ],
      front('rb-red'),
    ),
    rbBrown,
    rbBrownList,
  ],
  a37: [
    rbBlue,
    {
      ...rbBlueList,
      body: [
        '«Лимузин-Берлин» на обороте подписан цифрой 2. На основании ему отведена средняя колонка. Там указан 1913 год и отмечена особенность кузова — внутреннее управление.',
        'Drawing 2 shows the Limousine Berlin. The middle column on the underside dates the full-size car to 1913 and notes that the driver sat inside the enclosed body.',
      ],
    },
  ],
  a23: [
    chapter(
      ['С начала 1980-х годов', 'From the early 1980s'],
      ['Два самолёта на коробках «Эскорта»', 'Two aircraft on Escort boxes'],
      [
        'С лицевой стороны эти коробки почти одинаковы. Под окном золотистыми буквами написано «Эскорт», у края — косые красно-белые полоски. На обороте за оранжевой «Волгой» то взлетает самолёт с острым носом, то стоит на перроне пассажирский лайнер. Цвет машины в коробке мог отличаться от рисунка.',
        'The fronts look almost identical, with gold lettering below the window and a red and white striped edge. Behind the orange Volga one picture shows a pointed jet taking off and the other an airliner on the apron. The model inside could be a different colour.',
      ],
      box('escort', ['На взлёте', 'Take-off']),
      box('escort-jet', ['На перроне', 'Apron']),
    ),
    chapter(
      ['Советские выпуски', 'Soviet production'],
      ['Готовая машина и набор', 'Built model and kit'],
      [
        'У готового саратовского «Эскорта» на коробке стоит артикул 143Д, у набора для самостоятельной сборки — 149Д. Горьковский автозавод выпускал свой вариант с обозначением СГО-876Д на вкладыше.',
        'The ready-built Saratov Escort carried code 143Д and the kit 149Д. The Gorky factory used СГО-876Д on the insert for its version.',
      ],
    ),
    {
      ...chapter(
        ['Набор 149Д', 'Kit 149Д'],
        ['«Аэрофлот». Собери сам', 'Aeroflot. Assemble it yourself'],
        [
          'На синей крышке над двухцветным универсалом летит Ту-144. Название «Эскорт» напечатано белым, ниже стоят GAZ-24-02 и «Волга». На внутренней стороне крышки помещены схема и перечень из 26 позиций. Табло на крыше обозначено номером 18, две антенны — 23 и 24, задние фонари — 25 и 26.',
          'A Tu-144 flies above a two-tone estate on the blue lid. White lettering spells out Эскорт above GAZ-24-02 and Волга. Inside the lid a drawing identifies 26 parts and assemblies. The roof sign is 18, the aerials are 23 and 24, and the rear lights are 25 and 26.',
        ],
        box('escort-kit'),
      ),
      windowFirst: true,
      caption: ['Крышка набора', 'Kit lid'],
      artCaption: ['Схема и перечень деталей', 'Diagram and parts list'],
    },
  ],
  a24: [
    {
      ...volgaSlots,
      body: [
        'У «Скорой помощи» свой артикул 168Д. Через окно в красной коробке видны четыре прорези, в которые садятся колёса. На ранних коробках чёрная полоса обведена золотом. Позже окантовка исчезла, а на российских выпусках сверху появилось «Сделано в России».',
        'The ambulance carries code 168Д. The window reveals four slots for the wheels in the cardboard insert. The early black band had a gold border. Later boxes lost the border, and Russian printings added «Сделано в России» on top.',
      ],
    },
  ],
  a25: [
    {
      ...raf,
      body: [
        'На коробке патрульного РАФа осталась фотография обычного микроавтобуса. Выдаёт его штамп 226Д на клапане. Особенно полезна эта деталь у ранних машин, на днище которых ещё можно встретить номер гражданского РАФа А18.',
        'The patrol van retained a picture of the standard minibus. Look for code 226Д on the flap. It is particularly helpful on early vans whose bases can still bear the civilian A18 number.',
      ],
    },
  ],
  a26: [
    {
      ...volgaSlots,
      body: [
        'У патрульной «Волги» под каждым колесом своя прорезь во вкладыше. На длинном вкладыше встречается штамп 120Д. Этот артикул был и у других седанов с тампопечатью. Коробки различаются золотой окантовкой под окном и надписью о стране выпуска сверху.',
        'Each wheel of the patrol Volga sits in its own slot. The long insert can carry the 120Д stamp, a code shared with other pad-printed saloons. Look for the gold border below the window and the country of origin on top to distinguish the printings.',
      ],
    },
  ],
  a27: [
    {
      ...raf,
      body: [
        'У «Скорой помощи» на клапане полосатой коробки встречается артикул 227Д. Разница с патрульной машиной всего в одной цифре — у неё 226Д. За окном у медицинского РАФа видна перегородка, разделяющая кабину и салон.',
        'The ambulance was packed in a striped carton with code 227Д. The patrol van’s code differs by one digit, 226Д. The cab partition is visible through the window on the ambulance.',
      ],
    },
  ],
  a31: [
    chapter(
      ['С 1982 года', 'From 1982'],
      ['Красное поле и синяя полоса', 'Red and blue'],
      [
        'У ЗИЛ-117 длинная коробка с красным вкладышем. На синей полосе под окном напечатано ZIL•117, на обороте название дано по-русски рядом с изображением седана. На клапане встречается артикул 214Д.',
        'The long ZIL-117 carton has a red insert and ZIL•117 on a blue band below the window. The reverse gives the Russian name beside the saloon. Code 214Д appears on the flap.',
      ],
      box('zil117'),
    ),
  ],
  a42: [
    chapter(
      ['С декабря 1985 года', 'From December 1985'],
      ['Длинная коробка ZIL•115', 'The long ZIL•115 carton'],
      [
        'Лимузин занял почти всю длину окна. На тёмной полосе под ним в отдельной рамке стоит ZIL•115. На обороте чёрная машина выделяется на розоватом городском пейзаже. У сохранившейся коробки на одном торце стоит «ДЕК 1985», на другом — ОТК 110 и артикул С-СО-286д. Цена лимузина — восемь рублей.',
        'The limousine fills the long window. A separate panel in the dark lower band reads ZIL•115. The black car stands out against a pale pink cityscape on the reverse. One early carton carries ДЕК 1985, inspection mark ОТК 110 and article code С-СО-286д across its two ends. The price was eight roubles.',
      ],
      box('zil115'),
    ),
  ],
  a38: [
    chapter(
      ['Со второй половины 1980-х годов', 'From the second half of the 1980s'],
      ['«Волга» из Саратова и из Горького', 'Volgas from Saratov and Gorky'],
      [
        'Саратовский ГАЗ-3102 упаковывали в том числе в знакомую по ГАЗ-24 красную коробку с белой надписью «Волга» на чёрной полосе. На клапане у 3102-го стоит артикул 310Д. У горьковской модели была своя жёлто-красная коробка «Сувенир» с вкладышем СГО-1015Д.',
        'One carton used for the Saratov GAZ-3102 was the red GAZ-24 box with the Volga name in white on a black band. The flap for the 3102 carried code 310Д. The Gorky version had a yellow and red Souvenir box with a СГО-1015Д insert.',
      ],
      box('volga-white'),
    ),
    chapter(
      ['Нижний Новгород', 'Nizhny Novgorod'],
      ['Два варианта коробки «Сувенир»', 'Two versions of the Souvenir carton'],
      [
        'Под окном золотистыми буквами написано «Волга ГАЗ-3102». Варианты различают по фотографии на обороте. На одной светло-жёлтая «Волга» стоит на траве, а вдали справа видна синяя. На другой синяя машина снята у обочины на фоне жилого дома. На красном основании коробки с жёлтой машиной указан изготовитель — ПО «ГАЗ», г. Н. Новгород.',
        'Gold lettering below the window reads “Волга ГАЗ-3102”. One photograph shows a pale yellow Volga on grass with a blue car in the distance on the right. The other shows a blue Volga parked by the kerb in front of a residential building. The red underside of the yellow car’s carton names GAZ in Nizhny Novgorod.',
      ],
      box('gorky-yellow', ['Жёлтая «Волга»', 'Yellow Volga']),
      box('gorky-yellow', ['Синяя «Волга»', 'Blue Volga'], 'gorky-blue'),
    ),
  ],
  a34: [
    chapter(
      ['1980-е и 1990-е годы', '1980s and 1990s'],
      ['Жёлтая коробка с синим верхом', 'A yellow box with a blue top'],
      [
        'Под окном слева уместилась короткая надпись о стране выпуска, справа — крупное UAZ 469. Советская и российская коробки очень похожи. На ранних клапанах бывает штамп «Тантала», на других сохранилась этикетка Ульяновского автозавода.',
        'Small lettering under the window gives the country of manufacture, with a large UAZ 469 badge opposite. The Soviet and Russian cartons look very similar. Some early flaps have a Tantal stamp, others an Ulyanovsk factory label.',
      ],
      box('uaz469', ['СССР', 'USSR']),
      box('uaz469-ru', ['Россия', 'Russia']),
    ),
    roadSet,
    trailerArtwork,
  ],
  a41: [
    chapter(
      ['С конца 1986 года', 'From late 1986'],
      ['Звезда на торце', 'A star on the end'],
      [
        'От красной звезды на торце зелёной коробки к окну идут диагональные полосы. На обороте изображён красный микроавтобус. На клапанах встречаются штампы «Тантала» и этикетки Ульяновского автозавода. У одной из ранних саратовских коробок на клапане читаются «ДЕК 1986» и «ОТК 870».',
        'Diagonal stripes run from the red star on the end of the green carton to the window. A red minibus appears on the back. The flaps can carry a Tantal stamp or a label from the Ulyanovsk factory. An early Saratov carton bears the stamps ДЕК 1986 (December 1986) and ОТК 870 (inspection code 870).',
      ],
      box('uaz452'),
    ),
  ],
  'gaz-a': [
    chapter(
      ['С конца 1980-х годов', 'From the late 1980s'],
      ['Автомобиль с гравюры', 'An engraved motor car'],
      [
        'У коробки ГАЗ-А синяя рамка и чёрная полоса с красными буквами под окном. На обороте между двумя красными полями помещён чёрно-белый рисунок открытого автомобиля.',
        'The GAZ-A carton has a blue surround and a black band with red lettering under the window. A black-and-white drawing of the open car sits between two red panels on the back.',
      ],
      box('gaza'),
    ),
  ],
  a39: [
    {
      ...vaz57,
      body: [
        '«Пятёрка» и «семёрка» делили одну синюю коробку с надписью «Жигули». На обороте поместили фотографии двух красных седанов. Под каждым снимком напечатали индекс машины — VAZ-2105 или VAZ-2107.',
        'The 2105 and 2107 shared a blue Zhiguli carton. Two red saloons appeared on the back, with VAZ-2105 and VAZ-2107 printed below the respective photographs.',
      ],
    },
    vazRu,
  ],
  a40: [
    {
      ...vaz57,
      body: [
        'На обороте синей коробки «семёрку» легко узнать по высокой решётке радиатора. Рядом помещена фотография 2105-й. Обе машины красные, и у каждой под снимком свой индекс. Какая из двух лежит в коробке, видно с другой стороны, сквозь окно.',
        'The tall grille picks out the 2107 beside the 2105 on the back of the blue carton. Both cars are red, each with its own number below the picture. The window on the other side reveals which one is inside.',
      ],
    },
    vazRu,
  ],
  v2108_24: [
    {
      ...chapter(
        ['Начало 1990-х', 'Early 1990s'],
        ['«Спутник» в масштабе 1:24', 'Sputnik in 1:24 scale'],
        [
          'Под окном красными буквами напечатано «Спутник». Слева и справа от названия дважды указан масштаб 1:24. На обороте по заснеженной дороге едет белая пятидверная «девятка». Под рисунком по обе стороны от слова LADA стоят индексы ВАЗ-2108 и ВАЗ-2109. Коробка встречается и с трёхдверной «восьмёркой». Один из владельцев датирует свой металлический экземпляр 1993 годом, хотя на коробке стоит Made in USSR. На иллюстрациях торцы и верхняя грань восстановлены приблизительно.',
          'Below the window, the name Sputnik appears in red with the scale 1:24 on either side. The reverse shows a white five-door hatchback on a snowy road. The numbers VAZ-2108 and VAZ-2109 flank the LADA logo. The three-door 2108 also came in this box. One collector dates his metal example to 1993 even though the box reads Made in USSR. The top and end panels in the illustrations are approximate reconstructions.',
        ],
        box('sputnik-24'),
      ),
      windowFirst: true,
      artCaption: ['Оборот с зимним рисунком', 'Winter illustration on the reverse'],
    },
  ],
  v2108: [
    chapter(
      '1989',
      ['Два чёрных прямоугольника', 'Two black rectangles'],
      [
        'Для первых «восьмёрок» взяли готовые коробки от «Жигулей». Фотографии двух красных седанов оставили на месте, а подписи 2105 и 2107 под ними закрасили чёрным. Так появились два характерных чёрных прямоугольника.',
        'The first three-door Samaras travelled in existing Zhiguli cartons. The red saloons stayed on the back, but black ink covered the 2105 and 2107 captions. Two telltale black rectangles remained.',
      ],
      box('samara-mask'),
    ),
    samara,
    vazRu,
  ],
  v2109: [
    {
      ...samara,
      body: [
        'За окном синей коробки стоит пятидверная «девятка», а с обратной стороны всё ещё красуются два седана. На чёрной полосе под фотографиями осталось только слово LADA. В такую же коробку упаковывали и трёхдверный ВАЗ-2108.',
        'A five-door Samara stands in the window, yet the back still shows two saloons. Only LADA remains on the black strip below the photographs. The three-door 2108 used the same design.',
      ],
    },
    vazRu,
  ],
  v21099: [
    chapter(
      ['1990-е годы', '1990s'],
      ['«Самара» с багажником', 'The Samara saloon'],
      [
        'Металлический седан, как и хетчбэки 2108 и 2109, встречается в синей коробке с фотографиями ВАЗ-2105 и 2107. Сквозь окно видна короткая крышка багажника «девяносто девятой».',
        'The metal saloon, like the 2108 and 2109 hatchbacks, came in a blue carton showing the 2105 and 2107. The short boot lid identifies the 21099 through the window.',
      ],
      box('lada-ru'),
    ),
    {
      ...chapter(
        ['1999 · известный экземпляр', '1999 · documented example'],
        ['Синий седан на именном подиуме', 'Blue saloon on a named plinth'],
        [
          'У варианта с пластиковым кузовом сохранилась коробка под мрамор от семейства ВАЗ-2110. На чёрном подиуме закреплена светлая овальная табличка с рельефным индексом «ВАЗ-21099». Ладья на картоне находится под окном.',
          'A plastic-bodied example survives in a marbled 2110-family carton. A pale oval plaque on the black plinth bears the raised inscription ВАЗ-21099. The Lada emblem sits below the window.',
        ],
        box('samara-plinth'),
      ),
      caption: ['Коробка с подиумом', 'Box with plinth'],
      artCaption: ['Именная табличка ВАЗ-21099', 'VAZ-21099 nameplate'],
      windowFirst: true,
    },
  ],
  v2110: [
    chapter(
      ['Первые выпуски', 'First releases'],
      ['Коричневая коробка под мрамор', 'Brown marbled carton'],
      [
        'У первых «десяток» коробка глянцевая, с коричневыми разводами под мрамор. Под окном — синяя эмблема с ладьёй. На обороте в золотистой рамке помещена фотография серебристо-голубого ВАЗ-2110. Известен комплект 1996 года с люком в крыше модели и подиумом.',
        'The first 2110s came in glossy brown cartons with a marbled finish. A blue oval with the Lada sailing boat sits below the window. A gold border frames a photograph of a silver-blue VAZ-2110 on the back. A set from 1996 includes a sunroof model and a display plinth.',
      ],
      box('marble-2110'),
    ),
    marbleFamily,
    {
      ...chapter(
        ['Поздние выпуски', 'Later releases'],
        ['Две серебристые коробки', 'Two silver cartons'],
        [
          'На обеих коробках окно обведено синим. У «Агата» слева внизу стоят логотипы завода и Экономбанка. У дилерской коробки справа — ладья и надпись LADA, а под окном указана Международная ассоциация дилеров АО «АвтоВАЗ». На обороте шесть машин в два ряда, а под рамкой напечатано WWW.LADA110.RU.',
          'Both cartons have blue window surrounds. The Agat and Econombank logos appear at the bottom left on the factory carton. The dealer version has the sailing boat and LADA at the bottom right, with the name of the international association of AvtoVAZ dealers below the window. The back shows six cars in two rows, with WWW.LADA110.RU below the border.',
        ],
        front('silver-2110', ['Агат и Экономбанк', 'Agat and Econombank']),
        box('dealer-2110', ['Дилерская LADA', 'LADA dealer carton']),
      ),
      windowFirst: true,
    },
    smallCase,
  ],
  v2112: [
    smallCase,
    chapter(
      ['Дилерское оформление', 'Dealer issue'],
      ['Синяя ладья справа', 'The blue LADA emblem on the right'],
      [
        'В серебристой коробке с синей рамкой и ладьёй справа встречается белый ВАЗ-2112 «ЛУКОЙЛ» № 15. На обороте в два ряда стоят шесть машин. Внизу справа показана LADA 112 «Ралли».',
        'A white LUKOIL No. 15 hatchback is known in a silver carton with a blue frame and a LADA badge on the right. Six cars appear in two rows on the back, with the LADA 112 Rally at bottom right.',
      ],
      box('lada-six'),
    ),
    chapter(
      ['Серийная упаковка', 'Standard packaging'],
      ['Красно-жёлтая рамка «Агата»', 'Agat’s red and yellow border'],
      [
        'У коробки зелёной «двенадцатой» эмблемы Экономбанка и «Агата» находятся справа внизу. Машину удерживают картонные упоры. У серебристо-голубого экземпляра в сине-белой обечайке виден чёрный подиум. Встречается и поздняя упаковка «Инкотекса» из рифлёного картона.',
        'On the green car’s carton the Econombank and Agat marks sit at lower right. Cardboard supports hold the car in place. A silver-blue car in a blue and white sleeve sits on a black plinth. Later Incotex examples also come in corrugated card.',
      ],
      front('agat-112'),
    ),
  ],
  v21213: [
    chapter(
      russia,
      ['Два поколения «Нивы»', 'Two generations of Niva'],
      [
        'На днище светло-серой «Тайги» отлито «LADA 21213 NIVA», а над окном зелёной коробки ещё стоит LADA 2121. Слева уже напечатано «Сделано в России». На обороте жёлтая «Нива» на снегу. Позднее встречается и серебристая коробка «Агата».',
        'The light grey Taiga has LADA 21213 NIVA moulded into its base, yet the green carton still reads LADA 2121 above the window. The left panel says Made in Russia in Russian. The back shows a yellow Niva in snow. Silver Agat cartons also occur later.',
      ],
      box('niva-russia'),
    ),
  ],
  bizon: [
    chapter(
      ['С конца 1990-х годов', 'From the late 1990s'],
      ['«Бизон» под тентом', 'Under the Bizon’s canvas top'],
      [
        'У красного пикапа с белым тентом на днище отлито «ФВК-2302». На зелёной коробке «Нивы» обозначение «ВИС 2346» добавлено от руки. Описывать эту надпись как типографскую маркировку отдельного тиража оснований нет.',
        'A red pickup with a white cover has ФВК-2302 moulded into the base. The ВИС 2346 inscription on its green Niva carton was added by hand. It does not identify a separate print run.',
      ],
      front('niva-russia'),
    ),
    chapter(
      ['«Инкотекс»', 'Incotex'],
      ['«Бизон» с прицепом', 'Bizon with trailer'],
      [
        'Бирюзовая кабина, красные борта и два голубых тента видны через общее окно. Справа внизу стоит знак холдинга «Инкотекс». На этикетке с обратной стороны этого экземпляра указан трактор МТЗ-82 с прицепом и навесным оборудованием. Принадлежность этикетки к пикапу не установлена.',
        'A turquoise cab, red sides and two light blue covers share a single window. The Incotex mark is at lower right. The label on the back of this example describes an MTZ-82 tractor with trailer and attachments. Its original association with the pickup is uncertain.',
      ],
      box('bizon-set'),
    ),
  ],
  kp248: [
    chapter(
      ['Комплектация', 'Set contents'],
      ['Полевая кухня за УАЗом', 'The field kitchen behind a UAZ'],
      [
        'В длинной коробке «УАЗ с прицепом» за автомобилем могла стоять полевая кухня. Через окно у неё видны крышки котлов и дымовая труба. В другом варианте комплекта это место занимает бортовой прицеп ГАЗ-704.',
        'The long UAZ with Trailer carton could hold a field kitchen behind the vehicle. The pot lids and chimney are visible through the window. Another version of the set has a GAZ-704 dropside trailer in the same space.',
      ],
    ),
    trailerArtwork,
  ],
  gaz704: [
    {
      ...roadSet,
      body: [
        'В длинном окне сразу за УАЗом виден ГАЗ-704. У прицепа одна ось, низкие борта и съёмный верх. На синей коробке набора рядом с триколором напечатано TANTAL и SARATOV. Для одного УАЗа хватало обычной короткой коробки.',
        'The long window reveals a GAZ-704 behind the UAZ. It has a single axle, low sides and a removable cover. TANTAL and SARATOV appear beside the tricolour on a blue version of the set. A UAZ on its own fitted a shorter carton.',
      ],
    },
    trailerArtwork,
  ],
  izh24: [
    {
      ...chapter(
        ['Около 1980 года', 'Around 1980'],
        ['Бокс на чёрной подставке', 'Display case with black base'],
        [
          'У олимпийского «Юпитера» широкая чёрная подставка с мелким рельефом. Под прозрачным колпаком хорошо видна белая коляска с Мишкой. При сравнении боксов важно учитывать масштаб. ИЖ 1:30, который выпускали раньше, помещался в такой же бокс, как «Днепр-2».',
          'The Olympic Jupiter stands on a broad, finely textured black base. The clear cover leaves the white sidecar and bear visible. Check the scale when comparing cases. The earlier 1:30 IZH shared its case design with the Dnepr-2.',
        ],
        front('izh24'),
      ),
      caption: ['Бокс с моделью', 'Boxed motorcycle'],
    },
  ],
  dnepr2: [
    {
      ...chapter(
        ['Масштаб 1:30', 'Scale 1:30'],
        ['Мотоцикл в прозрачном боксе', 'A motorcycle in a clear case'],
        [
          'У колпака скошены верхние углы. На светлом основании есть рельефная площадка и крепёжная лента. На красно-жёлтой этикетке стоит «1:30 ДНЕПР•2». У синего экземпляра виден штамп 1978 года, красный относят к 1979 году. Цвет мотоцикла сам по себе год не определяет.',
          'The cover has bevelled upper corners. A pale textured base carries a retaining strap and a red and yellow 1:30 ДНЕПР•2 label. The blue example has a 1978 stamp, while the red example is attributed to 1979. Colour alone cannot date another motorcycle.',
        ],
        box('dnepr-blue', ['Синий · 1978', 'Blue · 1978']),
        front('dnepr-red', ['Красный · 1979', 'Red · 1979']),
      ),
      caption: ['Бокс с моделью', 'Boxed motorcycle'],
      artCaption: ['Коляска и снятый колпак', 'Sidecar and detached cover'],
      windowFirst: true,
    },
  ],
  t1: [
    {
      ...chapter(
        ['Советские выпуски', 'Soviet production'],
        ['«Беларусь» и «Трактороэкспорт»', 'Belarus and Traktoroexport'],
        [
          'На чёрной рамке над окном напечатано MTZ-82, на верхней грани — Belarus. Почти весь оборот занимает надпись TRAKTOROEXPORT.',
          'MTZ-82 appears on the black surround above the window, with Belarus on top. The TRAKTOROEXPORT name fills most of the back panel.',
        ],
        box('tractor'),
      ),
      artCaption: ['Сторона с надписью', 'Lettered side'],
    },
  ],
  t2: [
    chapter(
      ['Советские выпуски', 'Soviet production'],
      ['ДЗ-117 под окном', 'DZ-117 below the window'],
      [
        'На светлой полосе под окном крупно напечатано BULLDOZER DZ-117. Окно захватывает и верх коробки, так что отвал и гусеницы можно рассмотреть с двух сторон. На обороте слева напечатана фотография работающего бульдозера, справа — слова RELIABILITY, QUALITY, EFFICIENCY. Т-2 — номер миниатюры в саратовской серии, а ДЗ-117 — обозначение самой машины.',
        'BULLDOZER DZ-117 runs across the pale band below the window. The opening extends over the top, giving two views of the blade and tracks. The reverse pairs an earthmoving scene with the words RELIABILITY, QUALITY and EFFICIENCY. T-2 is the Saratov miniature’s number, DZ-117 the designation of the real machine.',
      ],
      box('solo-t2'),
    ),
  ],
  gaz2705: [
    gazelle([
      'На обороте коробки «Инкотекса» индекс 2705 встречается несколько раз. Строка «фургон 3 места» относится к грузовой машине. Все три места у неё в кабине, а за кабиной сквозь окно коробки видна сплошная боковина кузова.',
      'The Incotex list uses 2705 several times. The three-seat van is the cargo version. All the seats are in the cab and the side panel behind it is solid.',
    ]),
  ],
  'gaz2705-combi': [
    gazelle([
      'У «Комби» за передними дверями видно ещё одно окно. Внутри второй ряд сидений. На общей коробке «Инкотекса» обе машины проходят под номером 2705, но рядом с «Комби» указано семь мест, а у грузового фургона — три.',
      'The Combi has a window and a second row behind the cab. The Incotex list uses 2705 for both vans, distinguishing the seven-seat Combi from the three-seat cargo version.',
    ]),
  ],
  'gaz2705-fire': [
    gazelle([
      'На поздней общей коробке «ГАЗелей» в списке моделей указан фургон ГАЗ-2705. Надпись «Москва, 15» есть только на борту самой пожарной машины.',
      'The later shared GAZelle carton lists the GAZ-2705 van. The fire station marking “Москва, 15” appears only on the side of the vehicle.',
    ]),
  ],
  gaz3221: [
    gazelle([
      'На серебристой коробке «Инкотекса» большая часть оборота занята перечнем «ГАЗелей». Сразу несколько строк начинаются с 3221. Автобусы различаются числом мест, и через широкое окно хорошо видно, как расставлены сиденья.',
      'A list of GAZelle variants fills most of the back of the silver Incotex carton. Several entries start with 3221. They differ in capacity, and the wide window shows the seating layout.',
    ]),
  ],
  gaz32213: [
    gazelle([
      'У автобуса с тринадцатью местами в конце индекса появляется ещё одна тройка. На обороте общей коробки «Инкотекса» строка «32213 автобус 13 мест» соседствует с несколькими вариантами 3221. На лицевой стороне у них одно и то же широкое окно.',
      'The thirteen-seat bus adds a final 3 to the number. Its 32213 entry sits alongside several 3221 variants on the Incotex carton. All share the same wide front window.',
    ]),
  ],
  gaz32214: [
    gazelle([
      'На обороте поздней коробки «Инкотекса» сразу две «скорые». Одна сделана на базе фургона 2705. Ниже стоит 32214 с полной подписью «Скорая медицинская помощь». Опознать санитарную машину спереди помогают красная полоса на борту и маяк над кабиной.',
      'Two ambulances feature on the later Incotex carton. One is based on the 2705 van. Below it the 32214 has a separate entry for emergency medical services. A red stripe and roof beacon are visible through the window.',
    ]),
  ],
  disa: [
    gazelle([
      'В основе «Бастиона» легко узнать «ГАЗель», хотя над лобовым стеклом у него выступает броня. На общей коробке «Инкотекса» есть перечень базовых фургонов и автобусов. Собственное имя броневика и номер ДИСА-2952-01 в этот список не попали.',
      'The armoured projection above the windscreen marks out the Bastion. The later Incotex family carton lists the underlying GAZelle vans and buses, without the Bastion name or its DISA-2952-01 number.',
    ]),
  ],
};

export const moskvichLate: Text = [
  'В девяностые рисунок «Радуги» сохранили, но печатали его уже на более шероховатом картоне. Следующей упаковкой для «Москвичей» стала универсальная белая коробка «Агата».',
  'In the 1990s the Rainbow artwork was printed on rougher card. Agat’s standard white carton was the next box used for the Moskvich range.',
];
const zhiguliLate: Text = [
  'В девяностые на смену цветным коробкам «Жигулей» пришла универсальная белая коробка «Агата».',
  'In the 1990s Agat’s standard white carton replaced the colourful Zhiguli boxes.',
];
const rafLate: Text = [
  'В девяностые привычную коробку с разноцветными полосами и крупными буквами RAF сменила универсальная белая коробка «Агата».',
  'In the 1990s Agat’s standard white carton replaced the striped box with the large RAF lettering.',
];
// Only editions still in production during the change of packaging share this closing.
const laterBoxes: Partial<Record<Key, Text>> = {
  a3: moskvichLate,
  a4: moskvichLate,
  a5: moskvichLate,
  a6: moskvichLate,
  a8: moskvichLate,
  a12: moskvichLate,
  a19: moskvichLate,
  a9: zhiguliLate,
  a11: zhiguliLate,
  a17: zhiguliLate,
  a39: zhiguliLate,
  a40: zhiguliLate,
  a18: rafLate,
  a25: rafLate,
  a27: rafLate,
  a15: [
    'В девяностые вместо цветных коробок с названием «Чайка» для ГАЗ-13 стали использовать универсальные белые коробки «Агата».',
    'In the 1990s Agat’s standard white cartons replaced the colourful GAZ-13 boxes bearing the Chaika name.',
  ],
};
export function linePackaging(id: string | undefined, russian: boolean) {
  const key = (Object.keys(saratovPackagingIds) as Key[]).find(
    (k) => saratovPackagingIds[k] === id,
  );
  if (!key) return undefined;
  const lang = russian ? 0 : 1;
  const editions = histories[key].map((x) => localizeBox(x, russian));
  return { editions, closing: laterBoxes[key]?.[lang] ?? '' };
}

export function localizeBox(x: Chapter, russian: boolean): BoxEdition {
  const lang = russian ? 0 : 1;
  const prefix = 'assets/saratov/packaging/';
  return {
    period: typeof x.period === 'string' ? x.period : x.period[lang],
    title: x.title[lang],
    text: x.body[lang],
    artCaption: x.artCaption?.[lang],
    windowFirst: x.windowFirst,
    windowCaption: x.caption?.[lang] ?? (russian ? 'Сторона с окном' : 'Window side'),
    variants: x.pictures.map((v) => ({
      label: v.label[lang],
      ...(v.secondCaption && { artCaption: v.secondCaption[lang] }),
      art: v.frontOnly ? '' : prefix + (v.back ?? v.key) + '-art.webp',
      window: prefix + v.key + '-window.webp',
    })),
  };
}
