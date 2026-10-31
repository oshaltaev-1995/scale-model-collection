import { CollectorDirectoryContextService } from './collector-directory-context.service';

describe('CollectorDirectoryContextService', () => {
  beforeEach(() => sessionStorage.clear());

  it('keeps return state account-scoped and free of profile content', () => {
    const service = new CollectorDirectoryContextService();
    const key = service.createKey();
    service.save(key, {
      version: 1,
      userId: 'viewer-a',
      savedAt: Date.now(),
      query: 'collector',
      cursor: 'page-two',
      scrollY: 420,
      focusHandle: 'collector-one',
    });
    expect(service.read(key, 'viewer-a')?.focusHandle).toBe('collector-one');
    expect(
      sessionStorage.getItem(`oma-verstas.collector-directory-return.v1.${key}`),
    ).not.toContain('display_name');
    expect(service.read(key, 'viewer-b')).toBeNull();
  });

  it('keeps page predecessors isolated by account and normalized query', () => {
    const service = new CollectorDirectoryContextService();
    service.rememberPredecessor('viewer-a', 'collector', 'page-two', null);
    service.rememberPredecessor('viewer-a', 'collector', 'page-three', 'page-two');
    service.rememberPredecessor('viewer-a', 'different', 'page-two', null);
    expect(service.predecessor('viewer-a', 'collector', 'page-two')).toBeNull();
    expect(service.predecessor('viewer-a', 'collector', 'page-three')).toBe('page-two');
    expect(service.predecessor('viewer-b', 'collector', 'page-three')).toBeNull();
  });
});
