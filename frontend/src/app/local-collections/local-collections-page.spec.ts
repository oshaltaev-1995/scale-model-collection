import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { LocalCollectionService } from '../core/local-collection.service';
import { NativeRuntimeService } from '../core/native-runtime.service';
import { LocalCollectionsPage } from './local-collections-page';

describe('LocalCollectionsPage native shell', () => {
  const selectionKey = 'oma-verstas.local-collection.selected';
  let fixture: ComponentFixture<LocalCollectionsPage>;
  let storage: {
    listCollections: ReturnType<typeof vi.fn>;
    storageEstimate: ReturnType<typeof vi.fn>;
    listItems: ReturnType<typeof vi.fn>;
    listPhotos: ReturnType<typeof vi.fn>;
    photoBlob: ReturnType<typeof vi.fn>;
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
});
