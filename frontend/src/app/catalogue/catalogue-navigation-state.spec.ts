import { describe, expect, it } from 'vitest';
import { catalogueNavigationState } from './catalogue-navigation-state';

describe('Catalogue return path', () => {
  it.each([
    '/catalogue',
    '/catalogue/search?q=efp&page=2',
    '/catalogue/sections/saratov-lineage?q=A-01',
    '/catalogue/manufacturers/abc-123?scale=43',
    '/catalogue/series/42#cards',
  ])('keeps only the list URL from %s', (catalogueOrigin) => {
    const state = { catalogueOrigin, navigationId: 31, privateField: true };
    expect(catalogueNavigationState(state)).toEqual({ catalogueOrigin });
  });

  it.each([null, 12, {}, '//other', '/catalogue/items/x/guide', '/catalogue/searching', '/admin'])(
    'drops unrelated state %s',
    (catalogueOrigin) => {
      expect(catalogueNavigationState({ catalogueOrigin })).toBeUndefined();
    },
  );

  it('accepts a direct visit with no previous page', () => {
    expect(catalogueNavigationState(null)).toBeUndefined();
  });
});
