import { afterEach, describe, expect, it } from 'vitest';

import { localizedCountNoun } from './localized-count';

describe('localizedCountNoun', () => {
  afterEach(() => {
    document.documentElement.lang = 'en';
  });

  it('uses complete Russian plural rules instead of number-specific hard-codes', () => {
    document.documentElement.lang = 'ru';
    expect(localizedCountNoun(1, 'record')).toBe('позиция');
    expect(localizedCountNoun(2, 'record')).toBe('позиции');
    expect(localizedCountNoun(5, 'record')).toBe('позиций');
    expect(localizedCountNoun(21, 'variant')).toBe('вариант');
    expect(localizedCountNoun(23, 'variant')).toBe('варианта');
    expect(localizedCountNoun(52, 'record')).toBe('позиции');
  });

  it('uses English singular and plural forms', () => {
    document.documentElement.lang = 'en';
    expect(localizedCountNoun(1, 'record')).toBe('record');
    expect(localizedCountNoun(1, 'assertion')).toBe('assertion');
    expect(localizedCountNoun(2, 'assertion')).toBe('assertions');
    expect(localizedCountNoun(3, 'variant')).toBe('variants');
    expect(localizedCountNoun(1, 'saved_entry')).toBe('bookmark');
    expect(localizedCountNoun(2, 'saved_entry')).toBe('bookmarks');
  });

  it.each([
    [0, 'подписчиков'],
    [1, 'подписчик'],
    [2, 'подписчика'],
    [5, 'подписчиков'],
    [11, 'подписчиков'],
    [21, 'подписчик'],
    [22, 'подписчика'],
    [25, 'подписчиков'],
  ])('uses the complete Russian follower matrix for %i', (count, expected) => {
    document.documentElement.lang = 'ru';
    expect(localizedCountNoun(count as number, 'follower')).toBe(expected);
  });

  it.each([
    [
      'assertion',
      [
        'утверждений',
        'утверждение',
        'утверждения',
        'утверждений',
        'утверждений',
        'утверждение',
        'утверждения',
        'утверждений',
      ],
    ],
    [
      'collection',
      [
        'коллекций',
        'коллекция',
        'коллекции',
        'коллекций',
        'коллекций',
        'коллекция',
        'коллекции',
        'коллекций',
      ],
    ],
    ['item', ['моделей', 'модель', 'модели', 'моделей', 'моделей', 'модель', 'модели', 'моделей']],
    [
      'profile',
      ['профилей', 'профиль', 'профиля', 'профилей', 'профилей', 'профиль', 'профиля', 'профилей'],
    ],
    [
      'saved_entry',
      [
        'закладок',
        'закладка',
        'закладки',
        'закладок',
        'закладок',
        'закладка',
        'закладки',
        'закладок',
      ],
    ],
  ] as const)('uses complete Russian forms for %s counters', (noun, expected) => {
    document.documentElement.lang = 'ru';
    const counts = [0, 1, 2, 5, 11, 21, 22, 25];
    expect(counts.map((count) => localizedCountNoun(count, noun))).toEqual(expected);
  });
});
