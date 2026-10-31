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

  it('keeps bounded page predecessors isolated by account and filter', () => {
    const service = new SavedReturnContextService();
    service.rememberPredecessor('viewer-a', 'all', 'page-2', null);
    service.rememberPredecessor('viewer-a', 'all', 'page-3', 'page-2');
    service.rememberPredecessor('viewer-a', 'posts', 'page-2', null);

    expect(service.predecessor('viewer-a', 'all', 'page-2')).toEqual({ cursor: null });
    expect(service.predecessor('viewer-a', 'all', 'page-3')).toEqual({ cursor: 'page-2' });
    expect(service.predecessor('viewer-a', 'posts', 'page-2')).toEqual({ cursor: null });
    expect(service.predecessor('viewer-b', 'all', 'page-2')).toBeNull();
    expect(service.predecessor('viewer-a', 'items', 'page-2')).toBeNull();
  });

  it('bounds page predecessor storage and rejects malformed cursors', () => {
    const service = new SavedReturnContextService();
    for (let index = 0; index < 60; index += 1) {
      service.rememberPredecessor('viewer-a', 'all', `page-${index}`, null);
    }

    expect(service.predecessor('viewer-a', 'all', 'page-0')).toBeNull();
    expect(service.predecessor('viewer-a', 'all', 'page-59')).toEqual({ cursor: null });
    service.rememberPredecessor('viewer-a', 'all', 'bad cursor!', null);
    expect(service.predecessor('viewer-a', 'all', 'bad cursor!')).toBeNull();
  });
});
