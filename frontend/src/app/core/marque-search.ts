// Reviewed vehicle names only. A free-text fragment such as "рефриж" stays searchable.
const spellings = new Map<string, string>();
for (const pair of [
  'амо amo',
  'белаз belaz',
  'ваз vaz',
  'вис vis',
  'газ gaz',
  'газель gazelle',
  'ераз eraz',
  'заз zaz',
  'зил zil',
  'зим zim',
  'зис zis',
  'иж izh',
  'кавз kavz',
  'камаз kamaz',
  'ким kim',
  'краз kraz',
  'куаз kuaz',
  'лиаз liaz',
  'луаз luaz',
  'маз maz',
  'нами nami',
  'нати nati',
  'паз paz',
  'раф raf',
  'смз smz',
  'уаз uaz',
  'яаз yaaz',
]) {
  const forms = pair.split(' ');
  const alternatives = pair === 'газ gaz' ? [...forms, 'газель', 'gazelle'] : forms;
  for (const form of forms) spellings.set(form, alternatives.join('|'));
}

// Correct whole known names only. A partial article number remains literal.
const lexicon = new Map(spellings);
for (const names of [
  'москвич moskvich moskvitch',
  'нива niva',
  'волга volga',
  'лада lada',
  'жигули zhiguli',
  'чайка chaika',
  'запорожец zaporozhets',
  'агат agat',
  'тантал tantal',
  'радон radon',
  'такси taxi',
  'саратов saratov',
  'уазик uazik',
  'автолегенды autolegends',
  'велли welly',
  'hongwell хонгвелл',
  'ford форд',
  'bmw бмв',
  'audi ауди',
  'mercedes мерседес',
  'toyota тойота',
  'renault рено',
  'киа kia',
  'шкода skoda',
  'опель opel',
  'камри camry',
  'победа pobeda',
  'днепр dnepr',
  'зил zil',
  'модель model',
]) {
  const variants = names.split(' ');
  for (const word of variants) lexicon.set(word, variants.join('|'));
}
const enKeys = "qwertyuiop[]asdfghjkl;'zxcvbnm,.";
const ruKeys = 'йцукенгшщзхъфывапролджэячсмитьбю';
const layout = new Map<string, string>();
for (const [word, match] of lexicon) {
  const slip = Array.from(word, (c) => (ruKeys + enKeys)[(enKeys + ruKeys).indexOf(c)] ?? c).join(
    '',
  );
  if (!lexicon.has(slip)) layout.set(slip, match);
}
const special = [...layout.keys()].filter((s) => /[^a-zа-я]/u.test(s)).map(escapeLiteral);
const tokens = new RegExp(String.raw`(?<!\p{L})(?:${special.join('|')})(?!\p{L})|\p{L}+`, 'gu');

// Offline indexing strips punctuation. Recover known slips such as ";buekb" first.
export function recoverLayoutKeys(value: string) {
  return value
    .toLocaleLowerCase()
    .replace(tokens, (token) =>
      /[^a-zа-я]/u.test(token) ? (layout.get(token)?.split('|')[0] ?? token) : token,
    );
}

const latin = 'abekmopctyx';
const cyrillic = 'авекморстух';
function marque(word: string) {
  const match = lexicon.get(word) ?? layout.get(word);
  if (match || !/[а-я]/u.test(word) || !/[a-z]/u.test(word)) return match;
  const convert = (from: string, to: string) =>
    Array.from(word, (c) => to[from.indexOf(c)] ?? c).join('');
  return spellings.get(convert(latin, cyrillic)) ?? spellings.get(convert(cyrillic, latin));
}

// Input fields are already lowercase. Compile once per search, never once per card.
export function vehicleSearch(value: string, allWords = false): (text: string) => boolean {
  const query = value.trim().toLocaleLowerCase();
  if (allWords && query.includes(' ')) {
    const tests = query.split(/\s+/u).map((term) => vehicleSearch(term));
    return (text) => tests.every((test) => test(text));
  }
  let end = 0;
  let pattern = '';
  for (const token of query.matchAll(tokens)) {
    const variants = marque(token[0]);
    if (!variants) continue;
    pattern += escapeLiteral(query.slice(end, token.index));
    pattern += '(?<!\\p{L})(?:' + variants + ')(?!\\p{L})';
    end = token.index + token[0].length;
    const separator = /^[\s\p{Pd}]*(?=\d)/u.exec(query.slice(end));
    if (separator) {
      pattern += '[\\s\\p{Pd}]*';
      end += separator[0].length;
    }
  }
  if (!pattern) return (text) => text.includes(query);
  const match = new RegExp(pattern + escapeLiteral(query.slice(end)), 'u');
  return (text) => match.test(text);
}

function escapeLiteral(value: string) {
  return value.replace(/[.*+?^${}()|[\]\\]/gu, '\\$&');
}
