import { SocialJourneyContextService } from './social-journey-context.service';

describe('SocialJourneyContextService', () => {
  beforeEach(() => sessionStorage.clear());

  it('keeps a bounded Community return context scoped to its account', () => {
    const service = new SocialJourneyContextService();
    const key = '11111111-1111-4111-8111-111111111111';
    service.save(key, {
      version: 1,
      userId: 'viewer-a',
      savedAt: Date.now(),
      source: 'community',
      feed: 'following',
      pageCursors: ['cursor-1', 'cursor_2'],
      scrollY: 480,
      focusId: 'post-a',
    });

    expect(service.read(key, 'viewer-a')).toMatchObject({
      source: 'community',
      feed: 'following',
      focusId: 'post-a',
    });
    expect(service.read(key, 'viewer-b')).toBeNull();
  });

  it('rejects oversized replay chains and malformed notification state', () => {
    const service = new SocialJourneyContextService();
    const key = '22222222-2222-4222-8222-222222222222';
    service.save(key, {
      version: 1,
      userId: 'viewer-a',
      savedAt: Date.now(),
      source: 'community',
      feed: 'latest',
      pageCursors: ['one', 'two', 'three', 'four', 'five', 'six'],
      scrollY: 0,
      focusId: 'post-a',
    });
    expect(service.read(key, 'viewer-a')).toBeNull();

    sessionStorage.setItem(
      `oma-verstas.social-return.v1.${key}`,
      JSON.stringify({
        version: 1,
        userId: 'viewer-a',
        savedAt: Date.now(),
        source: 'notifications',
        pagesLoaded: 6,
        scrollY: 0,
        focusId: 'notification-a',
      }),
    );
    expect(service.read(key, 'viewer-a')).toBeNull();
  });

  it('preserves two independent history contexts', () => {
    const service = new SocialJourneyContextService();
    const first = '33333333-3333-4333-8333-333333333333';
    const second = '44444444-4444-4444-8444-444444444444';
    service.save(first, {
      version: 1,
      userId: 'viewer-a',
      savedAt: Date.now(),
      source: 'profile',
      handle: 'collector-a',
      collectionsPage: 1,
      itemsPage: 2,
      pageCursors: [],
      scrollY: 100,
      focusId: 'post-a',
    });
    service.save(second, {
      version: 1,
      userId: 'viewer-a',
      savedAt: Date.now(),
      source: 'notifications',
      pagesLoaded: 3,
      scrollY: 900,
      focusId: 'notification-b',
    });

    expect(service.read(first, 'viewer-a')).toMatchObject({ source: 'profile', scrollY: 100 });
    expect(service.read(second, 'viewer-a')).toMatchObject({
      source: 'notifications',
      scrollY: 900,
    });
  });
});
