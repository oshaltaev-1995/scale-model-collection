import { SavedReturnContextService } from './saved-return-context.service';

describe('SavedReturnContextService', () => {
  const key = '11111111-1111-4111-8111-111111111111';

  beforeEach(() => sessionStorage.clear());

  it('restores only the matching account without storing target content', () => {
    const service = new SavedReturnContextService();
    service.save(key, {
      version: 1,
      userId: 'viewer-a',
      savedAt: Date.now(),
      kind: 'posts',
      cursor: 'opaque-cursor',
      scrollY: 420,
      focusEntryKey: 'post:saved-a',
    });

    expect(service.read(key, 'viewer-a')).toMatchObject({
      kind: 'posts',
      cursor: 'opaque-cursor',
      focusEntryKey: 'post:saved-a',
    });
    expect(sessionStorage.getItem(`oma-verstas.saved-return.v1.${key}`)).not.toContain(
      'post title',
    );
    expect(service.read(key, 'viewer-b')).toBeNull();
  });

  it('rejects malformed keys and expired state', () => {
    const service = new SavedReturnContextService();
    expect(service.validKey('not-a-key')).toBe(false);
    service.save(key, {
      version: 1,
      userId: 'viewer-a',
      savedAt: Date.now() - 25 * 60 * 60 * 1000,
      kind: 'all',
      cursor: null,
      scrollY: 0,
      focusEntryKey: '',
    });
    expect(service.read(key, 'viewer-a')).toBeNull();
  });
});
