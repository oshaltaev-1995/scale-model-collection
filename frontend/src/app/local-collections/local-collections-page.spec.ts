import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import {
  LocalCollectionItem,
  LocalCollectionService,
  LocalCollectionStats,
  LocalPhoto,
} from '../core/local-collection.service';
import { NativeRuntimeService } from '../core/native-runtime.service';
import { LocalCollectionsPage } from './local-collections-page';

interface LocalPageHarness {
  itemDraft: LocalCollectionItem;
  selectedId: () => string;
  items: () => LocalCollectionItem[];
  busy: () => boolean;
  error: () => string;
  status: () => string;
  selectedItem: () => LocalCollectionItem | null;
  photos: () => (LocalPhoto & { url: string })[];
  selectCollection(value: string): Promise<void>;
  editItem(item: LocalCollectionItem): Promise<void>;
  makePhotoPrimary(photo: LocalPhoto): Promise<void>;
  movePhoto(photo: LocalPhoto, offset: -1 | 1): Promise<void>;
  deletePhoto(photo: LocalPhoto): Promise<void>;
}

function localPage(fixture: ComponentFixture<LocalCollectionsPage>): LocalPageHarness {
  return fixture.componentInstance as unknown as LocalPageHarness;
}

describe('LocalCollectionsPage native shell', () => {
  const selectionKey = 'oma-verstas.local-collection.selected';
  let fixture: ComponentFixture<LocalCollectionsPage>;
  let storage: {
    listCollections: ReturnType<typeof vi.fn>;
    storageEstimate: ReturnType<typeof vi.fn>;
    listItems: ReturnType<typeof vi.fn>;
    saveItem: ReturnType<typeof vi.fn>;
    listPhotos: ReturnType<typeof vi.fn>;
    photoBlob: ReturnType<typeof vi.fn>;
    setPrimaryPhoto: ReturnType<typeof vi.fn>;
    movePhoto: ReturnType<typeof vi.fn>;
    deletePhoto: ReturnType<typeof vi.fn>;
    stats: ReturnType<typeof vi.fn>;
    restoreFromTrash: ReturnType<typeof vi.fn>;
    inspectPortableZip: ReturnType<typeof vi.fn>;
    importPortableZip: ReturnType<typeof vi.fn>;
  };
  let native: {
    pickPortableZip: ReturnType<typeof vi.fn>;
    isNative: boolean;
    openExternal: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    localStorage.removeItem(selectionKey);
    storage = {
      listCollections: vi.fn().mockResolvedValue([]),
      storageEstimate: vi.fn().mockResolvedValue({ usage: 1024, quota: 1024 * 1024 }),
      listItems: vi.fn().mockResolvedValue([]),
      saveItem: vi.fn().mockImplementation(async (_id, item) => ({ ...item })),
      listPhotos: vi.fn().mockResolvedValue([]),
      photoBlob: vi.fn(),
      setPrimaryPhoto: vi.fn().mockResolvedValue([]),
      movePhoto: vi.fn().mockResolvedValue([]),
      deletePhoto: vi.fn().mockResolvedValue(undefined),
      stats: vi.fn().mockResolvedValue(null),
      restoreFromTrash: vi.fn(),
      inspectPortableZip: vi.fn(),
      importPortableZip: vi.fn(),
    };
    native = {
      isNative: true,
      pickPortableZip: vi.fn(),
      openExternal: vi.fn().mockResolvedValue(true),
    };
    await TestBed.configureTestingModule({
      imports: [LocalCollectionsPage],
      providers: [
        provideRouter([]),
        { provide: LocalCollectionService, useValue: storage },
        { provide: NativeRuntimeService, useValue: native },
      ],
    }).compileComponents();
  });

  afterEach(() => localStorage.removeItem(selectionKey));

  it('clears a verified preview before inspecting a second, invalid file or cancelling the picker', async () => {
    native.pickPortableZip
      .mockResolvedValueOnce({ file: new File(['ok'], 'ready.zip') })
      .mockResolvedValueOnce({ file: new File(['bad'], 'invalid.zip') })
      .mockResolvedValueOnce(null);
    storage.inspectPortableZip
      .mockResolvedValueOnce({ version: '1.3', collections: 2, items: 3, photos: 4 })
      .mockRejectedValueOnce(new Error('LOCAL_RESTORE_FORMAT'));
    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const picker = root.querySelector<HTMLButtonElement>('.native-file-choice button')!;
    for (const expected of [true, false, false]) {
      picker.click();
      await vi.waitFor(() => expect(localPage(fixture).busy()).toBe(false));
      fixture.detectChanges();
      expect(!!root.querySelector('.restore-preview button')).toBe(expected);
      if (expected)
        expect(root.querySelector('.preview-counts')?.textContent).toMatch(/Collections\s+2/u);
      if (localPage(fixture).error()) {
        expect(root.querySelector('.restore-panel [role="alert"]')?.textContent).toContain(
          'Choose another ZIP',
        );
      }
    }
    expect(storage.importPortableZip).not.toHaveBeenCalled();
    expect(root.textContent).not.toContain('ready.zip');
  });

  it('restores a trashed duplicate to the main list without editing or copying it', async () => {
    const item = localItem('dup', 'RAF');
    item.holdingRole = 'duplicate';
    item.characteristics = { 'oma.deletedAt': '2026-01-03', 'oma.deletionId': 'abc' };
    storage.listCollections.mockResolvedValue([{ id: 'collection-a', name: 'A' }]);
    storage.listItems.mockResolvedValue([item]);
    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.local-item-card')).toBeNull();
    expect(root.querySelector('.local-trash')?.textContent).toContain('RAF');
    storage.listItems.mockResolvedValue([{ ...item, characteristics: {} }]);
    root.querySelector<HTMLButtonElement>('.local-trash button')!.click();
    await vi.waitFor(() => expect(localPage(fixture).busy()).toBe(false));
    fixture.detectChanges();
    expect(storage.restoreFromTrash).toHaveBeenCalledWith(item);
    expect(root.querySelector('.local-trash')).toBeNull();
    expect(root.querySelector('.local-item-card')?.textContent).toContain('Duplicate');
    expect(storage.saveItem).not.toHaveBeenCalled();
  });

  it('uses native file controls and explains the local/account boundary without a duplicate CTA', async () => {
    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Your collection, stored on this device');
    expect(root.textContent).toContain('Choose Portable ZIP');
    expect(root.querySelector('input[type="file"][accept*="zip"]')).toBeNull();

    expect(root.textContent).toContain('not uploaded or synchronized automatically');
    expect(root.textContent).toContain('Protect local data');
    expect(root.textContent).not.toContain('Use account storage');
    expect(native.openExternal).not.toHaveBeenCalled();
  });

  it('shows a recoverable error surface when native storage cannot be opened', async () => {
    storage.listCollections.mockRejectedValue(new Error('BROKEN_NATIVE_STORAGE'));
    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    fixture.detectChanges();

    const alert = (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]');
    expect(alert?.textContent).toContain('local operation could not be completed');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Restore Portable ZIP on this device',
    );
  });

  it('renders human-readable compact cards without empty technical separators', async () => {
    storage.listCollections.mockResolvedValue([
      {
        id: 'collection-a',
        name: 'Saratov',
        description: '',
        createdAt: '2026-10-24T10:00:00Z',
        updatedAt: '2026-10-24T10:00:00Z',
      },
    ]);
    storage.listItems.mockResolvedValue([
      {
        id: 'item-a',
        collectionId: 'collection-a',
        name: 'Moskvich-408 with a deliberately long collector title',
        modelManufacturer: 'Tantal',
        series: 'Saratov',
        scale: '1:43',
        condition: 'unknown',
        lifecycleStatus: 'owned',
        holdingRole: 'duplicate',
        price: null,
        currency: null,
        acquisitionDate: null,
        notes: '',
        catalogueItemId: null,
        characteristics: {},
        createdAt: '2026-10-24T10:00:00Z',
        updatedAt: '2026-10-24T10:00:00Z',
      },
    ]);
    storage.stats.mockResolvedValue({
      total: 1,
      current: 1,
      duplicate: 1,
      former: 0,
      knownPrices: {},
      unknownPrices: 1,
    });

    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    await fixture.whenStable();
    fixture.detectChanges();

    const card = (fixture.nativeElement as HTMLElement).querySelector(
      '.local-item-card',
    ) as HTMLButtonElement;
    expect(card.textContent).toContain('Moskvich-408');
    expect(card.textContent).toContain('Tantal · Saratov · 1:43');
    expect(card.textContent).toContain('Owned');
    expect(card.textContent).toContain('Duplicate');
    expect(card.textContent).not.toContain('owned');
    expect(card.textContent).not.toContain('— · —');
    expect(card.getAttribute('aria-label')).toContain('Edit Moskvich-408');
  });

  it('keeps local browser summaries scoped and excludes historical statuses for a new item', async () => {
    native.isNative = false;
    storage.listCollections.mockResolvedValue([
      { id: 'collection-a', name: 'A', description: '', createdAt: '', updatedAt: '' },
    ]);
    storage.stats.mockResolvedValue({
      total: 0,
      current: 0,
      duplicate: 0,
      former: 0,
      knownPrices: {},
      unknownPrices: 0,
    });
    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.collection-summary .local-stat-grid > span')?.textContent).toBe(
      '0Models',
    );
    root.querySelector<HTMLButtonElement>('.add-item-action')?.click();
    fixture.detectChanges();
    await fixture.whenStable();
    const lifecycle = root.querySelector<HTMLSelectElement>('#local-lifecycle')!;
    expect([...lifecycle.options].map((option) => option.value)).toEqual([
      'owned',
      'sold',
      'exchanged',
      'gifted',
    ]);
  });

  it.each([
    ['lost', 'Reported lost'],
    ['disposed', 'Other disposition'],
  ])('preserves browser-local %s on an ordinary edit', async (lifecycleStatus, label) => {
    native.isNative = false;
    const item = { ...localItem('historic-item', 'Historical model'), lifecycleStatus };
    storage.listCollections.mockResolvedValue([
      { id: 'collection-a', name: 'A', description: '', createdAt: '', updatedAt: '' },
    ]);
    storage.listItems.mockResolvedValue([item]);
    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.local-item-card')?.click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const lifecycle = root.querySelector<HTMLSelectElement>('#local-lifecycle')!;
    expect(lifecycle.value).toBe(lifecycleStatus);
    expect(lifecycle.selectedOptions[0]?.textContent?.trim()).toBe(label);
    expect([...lifecycle.options].map((option) => option.value)).toEqual([
      'owned',
      'sold',
      'exchanged',
      'gifted',
      lifecycleStatus,
    ]);

    const name = root.querySelector<HTMLInputElement>('#local-name')!;
    name.value = 'Edited historical model';
    name.dispatchEvent(new Event('input', { bubbles: true }));
    name.form?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    await fixture.whenStable();
    expect(storage.saveItem).toHaveBeenCalledWith(
      'collection-a',
      expect.objectContaining({ id: item.id, name: name.value, lifecycleStatus }),
    );
  });

  it('restores the selected local collection across localized route recreation', async () => {
    storage.listCollections.mockResolvedValue([
      { id: 'collection-a', name: 'A', description: '', createdAt: '', updatedAt: '' },
      { id: 'collection-b', name: 'B', description: '', createdAt: '', updatedAt: '' },
    ]);
    localStorage.setItem(selectionKey, 'collection-b');

    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(storage.listItems).toHaveBeenCalledWith('collection-b', '');
    expect(
      (fixture.nativeElement as HTMLElement).querySelector<HTMLSelectElement>(
        '#local-collection-selector',
      )?.value,
    ).toBe('collection-b');
  });

  it('omits the meaningless collection selector in the empty state', async () => {
    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(
      (fixture.nativeElement as HTMLElement).querySelector('#local-collection-selector'),
    ).toBeNull();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Create your first local collection',
    );
  });

  it('changes local primary/order/delete without replacing an unsaved item draft', async () => {
    const item = {
      id: 'item-a',
      collectionId: 'collection-a',
      name: 'Moskvich-408',
      modelManufacturer: 'Tantal',
      series: 'Saratov',
      scale: '1:43',
      condition: 'good',
      lifecycleStatus: 'owned',
      holdingRole: 'collection',
      price: null,
      currency: null,
      acquisitionDate: null,
      notes: 'persisted',
      catalogueItemId: null,
      characteristics: {},
      createdAt: '2026-10-24T10:00:00Z',
      updatedAt: '2026-10-24T10:00:00Z',
    };
    const first = {
      id: 'photo-a',
      itemId: item.id,
      filename: 'front.jpg',
      mediaType: 'image/jpeg',
      byteSize: 1,
      sortOrder: 0,
      isPrimary: true,
      storage: 'indexeddb' as const,
      createdAt: '2026-10-24T10:00:00Z',
    };
    const second = {
      ...first,
      id: 'photo-b',
      filename: 'rear.jpg',
      sortOrder: 1,
      isPrimary: false,
    };
    let photos = [first, second];
    storage.listCollections.mockResolvedValue([
      { id: 'collection-a', name: 'A', description: '', createdAt: '', updatedAt: '' },
    ]);
    storage.listItems.mockResolvedValue([item]);
    storage.stats.mockResolvedValue({
      total: 1,
      current: 1,
      duplicate: 0,
      former: 0,
      knownPrices: {},
      unknownPrices: 1,
    });
    storage.listPhotos.mockImplementation(async () => photos);
    storage.photoBlob.mockResolvedValue(new Blob([new Uint8Array([1])], { type: 'image/jpeg' }));
    storage.setPrimaryPhoto.mockImplementation(async (_itemId: string, photoId: string) => {
      photos = photos.map((photo) => ({ ...photo, isPrimary: photo.id === photoId }));
      return photos;
    });
    storage.movePhoto.mockImplementation(async () => {
      photos = [photos[1], photos[0]].map((photo, sortOrder) => ({ ...photo, sortOrder }));
      return photos;
    });
    storage.deletePhoto.mockImplementation(async (photo: { id: string }) => {
      photos = photos
        .filter((row) => row.id !== photo.id)
        .map((row, sortOrder) => ({ ...row, sortOrder, isPrimary: sortOrder === 0 }));
    });
    vi.spyOn(URL, 'createObjectURL').mockImplementation(
      (blob) => `blob:${(blob as Blob).size}:${Math.random()}`,
    );
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);

    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    await localPage(fixture).editItem(item);
    localPage(fixture).itemDraft.notes = 'unsaved note';
    await localPage(fixture).makePhotoPrimary(second);
    await localPage(fixture).movePhoto(second, -1);
    await localPage(fixture).deletePhoto(first);
    fixture.detectChanges();

    expect(storage.setPrimaryPhoto).toHaveBeenCalledWith(item.id, second.id);
    expect(storage.movePhoto).toHaveBeenCalledWith(item.id, second.id, -1);
    expect(storage.deletePhoto).toHaveBeenCalledWith(first);
    expect(localPage(fixture).itemDraft.notes).toBe('unsaved note');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Primary photo');
  });

  it('fences late local photo reads when the editor switches rapidly between items', async () => {
    const itemA = localItem('item-a', 'Item A');
    const itemB = localItem('item-b', 'Item B');
    storage.listCollections.mockResolvedValue([
      { id: 'collection-a', name: 'A', description: '', createdAt: '', updatedAt: '' },
    ]);
    storage.listItems.mockResolvedValue([itemA, itemB]);
    storage.stats.mockResolvedValue({
      total: 2,
      current: 2,
      duplicate: 0,
      former: 0,
      knownPrices: {},
      unknownPrices: 2,
    });
    let editorPhase = false;
    const photosA = deferred<LocalPhoto[]>();
    const photosB = deferred<LocalPhoto[]>();
    storage.listPhotos.mockImplementation((itemId: string) => {
      if (!editorPhase) return Promise.resolve([]);
      return itemId === itemA.id ? photosA.promise : photosB.promise;
    });
    storage.photoBlob.mockResolvedValue(new Blob([new Uint8Array([1])], { type: 'image/jpeg' }));
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:photo');
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);

    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    editorPhase = true;
    const firstLoad = localPage(fixture).editItem(itemA);
    const secondLoad = localPage(fixture).editItem(itemB);
    photosB.resolve([localPhoto('photo-b', itemB.id, true)]);
    await secondLoad;
    photosA.resolve([localPhoto('photo-a', itemA.id, true)]);
    await firstLoad;
    fixture.detectChanges();

    expect(localPage(fixture).selectedItem()?.id).toBe(itemB.id);
    expect(
      localPage(fixture)
        .photos()
        .map((photo) => photo.id),
    ).toEqual(['photo-b']);
  });

  it('removes item A gallery and viewer while item B photo membership is pending', async () => {
    const itemA = localItem('item-a', 'Item A');
    const itemB = localItem('item-b', 'Item B');
    const photoA = localPhoto('photo-a', itemA.id, true);
    const photoB = localPhoto('photo-b', itemB.id, true);
    const photosB = deferred<LocalPhoto[]>();
    let editorPhase = false;
    storage.listCollections.mockResolvedValue([
      { id: 'collection-a', name: 'A', description: '', createdAt: '', updatedAt: '' },
    ]);
    storage.listItems.mockResolvedValue([itemA, itemB]);
    storage.stats.mockResolvedValue({
      total: 2,
      current: 2,
      duplicate: 0,
      former: 0,
      knownPrices: {},
      unknownPrices: 2,
    });
    storage.listPhotos.mockImplementation((itemId: string) => {
      if (!editorPhase) return Promise.resolve([]);
      return itemId === itemA.id ? Promise.resolve([photoA]) : photosB.promise;
    });
    storage.photoBlob.mockResolvedValue(new Blob([new Uint8Array([1])], { type: 'image/jpeg' }));
    vi.spyOn(URL, 'createObjectURL').mockImplementation(() => `blob:${Math.random()}`);
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);

    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    editorPhase = true;
    await localPage(fixture).editItem(itemA);
    fixture.detectChanges();
    (
      (fixture.nativeElement as HTMLElement).querySelector('.local-photo-open') as HTMLButtonElement
    ).click();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('app-photo-viewer')).not.toBeNull();

    const loadingB = localPage(fixture).editItem(itemB);
    fixture.detectChanges();
    const editorWhilePending = (fixture.nativeElement as HTMLElement).querySelector(
      '.photo-editor',
    ) as HTMLElement;
    const pendingText = editorWhilePending.textContent ?? '';
    const pendingPhotoText = [...editorWhilePending.querySelectorAll('figure')].map(
      (row) => row.textContent ?? '',
    );
    const viewerWhilePending = (fixture.nativeElement as HTMLElement).querySelector(
      'app-photo-viewer',
    );

    photosB.resolve([photoB]);
    await loadingB;
    fixture.detectChanges();

    expect(localPage(fixture).selectedItem()?.id).toBe(itemB.id);
    expect(pendingPhotoText.join(' ')).not.toContain('photo-a.jpg');
    expect(viewerWhilePending).toBeNull();
    expect(pendingText).toContain('Loading…');
    expect(pendingText).not.toContain('No photos yet.');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('photo-b.jpg');
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('photo-a.jpg');
  });

  it('shows a scoped retry after item B photo membership fails without restoring item A', async () => {
    const itemA = localItem('item-a', 'Item A');
    const itemB = localItem('item-b', 'Item B');
    const photoA = localPhoto('photo-a', itemA.id, true);
    const photoB = localPhoto('photo-b', itemB.id, true);
    const failedPhotosB = deferred<LocalPhoto[]>();
    let editorPhase = false;
    let itemBReads = 0;
    storage.listCollections.mockResolvedValue([
      { id: 'collection-a', name: 'A', description: '', createdAt: '', updatedAt: '' },
    ]);
    storage.listItems.mockResolvedValue([itemA, itemB]);
    storage.stats.mockResolvedValue({
      total: 2,
      current: 2,
      duplicate: 0,
      former: 0,
      knownPrices: {},
      unknownPrices: 2,
    });
    storage.listPhotos.mockImplementation((itemId: string) => {
      if (!editorPhase) return Promise.resolve([]);
      if (itemId === itemA.id) return Promise.resolve([photoA]);
      itemBReads += 1;
      return itemBReads === 1 ? failedPhotosB.promise : Promise.resolve([photoB]);
    });
    storage.photoBlob.mockResolvedValue(new Blob([new Uint8Array([1])], { type: 'image/jpeg' }));
    vi.spyOn(URL, 'createObjectURL').mockImplementation(() => `blob:${Math.random()}`);
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);

    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    editorPhase = true;
    await localPage(fixture).editItem(itemA);
    fixture.detectChanges();

    const loadingB = localPage(fixture).editItem(itemB);
    failedPhotosB.reject(new Error('synthetic item B photo-list failure'));
    const rejected = await loadingB.then(
      () => false,
      () => true,
    );
    fixture.detectChanges();
    const editorAfterFailure = (fixture.nativeElement as HTMLElement).querySelector(
      '.photo-editor',
    ) as HTMLElement;
    const failureText = editorAfterFailure.textContent ?? '';
    const retry = [...editorAfterFailure.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Retry',
    ) as HTMLButtonElement | undefined;
    retry?.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(rejected).toBe(false);
    expect(failureText).toContain('local operation could not be completed');
    expect(failureText).not.toContain('photo-a.jpg');
    expect(failureText).not.toContain('No photos yet.');
    expect(retry).toBeDefined();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('photo-b.jpg');
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('photo-a.jpg');
  });

  it('does not let a completed photo command for item A clear item B state', async () => {
    const itemA = localItem('item-a', 'Item A');
    const itemB = localItem('item-b', 'Item B');
    const photoA = localPhoto('photo-a', itemA.id, false);
    const photoB = localPhoto('photo-b', itemB.id, true);
    const mutation = deferred<LocalPhoto[]>();
    storage.listCollections.mockResolvedValue([
      { id: 'collection-a', name: 'A', description: '', createdAt: '', updatedAt: '' },
    ]);
    storage.listItems.mockResolvedValue([itemA, itemB]);
    storage.stats.mockResolvedValue({
      total: 2,
      current: 2,
      duplicate: 0,
      former: 0,
      knownPrices: {},
      unknownPrices: 2,
    });
    storage.listPhotos.mockImplementation(async (itemId: string) =>
      itemId === itemA.id ? [photoA] : [photoB],
    );
    storage.photoBlob.mockResolvedValue(new Blob([new Uint8Array([1])], { type: 'image/jpeg' }));
    storage.setPrimaryPhoto.mockReturnValueOnce(mutation.promise);
    vi.spyOn(URL, 'createObjectURL').mockImplementation(() => `blob:${Math.random()}`);
    const revoke = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);

    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    await localPage(fixture).editItem(itemA);
    const command = localPage(fixture).makePhotoPrimary(photoA);
    await localPage(fixture).editItem(itemB);
    const itemBUrl = localPage(fixture).photos()[0].url;

    mutation.resolve([{ ...photoA, isPrimary: true }]);
    await command;

    expect(localPage(fixture).selectedItem()?.id).toBe(itemB.id);
    expect(
      localPage(fixture)
        .photos()
        .map((photo) => photo.id),
    ).toEqual([photoB.id]);
    expect(revoke).not.toHaveBeenCalledWith(itemBUrl);
    expect(localPage(fixture).status()).toBe('');
  });

  it('keeps a newer item B operation busy when an older item A operation fails', async () => {
    const itemA = localItem('item-a', 'Item A');
    const itemB = localItem('item-b', 'Item B');
    const photoA = localPhoto('photo-a', itemA.id, false);
    const photoB = localPhoto('photo-b', itemB.id, false);
    const mutationA = deferred<LocalPhoto[]>();
    const mutationB = deferred<LocalPhoto[]>();
    storage.listCollections.mockResolvedValue([
      { id: 'collection-a', name: 'A', description: '', createdAt: '', updatedAt: '' },
    ]);
    storage.listItems.mockResolvedValue([itemA, itemB]);
    storage.stats.mockResolvedValue({
      total: 2,
      current: 2,
      duplicate: 0,
      former: 0,
      knownPrices: {},
      unknownPrices: 2,
    });
    storage.listPhotos.mockImplementation(async (itemId: string) =>
      itemId === itemA.id ? [photoA] : [photoB],
    );
    storage.photoBlob.mockResolvedValue(new Blob([new Uint8Array([1])], { type: 'image/jpeg' }));
    storage.setPrimaryPhoto
      .mockReturnValueOnce(mutationA.promise)
      .mockReturnValueOnce(mutationB.promise);
    vi.spyOn(URL, 'createObjectURL').mockImplementation(() => `blob:${Math.random()}`);
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);

    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    await localPage(fixture).editItem(itemA);
    const commandA = localPage(fixture).makePhotoPrimary(photoA);
    await localPage(fixture).editItem(itemB);
    const commandB = localPage(fixture).makePhotoPrimary(photoB);
    expect(localPage(fixture).busy()).toBe(true);

    mutationA.reject(new Error('stale item A failure'));
    await commandA;
    expect(localPage(fixture).busy()).toBe(true);
    expect(localPage(fixture).error()).toBe('');

    mutationB.resolve([{ ...photoB, isPrimary: true }]);
    await commandB;
    expect(localPage(fixture).busy()).toBe(false);
    expect(localPage(fixture).selectedItem()?.id).toBe(itemB.id);
    expect(localPage(fixture).status()).toBe('Primary photo updated.');
  });

  it('releases URLs from a photo read that finishes after component destruction', async () => {
    const item = localItem('item-a', 'Item A');
    const photos = deferred<LocalPhoto[]>();
    storage.listCollections.mockResolvedValue([
      { id: 'collection-a', name: 'A', description: '', createdAt: '', updatedAt: '' },
    ]);
    storage.listItems.mockResolvedValue([item]);
    storage.stats.mockResolvedValue(null);
    storage.listPhotos.mockResolvedValue([]);
    storage.photoBlob.mockResolvedValue(new Blob([new Uint8Array([1])], { type: 'image/jpeg' }));
    const create = vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:obsolete');
    const revoke = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);

    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    storage.listPhotos.mockReturnValueOnce(photos.promise);
    const loading = localPage(fixture).editItem(item);
    fixture.destroy();
    photos.resolve([localPhoto('photo-a', item.id, true)]);
    await loading;

    expect(create).toHaveBeenCalled();
    expect(revoke).toHaveBeenCalledWith('blob:obsolete');
  });

  it('fences late collection reads and operation finalizers across a newer selection', async () => {
    const itemA = localItem('item-a', 'Item A');
    const itemB = localItem('item-b', 'Item B');
    const itemsA = deferred<LocalCollectionItem[]>();
    const statsA = deferred<LocalCollectionStats>();
    const itemsB = deferred<LocalCollectionItem[]>();
    const statsB = deferred<LocalCollectionStats>();
    storage.listCollections.mockResolvedValue([
      { id: 'collection-a', name: 'A', description: '', createdAt: '', updatedAt: '' },
      { id: 'collection-b', name: 'B', description: '', createdAt: '', updatedAt: '' },
    ]);
    storage.listItems.mockResolvedValue([]);
    storage.stats.mockResolvedValue(null);

    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.whenStable();
    storage.listItems.mockImplementation((collectionId: string) =>
      collectionId === 'collection-a' ? itemsA.promise : itemsB.promise,
    );
    storage.stats.mockImplementation((collectionId: string) =>
      collectionId === 'collection-a' ? statsA.promise : statsB.promise,
    );
    const first = localPage(fixture).selectCollection('collection-a');
    const second = localPage(fixture).selectCollection('collection-b');
    itemsB.resolve([itemB]);
    statsB.resolve({
      total: 1,
      current: 1,
      duplicate: 0,
      former: 0,
      knownPrices: {},
      unknownPrices: 1,
    });
    await second;
    itemsA.resolve([itemA]);
    statsA.resolve({
      total: 1,
      current: 1,
      duplicate: 0,
      former: 0,
      knownPrices: {},
      unknownPrices: 1,
    });
    await first;

    expect(localPage(fixture).selectedId()).toBe('collection-b');
    expect(
      localPage(fixture)
        .items()
        .map((item) => item.id),
    ).toEqual([itemB.id]);
  });

  it('keeps item fields readable when a local photo blob is missing', async () => {
    const item = localItem('item-a', 'Readable item');
    storage.listCollections.mockResolvedValue([
      { id: 'collection-a', name: 'A', description: '', createdAt: '', updatedAt: '' },
    ]);
    storage.listItems.mockResolvedValue([item]);
    storage.stats.mockResolvedValue({
      total: 1,
      current: 1,
      duplicate: 0,
      former: 0,
      knownPrices: {},
      unknownPrices: 1,
    });
    storage.listPhotos.mockResolvedValue([localPhoto('missing', item.id, true)]);
    storage.photoBlob.mockRejectedValue(new Error('LOCAL_PHOTO_MISSING'));

    fixture = TestBed.createComponent(LocalCollectionsPage);
    fixture.detectChanges();
    await fixture.componentInstance.ngOnInit();
    await localPage(fixture).editItem(item);
    fixture.detectChanges();

    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Readable item');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'One or more local photos could not be opened',
    );
  });
});

function localItem(id: string, name: string): LocalCollectionItem {
  return {
    id,
    collectionId: 'collection-a',
    name,
    modelManufacturer: '',
    series: '',
    scale: '',
    condition: 'unknown',
    lifecycleStatus: 'owned',
    holdingRole: 'collection',
    price: null,
    currency: null,
    acquisitionDate: null,
    notes: '',
    catalogueItemId: null,
    characteristics: {},
    createdAt: '2026-10-24T10:00:00Z',
    updatedAt: '2026-10-24T10:00:00Z',
  };
}

function localPhoto(id: string, itemId: string, isPrimary: boolean): LocalPhoto {
  return {
    id,
    itemId,
    filename: `${id}.jpg`,
    mediaType: 'image/jpeg',
    byteSize: 1,
    sortOrder: 0,
    isPrimary,
    storage: 'indexeddb' as const,
    createdAt: '2026-10-24T10:00:00Z',
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((done, fail) => {
    resolve = done;
    reject = fail;
  });
  return { promise, resolve, reject };
}
