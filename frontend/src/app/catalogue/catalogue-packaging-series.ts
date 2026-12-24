import type { BoxEdition } from './catalogue-packaging-data';

// Each entry points to a catalogue UUID. An A-number alone can identify several releases.
export const saratovPackagingIds = {
  a10: 'cfe445d8-a363-4d3f-b363-08e891fec263',
  a11: 'ab201d06-1a4d-4232-9360-4e37ef4a3646',
  a12: '57f7aa6e-4f73-4065-b57e-3337055dc447',
  a13: '8fbb247a-0763-4d26-9591-d9e58187fba0',
  a14: 'e0043d18-c72a-4bcb-a22f-f926ba51afbd',
  'a15-electric': 'f03f1fbc-69ad-4ace-8166-5b9f8b613b7f',
  a15: '3a09931a-9b95-44d8-8494-bedf32a4c0e4',
  a16: '2ac92f8e-c15d-42f3-819a-dd954c1769af',
  a17: '5073811c-2749-4c38-ab59-7e6561868966',
  a18: '8bda3b30-b1ad-44dd-8489-fb0968468ffa',
  a19: 'e11a1fd9-c970-4bd4-8af3-9461d496f158',
  a20: 'bda9fc22-47f8-46c2-b592-976b3276321a',
  a21: '260d118c-4fbb-443f-8488-a24228521e8e',
  a22: 'ae41602b-2597-4701-a7b4-d299d8d7e6b9',
  a23: 'ee5b337b-31d9-4624-ba45-e6627e65f5ec',
  a24: '8e131fde-2401-4a1d-9f90-365809992471',
  a25: 'f41ada15-7af8-454f-a6d9-445ae3b0ce2a',
  a26: 'fd4d4632-062c-4d33-b85f-172013d6d452',
  a27: '146c70fa-0249-4dbf-b397-39a56e52d218',
  a3: '0898b923-0941-49cf-95fe-582f4a3aac1e',
  a31: 'c547338c-e9aa-46a8-a7e4-4756af4518ab',
  a32: '008b4200-ca9d-43d6-b213-3ba8bf4bb1fc',
  a34: 'cef586aa-4564-41b8-8b01-53b0b5be0c35',
  a35: '893ca037-b9cd-47cd-bab9-9ab96851b6fe',
  a36: 'e231f01b-7312-4ccd-b19f-1d64d4ba7dcd',
  a37: '7bb1393d-421d-4ea0-a57a-1d19f0766d80',
  a38: '93ef9c89-1ff8-42a2-8fad-07849a91ccc1',
  a39: '8cf75bb9-476f-4d5f-9c5b-99dd58ccb985',
  a4: '01606bcd-5316-481c-b1f4-a6794d1d3606',
  a40: 'b0297de1-2219-49c3-a95e-ba1206d7bf24',
  a41: 'cd88b9a4-8ac6-4f35-a850-faccb92958a7',
  a42: '20db1c3f-a635-4aaf-9d60-bf2c1adad322',
  a5: '205c8c0b-ae8a-4574-aec4-0cc7602a7bf3',
  a6: 'd1ebc6f4-8cd8-40e5-b7f5-6f77130c26d7',
  a7: 'cbffb2b6-feed-4a0a-8eca-b218b0460dca',
  a8: 'a349bb9a-6491-406f-b91e-a7ffb6778fd2',
  a9: 'aaedbab6-7533-4d26-827d-7312c9e98d43',
  bizon: '35a52b22-fb6e-4836-bc1f-23981cc677cb',
  disa: 'fea677a9-ba02-4b3e-85f1-e602ba100650',
  dnepr2: '07a12767-1efe-4e71-8995-c86e579c0fed',
  'gaz-a': '7d72bd76-cdc3-4f3b-a40e-e4977c35e1ad',
  'gaz2705-combi': 'b965e337-b547-41b6-a107-556d5491ca0d',
  'gaz2705-fire': 'aba7a438-cdbe-454b-bc53-528c1405120c',
  gaz2705: '78076223-b06a-4464-bb43-9a223c9a3f93',
  gaz3221: '9cc721b6-4a92-4ed4-a1e8-959cd5a69fca',
  gaz32213: 'bc50596f-17b9-46da-9b8a-6f39e8ccde1d',
  gaz32214: 'cf0a1f7e-f491-4acb-879c-e2e7893be652',
  gaz704: 'b10e86e1-4b17-41d5-9343-e4ec3d14dc8f',
  kp248: 'fd6617e1-2012-4e9d-a2b0-25427d09a306',
  m2141: '79c236b7-f960-49a2-9412-0902d0efab02',
  skif: '3a597ae5-7e35-457c-b7c8-d28bab814b80',
  t1: 'e91550cb-f7e5-4c61-ba46-5ad3111f0369',
  t2: 'f4403b2f-917a-4aa3-ab0f-c1ff6d036dac',
  v2108: 'ba387050-31a8-4cfc-8cfa-e0f47f8bb36f',
  v2109: '42a408dd-d1e5-446e-b5ef-1ba124792742',
  v21099: '0ffdb744-d5c8-4dd6-83e9-6b89f955e9c2',
  v2110: 'ed4b6aef-7195-4c2c-b08e-70bbfee77205',
  v2112: '2d9578ce-ec5f-441a-8920-baadc2fd9bfb',
  v21213: '0ab27105-e9b2-4142-8db1-8954a8aacf5b',
} as const;

type Key = keyof typeof saratovPackagingIds;
type Text = readonly [string, string];
interface Variant {
  label: Text;
  key: string;
  frontOnly?: boolean;
  backOnly?: boolean;
  back?: string;
}
interface Chapter {
  period: string | Text;
  title: Text;
  body: Text;
  pictures: Variant[];
  caption?: Text;
  artCaption?: Text;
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
    'С одной стороны под окном крупно напечатано NOVOEXPORT, с другой девушка держит миниатюру на ладони. На торце перечислены сразу несколько «Москвичей». Какой из них лежал внутри, подсказывают штамп на клапане и вкладыш.',
    'A list of Moskviches fills one end panel. Next to a photo of the full-size car, a woman holds a miniature in her palm. The flap and insert identify the particular release.',
  ],
  box('novoexport'),
);
const rainbow = chapter(
  late,
  ['«Радуга»', 'The “Rainbow” box'],
  [
    'У окна три цветные полосы поворачивают под прямым углом и огибают надпись MOSKVITCH. На обороте летний пейзаж соседствует с зимним. В одной и той же «Радуге» продавали разные кузова. На клапанах часто встречаются два артикула — 51Д у обычных моделей и 96Д у машин с тамповкой.',
    'Three stripes turn around the window and frame MOSKVITCH. Summer and winter scenes share the back. This carton held several body styles. The flaps often carry 51Д for a standard car or 96Д for a pad-printed one.',
  ],
  box('rainbow'),
);
const games = chapter(
  ['Около 1978–1981 годов', 'Around 1978–1981'],
  ['К московской Олимпиаде', 'The Moscow Olympics'],
  [
    'У оранжево-белой коробки вдоль окна идёт чёрная полоса с надписью «Автомобили СССР». На торце видна эмблема Игр. Этот рисунок встречается на упаковке разных машин, а олимпийский выпуск выдают эмблема на кузове и артикул на клапане.',
    'A black band below the window reads “Автомобили СССР”. The Games emblem is on the end. Several cars shared the orange and white carton. The marking on the body and the product code on the flap help identify an Olympic edition.',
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
    'Под окном голубой коробки тянется красная полоса с белыми буквами. На обороте седан и универсал впервые оказались рядом, каждый со своей подписью. Для обеих машин хватало одной коробки. Остатки этого тиража попадались ещё в девяностые.',
    'A red band with white lettering runs under the window. The saloon and estate appear side by side, each with its own caption. The carton served both models. Old stock was still turning up in the 1990s.',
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
    'В длинной жёлтой коробке у «Нивы» и прицепа общее окно. Слева от него на советском выпуске стоит красный флажок, а над машиной напечатано «Лада 2121». У российского варианта на этом месте осталось короткое «Лада».',
    'One long window frames both the Niva and the trailer. The Soviet carton carries a red flag on the left and “Лада 2121” above the car. The Russian version shortens the name to “Лада”.',
  ],
  front('skif', ['Лада 2121', 'Lada 2121']),
  front('skif-ru', ['Лада', 'Lada']),
);
const volgaEarly = chapter(
  ['Около 1978–1979 годов', 'Around 1978–1979'],
  ['Первые «Волги»', 'Early Volga boxes'],
  [
    'У ранней красной коробки под окном крупно напечатано NOVOEXPORT. На обороте на двух осенних фотографиях видны сразу оба кузова — синий седан и оранжевый универсал.',
    'The early red box has NOVOEXPORT in large letters below the window. Two autumn photographs on the back show a blue saloon and an orange estate.',
  ],
  box('volga-neo'),
);
const volga = chapter(
  ['Конец 1970-х — начало 1990-х', 'Late 1970s – early 1990s'],
  ['Золотая и белая «Волга»', 'Gold and white Volga lettering'],
  [
    'На чёрной полосе под окном название «Волга» сначала тиснили золотом. На обороте рядом с фотографией оставалась надпись «ГАЗ-24». В середине восьмидесятых появился вариант с белыми буквами и без этой подписи. Старые коробки ещё встречались в 1987 году.',
    'The name on the black band was initially stamped in gold, with “ГАЗ-24” beside the photograph on the back. White lettering and a back without the caption followed. The gold version was still in use in 1987.',
  ],
  box('volga', ['Золотая надпись', 'Gold lettering']),
  box('volga-white', ['Белая надпись', 'White lettering']),
);
const volgaRu = chapter(
  ['С начала девяностых', 'From the early 1990s'],
  ['«Автомобили России»', '“Cars of Russia”'],
  [
    'У российской коробки сохранилась знакомая красная рамка. Изменилось то, что под окном. Место названия «Волга» на чёрной полосе заняла надпись «Автомобили России».',
    'The familiar red surround remained, but the black band under the window now read “Автомобили России” in place of the Volga name.',
  ],
  front('volga-ru'),
);
const raf = chapter(
  ['1980-е годы', '1980s'],
  ['Полосатая коробка RAF', 'The striped RAF box'],
  [
    'На жёлтых торцах издалека видны три белые буквы RAF на чёрном поле. Разноцветные полосы переходят с торца на длинные стороны. На обороте между двумя надписями RAF помещена фотография микроавтобуса. В этой узкой коробке уже нет глубокого ложемента ранних выпусков.',
    'Bold white RAF lettering stands out on black panels at the ends. Stripes wrap around the yellow carton. A minibus photograph sits between two RAF signs on the back. This narrower box dispenses with the deep tray used on early releases.',
  ],
  box('raf'),
);
const rbBlue = chapter(
  ['1980-е годы', '1980s'],
  ['Синяя коробка «Руссо-Балт»', 'The blue Russo-Balt carton'],
  [
    'Огромная золотистая «Р» поднимается почти на всю высоту коробки. Справа от названия в три строки набрано «Модель автомобиля. Масштаб 1:43». На обороте несколько старинных автомобилей, как на раскрытых страницах альбома. Эту коробку использовали для разных кузовов.',
    'A tall gold Р takes up almost the full height of the front. Russian lettering on the right gives the scale. The pictures on the back look like the open pages of an album. This design served several body styles.',
  ],
  box('rb-blue'),
);
const rbRed = chapter(
  ['Советские выпуски', 'Soviet production'],
  ['Красная RUSSO•BALT', 'The red RUSSO•BALT carton'],
  [
    'У красной коробки справа от окна вертикально набрано Metal. Внизу видны масштаб и MADE IN U.S.S.R. На обороте рядом с автомобилем помещён овальный портрет дамы в шляпе.',
    'Metal runs vertically beside the window. The scale and MADE IN U.S.S.R. are printed below. An oval portrait of a lady in a hat appears next to the car on the back.',
  ],
  box('rb-red'),
);
const rbBrown = chapter(
  ['Разные годы', 'Various years'],
  ['Бордовая RUSSO•BALT', 'The burgundy RUSSO•BALT carton'],
  [
    'У бордового варианта под окном справа уместилась английская надпись COLLECTION SCALE MODEL OF CARS. Золотые буквы отбрасывают длинную тень. Похожая коричневая упаковка встречалась вновь уже в двухтысячных, так что по цвету картона год выпуска определить трудно.',
    'Small English lettering fills the lower right corner. The gold letters cast long shadows. Similar brown cartons returned in the 2000s, so colour alone is a poor guide to age.',
  ],
  front('rb-brown'),
);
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
      ['Поздние выпуски семейства', 'Later GAZelle range'],
      ['Общая коробка «ГАЗели»', 'The shared GAZelle carton'],
      body,
      box('gazelle'),
    ),
    artCaption: ['Перечень моделей', 'Model list'],
  };
}
const artOnly = (key: string, label: Text): Variant => ({ key, label, backOnly: true });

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
    games,
    rainbow,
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
    games,
    rainbow,
    chapter(
      ['1980-е годы', '1980s'],
      ['Экспортный «Аэрофлот»', 'Aeroflot for export'],
      [
        'У 427-го «Аэрофлот» известна ещё одна упаковка. В экспортном блистере Moskvich Elite весь бок универсала виден сквозь прозрачный пластик. Обычная «Радуга» в это время тоже оставалась в продаже.',
        'An Aeroflot 427 also survives in a Moskvich Elite blister. Its clear cover shows the whole side of the estate. The Rainbow carton remained in use alongside it.',
      ],
    ),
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
    rainbow,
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
    rainbow,
  ],
  a7: [
    chapter(
      early,
      ['Зелёная коробка А7', 'The green A7 carton'],
      [
        'В 1976 году у 403-го появилась собственная тёмно-зелёная коробка. Красный седан на рисунке едет влево. В углу отдельно выделен номер А7, а на торце почти всю высоту занимают цифры «403».',
        'The 403 first had its own dark green box in 1976. A red saloon travels to the left. A7 appears in the corner, and the number 403 fills almost the entire end panel.',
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
  ],
  a8: [
    chapter(
      '1976–1978',
      ['Две патрульные коробки', 'Two patrol cartons'],
      [
        'На первом рисунке над жёлтым седаном крупно написано «Патрульная». В 1978 году появилась жёлтая коробка с синей полосой PATROL CAR. На ней хорошо видны маячок и герб на двери. В девяностые старую патрульную упаковку использовали ещё раз.',
        'The first design reads “Патрульная” above a yellow saloon. A yellow box with a blue PATROL CAR band followed in 1978. The picture shows the beacon and door crest. Old patrol cartons returned in the 1990s.',
      ],
      artOnly('patrol-ru', ['Патрульная', 'Патрульная']),
      box('patrol-en', ['Patrol Car', 'Patrol Car']),
    ),
    {
      ...rainbow,
      body: [
        'С 1979 года жёлтые патрульные седаны стали попадаться и в «Радуге». У такого 412-го на коробке уже нет рисунка милицейской машины. О служебном оформлении напоминает штамп 96Д, общий для нескольких вариантов с тамповкой.',
        'From 1979 the yellow patrol car also came in a Rainbow carton. The police car disappeared from the illustration. The 96Д stamp was shared with several other pad-printed releases.',
      ],
    },
  ],
  a10: [
    chapter(
      early,
      ['Декаль «ИЖ»', 'The ИЖ transfer'],
      [
        'Для ижевской модели приспособили коробку обычного 412-го с зимней дорогой. К печатному оформлению добавляли небольшую переводную надпись «ИЖ». Сам индекс А10 отлит на днище машинки.',
        'The Izhevsk car used the winter-road carton from the standard 412. A small ИЖ transfer was added to the printed design. The A10 number appears on the base of the model.',
      ],
    ),
    neo,
  ],
  a12: [
    {
      ...neo,
      body: [
        'Когда в 1977 году появился «Комби», у саратовского семейства уже была общая красная коробка. На её торце среди других названий встречается «ИЖ-1500». Так пятидверный «Комби» можно узнать по упаковке, хотя на обороте изображена совсем другая машина.',
        'When the Kombi arrived in 1977 the family already shared a red carton. “ИЖ-1500” appears in the list on the end even though the picture on the back shows a different car.',
      ],
    },
    rainbow,
  ],
  a19: [
    {
      ...rainbow,
      body: [
        'Пикап вышел, когда в ходу уже была «Радуга». На коробке он входит в общий перечень «Москвичей». На клапанах встречается знакомый по легковым машинам артикул 51Д. У части пикапов начала восьмидесятых есть и собственный штамп 98Д. Последнюю восьмёрку на слабом оттиске легко принять за шестёрку.',
        'The pickup arrived when Rainbow cartons were already in use. It appears on the list alongside the passenger cars and sometimes shares their 51Д code. Some early 1980s pickups have a separate 98Д stamp. A faint 8 can look like a 6.',
      ],
    },
  ],
  m2141: [
    chapter(
      ['Конец 1980-х годов', 'Late 1980s'],
      ['На коробке раньше, чем внутри', 'On the box before it was inside'],
      [
        'Красный 2141-й появился на рисунке раньше, чем готовая миниатюра поступила в продажу. Пока её ждали, в такие коробки укладывали в том числе 408-е и 412-е. Коллекционеры прозвали коробку «с терминатором» из-за водителя в тёмных очках.',
        'The red 2141 appeared in print before the miniature went on sale. The 408 and 412 were among the cars sold in the meantime in this carton, nicknamed the Terminator after the driver in sunglasses.',
      ],
      box('late'),
    ),
    chapter(
      ['Серийные выпуски', 'Production models'],
      ['От «Радуги» до «Агата»', 'From Rainbow to Agat'],
      [
        'Сам пятидверный «Москвич» встречается и в коробке MOSKVITCH с цветными полосами. У более позднего «Агата» под окном появились название предприятия и полное обозначение «Москвич-2141».',
        'The five-door car itself can be found in the striped MOSKVITCH box. Later Agat packaging gives both the maker and the full Москвич-2141 designation below the window.',
      ],
      box('rainbow', ['Радуга', 'Rainbow']),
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
    lada,
  ],
  a11: [
    chapter(
      early,
      ['Своя коробка для универсала', 'A box for the estate'],
      [
        'У «двушки» на торце вместо 2101 стоит 2102. На оранжево-красной коробке под окном светлыми буквами набрано NOVOEXPORT, а справа от надписи виден знак экспортного объединения. В такой коробке сохранилась и машинка цвета охры.',
        'The estate carries 2102 on the end. On the orange-red carton pale NOVOEXPORT lettering runs below the window, with the export emblem to the right. An ochre estate survives in this design.',
      ],
      box('lada02'),
    ),
    ladaNeo,
    lada,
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
        'В комплекте «Скиф-М» занимал правую часть длинной коробки. Слева стояла «Нива», а над крышкой прицепа виднелась картонная вставка с треугольником из красных точек. У двух выпусков различается и название машины над окном.',
        'The Skif-M sits on the right of the long carton, the Niva on the left. A card spacer with a triangle of red dots sits above the trailer lid. The two versions differ in the name above the window.',
      ],
    },
  ],
  a13: [
    {
      ...volgaEarly,
      body: [
        'У оливкового универсала сохранилась коробка за март 1979 года. На обороте он делит место с седаном, а под окном крупными буквами напечатано NOVOEXPORT. Вскоре здесь появилось название самой машины.',
        'An olive estate survives with a carton dated March 1979. The reverse shows both body styles, while NOVOEXPORT fills the band under the window. The car’s own name would soon take its place.',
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
      ['Что скрывает синяя коробка', 'What the blue box held'],
      [
        'Синюю коробку с цветной окантовкой окна придумали для электрифицированной «Чайки». Позднее в неё попадали и обычные ГАЗ-13. Известен такой комплект 1987 года с пластмассовым днищем.',
        'The striped blue box was designed for the electric Chaika but later also held regular cars. One such 1987 example has a plastic base.',
      ],
      box('chaika-blue'),
    ),
  ],
  'a15-electric': [
    chapter(
      ['Начало 1980-х годов', 'Early 1980s'],
      ['«Чайка» с подсветкой', 'The light-up Chaika'],
      [
        'У синей коробки окно обведено белой, голубой и золотистой полосами. На обороте такие же полосы тянутся за чёрным автомобилем. Самая важная деталь здесь — мелкое слово «электрифицированная» под названием «Чайка».',
        'White, blue and gold lines frame the window and trail behind the black car on the back. The small word “электрифицированная” under Чайка identifies the electric version.',
      ],
      box('chaika-blue'),
    ),
    chapter(
      ['Вторая половина 1980-х', 'Late 1980s'],
      ['Второй срок коробки', 'A second life for the box'],
      [
        'В сохранившейся коробке со штампом «II 89» указан артикул 100Д и цена 9 рублей 40 копеек. К этому времени старую упаковку уже использовали для обычных «Чаек». У самой модели с подсветкой сохранились контакты и проводка.',
        'A surviving carton stamped “II 89” carries code 100Д and a price of 9 roubles 40 kopecks. By then the design was also used for regular cars. The light-up model has electrical contacts and wiring.',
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
        'Ранний РАФ стоял в глубоком формованном ложементе. На коробке даже объясняли, как освободить машинку. У обычного микроавтобуса встречается артикул 133Д. У РАФа с переводной полосой сохранилась коробка за октябрь 1980 года со штампом 134Д и ценой 6 рублей 50 копеек.',
        'Early minibuses sat in a deep moulded tray. The carton explained how to remove the model. A standard bus can carry code 133Д. One with a transfer stripe survives in an October 1980 carton marked 134Д and priced at 6 roubles 50 kopecks.',
      ],
    ),
    raf,
  ],

  a21: [
    chapter(
      ['1980 год и последующие выпуски', '1980 and later releases'],
      ['Олимпийский РАФ', 'The Olympic RAF'],
      [
        'На коробке олимпийского РАФа рядом с артикулом 134Д-ОЛ можно встретить цену 8 рублей 50 копеек. Внутри микроавтобус стоял в формованном ложементе. В описании Игр менялось время глагола. В одних экземплярах микроавтобусы ещё «будут обеспечивать» работу Олимпиады, в других уже «обеспечивали». Когда именно сменился текст, пока неясно.',
        'The Olympic RAF carton can carry code 134Д-ОЛ and a price of 8 roubles 50 kopecks. Inside, the vehicle sat in a moulded tray. Two versions describe the minibuses’ work at the Games, one in the future tense and the other in the past. The date of the change remains uncertain.',
      ],
    ),
  ],
  a22: [
    {
      ...rbRed,
      body: [
        'Для открытого «Торпедо» сначала выпускали собственную коробку. У раннего RUSSO•BALT высокая золотистая R идёт вдоль окна, справа напечатано Metal. Оформление с портретом дамы встречается и у других кузовов.',
        'The open Torpedo began with its own packaging. A tall gold R borders the window, with Metal on the right. The design featuring a portrait of a lady was also used for other bodies.',
      ],
    },
    rbBlue,
    rbBrown,
  ],
  a32: [
    {
      ...rbBlue,
      body: [
        'Высокая крыша лимузина почти касается верхнего края окна. На синей коробке под ним написано только «Руссо-Балт». Среди нескольких машин на обороте есть и закрытый автомобиль, но определить кузов по одному этому рисунку нельзя.',
        'The limousine roof nearly touches the upper edge of the window. The blue carton names only the Russo-Balt family. A closed car appears among the vehicles on the back, although the illustration was shared by several bodies.',
      ],
    },
    rbBrown,
  ],
  a35: [
    {
      ...rbBlue,
      body: [
        'Сквозь длинное окно хорошо видно, где у «Ландоле» кончается жёсткая крыша и начинается складной верх над задним сиденьем. На общей синей коробке название кузова под окном не печатали.',
        'The long window shows where the Landaulet’s fixed roof gives way to a folding section over the rear seat. The shared blue carton has no body-style name below the window.',
      ],
    },
    rbBrown,
  ],
  a36: [
    {
      ...rbRed,
      body: [
        'В широком окне красной коробки хорошо видны оба ряда сидений «Дубль-фаэтона». Справа напечатано Metal, а масштаб уместился в маленьком светлом прямоугольнике. На другой стороне — портрет дамы и старинный автомобиль.',
        'The red carton shows both rows of seats of the Double Phaeton through its broad window. Metal appears vertically beside it and the scale sits in a small pale panel. A portrait and an early motor car fill the back.',
      ],
    },
    rbBlue,
    rbBrown,
  ],
  a37: [
    {
      ...rbBlue,
      body: [
        'Для «Лимузина-Берлин» использовали и общую синюю коробку. Сама машина видна сбоку, а по рисункам на обороте можно сравнить открытые и закрытые кузова семейства. На торце у таких коробок бывает и экспортная этикетка.',
        'The Limousine Berlin also used the common blue carton. Its window shows the car in profile, while the illustrations compare open and closed bodies. An export label sometimes survives on the end.',
      ],
    },
    rbBrown,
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
        'На коробках готового «Эскорта» встречается артикул 143Д, на наборах для сборки — 149Д. Выпускал «Эскорт» и Горьковский автозавод. В его голубой коробке сохранился бумажный вкладыш с артикулом СГО-876Д.',
        'The assembled Escort carries code 143Д and the kit 149Д. The Gorky factory also made an Escort. A surviving paper slip in its blue box gives code СГО-876Д.',
      ],
    ),
  ],
  a24: [
    {
      ...volga,
      body: [
        'У медицинского универсала знакомая красная коробка с надписью «Волга». Заметная деталь внутри — прорези под колёса, которые удерживали машину на месте. У «Скорой помощи» свой артикул 168Д. На упаковке встречаются оба обозначения универсала — 24-02 и 24-03.',
        'The ambulance estate used the familiar red Volga carton. Slots in the insert held its wheels in place. The ambulance has code 168Д. Both 24-02 and 24-03 appear in packaging descriptions.',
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
      ...volga,
      body: [
        'На коробке за ноябрь 1981 года у патрульной «Волги» есть прорези под колёса. Встречается и длинный вкладыш со штампом 120Д. Этот артикул ставили также на другие седаны с печатью на кузове, поэтому важны и рисунок на дверях, и оборудование на крыше.',
        'A November 1981 patrol Volga box has wheel slots. A long card insert can carry code 120Д, also used on other printed saloons. Door markings and roof equipment help distinguish the patrol car.',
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
      ['С 1985 года', 'From 1985'],
      ['Длинная коробка ZIL•115', 'The long ZIL•115 carton'],
      [
        'Лимузин занял почти всю длину окна. На тёмной полосе под ним в отдельной рамке стоит ZIL•115. На обороте чёрная машина выделяется на розоватом городском пейзаже. У этого выпуска на клапане встречается артикул 286Д.',
        'The limousine fills the long window. A separate panel in the dark lower band reads ZIL•115. The black car stands out against a pale pink cityscape on the reverse. The flap can carry code 286Д.',
      ],
      box('zil115'),
    ),
  ],
  a38: [
    chapter(
      ['Со второй половины 1980-х годов', 'From the second half of the 1980s'],
      ['«Волга» из Саратова и из Горького', 'Volgas from Saratov and Gorky'],
      [
        'Саратовский ГАЗ-3102 встречается в красной коробке «Волга» с белыми буквами на чёрной полосе. Такой же рисунок знаком по ГАЗ-24. Уточнить происхождение комплекта помогает артикул 310Д на клапане. У горьковской модели был свой вкладыш СГО-1015Д и отдельная жёлто-красная коробка «Сувенир».',
        'The 3102 can come in a carton that looks just like the GAZ-24 box, with the same black band and two body styles on the back. Saratov examples carry code 310Д. The Gorky version has its own СГО-1015Д slip and a separate yellow and red souvenir design.',
      ],
      box('volga-white'),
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
  ],
  a41: [
    chapter(
      ['С конца 1986 года', 'From late 1986'],
      ['Звезда на торце', 'A star on the end'],
      [
        'У зелёной коробки красная звезда на торце переходит в диагональные полосы у окна. На обороте изображён красный микроавтобус. Сохранилась коробка «Тантала» со штампом за декабрь 1986 года. У других выпусков на похожем картоне встречается этикетка УАЗа.',
        'The red star on the end of the green carton leads into diagonal bands by the window. A red minibus appears on the back. A surviving Tantal box is stamped December 1986. Similar cartons can have a UAZ label.',
      ],
      box('uaz452'),
    ),
  ],
  'gaz-a': [
    chapter(
      ['С конца 1980-х годов', 'From the late 1980s'],
      ['Автомобиль с гравюры', 'An engraved motor car'],
      [
        'Спереди у ГАЗ-А синяя рамка и чёрная полоса с красными буквами. На обороте между двумя красными полями помещён чёрно-белый рисунок открытого автомобиля. Одна из ранних известных коробок датирована февралём 1989 года.',
        'The front of the GAZ-A carton has a blue surround and red lettering on black. A monochrome picture of the open car sits between two red panels on the back. One early example is dated February 1989.',
      ],
      box('gaza'),
    ),
  ],
  a39: [
    {
      ...vaz57,
      body: [
        '«Пятёрка» и «семёрка» делили одну синюю коробку с надписью «Жигули». С оборота на нас смотрят два красных седана. Под фотографиями ещё стоят оба индекса, VAZ-2105 и VAZ-2107. У одной из первых «пятёрок» на клапане сохранилась дата — август 1984 года.',
        'The two saloons shared a blue box marked Жигули. On the back each red car still has its own caption, VAZ-2105 or VAZ-2107. The flap on one early 2105 box is dated August 1984.',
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
        'У седана 21099 за задним стеклом видна короткая крышка багажника. По ней его легко отличить в окне общей синей коробки ВАЗ от похожей спереди «девятки». К концу десятилетия встречаются и модели на подставке. Какая упаковка была у самых первых седанов, пока неизвестно.',
        'A short boot lid behind the rear glass distinguishes the 21099 from the five-door Samara in the shared blue VAZ box. Some late 1990s examples sit on display bases. The very first carton has yet to be identified.',
      ],
      box('lada-ru'),
    ),
  ],
  v2110: [
    chapter(
      ['Со второй половины 1990-х годов', 'From the late 1990s'],
      ['«Десятка» на подставке', 'The 2110 on a plinth'],
      [
        'У ранних ВАЗ-2110 «Аргона» под колёсами появилась отдельная подставка. Вместе с ней в коробку вкладывали листок с данными модели. До этого несколько разных ВАЗов годами делили синюю коробку с двумя красными седанами.',
        'The early Argon 2110 sat on its own plinth and came with a model-specific insert. Several earlier VAZ models had shared a blue carton showing two red saloons for years.',
      ],
    ),
    chapter(
      ['2000-е годы', '2000s'],
      ['Серебристая коробка', 'The silver carton'],
      [
        'У «Агата» название ВАЗ-2110 вынесли под окно. Даже когда коробки стоят вплотную друг к другу, индекс виден в правом нижнем углу.',
        'Agat placed the VAZ-2110 designation under the window. It remains visible at the bottom right even when the boxes stand side by side.',
      ],
      front('silver-2110'),
    ),
  ],
  v2112: [
    chapter(
      ['2000-е — начало 2010-х', '2000s – early 2010s'],
      ['От прозрачного бокса к рифлёному картону', 'From a clear case to corrugated card'],
      [
        'Для ВАЗ-2112 начала двухтысячных упоминают прозрачный бокс. Точные годы его выпуска пока неизвестны. Сохранились и более поздние «двенадцатые» в коробках «Инкотекса» из рифлёного картона.',
        'Early five-door 2112s are reported in clear cases. The exact years of use are still uncertain. Later examples survive in corrugated Incotex cartons.',
      ],
    ),
  ],
  v21213: [
    chapter(
      russia,
      ['Два поколения «Нивы»', 'Two generations of Niva'],
      [
        'На знакомой зелёной коробке напечатано LADA 2121. У «Тайги» в индексе на одну цифру больше — 21213. Даже без вкладыша её выдаёт задняя дверь, которая опускается почти до бампера. Первую коробку с полным обозначением 21213 ещё предстоит датировать.',
        'The familiar green box reads LADA 2121. The Taiga carries an extra digit, 21213. Even without its insert, the tailgate reaching almost to the bumper identifies the later car. The earliest carton bearing the full 21213 number is still undated.',
      ],
    ),
  ],
  bizon: [
    chapter(
      ['С конца 1990-х годов', 'From the late 1990s'],
      ['«Бизон» под тентом', 'Under the Bizon’s canvas top'],
      [
        'Пикап на базе «Нивы» встречается под двумя названиями — «Нива-Бизон» и ФВК-2302. За кабиной виден грузовой кузов с тентом, который нередко отличается по цвету от самой кабины. Каким был первый заводской вкладыш «Бизона», пока неизвестно.',
        'The pickup appears under both Niva and its own name, Bizon. Its full designation is FVK-2302. The cargo bed directly behind the cab often has a contrasting canvas top. The first factory insert has yet to be identified.',
      ],
    ),
  ],
  kp248: [
    chapter(
      ['Комплектация', 'Set contents'],
      ['Полевая кухня за УАЗом', 'The field kitchen behind a UAZ'],
      [
        'Под общим названием «УАЗ с прицепом» встречаются разные комплекты. Иногда за автомобилем стоит полевая кухня. Её выдают крышки котлов и дымовая труба. У грузового ГАЗ-704 на том же месте обычный кузов с бортами. Отдельная заводская коробка с обозначением КП-2-48 пока неизвестна.',
        'The description “UAZ with trailer” may also refer to a field kitchen. Boiler lids and a chimney distinguish it from the plain cargo bed of a GAZ-704. A dedicated factory carton marked КП-2-48 has yet to be documented.',
      ],
    ),
  ],
  gaz704: [
    {
      ...roadSet,
      body: [
        'В длинном окне сразу за УАЗом виден ГАЗ-704. У прицепа одна ось, низкие борта и съёмный верх. На синей коробке набора рядом с триколором напечатано TANTAL и SARATOV. Для одного УАЗа хватало обычной короткой коробки.',
        'The long window reveals a GAZ-704 behind the UAZ. It has a single axle, low sides and a removable cover. TANTAL and SARATOV appear beside the tricolour on a blue version of the set. A UAZ on its own fitted a shorter carton.',
      ],
    },
  ],
  dnepr2: [
    chapter(
      ['Масштаб 1:30', 'Scale 1:30'],
      ['Мотоцикл в прозрачном боксе', 'A motorcycle in a clear case'],
      [
        '«Днепр-2» с коляской занимает почти всю ширину прозрачного бокса. У полных комплектов сохранилась даже узкая лента, которой крепили мотоцикл. У этой миниатюры свой масштаб — 1:30, крупнее привычного автомобильного 1:43.',
        'The Dnepr-2 and its sidecar fill most of the clear case. Some complete sets still have the thin retaining strap. At 1:30 the motorcycle is on a larger scale than the familiar 1:43 cars.',
      ],
    ),
  ],
  t1: [
    {
      ...chapter(
        ['Советские выпуски', 'Soviet production'],
        ['«Беларусь» и «Трактороэкспорт»', 'Belarus and Traktoroexport'],
        [
          'В узком чёрном обрамлении окна видны высокие задние колёса трактора. Над окном напечатано MTZ-82, сверху — Belarus. Почти весь чёрный оборот отдан названию TRAKTOROEXPORT. На одной из таких коробок уцелел штамп от 16 февраля 1991 года.',
          'Tall rear wheels fill the black-edged window. MTZ-82 appears above it and Belarus on top. TRAKTOROEXPORT fills the black reverse. One surviving carton bears a stamp dated 16 February 1991.',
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
        'На светлой полосе под окном крупно напечатано BULLDOZER DZ-117. Окно захватывает и верх коробки, так что отвал и гусеницы можно рассмотреть с двух сторон. Т-2 — номер миниатюры в саратовской серии, а ДЗ-117 — обозначение самой машины.',
        'BULLDOZER DZ-117 runs across the pale band below the window. The opening extends over the top, giving two views of the blade and tracks. T-2 is the Saratov miniature’s number, DZ-117 the designation of the real machine.',
      ],
      front('solo-t2'),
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
      'На борту пожарного фургона читается «Москва, 15». На общей коробке поздних «ГАЗелей» такой строки нет. В перечень попал сам фургон 2705, без номера пожарной части. По этому перечню нельзя установить, как упаковывали первые машины со старой облицовкой.',
      'The fire van carries “Москва, 15” on its side. The later family carton lists the underlying 2705 van without a fire station number. This list leaves the original packaging of the early grille version an open question.',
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

export function lineEditions(id: string | undefined, russian: boolean): BoxEdition[] | undefined {
  const key = (Object.keys(saratovPackagingIds) as Key[]).find(
    (k) => saratovPackagingIds[k] === id,
  );
  if (!key) return undefined;
  const lang = russian ? 0 : 1;
  const prefix = 'assets/saratov/packaging/';
  return histories[key].map((x) => ({
    period: typeof x.period === 'string' ? x.period : x.period[lang],
    title: x.title[lang],
    text: x.body[lang],
    artCaption: x.artCaption?.[lang],
    windowCaption: x.caption?.[lang] ?? (russian ? 'Сторона с окном' : 'Window side'),
    variants: x.pictures.map((v) => ({
      label: v.label[lang],
      art: v.frontOnly ? '' : prefix + (v.back ?? v.key) + '-art.webp',
      window: v.backOnly ? '' : prefix + v.key + '-window.webp',
    })),
  }));
}
