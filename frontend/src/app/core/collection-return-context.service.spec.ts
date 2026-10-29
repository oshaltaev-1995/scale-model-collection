import {
  CollectionReturnContext,
  CollectionReturnContextService,
} from './collection-return-context.service';

describe('CollectionReturnContextService', () => {
  let service: CollectionReturnContextService;

  beforeEach(() => {
    sessionStorage.clear();
    service = new CollectionReturnContextService();
  });

  it('restores a bounded context only for the same account', () => {
    const key = service.createKey();
    const context: CollectionReturnContext = {
      version: 1,
      userId: 'collector-a',
      savedAt: Date.now(),
      collectionId: 'collection-a',
      section: 'duplicate',
      view: 'table',
      page: 3,
      pageSize: 24,
      search: 'Москвич',
      sortBy: 'model_number',
      sortDirection: 'asc',
      filters: { scale: '1:43', lifecycle: '' },
      tagIds: ['tag-a'],
      scrollY: 640,
      focusItemId: 'item-a',
    };

    service.save(key, context);
    expect(service.read(key, 'collector-a')).toEqual(context);
    expect(service.read(key, 'collector-b')).toBeNull();
  });

  it('rejects malformed keys and unbounded or expired payloads', () => {
    const key = service.createKey();
    service.save(key, {
      version: 1,
      userId: 'collector-a',
      savedAt: Date.now(),
      collectionId: 'collection-a',
      section: 'collection',
      view: 'gallery',
      page: 1,
      pageSize: 24,
      search: 'x'.repeat(501),
      sortBy: 'created_at',
      sortDirection: 'desc',
      filters: {},
      tagIds: [],
      scrollY: 0,
      focusItemId: 'item-a',
    });
    expect(service.read(key, 'collector-a')).toBeNull();
    expect(service.read('../unsafe', 'collector-a')).toBeNull();

    const expired = { savedAt: Date.now() - 25 * 60 * 60 * 1000 };
    sessionStorage.setItem(
      `oma-verstas.collection-return.v1.${key}`,
      JSON.stringify({
        version: 1,
        userId: 'collector-a',
        collectionId: 'collection-a',
        section: 'collection',
        view: 'gallery',
        page: 1,
        pageSize: 24,
        search: '',
        sortBy: 'created_at',
        sortDirection: 'desc',
        filters: {},
        tagIds: [],
        scrollY: 0,
        focusItemId: 'item-a',
        ...expired,
      }),
    );
    expect(service.read(key, 'collector-a')).toBeNull();
  });

  it('rejects unsupported sort, page-size and filter vocabulary', () => {
    const base: CollectionReturnContext = {
      version: 1,
      userId: 'collector-a',
      savedAt: Date.now(),
      collectionId: 'collection-a',
      section: 'collection',
      view: 'gallery',
      page: 1,
      pageSize: 24,
      search: '',
      sortBy: 'created_at',
      sortDirection: 'desc',
      filters: {},
      tagIds: [],
      scrollY: 0,
      focusItemId: 'item-a',
    };

    for (const invalid of [
      { ...base, sortBy: 'private_notes' },
      { ...base, pageSize: 500 },
      { ...base, filters: { externalUrl: 'https://example.invalid' } },
    ]) {
      const key = service.createKey();
      service.save(key, invalid as CollectionReturnContext);
      expect(service.read(key, 'collector-a')).toBeNull();
    }
  });

  it('bounds immutable return snapshots per account', () => {
    const keys: string[] = [];
    const startedAt = Date.now();
    for (let index = 0; index < 36; index += 1) {
      const key = service.createKey();
      keys.push(key);
      service.save(key, {
        version: 1,
        userId: 'collector-a',
        savedAt: startedAt + index,
        collectionId: 'collection-a',
        section: 'collection',
        view: 'gallery',
        page: 1,
        pageSize: 24,
        search: `visit-${index}`,
        sortBy: 'created_at',
        sortDirection: 'desc',
        filters: {},
        tagIds: [],
        scrollY: 0,
        focusItemId: `item-${index}`,
      });
    }

    expect(service.read(keys[0], 'collector-a')).toBeNull();
    expect(service.read(keys.at(-1)!, 'collector-a')?.search).toBe('visit-35');
    expect(
      Object.keys(sessionStorage).filter((key) =>
        key.startsWith('oma-verstas.collection-return.v1.'),
      ),
    ).toHaveLength(32);
  });
});
