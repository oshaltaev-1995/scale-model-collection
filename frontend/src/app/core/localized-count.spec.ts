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
    expect(localizedCountNoun(3, 'variant')).toBe('variants');
  });
});
