const MAX_TEXT_BYTES = 2 * 1024 * 1024;
const MAX_LINES = 9_999;
const MAX_CELL_LENGTH = 32_767;
export const TEXT_IMPORT_FILENAME = 'text-list.csv';
export const TEXT_IMPORT_ORIGINAL_HEADER = 'Original line';
const HEADERS = [
  'Name',
  'Colour',
  'Acquisition type',
  'Acquisition price',
  'Acquisition currency',
  TEXT_IMPORT_ORIGINAL_HEADER,
];

export class TextImportError extends Error {
  constructor(readonly code: 'too-large' | 'invalid' | 'empty') {
    super(code);
  }
}

const EN_COLOURS =
  /^(?:(?:light|dark)[ -])?(?:black|white|red|green|blue|yellow|orange|brown|purple|pink|gr[ae]y|silver|gold|beige|cream|maroon|burgundy|turquoise)$/u;
const RU_COLOURS =
  /^(?:(?:темно|светло)[ -])?(?:(?:черн|бел|красн|зелен|желт|оранжев|коричнев|фиолетов|розов|сер|серебрист|золотист|бежев|кремов|бордов|бирюзов|голуб)(?:ый|ая|ое|ые)|син(?:ий|яя|ее|ие))$/u;
const AMOUNT =
  /^(?<prefix>(?:(?:купил(?:а)?|покупка|bought|purchased)\s+(?:за\s+|for\s+)?|(?:цена|price)\s*:\s*)?)(?<symbol>[€£₽$])?\s*(?<value>(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d{1,12})(?:[.,]\d{1,2})?)\s*(?<currency>.*)$/iu;
const CURRENCIES: Readonly<Record<string, string>> = {
  rub: 'RUB',
  '₽': 'RUB',
  руб: 'RUB',
  'руб.': 'RUB',
  рубль: 'RUB',
  рубля: 'RUB',
  рублей: 'RUB',
  ruble: 'RUB',
  rubles: 'RUB',
  rouble: 'RUB',
  roubles: 'RUB',
  eur: 'EUR',
  '€': 'EUR',
  евро: 'EUR',
  euro: 'EUR',
  euros: 'EUR',
  usd: 'USD',
  gbp: 'GBP',
  '£': 'GBP',
  cad: 'CAD',
  aud: 'AUD',
  chf: 'CHF',
  cny: 'CNY',
  jpy: 'JPY',
  pln: 'PLN',
  czk: 'CZK',
  kzt: 'KZT',
  byn: 'BYN',
  uah: 'UAH',
};
const AMBIGUOUS_CURRENCIES = /^(?:\$|доллар(?:а|ов)?|dollars?)$/iu;

const folded = (value: string): string => value.toLowerCase().replaceAll('ё', 'е');

function asColour(value: string): string | null {
  const labelled = /^(?:цвет|colou?r)\s*:\s*(.+)$/iu.exec(value)?.[1]?.trim();
  if (labelled) return labelled;
  return EN_COLOURS.test(folded(value)) || RU_COLOURS.test(folded(value)) ? value : null;
}

function asMoney(value: string): { amount: string; currency: string; purchase: boolean } | null {
  const parts = AMOUNT.exec(value)?.groups;
  if (!parts) return null;
  const suffix = parts['currency'].trim().toLowerCase();
  const symbol = parts['symbol'] ?? '';
  if (!parts['prefix'] && !symbol && !suffix) return null; // a bare number may be a year/issue
  const currencySymbol = Object.hasOwn(CURRENCIES, symbol) ? CURRENCIES[symbol] : undefined;
  const currencySuffix = Object.hasOwn(CURRENCIES, suffix) ? CURRENCIES[suffix] : undefined;
  if (suffix && !currencySuffix && !AMBIGUOUS_CURRENCIES.test(suffix)) return null;
  const conflicting = currencySymbol && currencySuffix && currencySymbol !== currencySuffix;
  return {
    amount: parts['value'].replace(/[ \u00a0\u202f]/gu, '').replace(',', '.'),
    currency: conflicting ? '' : (currencySuffix ?? currencySymbol ?? ''),
    purchase: /^(?:купил(?:а)?|покупка|bought|purchased)/iu.test(parts['prefix']),
  };
}

function textRow(line: string): string[] {
  const text = line.trim();
  // Adjacent digits on both sides of a comma are reserved for decimal input.
  const [name, ...fields] = text.split(/;|(?<!\d),|,(?!\d)/u).map((part) => part.trim());
  const fallback = [text, '', '', '', '', ''];
  if (!name || !fields.length) return fallback;

  const colours = new Set<string>();
  const money = [];
  for (const field of fields) {
    const colour = asColour(field);
    if (colour !== null) {
      colours.add(colour);
    } else {
      const acquisition = asMoney(field);
      if (!acquisition) return fallback; // keep unfamiliar prose intact
      money.push(acquisition);
    }
  }
  const amount = money.length === 1 ? money[0] : undefined;
  return [
    name,
    colours.size === 1 ? [...colours][0] : '',
    amount?.purchase ? 'purchase' : '',
    amount?.amount ?? '',
    amount?.currency ?? '',
    line,
  ];
}

export function makeTextImport(source: string): File {
  if (source.length > MAX_TEXT_BYTES || new TextEncoder().encode(source).length > MAX_TEXT_BYTES) {
    throw new TextImportError('too-large');
  }
  const text = source
    .replace(/^\uFEFF/u, '')
    .replace(/\r\n?/gu, '\n')
    .replace(/\n+$/u, '');
  if (!text.trim()) throw new TextImportError('empty');
  for (const character of text) {
    if (character < ' ' && character !== '\t' && character !== '\n') {
      throw new TextImportError('invalid');
    }
  }
  const lines = text.split('\n');
  if (lines.length > MAX_LINES) throw new TextImportError('too-large');
  const table = lines.some((line) => line.includes('\t'));
  const rows = table ? lines.map((line) => line.split('\t')) : [HEADERS, ...lines.map(textRow)];
  if (rows.some((row) => row.some((cell) => cell.length > MAX_CELL_LENGTH))) {
    throw new TextImportError('too-large');
  }
  const body = rows
    .map((row) => row.map((cell) => `"${cell.replaceAll('"', '""')}"`).join('\t'))
    .join('\r\n');
  return new File([body], table ? 'pasted-list.csv' : TEXT_IMPORT_FILENAME, { type: 'text/csv' });
}

export async function readTextImport(file: File): Promise<File> {
  if (file.size > MAX_TEXT_BYTES) throw new TextImportError('too-large');
  let source: string;
  try {
    source = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer());
  } catch {
    throw new TextImportError('invalid');
  }
  return makeTextImport(source);
}
