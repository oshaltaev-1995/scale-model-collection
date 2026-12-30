import {
  elers,
  jubilee,
  linePackaging,
  localizeBox,
  moskvichLate,
} from './catalogue-packaging-series';

import { moskvich408, moskvich412, saratovPackagingIds as ids } from './catalogue-packaging-ids';

export interface BoxEdition {
  title: string;
  period: string;
  text: string;
  variants: { art: string; window: string; label: string; artCaption?: string }[];
  artCaption?: string;
  windowFirst?: boolean;
  windowCaption: string;
}

export function packagingFor(itemId: string | undefined, russian: boolean) {
  const extra = linePackaging(itemId, russian);
  if (!extra && itemId !== moskvich408 && itemId !== moskvich412) return null;
  const is408 = itemId === moskvich408;
  const model = is408 ? '408' : '412';
  const t = (ru: string, en: string) => (russian ? ru : en);
  const pair = (key: string, label = '', art = key) => ({
    art: 'assets/saratov/packaging/' + art + '-art.webp',
    window: 'assets/saratov/packaging/' + key + '-window.webp',
    label,
  });
  const windowCaption = t('Сторона с окном', 'Window side');
  const editions: BoxEdition[] = extra?.editions ?? [
    {
      period: t('Около 1973–1975 годов', 'Around 1973–1975'),
      title: is408
        ? t('«Москвич 408» с индексом А2', 'The 408 marked A2')
        : t('«Москвич 412» с индексом А1', 'The 412 marked A1'),
      text: is408
        ? t(
            'На первых жёлто-синих коробках над красным седаном стояло «Москвич 408 А2». На основании коробки повторялся тот же индекс. В такую упаковку укладывали ранние 408-е с решёткой и бампером, отлитыми заодно. Привычный индекс А1 закрепился за моделью в 1975 году.',
            'The earliest yellow and blue boxes read “Москвич 408 А2” above a red saloon. The same number appears underneath the carton. Early 408s with the grille and bumper cast in one piece came in this design. A1 became the regular number for the 408 in 1975.',
          )
        : t(
            'У ранних саратовских седанов почти одинаковые жёлто-синие коробки с красным «Москвичом» на летней дороге. В правом верхнем углу рядом с названием 412-го стоит А1, а у 408-го — А2. Под окном поперёк надписи MOSKVITCH напечатано SOUVENIR. Привычный индекс А2 закрепился за 412-м в 1975 году.',
            'Both early Saratov saloons came in yellow and blue boxes showing a red Moskvich on a summer road. In the top right corner the 412 carries A1 and the 408 carries A2. Below the window, SOUVENIR is printed across the word MOSKVITCH. The 412 took its familiar A2 designation in 1975.',
          ),
      variants: [pair('early-' + model)],
      windowCaption: is408
        ? t('Маркировка на основании', 'Marking on the underside')
        : windowCaption,
    },
    {
      period: t('Около 1975–1976 годов', 'Around 1975–1976'),
      title: t('Одна коробка на шесть моделей', 'One box for six models'),
      text: t(
        'На рисунке перед заводом выстроились три «Москвича», а на чёрной полосе снизу перечислены сразу шесть — 408, 412, 426, 427, 433 и 434. При упаковке напротив нужного номера пробивали отверстие. Отсюда и прозвище коробки — «дырчатая». ' +
          (is408
            ? 'У 408-го отметка приходилась на самый край ряда, под первой тройкой цифр.'
            : 'У 412-го отверстие находилось под вторым номером слева, между 408 и 426.'),
        'Three Moskviches stand outside the factory, yet the black strip underneath lists six models — 408, 412, 426, 427, 433 and 434. The packer punched a hole beside the right number, giving the box its nickname, the “punched box”. ' +
          (is408
            ? 'The mark for the 408 is at the very start of the row.'
            : 'The 412 has the second position from the left, between 408 and 426.'),
      ),
      variants: [pair('six-' + model, '', 'six')],
      windowCaption: t('Пробивка у номера ', 'Punch mark by ') + model,
    },
    {
      period: t('1976 — весна 1977 года', '1976 – spring 1977'),
      title: t('Зимняя дорога', 'The winter road'),
      text: is408
        ? t(
            'В 1976 году у 408-го снова появилась своя коробка. На рисунке синий седан выходит из поворота на заснеженной дороге. Рамка вокруг рисунка бывает жёлтой, морковной или красной. Под окном белые буквы «Автомобили СССР» обведены тонкой линией, а на торце крупно напечатано «408».',
            'In 1976 the 408 once again had its own box. A blue saloon rounds a snowy bend within a yellow, orange or red border. A fine line frames the white lettering below the window, and a large 408 fills the end panel.',
          )
        : t(
            'На красной коробке 412-го тот же синий седан на снежном повороте, что и у 408-го. Под окном белая надпись «Автомобили СССР» в тонкой рамке. Различить коробки проще всего по крупным цифрам на торце. Номер повторяется и над зимним пейзажем.',
            'The red 412 box features the same blue saloon on a snowy bend as the 408. A thin frame surrounds the white lettering below the window. The large numbers on the end distinguish the two designs. Each number is repeated above the winter scene.',
          ),
      variants: is408
        ? [
            pair('408-yellow', t('Жёлтая', 'Yellow')),
            pair('408-orange', t('Морковная', 'Carrot orange')),
            pair('408-red', t('Красная', 'Red')),
          ]
        : [pair('412-red')],
      windowCaption,
    },
    {
      period: t('Рубеж 1976–1977 годов', 'Late 1976 – early 1977'),
      title: t('«Автомобили СССР»', '“Cars of the USSR”'),
      text: is408
        ? t(
            'Зимний пейзаж сохранили и на общей коробке. Над рисунком вместо «Москвич 408» напечатали «Автомобили СССР». Вокруг окна на жёлтой полосе перечислили сразу несколько моделей, в том числе «Жигули».',
            'The shared carton kept the winter scene. “Автомобили СССР” replaced “Москвич 408” above the picture. The yellow band around the window listed several models, including Zhigulis.',
          )
        : t(
            'Зимняя дорога осталась, а вместо индекса 412 над ней появилась надпись «Автомобили СССР». На жёлтой полосе вокруг окна перечислены сразу несколько моделей, среди них «Москвич-412», «Москвич-ИЖ-412» и «Москвич-ГАИ».',
            'The winter road remained, with “Автомобили СССР” taking the place of 412 above the picture. The yellow band around the window lists several models, including Москвич-412, Москвич-ИЖ-412 and Москвич-ГАИ.',
          ),
      variants: [pair('universal')],
      windowCaption,
    },
    {
      period: t('С весны 1977 года', 'From spring 1977'),
      title: t('Красная коробка NOVOEXPORT', 'The red NOVOEXPORT box'),
      text: t(
        'Под окном рядом со знаком «Новоэкспорта» крупно напечатано NOVOEXPORT. На обороте слева — красный универсал и семья на берегу, справа — женщина за столом с миниатюрами. На клапане обычной модели ставили артикул 51Д, у машин с тампопечатью — 96Д.',
        'The Novoexport emblem and name run below the window. On the back, a family stands by a red estate at the water’s edge. The second photograph shows a woman at a table covered with miniature cars. Standard models carried code 51Д on the flap, pad-printed versions 96Д.',
      ),
      variants: [pair('novoexport')],
      windowCaption,
    },
    localizeBox(jubilee, russian),
    {
      period: t('Около 1978–1981 годов', 'Around 1978–1981'),
      title: t('Олимпийская коробка', 'The Olympic box'),
      text: is408
        ? t(
            'За окном оранжево-белой коробки виден жёлтый вкладыш. На чёрной полосе под окном напечатано «Автомобили СССР», на торце — эмблема московской Олимпиады. На обороте пять колец наложены на решётку жёлтого «Москвича», а на капоте крупно написано «Москва 80».',
            'A yellow insert shows through the window of the orange and white carton. The black band below the window reads “Автомобили СССР”. The Moscow Olympics emblem appears on the end. On the back, five rings span the grille of a yellow Moskvich, with “Москва 80” on the bonnet.',
          )
        : t(
            'У оранжево-белой коробки жёлтый вкладыш. Окно обрамляет чёрная полоса с надписью «Автомобили СССР». На торце видна эмблема московской Олимпиады, на обороте — жёлтый «Москвич» с пятью кольцами на решётке.',
            'The orange and white carton has a yellow insert. A black band curves around the window and carries the words “Автомобили СССР” below it. The Moscow Olympics emblem appears on the end, while a yellow Moskvich with five rings across its grille fills the back.',
          ),
      variants: [pair('olympic')],
      windowCaption,
    },
    {
      period: t('С конца 1970-х годов', 'From the late 1970s'),
      title: t('«Радуга»', 'The “Rainbow” box'),
      text: is408
        ? t(
            'Голубая, зелёная и оранжевая полосы огибают окно и надпись MOSKVITCH. На обороте рядом оказались зима и лето. Оранжевый универсал стоит на снегу, а белый седан — в берёзовой роще. В «Радугу» упаковывали и обычные 408-е, и такси.',
            'Blue, green and orange stripes frame the window and the MOSKVITCH name. Two seasons meet on the back, with an orange estate in the snow and a white saloon in a summer birch grove. The Rainbow carton housed both standard 408s and taxis.',
          )
        : t(
            'Узкие цветные полосы обходят окно, поворачивают у его нижнего края и обрамляют надпись MOSKVITCH. В перечне на основании рядом с 412-м есть и универсалы, и фургоны, и пикап, и «Комби». В «Радуге» встречаются как номерные 412-е с А2 на днище, так и более поздние машины, у которых номер уже исчез.',
            'Narrow coloured stripes turn below the window to frame the MOSKVITCH lettering. The list underneath includes estates, vans, a pickup and the Kombi alongside the 412. The Rainbow box spans both the period when the 412 had A2 on its base and later runs without the number.',
          ),
      variants: [pair('rainbow')],
      windowCaption,
    },
    localizeBox(elers, russian),
    {
      period: '1987–1989',
      title: t('«Москвич-2141» на коробке', 'The 2141 on the box'),
      text: t(
        'Одновременно с «Радугой» выпускали серо-красную коробку. На рисунке красный 2141-й едет впереди двух синих «Москвичей». Пока сам хэтчбек готовили к выпуску в миниатюре, в эти коробки уже укладывали седаны 408 и 412.',
        'A grey and red carton appeared alongside the Rainbow. A red 2141 leads two blue Moskviches in the illustration. The 408 and 412 saloons already came in these boxes while the miniature hatchback was still in development.',
      ),
      variants: [pair('late')],
      windowCaption,
    },
  ];
  return {
    title: t('Варианты упаковки', 'Packaging variants'),
    markings: boxMarkings(itemId, russian),
    otherBox:
      itemId === ids.a8
        ? t(
            'Сохранился патрульный «Москвич» в подарочном пластиковом боксе в виде гаража. Владелец относит этот комплект к 1976 году.',
            'One surviving patrol Moskvich came in a gift case shaped like a garage. Its owner dates the set to 1976.',
          )
        : itemId === ids.a13 || itemId === ids.a14
          ? t(
              'Среди коллекционных витрин встречается гараж на восемь «Волг». У каждого отсека сзади есть своя клавиша. Нажатие снимает упор под задним колесом, дверца открывается, и машина выкатывается наружу.',
              'One display garage holds eight Volgas. Each bay has its own button at the back. Pressing it releases the rear wheel stop, opens the door and lets the model roll out.',
            )
          : null,
    flaps:
      itemId === ids.a42
        ? t(
            'У первых коробок ЗИЛ-115 торцевые клапаны обычно цельные. Встречаются и клапаны с прорезями, но точная дата перехода к ним неизвестна. С обоих концов лимузин удерживают картонные «гармошки». Отдельный вырез под эмблему на капоте обычно находится слева. Для машин с откидной антенной описаны и коробки с вырезом справа, без штампов. По одному вырезу определить выпуск нельзя.',
            'Early ZIL 115 cartons usually have solid end flaps. Slit flaps also exist, though the date of the change is uncertain. Folded cardboard spacers hold the limousine at both ends. The separate cut-out for the bonnet ornament is usually on the left. Boxes with a right-hand cut-out and no stamps have also been reported with folding-aerial cars. The cut-out alone cannot date the set.',
          )
        : null,
    contents: t('Содержание', 'Contents'),
    reduce: t('Уменьшить', 'Zoom out'),
    note: !editions.some((e) => e.variants.length)
      ? ''
      : t(
          'Коробки на иллюстрациях воссозданы по фотографиям. Даты приблизительны. Штамп на клапане датирует упаковку, а саму модель могли собрать раньше.',
          'The illustrations are reconstructions based on photographs. Dates indicate when each design was in use. A stamp on the flap dates the box itself.',
        ),
    editions,
    closingTitle: t('Поздние коробки', 'Later boxes'),
    closing: extra?.closing ?? moskvichLate[russian ? 0 : 1],
    artCaption: t('Сторона с рисунком', 'Illustrated side'),
    variantLabel: extra ? t('Вариант коробки', 'Box design') : t('Цвет коробки', 'Box colour'),
    enlarge: t('Увеличить', 'Enlarge'),
    close: t('Закрыть', 'Close'),
    turn: t('Повернуть коробку', 'Turn the box'),
  };
}

function boxMarkings(id: string | undefined, russian: boolean) {
  // Only cards with a Soviet-era carton. Later-only lines have different marks.
  const early = [
    moskvich408,
    moskvich412,
    ids.a3,
    ids.a4,
    ids.a5,
    ids.a6,
    ids.a7,
    ids.a8,
    ids.a9,
    ids.a10,
    ids.a11,
    ids.a12,
    ids.a13,
    ids.a14,
    ids.a15,
    ids.a16,
    ids.a17,
    ids.a18,
    ids.a19,
    ids.a20,
    ids.a21,
    ids.a22,
    ids.a23,
    ids.a24,
    ids.a25,
    ids.a26,
    ids.a27,
    ids.a31,
    ids.a32,
    ids.a34,
    ids.a35,
    ids.a36,
    ids.a37,
    ids.a38,
    ids.a39,
    ids.a40,
    ids.a41,
    ids.a42,
  ];
  if (!id || !early.includes(id)) return null;
  const t = (ru: string, en: string) => (russian ? ru : en);
  const examples = [
    t(
      'До середины 1980-х месяц обычно сокращали до трёх букв. Так появились привычные оттиски «ОКТ 1979», «ЯНВ 1981» и «МАЙ 1983». В начале 1980-х встречалась и полная запись месяца с коротким годом, например «ОКТЯБРЬ 80» или «СЕНТЯБРЬ 82».',
      'Until the mid-1980s, a three-letter month was usual. ОКТ 1979, ЯНВ 1981 and МАЙ 1983 mean October 1979, January 1981 and May 1983. Some early 1980s stamps spell out the month and shorten the year, as in ОКТЯБРЬ 80 or СЕНТЯБРЬ 82.',
    ),
    t(
      'Примерно с 1985 года рядом с привычными оттисками появились квадратные штампы с артикулом и датой. Римская цифра обозначает месяц. Так, «III 86» читается как март 1986 года. ОТК с номером — отдельная отметка о проверке.',
      'From about 1985 square stamps combining the article code and date appeared alongside earlier types. A Roman numeral gives the month, so III 86 means March 1986. The numbered ОТК mark records inspection.',
    ),
  ];
  if (
    [
      moskvich408,
      moskvich412,
      ids.a3,
      ids.a4,
      ids.a5,
      ids.a6,
      ids.a7,
      ids.a8,
      ids.a19,
      ids.a9,
      ids.a11,
      ids.a39,
      ids.a40,
    ].includes(id)
  ) {
    examples.push(
      t(
        'Универсальную «Радугу» для «Москвичей» и типовые коробки «Жигулей» печатали сразу с двумя артикулами. На левом клапане стоял 96д, на правом — 51д. При упаковке ненужный клапан обычно отрывали. Дату продолжали ставить отдельно и в середине 1980-х, например «ЯНВ 1986».',
        'The shared Rainbow carton for Moskvich and the standard Zhiguli boxes were printed with two article codes. The left flap bore 96д and the right flap 51д. The packer usually tore off the unused flap. Separate dates such as ЯНВ 1986 were still used in the mid-1980s.',
      ),
    );
  }
  if ([moskvich408, moskvich412, ids.a3, ids.a4, ids.a5, ids.a6].includes(id)) {
    examples.push(
      t(
        'На первых коробках седанов А1 обозначал 412-й, а А2 — 408-й. На общей коробке 1975–1976 годов отверстие у номера указывало, какая из шести моделей внутри. Различить артикульный и ранний номерной выпуск помогают диски и надпись на днище самой машины.',
        'Early saloon boxes used A1 for the 412 and A2 for the 408. The punch mark on a shared 1975–76 carton identified one of six models. Compare wheel discs and base markings to distinguish an article-code example from an early numbered car.',
      ),
    );
  }
  if (id === ids.a34) {
    examples.push(
      t(
        'На упаковке ульяновского УАЗ-469 встречается артикул С-УЛ-545д с ценой 7 руб. 20 коп. На днище у той же модели ищите индекс А34.',
        'Ulyanovsk UAZ 469 boxes can carry article code С-УЛ-545д and a price of 7 roubles 20 kopecks. Look for the model index A34 on the base.',
      ),
    );
  }
  if (id === ids.a9 || id === ids.a11) {
    examples.push(
      t(
        'У обычных «Жигулей» встречаются оба артикула. На коробках с 51д и 96д указывали одну и ту же цену — 3 руб. 50 коп.',
        'Both article codes are known on standard Zhiguli boxes. The price was the same for 51д and 96д, at 3 roubles 50 kopecks.',
      ),
    );
  }
  if (id === ids.a5) {
    examples.push(
      t(
        'У коричневого артикульного «Москвича-433» описана коробка со штампом «АВГУСТ 75». Это дата на упаковке. На самом фургоне стоит проверить артикул на днище и точёные диски.',
        'A brown article-code Moskvich 433 was recorded with a carton stamped «АВГУСТ 75» (August 1975). The stamp dates the packaging. Check the code on the van’s base and the turned wheels as well.',
      ),
    );
  }
  return { title: t('Как читать штампы на клапанах', 'Reading the flap stamps'), examples };
}

export type Packaging = NonNullable<ReturnType<typeof packagingFor>>;
