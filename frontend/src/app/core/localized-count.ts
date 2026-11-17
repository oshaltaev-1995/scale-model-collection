export type CountNoun =
  | 'assertion'
  | 'collection'
  | 'follower'
  | 'item'
  | 'issue'
  | 'model'
  | 'profile'
  | 'record'
  | 'saved_entry'
  | 'variant';

const RU_FORMS: Record<CountNoun, readonly [string, string, string]> = {
  assertion: ['утверждение', 'утверждения', 'утверждений'],
  collection: ['коллекция', 'коллекции', 'коллекций'],
  follower: ['подписчик', 'подписчика', 'подписчиков'],
  item: ['модель', 'модели', 'моделей'],
  issue: ['выпуск', 'выпуска', 'выпусков'],
  model: ['модель', 'модели', 'моделей'],
  profile: ['профиль', 'профиля', 'профилей'],
  record: ['позиция', 'позиции', 'позиций'],
  saved_entry: ['сохранённое', 'сохранённых', 'сохранённых'],
  variant: ['вариант', 'варианта', 'вариантов'],
};

const EN_FORMS: Record<CountNoun, readonly [string, string]> = {
  assertion: ['assertion', 'assertions'],
  collection: ['collection', 'collections'],
  follower: ['follower', 'followers'],
  item: ['item', 'items'],
  issue: ['issue', 'issues'],
  model: ['model', 'models'],
  profile: ['profile', 'profiles'],
  record: ['record', 'records'],
  saved_entry: ['saved entry', 'saved entries'],
  variant: ['variant', 'variants'],
};

/** Localized count noun without number-specific templates or server coupling. */
export function localizedCountNoun(count: number, noun: CountNoun): string {
  const locale = document.documentElement.lang.toLowerCase();
  if (!locale.startsWith('ru')) {
    const [one, other] = EN_FORMS[noun];
    return count === 1 ? one : other;
  }
  const category = new Intl.PluralRules('ru').select(Math.abs(count));
  const [one, few, many] = RU_FORMS[noun];
  return category === 'one' ? one : category === 'few' ? few : many;
}

export function catalogueModelCount(count: number): string {
  const noun = localizedCountNoun(count, 'model');
  return $localize`:@@catalogueModelCount:In the Catalogue: ${count}:COUNT: ${noun}:MODEL_NOUN:`;
}
