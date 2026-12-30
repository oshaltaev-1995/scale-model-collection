import { TestBed } from '@angular/core/testing';

import { NativeRuntimeService } from './native-runtime.service';
import { isDeferredWebPath, ReleaseFeatures, safeReleaseReturnUrl } from './release-features';

describe('ReleaseFeatures', () => {
  it('keeps legacy multi-collection and social tools out of the web shelf', () => {
    TestBed.configureTestingModule({
      providers: [{ provide: NativeRuntimeService, useValue: { isNative: false } }],
    });
    const features = TestBed.inject(ReleaseFeatures);
    expect(features.appsEnabled).toBe(false);
    expect(features.personalCollectionsEnabled).toBe(false);
    expect(features.legacyWorkspaceEnabled).toBe(false);
    expect(features.socialEnabled).toBe(false);
    expect(features.exchangeEnabled).toBe(false);
  });

  it('preserves the existing native personal workspace without enabling social surfaces', () => {
    TestBed.configureTestingModule({
      providers: [{ provide: NativeRuntimeService, useValue: { isNative: true } }],
    });
    const features = TestBed.inject(ReleaseFeatures);
    expect(features.personalCollectionsEnabled).toBe(true);
    expect(features.legacyWorkspaceEnabled).toBe(true);
    expect(features.socialEnabled).toBe(false);
    expect(features.exchangeEnabled).toBe(false);
  });
});

describe('release navigation', () => {
  it.each([
    '/apps',
    '/apps/download',
    '/home',
    '/demo/catalogue/items/a',
    '/getting-started',
    '/collections/local',
    '/collections/shelf/items',
    '/items/personal-a',
    '/transfers',
    '/analytics',
    '/profile',
    '/privacy',
    '/feed',
    '/following',
    '/followers',
    '/collectors',
    '/saved',
    '/community/posts/a',
    '/messages/a',
    '/notifications/preferences',
    '/moderation',
    '/s/share-token',
    '/u/collector/collections/shelf',
    '/catalogue/contributions',
    '/catalogue/media',
    '/catalogue/media-review',
    '/catalogue/duplicates',
    '/catalogue/media/media-a?view=detail#current',
    '/catalogue/logos/history?page=2',
    '/catalogue/contributions/draft-a',
    '/catalogue/media-review/media-a',
    '/catalogue/duplicates/pair-a',
  ])('does not return into the deferred web route %s', (path) => {
    expect(isDeferredWebPath(path)).toBe(true);
    expect(safeReleaseReturnUrl(path)).toBe('/');
    expect(isDeferredWebPath(`/ru${path}`)).toBe(true);
    expect(safeReleaseReturnUrl(`/en${path}`, '/account')).toBe('/account');
  });

  it.each([
    '/catalogue',
    '/catalogue/search?maker=deagostini&q=%D0%93%D0%90%D0%97&page=2#results',
    '/catalogue/items/catalogue-a',
    '/catalogue/manufacturers/maker-a',
    '/catalogue/series/series-a',
    '/catalogue/sections/saratov-lineage',
    '/catalogue/manage?kind=manufacturers&edit=a&returnTo=%2Fcatalogue%3Fpage%3D2',
    '/catalogue/manage/items/catalogue-a',
    '/catalogue/logos?kind=manufacturer_group&target=soviet-factory-models&locale_scope=ru',
    '/catalogue/list',
    '/account',
    '/account/confirm-email?token=example#status',
    '/account/recover?token=example',
    '/wishlist?page=2',
    '/collections',
    '/collections/new',
    '/collections/models/abc',
    '/admin',
    '/admin/catalogue-archive?kind=items&q=bus&page=2',
    '/login?returnUrl=%2Fcatalogue%2Fitems%2Fa',
    '/register',
    '/forgot-password',
    '/reset-password?token=example',
    '/verify-email?token=example',
    '/terms',
    '/privacy-policy',
    '/community-guidelines',
    '/contacts',
    '/support-project',
  ])('preserves the current-release URL and its context: %s', (path) => {
    expect(isDeferredWebPath(path)).toBe(false);
    expect(safeReleaseReturnUrl(path)).toBe(path);
    expect(safeReleaseReturnUrl(`/ru${path}`)).toBe(path);
    expect(safeReleaseReturnUrl(`/en${path}`)).toBe(path);
  });

  it('matches whole route segments instead of similarly named modern routes', () => {
    expect(isDeferredWebPath('/items/model-a')).toBe(true);
    expect(isDeferredWebPath('/catalogue/items/model-a')).toBe(false);
    expect(isDeferredWebPath('/catalogue/manage/items/model-a')).toBe(false);
    expect(isDeferredWebPath('/collections-new')).toBe(false);
    expect(isDeferredWebPath('/profile-settings')).toBe(false);
    expect(isDeferredWebPath('/catalogue/media-gallery')).toBe(false);
    expect(isDeferredWebPath('/catalogue/logo-settings')).toBe(false);
  });

  it('recognizes localized, encoded and matrix-parameter legacy paths', () => {
    for (const path of [
      '/ru/collections/local;view=gallery?sort=name#items',
      '/en/%69tems/personal-a',
      '/r%75/catalogue/logos;scope=en/history',
      '/ru%2fcollections/local',
      '/catalogue/../collections/local',
      '/catalogue/%2e%2e/collections/local',
    ]) {
      expect(isDeferredWebPath(path)).toBe(true);
      expect(safeReleaseReturnUrl(path, '/wishlist')).toBe('/wishlist');
    }
  });

  it.each([
    undefined,
    null,
    '',
    'catalogue/items/a',
    'https://example.test/catalogue',
    '//example.test/catalogue',
    '/\\example.test/catalogue',
    '\\catalogue',
    '/catalogue\n/items/a',
    '/\u0000/catalogue',
    '/%5cexample.test/catalogue',
    '/%2fexample.test/catalogue',
    '/catalogue/%0a',
    '/catalogue/%zz',
    '/catalogue?q=%',
  ])('rejects invalid or nonlocal return URLs: %s', (path) => {
    expect(safeReleaseReturnUrl(path, '/account')).toBe('/account');
    expect(isDeferredWebPath(path)).toBe(false);
  });

  it('validates the fallback and strips locale-only prefixes', () => {
    expect(safeReleaseReturnUrl('/home?legacy=1#recent', '/ru/catalogue?q=bus#results')).toBe(
      '/catalogue?q=bus#results',
    );
    expect(safeReleaseReturnUrl('/collections/local', '/messages')).toBe('/');
    expect(safeReleaseReturnUrl(null, '//example.test')).toBe('/');
    expect(safeReleaseReturnUrl('/ru')).toBe('/');
    expect(safeReleaseReturnUrl('/en/?q=bus#top')).toBe('/?q=bus#top');
    expect(safeReleaseReturnUrl('/catalogue/../wishlist?page=2')).toBe('/wishlist?page=2');
  });
});
