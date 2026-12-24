import { lineEditions } from './catalogue-packaging-series';

// The early printed A numbers differ from the later catalogue numbers.
// Bind by catalogue identity so that patrol and Izhevsk editions remain separate.
const moskvich408 = 'b5cab3c2-412e-460e-accf-e8378aa629f2';
const moskvich412 = '3aed2932-abcf-4024-9c92-7ea9457eac96';

export interface BoxEdition {
  title: string;
  period: string;
  text: string;
  variants: { art: string; window: string; label: string }[];
  artCaption?: string;
  windowCaption: string;
}

export function packagingFor(itemId: string | undefined, russian: boolean) {
  const extra = lineEditions(itemId, russian);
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
  const editions: BoxEdition[] = extra ?? [
    {
      period: t('Около 1973–1975 годов', 'Around 1973–1975'),
      title: is408
        ? t('«Москвич 408» с индексом А2', 'The 408 marked A2')
        : t('«Москвич 412» с индексом А1', 'The 412 marked A1'),
      text: is408
        ? t(
            'На летней дороге мимо берёз едет красный седан. Над ним, в правом углу жёлтой полосы, стоит непривычное «А2». На другой стороне коробки индекс повторяется рядом с названием «Москвич-408». В такой упаковке встречаются ранние «цельномордые» машинки, у которых решётка и бампер отлиты вместе. Знакомая коллекционерам единица закрепилась за 408-м в 1975 году.',
            'A red saloon passes a stand of birches on a summer road. The little red panel above it reads A2. The same number appears beside Moskvich-408 on the other side. Early cars with the grille and bumper cast in one piece came in this box. The familiar A1 designation settled on the 408 in 1975.',
          )
        : t(
            'У ранних саратовских седанов почти одинаковые жёлто-синие коробки. На обеих нарисован красный «Москвич» на летней дороге. Отличие уместилось в правом верхнем углу. У 412-го рядом с названием стоит А1, у 408-го — А2. Привычным для 412-го индекс А2 стал в 1975 году.',
            'The two early Saratov saloons shared a yellow and blue design with a red Moskvich on a summer road. Look in the top right corner and the boxes tell different stories. The 412 carries A1 beside its name, while the 408 carries A2. A2 became the regular designation for the 412 in 1975.',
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
            'В 1976 году у 408-го снова появилась своя коробка. Красный автомобиль среди берёз уступил место синему седану на заснеженном повороте. Вдали за дорожным знаком видны заводские трубы. У этого рисунка встречаются жёлтая, морковная и красная рамки. Под окном белые буквы «Автомобили СССР» заключены в тонкую рамку. На торце во всю высоту напечатано «408».',
            'The 408 got its own box again in 1976. A blue saloon rounding a snowy bend took the place of the red car among the birches. Factory chimneys rise behind the road sign. The same scene appears in yellow, carrot orange and red borders. A thin white outline frames the lettering below the window. A large 408 fills the end panel.',
          )
        : t(
            'Синий седан на снежном повороте знаком и по упаковке 408-го. У красной коробки 412-го тот же дорожный знак слева, те же трубы за рекой. Под окном тоже белая надпись в тонкой рамке. Проще всего отличить коробки по крупным цифрам на торце. Номер повторяется и в рамке над зимним пейзажем. У ижевского варианта А10 эти цифры иногда закрывали переводной надписью «ИЖ».',
            'The blue saloon rounding a snowy bend also appears on the 408 box. The red 412 box has the same road sign on the left and the same chimneys across the river. It shares the white lettering in a thin frame under the window. The large numerals on the end flap are the easiest way to tell them apart. The number also appears above the winter scene. On some boxes for the Izhevsk A10, an “ИЖ” transfer covers these numerals.',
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
            'Зимняя дорога осталась, а место названия модели заняла надпись «Автомобили СССР». Вокруг окна по жёлтой полосе идут названия сразу нескольких машин, в том числе «Жигулей». В такой коробке сохранился белый 408-й, датированный январём 1977 года. На его днище рядом с «Москвич 408» по ошибке отлили «Модель А10».',
            'The snowy road remained, but “Cars of the USSR” replaced the model name. The yellow band around the window lists several cars, including Zhigulis. A white 408 dated January 1977 survives in this box. Its base reads “Moskvich 408” alongside an erroneous “Model A10”.',
          )
        : t(
            'С зимнего рисунка исчезли цифры 412. Сверху появилась надпись «Автомобили СССР», а названия машин переместились на жёлтую полосу вокруг окна. Там соседствуют «Москвич-412», «Москвич-ИЖ-412» и патрульный «Москвич-ГАИ». По одному рисунку на обороте уже нельзя понять, какой из них лежал внутри.',
            'The 412 number disappeared from above the winter scene. “Cars of the USSR” took its place, and the model names moved onto the yellow band around the window. It lists the Moskvich-412 alongside the Izhevsk 412 and the patrol car. The picture alone no longer identifies the car inside.',
          ),
      variants: [pair('universal')],
      windowCaption,
    },
    {
      period: t('С весны 1977 года', 'From spring 1977'),
      title: t('Красная коробка NOVOEXPORT', 'The red NOVOEXPORT box'),
      text: t(
        'На обороте красной коробки дважды встречается «Москвич». Слева по дороге едет настоящий автомобиль, а справа девушка держит его миниатюру на ладони. Под окном крупно напечатано NOVOEXPORT. За одинаковым оформлением скрывались разные исполнения. На клапанах обычных машин встречается артикул 51Д, а у моделей с тампопечатью — 96Д. В 1977 году часть тиража упаковали в юбилейные коробки к 60-летию Октябрьской революции.',
        'The red box shows a Moskvich at two scales. A full-size car drives along the road on the left. On the right a woman holds a miniature in her hands. NOVOEXPORT runs across the panel below the window. The same design covered several editions. Flaps marked 51Д are found on ordinary cars, while 96Д occurs on pad-printed versions. In 1977 some cars came in special boxes marking the sixtieth anniversary of the October Revolution.',
      ),
      variants: [pair('novoexport')],
      windowCaption,
    },
    {
      period: t('Около 1978–1981 годов', 'Around 1978–1981'),
      title: t('Олимпийская коробка', 'The Olympic box'),
      text: is408
        ? t(
            'У светлого 408-го с красной олимпийской эмблемой на двери сохранилась оранжево-белая коробка за сентябрь 1979 года. На её торце та же эмблема со звездой. На обороте пять колец закрывают почти всю решётку жёлтого «Москвича», а надпись «Москва 80» растянулась от лобового стекла до самых фар.',
            'An ivory 408 with a red Olympic emblem on its door survives with an orange and white box dated September 1979. The same star-topped emblem appears on the end flap. On the back, five rings cover the grille of a yellow Moskvich and the Moscow 80 lettering stretches from the windscreen to the headlights.',
          )
        : t(
            'Олимпийские выпуски 412-го получили особое оформление. Под окном оранжево-белой коробки проходит чёрная полоса с надписью «Автомобили СССР». На торце вытянулась башня со звездой, а на обороте пять колец легли прямо поверх решётки жёлтого «Москвича». Тем же рисунком украшали коробки других олимпийских моделей.',
            'Olympic editions of the 412 had special packaging. A black band reading “Cars of the USSR” runs below the window. A star-topped tower rises on the end flap, while five rings sit across the grille of a yellow Moskvich on the back. Other Olympic models shared the same design.',
          ),
      variants: [pair('olympic')],
      windowCaption,
    },
    {
      period: t('С конца 1970-х годов', 'From the late 1970s'),
      title: t('«Радуга»', 'The “Rainbow” box'),
      text: is408
        ? t(
            'У «Радуги» голубая, зелёная и оранжевая полосы огибают окно и надпись MOSKVITCH. На обороте оранжевый универсал стоит на снегу, а белый седан — в летней берёзовой роще. У тёмно-зелёного 408-го сохранилась такая коробка со штампом за февраль 1979 года. Десять лет спустя в неё по-прежнему упаковывали 408-е, в том числе голубые такси.',
            'Blue, green and orange stripes wrap around the window and the MOSKVITCH lettering. On the back an orange estate stands in snow and a white saloon sits in a summer birch grove. A dark green 408 is known with a box dated February 1979. A decade later the same design still housed the 408, including blue taxis.',
          )
        : t(
            'Узкие цветные полосы обходят окно, поворачивают у его нижнего края и обрамляют надпись MOSKVITCH. В перечне на основании рядом с 412-м есть и универсалы, и фургоны, и пикап, и «Комби». В «Радуге» встречаются как номерные 412-е с А2 на днище, так и более поздние машины, у которых номер уже исчез.',
            'Narrow coloured stripes turn below the window to frame the MOSKVITCH lettering. The list underneath includes estates, vans, a pickup and the Kombi alongside the 412. The Rainbow box spans both the period when the 412 had A2 on its base and later runs without the number.',
          ),
      variants: [pair('rainbow')],
      windowCaption,
    },
    {
      period: '1987–1989',
      title: t('«Москвич-2141» на коробке', 'The 2141 on the box'),
      text: t(
        'Одновременно с «Радугой» выпускали серо-красную коробку. Впереди двух синих «Москвичей» на рисунке едет красный 2141-й. Водитель в тёмных очках дал коробке прозвище «с терминатором». Пока миниатюру нового хэтчбека готовили к выпуску, в такие коробки уже укладывали знакомые седаны — и 408-й, и 412-й.',
        'A grey and red box appeared alongside the Rainbow. A red 2141 leads two blue Moskviches in the drawing. The driver in dark glasses gave the box its “Terminator” nickname. While the miniature of the new hatchback was still in preparation, the boxes were already being used for both the 408 and the 412.',
      ),
      variants: [pair('late')],
      windowCaption,
    },
  ];
  return {
    title: t('Упаковка', 'Packaging'),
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
    closing: extra
      ? ''
      : t(
          'В девяностые «Радугу» ещё можно было встретить с прежним рисунком, но уже на другом картоне. Позже появились коробки с надписью «Автомобили России», а у «Агата» — простые белые. На этих выпусках особенно интересны клапаны. Там сохранились название предприятия, артикул и порой точная дата упаковки.',
          'The Rainbow design survived into the 1990s on different card stock. Boxes marked “Cars of Russia” followed, as did plain white boxes from Agat. The end flaps on these later boxes can preserve the maker’s name, the product code and sometimes the exact packing date.',
        ),
    artCaption: t('Сторона с рисунком', 'Illustrated side'),
    variantLabel: extra ? t('Вариант коробки', 'Box design') : t('Цвет коробки', 'Box colour'),
    enlarge: t('Увеличить', 'Enlarge'),
    close: t('Закрыть', 'Close'),
    turn: t('Повернуть коробку', 'Turn the box'),
  };
}

export type Packaging = NonNullable<ReturnType<typeof packagingFor>>;
