import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import {
  LocalCollectionItem,
  LocalCollectionService,
  LocalPhoto,
} from '../core/local-collection.service';
import { NativeRuntimeService } from '../core/native-runtime.service';
import { LocalCollectionsPage } from './local-collections-page';

interface LocalPageHarness {
  itemDraft: LocalCollectionItem;
  selectedItem: () => LocalCollectionItem | null;
  photos: () => (LocalPhoto & { url: string })[];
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
    listPhotos: ReturnType<typeof vi.fn>;
    photoBlob: ReturnType<typeof vi.fn>;
    setPrimaryPhoto: ReturnType<typeof vi.fn>;
    movePhoto: ReturnType<typeof vi.fn>;
    deletePhoto: ReturnType<typeof vi.fn>;
    stats: ReturnType<typeof vi.fn>;
  };
  let native: { isNative: boolean; openExternal: ReturnType<typeof vi.fn> };

  beforeEach(async () => {
    localStorage.removeItem(selectionKey);
    storage = {
      listCollections: vi.fn().mockResolvedValue([]),
      storageEstimate: vi.fn().mockResolvedValue({ usage: 1024, quota: 1024 * 1024 }),
      listItems: vi.fn().mockResolvedValue([]),
      listPhotos: vi.fn().mockResolvedValue([]),
      photoBlob: vi.fn(),
      setPrimaryPhoto: vi.fn().mockResolvedValue([]),
      movePhoto: vi.fn().mockResolvedValue([]),
      deletePhoto: vi.fn().mockResolvedValue(undefined),
      stats: vi.fn().mockResolvedValue(null),
    };
    native = {
      isNative: true,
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
  const promise = new Promise<T>((done) => (resolve = done));
  return { promise, resolve };
}
