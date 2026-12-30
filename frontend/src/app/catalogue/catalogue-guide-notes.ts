type Pair = [string, string];
interface GuideNote {
  category: Pair;
  heading: Pair;
  text: Pair;

  images?: { file: string; alt: Pair }[];
  sections?: { title: Pair; steps: Pair[] }[];
  caption?: Pair;
}
const entries: GuideNote[] = [
  {
    category: ['Салон', 'Interior'],
    heading: ['Как менялся цвет салона', 'Interior colours over time'],
    text: [
      'У большинства номерных «Москвичей» салон отлит из желтоватого пластика. По наблюдениям коллекционеров, в 1976–1978 годах встречались и серые вставки, а в 1976–1977 годах — чёрные. Известны бежевые салоны и редкие полупрозрачные вставки из капрона. Последние обычно относят к 1977–1980 годам. Примерно с 1987 года всё чаще встречается белый пластик, а с середины 1990-х — чёрный. По одному цвету салона год выпуска определить трудно.',
      'Most numbered Moskvich models have yellowish plastic interiors. Collectors also report grey inserts around 1976–78 and black ones around 1976–77. Beige interiors are known, as are rare translucent nylon inserts generally dated to 1977–80. White became more common around 1987, followed by black in the mid-1990s. Interior colour alone cannot reliably date a model.',
    ],
  },
  {
    category: ['Салон', 'Interior'],
    heading: ['Две формы приборной панели', 'Two dashboard designs'],
    text: [
      'Посмотрите через ветровое стекло на панель перед рулём. У ранних универсалов и фургонов она широкая, с ровным верхом. У более поздних над ней выступает щиток приборов. Ещё одна примета раннего салона — вертикальные рёбра на задних колёсных арках. На 427-м и 434-м такую вставку отмечают примерно до 1983–1984 годов. Точно связать смену панели с заменой капота пока не удалось.',
      'Look through the windscreen at the dashboard. Early estates and vans have a wide, flat dashboard. On later cars the instrument cluster rises above it. Vertical ribs on the rear wheel arches are another clue to the early design. Collectors report this insert on the 427 and 434 until about 1983–84. It is unclear whether the dashboard and bonnet changed at the same time.',
    ],
  },
  {
    category: ['Салон', 'Interior'],
    heading: ['Красный салон', 'A red interior'],
    text: [
      'Среди ранних «Москвичей-427» попадаются машины с красным салоном. Такой вариант известен и у «Ралли-сервиса». По одной коробке точный год установки вставки определить трудно.',
      'Some early Moskvich 427 estates have red interiors, including a Rally Service example. A box alone cannot establish when the insert was fitted.',
    ],
  },
  {
    category: ['Салон', 'Interior'],
    heading: ['Оттенки пластика', 'Interior plastics'],
    text: [
      'В РАФах встречаются салонные вставки из полупрозрачного капрона и белого пластика нескольких оттенков. Известна и бежевая вставка, снятая с номерного микроавтобуса. Какой именно это был выпуск, пока установить не удалось.',
      'RAF vans from several periods have interiors in different shades of white or translucent nylon. A beige insert survives from a numbered van, but the precise issue is unknown.',
    ],
  },
  {
    category: ['Салон', 'Interior'],
    heading: ['Сиденья под тентом', 'Seats under the hood'],
    text: [
      'У ранних машин встречаются красные, бурые и болотно-зелёные сиденья. В начале 1980-х появились полупрозрачные капроновые, а примерно к 1982–1983 годам встречались и бежевые. Около 1987 года привычным стал белый пластик. На некоторых машинах начала 1990-х сиденья коричневые, у более поздних — чёрные.',
      'Early cars can have red, russet or olive green seats. Translucent nylon appeared in the early 1980s and beige seats are also known from around 1982–83. White plastic became common around 1987. Some cars from the early 1990s have brown seats, followed by black on later examples.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: [
      'Как разобрать и собрать «Ниву»',
      'Taking the Niva apart and putting it back together',
    ],
    text: [
      'У «Нивы» несколько деталей держат друг друга. При сборке особенно важен порядок установки днища. Сначала направьте рулевую рейку в отверстие днища и только потом заведите передний язычок в паз кузова.',
      'Several parts of the Niva hold one another in place. When refitting the base, guide the steering rack into its hole before engaging the front tab.',
    ],
    sections: [
      {
        title: ['Разборка', 'Disassembly'],
        steps: [
          [
            'Снимите задний бампер, затем передний.',
            'Remove the rear bumper first, then the front one.',
          ],
          [
            'Слегка оттяните заднюю часть днища вниз, пока не освободятся задние пружины.',
            'Gently pull the rear of the base down until the rear springs come free.',
          ],
          [
            'Осторожно потяните днище на себя. Самый трудный момент — вывести передний язычок из паза в кузове. Не тяните рывком.',
            'Ease the base towards you. The trickiest part is freeing the front tab from the slot in the body. Keep the movement slow and steady.',
          ],
          [
            'Снимите днище с рулевого вала. Руль останется на месте — его удерживает приборная панель.',
            'Slip the base off the steering shaft. The dashboard will hold the steering wheel in place.',
          ],
          [
            'Чуть приподнимите салон сзади. Слегка покачивая его, освободите переднюю часть. Берегите два боковых зажима, которые удерживают передние указатели поворота.',
            'Lift the rear of the interior insert slightly. Rock it gently to free the front, taking care with the two side clips that hold the front indicators.',
          ],
          [
            'Выньте приборную панель и руль. Теперь легко снять остекление и дворники.',
            'Lift out the dashboard and steering wheel. The glazing and wipers should now come away easily.',
          ],
          [
            'Снимите двери. Зеркало удобнее снимать, когда дверь уже у вас в руках. Со стороны петли аккуратно подденьте тонким лезвием край дверной карты. Слегка покачайте карту, чтобы снять её.',
            'Remove the doors. If you need to take off a mirror, hold the detached door in your hand. Use a thin blade to gently lift the edge of the inner door panel on the hinge side, then ease the panel free with a slight rocking motion.',
          ],
        ],
      },
      {
        title: ['Обратная сборка', 'Reassembly'],
        steps: [
          [
            'Установите двери. Проверьте, чтобы они сидели плотно и открывались с небольшим усилием.',
            'Refit the doors. They should sit snugly and offer a little resistance when opened.',
          ],
          [
            'Поставьте дворники и прижмите их остеклением. Затем прижмите остекление приборной панелью. Придерживайте руль под углом, пока салон не зафиксирует все эти детали.',
            'Fit the wipers and hold them in place with the glazing. Seat the dashboard against the glazing. Keep the steering wheel at an angle until the interior insert secures the parts.',
          ],
          [
            'Придерживая руль, заведите салон в кузов. Передние зажимы должны лечь на указатели поворота. Если они встали на место, задняя часть салона ляжет ровно.',
            'Hold the steering wheel steady as you fit the interior. Seat the front clips over the indicators. The rear of the insert should then sit flat.',
          ],
          [
            'Подведите днище к кузову. Сначала совместите отверстие в днище с рулевой рейкой и наденьте днище на рейку. Если первым завести передний язычок, руль уже не встанет на место.',
            'Bring the base up to the body and guide the steering rack into the hole in the base first. If you engage the front tab first, the steering wheel will not seat properly.',
          ],
          [
            'Заведите передний язычок в паз кузова. Затем прижмите заднюю часть днища.',
            'Slide the front tab into the slot in the body, then press the rear of the base into place.',
          ],
          [
            'Поставьте задний бампер, затем передний. Проверьте, что хромированная кромка днища проходит над бампером.',
            'Fit the rear bumper, then the front one. Check that the chrome edge of the base sits above the bumper.',
          ],
        ],
      },
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Тонкие рамки дверей', 'Thin door window frames'],
    text: [
      'У отдельных экземпляров А38 все четыре двери имеют тонкие оконные рамки. Коллекционеры называют их рамками первого типа. Разницу легче заметить, если поставить две модели боком и сравнить ширину металлической полоски над стёклами дверей.',
      'Some A38s have thin window frames on all four doors. Collectors call these first-type frames. To spot the difference, look at two models in profile and compare the width of the metal strip above the door windows.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Где продавали А38', 'Where the A38 was sold'],
    text: [
      'Один из свидетелей вспоминал, что номерные «Волги» А38 можно было купить в саратовском магазине «Электроника». По сведениям коллекционеров, в торговую сеть Саратова и других городов отгрузили не менее десяти коробок по 48 моделей. Общий тираж А38 по этой поставке определить нельзя.',
      'One eyewitness recalled that the Elektronika shop in Saratov sold Volgas with A38 marked on the base. Collectors report that at least ten cartons of 48 models each went to retailers in Saratov and other cities. The shipment alone does not establish the total production run.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Что коллекционеры называют «матрёхой»', 'What collectors mean by “matryokha”'],
    text: [
      'Так иногда называют необычную переделку серийной модели. Например, сохранился рассказ о «Москвиче» с неудачно нанесённым рисунком такси. Поверх него наклеили другие декали. Совпадение кузова и днища с обычной машиной в таком случае мало говорит о том, где появилось новое оформление.',
      'Collectors sometimes use this nickname for an unusual conversion of a production model. One account describes a Moskvich with a faulty taxi design covered over with other decals. Even when the body and base match a regular car, the new decoration may have a separate history.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Жёлтый круг на крыше', 'A circle on the roof'],
    text: [
      'На крыше синего «Москвича-426» с надписью «Аэрофлот» хорошо видны две полосы и плоский жёлтый круг. Издали он напоминает маячок. Такие необычные переделки коллекционеры иногда называют «матрёхами». Кто именно оформил этот универсал, неизвестно.',
      'The blue Aeroflot Moskvich 426 has two stripes and a flat yellow circle on its roof. From a distance the circle looks like a beacon. Collectors sometimes call unusual conversions like this “matryokhas”. The decorator of this particular car is unknown.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['ИЖ по заказу клуба', 'An Izh for the collectors’ club'],
    text: [
      'Для клубного заказа RCForum выбрали решётку с двумя круглыми фарами и синий значок. Самая полезная подробность в описании заказа спрятана снизу. Для этой партии предусмотрели отдельную надпись «РС-Форум Модель А10».',
      'The RCForum order specified two round headlights and a blue badge. The easiest feature to check is underneath. The order called for the special inscription “РС-Форум Модель А10” on the base.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Две антенны у «Аэрофлота»', 'Two aerials on an Aeroflot estate'],
    text: [
      'У одного из универсалов с надписью «Следуйте за мной» сзади видны две антенны. Сам владелец называет машину «матрёхой». Так коллекционеры порой обозначают необычную переделку серийной модели. История установки второй антенны неизвестна.',
      'One estate car with “Follow me” lettering has two aerials at the rear. Its owner calls it a “matryokha”, a collectors’ nickname for an unusual conversion of a production model. How the second aerial came to be fitted is unknown.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Как читать полосу СБД', 'Reading the road safety stripe'],
    text: [
      'На левом борту светло-жёлтой «Волги» слово «Служба» начинается на переднем крыле, «безопасности» занимает переднюю дверь, а «движения» — заднюю. Справа надпись начинается с задней двери. У этого экземпляра на крыше синий маячок-«стакан». Среди макетов оформления сохранился и сокращённый вариант с тремя буквами СБД.',
      'On the left of the pale yellow Volga the words “Служба безопасности движения” run across the front wing, front door and rear door, one word per panel. On the right the phrase starts on the rear door. This car has a blue cylindrical beacon. A separate design uses just the initials СБД.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['«Волга» из Звёздного городка', 'A Volga from Star City'],
    text: [
      'У голубой А14, купленной в Звёздном городке в 1985 году, часть синей надписи «ЦПК» с памятными датами уходит на заднюю кромку крышки багажника. Весь рисунок виден, если посмотреть на машину сзади и чуть сверху.',
      'On a light blue A14 bought in Star City in 1985, the blue lettering and commemorative dates wrap over the lip of the boot lid. Look from behind and slightly above to see the full design.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Подарочные «Чайки»', 'Chaikas given as gifts'],
    text: [
      'На чёрной «Чайке» из аукционного лота белые надписи украшают капот и крышку багажника. Самое интересное видно сверху — на крыше жёлтая птица с голубыми перьями. Такие подарочные машины иногда зовут «хохломой». По одному рисунку установить автора и дату росписи трудно.',
      'White lettering decorates the bonnet and boot lid of a black Chaika in an auction listing. The view from above reveals a yellow bird with blue plumage on the roof. Collectors sometimes call decorated gifts like this “Khokhloma”. The artist and date are unknown.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Олимпийский РАФ на белом днище', 'An Olympic RAF with a white base'],
    text: [
      'На снимках одного олимпийского микроавтобуса видны оборудование на крыше и белое днище. По словам владельца, оно металлическое, с обозначением РАФ-2203 и индексом А18. По одной маркировке нельзя установить, собрали ли машину на заводе или позднее из оставшихся деталей.',
      'One photographed Olympic minibus combines roof equipment with a white base. Its owner describes a metal base marked RAF-2203 and A18. The marking alone cannot distinguish between factory assembly and a later build using leftover parts.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Судейский РАФ с пластиковым днищем', 'A judges’ van bought in the early 1990s'],
    text: [
      'Владелец серой судейской машины вспоминает, что купил её в 1991 или 1992 году. Снизу у неё тёмно-серый пластик без номера. На другом олимпийском РАФе с пластиковым днищем видны трещины под окнами передних дверей и над арками. История сборки этих машин остаётся открытой.',
      'The owner of a grey judges’ van recalls buying it in 1991 or 1992. It has a dark grey plastic base without a model number. Another Olympic RAF with a plastic base has cracks below the front door windows and above the wheel arches. The assembly history of both examples remains unclear.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Как узнать «крокодила»', 'How to recognise the “crocodile”'],
    text: [
      'У редкого ЗИЛ-117 с прозвищем «крокодил» петли капота расположены у ветрового стекла. Поднимается передний край, прямо над решёткой. Такое направление открывания коллекционеры считают ошибкой ранней конструкции. Цифра «1» на капоте встречается и у обычного номерного ЗИЛа.',
      'The rare ZIL-117 nicknamed the “crocodile” has its bonnet hinges by the windscreen. The front edge lifts above the grille. Collectors describe this direction of opening as an early design error. A numeral 1 on the bonnet can also occur on a regular numbered ZIL.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Четыре красные фары', 'Four red headlights'],
    text: [
      'На снимке чёрного ЗИЛ-117 все четыре круглые фары выглядят красными. Как давно они стоят на машине и кто их установил, неизвестно.',
      'All four round headlights look red on a photograph of a black ZIL-117. It is unclear when they were fitted or by whom.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Поздние переделки на базе РАФ-2203', 'Later conversions based on the RAF-2203'],
    text: [
      'В обзорах саратовских моделей «Компаньон» связывают с поздними переделками РАФ-2203. Их датируют по-разному — девяностыми или рубежом 2000-х. Рисунок на кузове печатали, а на части машин ставили серебристое пластиковое днище А21. Обычного пластикового днища для определения мастерской недостаточно.',
      'Collectors associate some later RAF-2203 conversions with Kompanion. Accounts date them to the 1990s or the turn of the millennium. The designs were pad printed, and some examples had silver-finished plastic bases marked A21. A plastic base alone cannot identify the workshop.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Букет на крыше', 'A bouquet on the roof'],
    text: [
      'У белой ГАЗ-3102 всю крышу занимает бордовый букет с поздравлением «С днём рождения!». Владелец называет рисунок тамповкой. На фотографии рядом с машиной видна коробка «Инкотекс».',
      'A burgundy bouquet and a birthday greeting fill the roof of a white GAZ-3102. The owner describes the design as pad printing. An Incotex box appears beside the car in the photograph.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Подсказка на задней двери', 'A clue in the rear doors'],
    text: [
      'У двух очень похожих «семёрок» по-разному устроены петли задних дверей. На сравнительной фотографии это хорошо видно при открытых дверях. Чтобы определить место сборки, потребуются и другие признаки, в том числе маркировка днища и коробки.',
      'Two very similar VAZ-2107 models have different rear door hinges. A side-by-side photograph makes the difference clear with the doors open. Identifying the assembly site calls for further clues, including markings on the base and box.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Что видно снизу бампера', 'Under the bumper'],
    text: [
      'На сравнительных снимках у одного бампера по бокам видны дополнительные прорези и штырьки. У второго боковины сплошные. Эти мелочи легче разглядеть, если посмотреть на машину снизу.',
      'A pair of photographs shows extra side slots and pins on one bumper and solid sides on the other. The difference is easiest to see from below.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Две скорые с номером 03', 'Two ambulances marked 03'],
    text: [
      'Белый кузов, красная полоса и цифры 03 у двух машин почти одинаковы. Разницу выдают фары. На одной скорой они прямоугольные и соседствуют с хромированной решёткой. На другой верхняя кромка фары идёт под углом.',
      'The white bodies, red stripes and 03 markings look much the same. The headlights distinguish the two vans. One pairs rectangular lights with a chrome grille. On the other the top edge of each headlight slopes down.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Снежинка на двери', 'A snowflake on the door'],
    text: [
      'У белой «десятки» с голубым капотом на двери видна снежинка. По фотографии трудно определить, как нанесли рисунок. При сравнении двух машин стоит рассмотреть его край под увеличением.',
      'A white VAZ-2110 with a pale blue bonnet carries a snowflake on the door. The photograph leaves the application method unclear. A magnified view of the edge of the design can help when comparing two examples.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Заказ по почте', 'Ordering by post'],
    text: [
      'Вкладыш в коробке бордового «Москвича-412» приглашал присылать заказы в Саратов. Один юный коллекционер отправил туда список машин, которых ему не хватало. Только спустя годы он узнал, что оптовая база ждала заявок от магазинов.',
      'An insert in a burgundy Moskvich 412 invited orders by post. A young collector sent a list of the cars he still needed to Saratov. Only years later did he learn that the wholesaler expected orders from shops.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['«Связь» на двери', 'Lettering on the door'],
    text: [
      'На красном «Москвиче-433» короткая белая надпись «Связь» целиком помещается на двери. Гофрированный борт фургона оставили чистым. У этого экземпляра две круглые фары и выступающие клыки бампера.',
      'On a red Moskvich 433 the white word «Связь» (Communications) fits on the door, leaving the ribbed panel plain. This example has twin round headlights and projecting bumper overriders.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Книжный фургон', 'A van for books'],
    text: [
      'У красного «Москвича-434» надпись «КНИГИ» занимает почти весь рифлёный борт за дверью. Позже это оформление часто копировали. На крупном снимке стоит рассмотреть, как краска ложится на рёбра панели.',
      'The black word «КНИГИ» (Books) spans the ribbed panel of a red Moskvich 434. Later copies are common. A close view shows how the ink follows the ribs.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Надпись на крыле', 'Lettering on the wing'],
    text: [
      'На жёлтых патрульных «Жигулях» встречается короткая надпись «Милиция» над передним колесом. Она целиком помещается на синей полосе между фарой и дверью.',
      'On some yellow patrol cars the word «Милиция» sits above the front wheel. It fits on the blue stripe between the headlight and the door.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Пикап с мишкой', 'The pickup with the bear'],
    text: [
      'Олимпийский мишка на капоте прибавлял к цене пикапа 40 копеек. Обычный стоил 3 рубля 50 копеек, а олимпийский — 3 рубля 90 копеек.',
      'The Olympic bear on the bonnet added 40 kopecks to the price. A standard pickup cost 3 roubles 50 kopecks and the Olympic edition cost 3 roubles 90.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Как отличить 426-й от 427-го', 'Telling the 426 and 427 apart'],
    text: [
      'У обоих универсалов одного выпуска одинаковые кузова и фурнитура. Если на задней двери нет цифр, загляните под капот и сверьте надпись на днище. У 426-го (А3) под капотом копия двигателя «Москвича-408», у 427-го (А4) — «Москвича-412».',
      'Estates from the same production run share a body and fittings. If there is no number on the tailgate, compare the engine moulding with the lettering on the base. The 426 (A3) has a replica of the Moskvich 408 engine, while the 427 (A4) has the 412 engine.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Как отличить 433-й от 434-го', 'Telling the 433 and 434 apart'],
    text: [
      'У фургонов одного выпуска одинаковые кузова и фурнитура. Сравните моторы под капотом. У 433-го (А5) воспроизведён двигатель «Москвича-408», у 434-го (А6) — «Москвича-412». Сверьте и надпись на днище, но учтите, что на отдельных фургонах встречается ошибочная маркировка.',
      'Vans from the same production run share a body and fittings. Look under the bonnet. The 433 (A5) has a replica of the Moskvich 408 engine, while the 434 (A6) has the 412 engine. Check the lettering on the base too, bearing in mind that some vans were mismarked.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Ярко-жёлтая «Нива» с красным «Скифом»', 'A golden yellow Niva with a red Skif'],
    text: [
      'В одном из комплектов, найденных во Франции, у ярко-жёлтой «Нивы» чёрный салон, а у красного прицепа кремовая крышка. На днище автомобиля отлито А20, на прицепе — П1. По деталям модели этот комплект относят примерно к 1982–1984 годам. Такой оттенок жёлтого встречался и у постномерных «Нив».',
      'A set found in France pairs a golden yellow Niva with a black interior and a red trailer with a cream lid. The bases are marked A20 and P1 respectively. The details suggest a date around 1982–84. This yellow also appears on later Nivas without a model number.',
    ],
  },
  {
    category: ['Интересные факты', 'Collector notes'],
    heading: ['Два оттенка зелёного', 'Two shades of green'],
    text: [
      'У обычной зелёной «Нивы» эмаль с холодным, чуть синеватым отливом. Травяной оттенок заметно теплее. По наблюдениям коллекционеров, он чаще встречается во второй половине 1980-х, в том числе на машинах без номера на днище.',
      'The usual green has a cool, slightly blue cast. Grass green looks warmer. Collectors see it more often on models from the second half of the 1980s, including examples without a number on the base.',
    ],
  },
  {
    category: ['Из коллекции', 'From the collection'],
    heading: ['«Хохлома» ко дню рождения', 'A birthday Volga'],
    text: [
      'На зелёной «Волге» поздравление белой краской растянулось от капота до багажника. Такие подарочные машины коллекционеры иногда называют «хохломой». Поводом для росписи мог быть день рождения, Новый год или 8 Марта. Рисунок мог появиться гораздо позже выпуска самой машины.',
      'A white birthday greeting runs from the bonnet to the boot of this green Volga. Collectors sometimes call festively painted cars “Khokhloma”. Birthdays, New Year and 8 March all inspired these gifts. The painting could have been added long after the model left the factory.',
    ],
    images: [
      {
        file: 'a14-002.jpg',
        alt: [
          'Поздравление на капоте зелёной «Волги»',
          'Birthday message on the bonnet of the green Volga',
        ],
      },
      {
        file: 'a14-003.jpg',
        alt: ['Продолжение надписи на багажнике', 'The lettering continues on the boot lid'],
      },
    ],
    caption: [
      'ГАЗ-24, А14. Два ракурса одной модели из частной коллекции.',
      'GAZ-24, A14. Two views of the same model from a private collection.',
    ],
  },
  {
    category: ['Заводские документы', 'Factory records'],
    heading: ['«Жигули» в олимпийской переписке', 'Zhiguli in the Olympic correspondence'],
    text: [
      'В письме о продлении олимпийского диплома № 1347 от 7 декабря 1977 года рядом стоят ВАЗ-2101 и универсал ВАЗ-2102. В письме перечислены модели. Какой именно рисунок наносили на кузов, по этому перечню определить нельзя.',
      'A letter requesting an extension of Olympic certificate No. 1347, dated 7 December 1977, lists the VAZ-2101 and the VAZ-2102 estate side by side. The list identifies the cars but gives no details of their artwork.',
    ],
  },
  {
    category: ['Заводские документы', 'Factory records'],
    heading: ['Вместе в олимпийском списке', 'Two models on the Olympic list'],
    text: [
      'ИЖ-Комби и пикап упомянуты в одном письме о продлении олимпийского диплома № 1347 от 7 декабря 1977 года. По этому документу можно проверить состав списка, а для опознания конкретной эмблемы понадобится фотография машины.',
      'The Izh Kombi and the pickup appear together in a letter requesting an extension of Olympic certificate No. 1347, dated 7 December 1977. The letter tells us which cars were listed. A photograph of the model is still needed to identify the emblem.',
    ],
  },
  {
    category: ['Заводские документы', 'Factory records'],
    heading: ['Как назывались эмали', 'Names on the paint list'],
    text: [
      'В перечне покрытий для А16 сохранились названия шести эмалей Helios — «Арктика», «Гранат», «Золотое руно», «Кипарис», «Крон» и «Онега». По фотографии похожего оттенка трудно установить точное название краски без заводского образца.',
      'A surviving A16 finishes list names six Helios enamels — Arktika, Granat, Zolotoye Runo, Kiparis, Kron and Onega. Matching a colour in a photograph to a particular enamel is difficult without a factory swatch.',
    ],
  },
  {
    category: ['Заводские документы', 'Factory records'],
    heading: ['Какие РАФы просили к Олимпиаде', 'Which RAF was requested for the Olympics?'],
    text: [
      'Для продажи в 1980 году запросили 6 000 моделей РАФ-2203 с олимпийской символикой. В документе указан индекс пассажирского микроавтобуса. Сколько выпустили специальных РАФ-2907, по этой заявке узнать нельзя.',
      'A request for 1980 specifies 6,000 minibuses carrying Olympic symbols. The significant detail is the designation RAF-2203. The figure cannot be used to calculate production of the special RAF-2907.',
    ],
  },
  {
    category: ['Заводские документы', 'Factory records'],
    heading: ['Две даты в одном деле', 'Two dates in one file'],
    text: [
      'На обложке папки с актом № 120 по «Ниве» стоит 1980 год. На титульном листе самого акта есть более точная отметка. Приёмку установочной серии ВАЗ-2121 утвердили 18 марта 1981 года.',
      'The folder for Niva acceptance report No. 120 bears the year 1980. The title page inside gives the exact date when acceptance of the pilot batch of VAZ-2121 models was approved — 18 March 1981.',
    ],
  },
  {
    category: ['Заводские документы', 'Factory records'],
    heading: ['«Нива» и «Скиф» в одном комплекте', 'The Niva and Skif set'],
    text: [
      'В 1982 году для «Нивы» с прицепом оформили отдельный акт приёмки установочной серии № 126. В заголовке оба названия соединили в одно — «Нива-Скиф».',
      'In 1982 the Niva with a trailer received its own pilot batch acceptance report, No. 126. Its title combines the names of the two models into one, “Niva-Skif”.',
    ],
  },
  {
    category: ['Заводские документы', 'Factory records'],
    heading: ['Как готовили «Аэрофлот» к выпуску', 'Preparing the Aeroflot estate for production'],
    text: [
      'В деле по приёмке установочной серии сохранилась фотография универсала с табло на крыше и наружными зеркалами. По программе к 28 сентября 1981 года планировали изготовить 300 комплектов деталей, а к 12 октября собрать 200 машин. К акту № 125 приложена справка от 4 марта 1982 года с розничной ценой модели — 10 рублей 50 копеек.',
      'The pilot batch file includes a photograph of an estate car with a roof sign and exterior mirrors. The plan called for 300 sets of parts by 28 September 1981 and 200 assembled cars by 12 October. An appendix to report No. 125 records a retail price of 10 roubles and 50 kopecks on 4 March 1982.',
    ],
    images: [
      {
        file: 'a23-04.jpg',
        alt: [
          'Фотография универсала с табло на крыше в приложении к акту № 125',
          'Estate with roof sign in the appendix to report No. 125',
        ],
      },
    ],
    caption: [
      'Приложение № 1 к акту № 125. Нажмите на снимок, чтобы рассмотреть образец.',
      'Appendix 1 to report No. 125. Open the photograph for a closer look.',
    ],
  },
  {
    category: ['Заводские документы', 'Factory records'],
    heading: [
      'Детали № 23 и 24 в наборе «Собери сам»',
      'Parts 23 and 24 in the build-it-yourself kit',
    ],
    text: [
      'Решение по акту № 128 на комплект ГАЗ-2402 «Аэрофлот» утвердили 3 июня 1982 года. На внутренней стороне крышки под номерами 23 и 24 указаны две антенны. На некоторых коробках обе строки зачёркнуты.\n\nТонкие антенны легко ломались. По воспоминаниям коллекционеров, детали изготовили, но на серийные модели их не ставили. Часть антенн сохранилась отдельно, и на готовой «Волге» они могли появиться гораздо позже.\n\nКлали ли антенны в наборы для самостоятельной сборки? Такие рассказы встречаются, но есть и свидетельство о том, что при вскрытии запечатанного набора обеих антенн внутри не оказалось. Одного перечня на крышке, чтобы судить о комплектности, мало.',
      'Report No. 128 for the GAZ-2402 Aeroflot kit was approved on 3 June 1982. The parts list inside the lid identifies two aerials as parts 23 and 24. Some lids have both lines crossed out.\n\nThe slender aerials broke easily. Collectors recall that the parts were made but left off regular production models. Some survived separately and could have been fitted much later.\n\nWere they supplied in the kits? Some accounts say so, but a collector who opened a sealed kit reported finding neither aerial. The printed list alone cannot establish what was in the box.',
    ],
  },
  {
    category: ['Заводские документы', 'Factory records'],
    heading: ['Паспорт № 312 и цифры тиража', 'Passport No. 312 and the print run'],
    text: [
      'На фотографии в паспорте «Волги-Медпомощь» номер 03 стоит на передней двери, а по капоту идут две полосы. В документе указан протокол № 2 от 27 сентября 1982 года. Для первого основного тиража вписали 2 000 моделей. Число 10 000 на обложке относится к тиражу самих бланков.',
      'The photograph in the medical Volga’s design passport shows 03 on the front door and two stripes on the bonnet. The document cites minutes No. 2 of 27 September 1982. The first regular production run was planned at 2,000 models. The 10,000 on the cover refers to the number of blank forms printed.',
    ],
  },
  {
    category: ['Заводские документы', 'Factory records'],
    heading: ['Эталон для патрульного РАФа', 'The RAF-GAI reference model'],
    text: [
      '30 декабря 1982 года утвердили образец внешнего вида «РАФ-ГАИ» в масштабе 1:43. На жёлтом микроавтобусе с синей полосой хорошо видны белые диски и хромированные бамперы. В документе оставили важную оговорку — цвета отдельных деталей можно было сочетать по-разному. Модель с заводской пломбой и подписанным листом продали на «Мешке» за 242 556 рублей.',
      'The exterior of the 1:43 RAF-GAI was approved on 30 December 1982. The yellow van with its blue stripe has white wheels and chrome bumpers. The approval sheet allowed the colours of individual parts to vary. The sealed model and signed document sold together for 242,556 roubles on Meshok.',
    ],
  },
  {
    category: ['Заводские документы', 'Factory records'],
    heading: ['Проект скорой со светодиодами', 'An ambulance with LEDs'],
    text: [
      'По приказу № 561 от 1 августа 1980 года конструкторы должны были разработать сразу две модели медицинского РАФа. Одну из них собирались оснастить светодиодами. До какой стадии дошла работа, из приказа неизвестно.',
      'Order No. 561 of 1 August 1980 gave the designers an additional task. Alongside the standard ambulance they were to develop a version with LED lighting. The order does not tell us how far the work progressed.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['Прозрачный бокс ранних «Москвичей»', 'Early Moskvich cases'],
    text: [
      'У ранних «Москвичей» встречается бокс с прозрачным колпаком со скошенными гранями и бумажным вкладышем. Такие боксы воспроизводят и сегодня. Сравните печать, форму подставки и крепление модели.',
      'Some early cars came with a paper insert under a clear cover with bevelled edges. Reproduction cases exist. Compare the printing, the plinth and the way the model is secured.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['Этикетка на торце', 'A label on the end'],
    text: [
      'У одного из универсалов под прозрачным колпаком сохранилась цветная этикетка «Новоэкспорт» с надписью USSR. На снимке в профиль она почти теряется. Лучше всего рассматривать бокс с торца.',
      'One estate car in a clear case retains a colourful Novoexport label marked USSR. It is easy to miss in a side view. Look at the end of the case to see the lettering.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['Белые цифры на синем фоне', 'White numbers on blue'],
    text: [
      'У бокса для «Москвича-427» светлая подставка и прозрачный колпак со скосами. На торце крупно напечатано «427», а строкой ниже — «Москвич». Сейчас такие боксы продают и отдельно, в том числе в виде реплик. Этикетка помогает узнать модель, но не подтверждает, что именно эта машина лежала внутри с завода.',
      'The Moskvich 427 case has a pale plinth and a clear cover with sloping sides. A large white 427 appears above the name Moskvich on the end label. Loose cases and reproductions circulate today, so a label alone cannot establish which car originally came inside.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['Гараж с откидными дверцами', 'A garage with hinged doors'],
    text: [
      'У гаража на шесть мест общая прозрачная крышка. На фотографии пять машин стоят рядом, а пустая ячейка позволяет разглядеть перегородки. У каждого места своя откидная дверца.',
      'A surviving clear garage has six bays. Five are occupied in the photograph, and the empty one gives a good view of the partitions. Each bay has its own hinged door.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['Восемь «Волг» и восемь клавиш', 'Eight Volgas and eight keys'],
    text: [
      'У каждой из восьми «Волг» в гараже своя клавиша. По словам владельца, она связана с упором под задним колесом. Нажимаешь клавишу — упор отпускает машину.',
      'Each Volga in one surviving eight-car garage has a key of its own. The owner describes a stop under the rear wheel that releases the car when the key is pressed.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['Пять микроавтобусов под одной крышкой', 'Five minibuses under one cover'],
    text: [
      'В длинном прозрачном боксе пять отдельных мест. На фотографии в них стоят РАФы. По словам владельца, по длине сюда подходят и «Руссо-Балты».',
      'A long clear case has five separate compartments. The photograph shows a row of RAF minibuses. The owner says the compartments are also long enough for Russo-Balts.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['Патрульный РАФ в коробке 1983 года', 'Chrome and a September box'],
    text: [
      'У патрульного РАФа с декалями сохранился хромированный передний бампер. На белом днище уже стоит А25. На коробке рядом с машиной можно прочесть артикул С-СО-226Д, цену 9 рублей и дату — сентябрь 1983 года.',
      'A patrol RAF with decals has a chrome front bumper and a white base already marked A25. Its accompanying box shows product code С-СО-226Д, a price of 9 roubles and a September 1983 stamp.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['А26 на медицинском РАФе', 'An ambulance marked A26'],
    text: [
      'У ранней скорой с хромированным передним бампером на белом днище читается RAF-M-22031 и индекс А26. На коробке рядом с моделью стоит август 1983 года. Ещё одна подсказка для сравнения с патрульной машиной — артикул С-СО-227Д.',
      'An early ambulance with a chrome front bumper has RAF-M-22031 and A26 on its white base. The accompanying box is stamped August 1983. Product code С-СО-227Д is another clue when comparing the box with the patrol version.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['Длинный бокс на пять машин', 'A long five-car case'],
    text: [
      'В длинном прозрачном боксе с пятью отделениями можно разместить и «Руссо-Балты». На снимках владельца в нём стоят РАФы. Пока нет подтверждения, что завод выпускал в таком боксе комплект «Руссо-Балтов». У одиночного лимузина А32 была своя подставка с названием модели.',
      'A collector reports that Russo-Balts fit the five compartments of a long clear case. The photographs show RAF minibuses inside. A factory set of Russo-Balts in this case has yet to be documented. The individual A32 limousine had a plinth bearing its own name.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['Как лимузин держался на подставке', 'How the limousine stayed in place'],
    text: [
      'Под прозрачным колпаком со скошенными краями у лимузина две опоры. Сзади крючок подхватывает ось, спереди модель крепится винтом М4. На светлой подставке есть надпись «РУССОБАЛТ Лимузин 1912». Известны экземпляры с золотистыми и серебристыми буквами.',
      'Under the clear bevelled cover, a hook grips the rear axle and an M4 screw secures the front. The light plinth reads “РУССОБАЛТ Лимузин 1912”. Examples with both gold and silver lettering survive.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['Сколько стоил лимузин', 'The price of the limousine'],
    text: [
      'На наклейке снизу бокса и на клапане картонной коробки указана одна цена — 8 рублей 50 копеек. У машин в картонной упаковке ещё встречается резьбовое отверстие под винт. Само по себе оно не доказывает, что у машины когда-то был прозрачный колпак.',
      'The sticker under one case and the flap of a cardboard box both show 8 roubles and 50 kopecks. Some cars supplied in cardboard boxes still have a threaded hole. The hole alone cannot establish that the car once came under a clear cover.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['А если машин пять?', 'Room for five?'],
    text: [
      'Есть и длинный прозрачный бокс с пятью отделениями. Владелец показывает в нём РАФы и пишет, что помещаются также «Руссо-Балты». Сведений о заводском наборе из пяти «Руссо-Балтов» в такой упаковке пока нет.',
      'The owner of a long five-compartment case photographed it with RAF minibuses and says that Russo-Balts also fit. A factory set of five Russo-Balts in this packaging has yet to be documented.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['Масштаб на табличке', 'The scale on the nameplate'],
    text: [
      'Под прозрачным колпаком перед красным мотоциклом есть маленькая табличка. Масштаб на ней указан прямо перед названием — «1:30 ДНЕПР-2».',
      'A small plate sits in front of the red motorcycle under the clear cover. It gives the scale right before the name — “1:30 ДНЕПР-2”.',
    ],
  },
  {
    category: ['Упаковка и хранение', 'Packaging and storage'],
    heading: ['Поролон над капотом', 'Foam above the bonnet'],
    text: [
      'В некоторых экспортных коробках с «Нивой» и «Скифом» над капотом видна поролоновая вставка. Она удерживала машинку на месте. За сорок с лишним лет поролон может раскрошиться прямо в коробке, и мелкие частицы остаются на кузове и картоне. Если крошки так и лежат под вставкой, возможно, комплект с завода ни разу не вынимали.',
      'Some export boxes for the Niva and Skif have a foam pad above the bonnet to hold the car in place. After four decades the foam can crumble inside the box, leaving particles on the paint and cardboard. Undisturbed crumbs beneath the pad can suggest that the set has never been taken out.',
    ],
  },
  {
    category: ['Реплики', 'Replicas'],
    heading: ['Как распознать пластиковую копию', 'Recognising a plastic copy'],
    text: [
      'У современных копий 403-го из пластика отливают сам кузов. Если он окрашен в массе, цвет хорошо виден с изнанки, особенно у кромок и в проёмах. У некоторых реплик кузов дополнительно грунтуют и красят. Такие модели встречаются в разных коробках, в том числе с надписью Hongwell. По одной упаковке судить об изготовителе модели нельзя.',
      'Modern copies of the 403 have a moulded plastic body. On unpainted examples, look inside the openings to see the colour of the plastic. Some builders prime and paint the body. Various cartons are known, including ones marked Hongwell. The packaging alone does not identify the maker of the miniature.',
    ],
  },
  {
    category: ['Оформление', 'Decoration'],
    heading: ['Олимпийская символика Сочи', 'Sochi Olympic motifs'],
    text: [
      'У бело-синего РАФа с символикой Сочи на крыше три вытянутых белых контура, а под окнами идёт синяя полоса с английской надписью. Присмотритесь к слову OLIMPIAD. На этой миниатюре оно написано через I. Цифры 2014 относятся к Играм. Где и когда нанесли декали, пока неизвестно.',
      'Three elongated white outlines run along the blue roof of this Sochi souvenir. The blue strip below the windows carries an English inscription. Look closely at OLIMPIAD, spelled with an I on this miniature. The date 2014 refers to the Games. When and where the transfers were applied remains unknown.',
    ],
    images: [
      {
        file: 'raf-sochi.webp',
        alt: [
          'Бело-синий РАФ-2203 с символикой Сочи',
          'Blue and white RAF 2203 with Sochi graphics',
        ],
      },
    ],
    caption: [
      'Реконструкция по сохранившемуся экземпляру. Заводское происхождение оформления не подтверждено.',
      'Reconstruction of a surviving example. Factory application of the graphics has not been established.',
    ],
  },
  {
    category: ['Салон', 'Interior'],
    heading: ['Сиденья в маршрутном такси', 'Minibus seating'],
    text: [
      'Коллекционеры вспоминают маршрутные РАФы середины 1990-х, в которых ряды сидений повторяли планировку настоящего маршрутного такси. У таких моделей стоит сравнить расстановку кресел с обычным пассажирским РАФом. Цвет кузова сам по себе подсказки не даёт.',
      'Collectors recall mid-1990s RAF minibuses with seats arranged to match a full-size route taxi. Compare the rows of seats with an ordinary passenger RAF. The body colour alone offers no clue.',
    ],
  },
  {
    category: ['Оформление', 'Decoration'],
    heading: ['Почтовый фургон и «Ралли» № 27', 'The mail van and Rally No. 27'],
    text: [
      'У оранжевого фургона надпись «Почта» занимает гофрированную панель борта. Под ней тянется чёрная полоса, а на передней двери виден ромб. У жёлтого фургона на двери номер 27, за ним — синий глобус и надписи AVTOEXPORT и USSR.\n\nОба фургона относят к ранним машинам со вторым типом капота. У 433-го и 434-го одинаковые кузова. Чтобы различить их, нужно увидеть двигатель или надпись на днище. Для определения способа нанесения рисунка нужен крупный план края надписи.',
      'The orange van has Почта across the ribbed side panel, a black stripe below it and a diamond on the door. The yellow van carries 27 on its door, followed by a blue globe and the words AVTOEXPORT and USSR.\n\nBoth have been attributed to early production with the second bonnet design. The 433 and 434 share the same body. Check the engine or the base inscription to identify the model. A close-up of the edge of the lettering would help distinguish a transfer from pad printing.',
    ],
    images: [
      {
        file: 'van-post.webp',
        alt: ['Оранжевый фургон с надписью «Почта»', 'Orange mail van'],
      },
      {
        file: 'van-rally-27.webp',
        alt: ['Жёлтый фургон «Ралли» с номером 27', 'Yellow rally van with number 27'],
      },
    ],
    caption: [
      'Рисунок на бортах восстановлен по фотографиям. Варианты решётки показаны для примера.',
      'Side graphics reconstructed from photographs. The grilles illustrate two possible configurations.',
    ],
  },
  {
    category: ['Олимпиада-80', 'Moscow 1980'],
    heading: ['Сколько стоил Мишка', 'The price of the bear'],
    text: [
      'По воспоминаниям коллекционеров, обычный «Юпитер» в масштабе 1:24 продавался за 8 рублей. За мотоцикл с Мишкой на коляске просили 10 рублей 40 копеек. Разница составляла почти треть цены обычной модели.',
      'Collectors recall a price of eight roubles for the standard 1:24 Jupiter and ten roubles forty kopecks for the Olympic version. The bear on the sidecar added nearly a third to the price.',
    ],
  },
  {
    category: ['Реклама', 'Advertising'],
    heading: ['Три города на крыше', 'Three cities on the roof'],
    text: [
      'На правом борту светло-голубого РАФа видна красная надпись FAZ и под ней Tantal Co Ltd. На крыше над ветровым стеклом напечатано Moscow, ближе к задней двери — Nicosia и Saratov. Рядом с названиями городов указаны номера факсов. Когда и для кого изготовили этот экземпляр, пока неизвестно.',
      'The right side of the light blue RAF reads FAZ in red, with Tantal Co Ltd beneath. Moscow is printed above the windscreen, with Nicosia and Saratov near the rear of the roof. Fax numbers accompany the city names. The date and client are unknown.',
    ],
    images: [
      {
        file: 'raf-faz.webp',
        alt: ['Светло-голубой рекламный РАФ с надписью FAZ', 'Pale blue FAZ advertising minibus'],
      },
    ],
    caption: [
      'Реконструкция по фотографии правого борта. Расположение эмблемы слева условное, номера факсов опущены.',
      'Based on a photograph of the right side. The position of the badge on the left is conjectural. Fax numbers are omitted.',
    ],
  },
  {
    category: ['Отделка', 'Finish'],
    heading: ['Хром и рубиновые стёкла', 'Chrome and ruby glazing'],
    text: [
      'У одной из «буханок» с гальваническим покрытием красные даже стёкла и фары. На фоне серебристого кузова выделяются золотистые диски и решётка радиатора. Известен и экземпляр с прозрачными стёклами.\n\nПо одной из версий, такие УАЗы готовили в подарок высокопоставленным чиновникам. Кому они предназначались и сколько их изготовили, документально не установлено.',
      'One electroplated UAZ has ruby glazing and headlamps. Its gold-toned grille and wheels stand out against the silver body. A clear-glazed example is also known.\n\nCollectors have suggested these models were gifts for senior officials. Neither the intended recipients nor the number made have been documented.',
    ],
    images: [
      {
        file: 'uaz-chrome.webp',
        alt: [
          'УАЗ-452В с хромированным кузовом и красными стёклами',
          'Chrome UAZ-452V with ruby glazing',
        ],
      },
    ],
    caption: [
      'Реконструкция экземпляра с красным остеклением.',
      'Reconstruction of the example with ruby glazing.',
    ],
  },
  {
    category: ['Конструкция', 'Construction'],
    heading: ['Площадка на крыше', 'The mounting pad on the roof'],
    text: [
      'Прямо над ветровым стеклом на крыше видна небольшая площадка. Здесь собирались ставить антенну. По воспоминаниям коллекционеров, успели изготовить целую партию антенн, но серийные «буханки» выходили без них.\n\nНа сохранившихся моделях антенна иногда встречается. Даже подлинную заводскую деталь могли установить спустя годы. Датировать ранний УАЗ по одной антенне рискованно.',
      'A small pad just behind the windscreen was meant for an aerial. Collectors recall that a batch of aerials was made, but regular production vans left the factory without them.\n\nAn aerial does turn up on some surviving examples. Even a genuine factory part could have been fitted years later, so the aerial alone cannot date an early van.',
    ],
  },
  {
    category: ['Необычный экземпляр', 'Unusual example'],
    heading: ['«Скорая» с двумя красными маячками', 'An ambulance with two red beacons'],
    text: [
      'На крыше белого «Москвича-2141» стоят два красных маячка. На капоте крупно выведено «03», а по красной полосе на борту идёт надпись «Скорая медицинская помощь». Этот экземпляр описан как электрифицированный. Кто и когда установил электрооборудование, пока неизвестно.',
      'This white Moskvich 2141 carries two red beacons, a large 03 on the bonnet and ambulance lettering on the red side stripe. The car is described as having working electrics. Who fitted them and when remains unknown.',
    ],
    images: [
      {
        file: 'aleko-electric.webp',
        alt: [
          'Белый «Москвич-2141» с двумя красными маячками и цифрами «03»',
          'White Moskvich 2141 with two red beacons and 03 on the bonnet',
        ],
      },
    ],
    caption: [
      'Реконструкция по фотографии. Номерной знак показан условно.',
      'Reconstructed from a photograph. The number plate is illustrative.',
    ],
  },
  {
    category: ['Необычный экземпляр', 'Unusual example'],
    heading: ['Под открытым небом', 'Open to the sky'],
    text: [
      'У синего ЗИЛ-115 над передними сиденьями сохранилась часть крыши с прямоугольным люком. Задний диван открыт, по его краю проходит тёмный бортик. Кто изготовил этот экземпляр, неизвестно. Подтверждений серийного выпуска такой модели пока нет.',
      'The blue ZIL-115 retains a short roof with a rectangular sunroof over the front seats. A dark surround borders the exposed rear bench. The maker of this example is unknown, and there is no evidence of regular production.',
    ],
    images: [
      {
        file: 'zil-open.webp',
        alt: [
          'Синий ЗИЛ-115 с люком над передними сиденьями и открытым задним рядом',
          'Blue ZIL-115 with front sunroof and open rear seats',
        ],
      },
    ],
    caption: [
      'Реконструкция по фотографии сохранившейся модели.',
      'Reconstruction based on a photograph of the surviving model.',
    ],
  },
  {
    category: ['История модели', 'Model history'],
    heading: ['Ещё одна «Волга» на базе ГАЗ-3102', 'From the 3102 to the GAZ-31029'],
    text: [
      'В 1996 году началась работа над частным проектом ГАЗ-31029 в масштабе 1:43. За основу взяли саратовскую «Волгу» ГАЗ-3102. Кузов дорабатывали на фрезерном станке, а отверстия сверлили по шаблону. Капот, решётку радиатора, бамперы и оптику отливали из пластмассы.\n\nВсего доработали около 50 кузовов. Часть продали в виде китов — комплектов для самостоятельной сборки. Сколько машин собрали в 1997–1998 годах, точно неизвестно. Первыми были серые «Волги», за ними появились белые. Для версии ГАИ подготовили белые кузова с синими капотами и крышками багажника. Декали для них так и не заказали.\n\nУчастники проекта рассчитывали наладить на «Радоне» серийный выпуск ГАЗ-31029 и ГАЗ-24-10. После кризиса 1998 года от этих планов пришлось отказаться.',
      'A private project to make a GAZ-31029 in 1:43 scale began in 1996. The team milled the body of a Saratov GAZ-3102 Volga and drilled it using a jig. The bonnet, grille, bumpers and lights were moulded in plastic.\n\nAround 50 bodies were modified. Some were sold as kits, so the exact number of cars assembled in 1997–98 is unknown. The first Volgas were grey, followed by white ones. White bodies with blue bonnets and boot lids were prepared for a traffic police version, but the decals were never ordered.\n\nThe team hoped to put both the GAZ-31029 and the GAZ-24-10 into regular production at Radon. The financial crisis of 1998 put an end to those plans.',
    ],
  },
];
const index: Record<string, number[]> = {
  'b5cab3c2-412e-460e-accf-e8378aa629f2': [0, 46],
  '3aed2932-abcf-4024-9c92-7ea9457eac96': [0, 8, 25, 46],
  '0898b923-0941-49cf-95fe-582f4a3aac1e': [0, 1, 9, 30, 47],
  '01606bcd-5316-481c-b1f4-a6794d1d3606': [0, 1, 2, 8, 30, 48],
  '205c8c0b-ae8a-4574-aec4-0cc7602a7bf3': [0, 1, 26, 31, 63],
  'd1ebc6f4-8cd8-40e5-b7f5-6f77130c26d7': [0, 1, 8, 27, 31, 63],
  'a349bb9a-6491-406f-b91e-a7ffb6778fd2': [0, 49],
  'cfe445d8-a363-4d3f-b363-08e891fec263': [0, 10],
  'e11a1fd9-c970-4bd4-8af3-9461d496f158': [0, 29, 36],
  '8bda3b30-b1ad-44dd-8489-fb0968468ffa': [3, 38, 51, 61, 62, 65],
  '260d118c-4fbb-443f-8488-a24228521e8e': [3, 15, 16, 19, 38],
  'f41ada15-7af8-454f-a6d9-445ae3b0ce2a': [3, 44, 52],
  '146c70fa-0249-4dbf-b397-39a56e52d218': [3, 45, 53],
  'ae41602b-2597-4701-a7b4-d299d8d7e6b9': [4, 54],
  'bda9fc22-47f8-46c2-b592-976b3276321a': [5, 32, 33, 39, 40, 59],
  '93ef9c89-1ff8-42a2-8fad-07849a91ccc1': [6, 7, 20, 70],
  '8fbb247a-0763-4d26-9591-d9e58187fba0': [11],
  'ee5b337b-31d9-4624-ba45-e6627e65f5ec': [11, 41, 42],
  'e0043d18-c72a-4bcb-a22f-f926ba51afbd': [12, 13, 34, 50],
  '3a09931a-9b95-44d8-8494-bedf32a4c0e4': [14],
  'c547338c-e9aa-46a8-a7e4-4756af4518ab': [17, 18],
  'b0297de1-2219-49c3-a95e-ba1206d7bf24': [21],
  'bc50596f-17b9-46da-9b8a-6f39e8ccde1d': [22],
  '9cc721b6-4a92-4ed4-a1e8-959cd5a69fca': [22],
  'cf0a1f7e-f491-4acb-879c-e2e7893be652': [23],
  'ed4b6aef-7195-4c2c-b08e-70bbfee77205': [24],
  '5073811c-2749-4c38-ab59-7e6561868966': [28],
  '3a597ae5-7e35-457c-b7c8-d28bab814b80': [32, 40, 59],
  'aaedbab6-7533-4d26-827d-7312c9e98d43': [35],
  'ab201d06-1a4d-4232-9360-4e37ef4a3646': [35],
  '57f7aa6e-4f73-4065-b57e-3337055dc447': [36],
  '2ac92f8e-c15d-42f3-819a-dd954c1769af': [37],
  '8e131fde-2401-4a1d-9f90-365809992471': [43],
  '893ca037-b9cd-47cd-bab9-9ab96851b6fe': [54],
  'e231f01b-7312-4ccd-b19f-1d64d4ba7dcd': [54],
  '7bb1393d-421d-4ea0-a57a-1d19f0766d80': [54],
  '008b4200-ca9d-43d6-b213-3ba8bf4bb1fc': [55, 56, 57],
  '07a12767-1efe-4e71-8995-c86e579c0fed': [58],
  'cbffb2b6-feed-4a0a-8eca-b218b0460dca': [60],
  '35ee2040-c344-5d3f-948c-a1fc8b0af2dc': [64],
  'cd88b9a4-8ac6-4f35-a850-faccb92958a7': [66, 67],
  '79c236b7-f960-49a2-9412-0902d0efab02': [68],
  '20db1c3f-a635-4aaf-9d60-bf2c1adad322': [69],
};
export function notesFor(id: string, russian: boolean) {
  const language = russian ? 0 : 1;
  return (index[id] ?? []).map((i) => {
    const row = entries[i]!;
    return {
      category: row.category[language],
      title: row.heading[language],
      text: row.text[language],
      sections:
        row.sections?.map((part) => ({
          title: part.title[language],
          steps: part.steps.map((step) => step[language]),
        })) ?? [],

      images:
        row.images?.map((img) => ({
          src: 'assets/saratov/notes/gallery/' + img.file,
          zoom: 'assets/saratov/notes/detail/' + img.file,
          alt: img.alt[language],
        })) ?? [],
      caption: row.caption?.[language],
    };
  });
}
