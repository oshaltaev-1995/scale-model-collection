export type CountNoun = 'record' | 'variant';

const RU_FORMS: Record<CountNoun, readonly [string, string, string]> = {
  record: ['позиция', 'позиции', 'позиций'],
  variant: ['вариант', 'варианта', 'вариантов'],
};

/** Localized count noun without number-specific templates or server coupling. */
export function localizedCountNoun(count: number, noun: CountNoun): string {
  const locale = document.documentElement.lang.toLowerCase();
  if (!locale.startsWith('ru')) return count === 1 ? noun : `${noun}s`;
  const category = new Intl.PluralRules('ru').select(Math.abs(count));
  const [one, few, many] = RU_FORMS[noun];
  return category === 'one' ? one : category === 'few' ? few : many;
}
