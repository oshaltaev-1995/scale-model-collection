import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { Subject, of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { CollectionItem, CollectionService, CollectionSummary } from '../core/collection.service';
import { CollectionsPage } from './collections-page';

const timestamps = {
  created_at: '2026-08-28T10:00:00Z',
  updated_at: '2026-08-28T10:00:00Z',
};

function collection(
  id: string,
  name: string,
  options: Partial<CollectionSummary> = {},
): CollectionSummary {
  return {
    id,
    name,
    description: null,
    is_default: false,
    slug: name.toLowerCase().replaceAll(' ', '-'),
    ...timestamps,
    archived_at: null,
    item_count: 0,
    duplicate_count: 0,
    ...options,
  };
}

function createdItem(id = 'item-created'): CollectionItem {
  return {
    id,
    collection_id: 'default',
    name: 'New model',
    lifecycle_status: 'owned',
    holding_role: 'collection',
    vehicle_type: null,
    prototype_brand: null,
    prototype_model: null,
    model_manufacturer: null,
    model_number: null,
    article_number: null,
    series: null,
    scale: null,
    colour: null,
    production_date: null,
    condition: null,
    category_id: null,
    description: null,
    private_notes: null,
    archived_at: null,
    deleted_at: null,
    purge_after: null,
    primary_media_id: null,
    primary_thumbnail_url: null,
    primary_thumbnail_expires_at: null,
  };
}

interface PageHarness {
  selectedId: () => string;
  collectionMutation: () => string | null;
  defaultInvariantViolation: () => boolean;
  status: () => string;
  error: () => string;
  quickAddError: () => string;
  quickAddPending: () => boolean;
  showQuickAdd: () => boolean;
  showCollectionForm: () => boolean;
  showSettings: () => boolean;
  newCollectionName: string;
  newItemName: string;
  newCollectionDescription: string;
  collectionEditName: string;
  collectionEditDescription: string;
  activeCollections(): CollectionSummary[];
  loadCollections(preferredId?: string): void;
  selectCollection(id: string): void;
  createCollection(): void;
  createItem(): void;
  openQuickAdd(): void;
  closeQuickAdd(): void;
  saveCollection(): void;
  setDefault(): void;
  archiveCollection(): void;
  restoreCollection(): void;
  deleteCollection(): void;
  toggleSettings(): void;
  cancelCollectionEdit(): void;
}

describe('CollectionsPage collection management', () => {
  let fixture: ComponentFixture<CollectionsPage>;
  let page: PageHarness;
  let rows: CollectionSummary[];
  let api: {
    listCollections: ReturnType<typeof vi.fn>;
    listItems: ReturnType<typeof vi.fn>;
    listCategories: ReturnType<typeof vi.fn>;
    listDefinitions: ReturnType<typeof vi.fn>;
    createCollection: ReturnType<typeof vi.fn>;
    createItem: ReturnType<typeof vi.fn>;
    updateCollection: ReturnType<typeof vi.fn>;
    setDefault: ReturnType<typeof vi.fn>;
    archiveCollection: ReturnType<typeof vi.fn>;
    restoreCollection: ReturnType<typeof vi.fn>;
    deleteCollection: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    rows = [
      collection('default', 'My Collection', { is_default: true }),
      collection('second', 'Railway models', { description: 'Rail transport' }),
      collection('archived', 'Archived shelf', { archived_at: '2026-08-28T11:00:00Z' }),
    ];
    api = {
      listCollections: vi.fn(() => of(rows)),
      listItems: vi.fn(() => of({ items: [], page: 1, page_size: 24, total: 0 })),
      listCategories: vi.fn(() => of([])),
      listDefinitions: vi.fn(() => of([])),
      createCollection: vi.fn(() => of(rows[1])),
      createItem: vi.fn(() => of(createdItem())),
      updateCollection: vi.fn(() => of(rows[1])),
      setDefault: vi.fn(() => of(rows[1])),
      archiveCollection: vi.fn(() => of(rows[1])),
      restoreCollection: vi.fn(() => of(rows[1])),
      deleteCollection: vi.fn(() => of(undefined)),
    };
    await TestBed.configureTestingModule({
      imports: [CollectionsPage],
      providers: [
        provideRouter([]),
        { provide: CollectionService, useValue: api },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: convertToParamMap({}) } },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CollectionsPage);
    page = fixture.componentInstance as unknown as PageHarness;
    fixture.detectChanges();
  });

  afterEach(() => vi.restoreAllMocks());

  it('selects only the real default, reports malformed data, and clears the warning after repair', () => {
    expect(page.selectedId()).toBe('default');
    expect(page.defaultInvariantViolation()).toBe(false);
    expect(fixture.nativeElement.querySelector('#collection').textContent).toContain(
      'Default collection',
    );
    expect(fixture.nativeElement.querySelector('#collection').textContent).toContain('Archived');
    expect(page.activeCollections().map((row) => row.id)).toEqual(['default', 'second']);

    rows = rows.map((row) => ({ ...row, is_default: false }));
    page.loadCollections();
    fixture.detectChanges();
    expect(page.selectedId()).toBe('');
    expect(page.defaultInvariantViolation()).toBe(true);
    expect(
      fixture.nativeElement.querySelector('[aria-controls="collection-settings-panel"]').disabled,
    ).toBe(true);

    rows = rows.map((row) => ({ ...row, is_default: row.id === 'second' }));
    page.loadCollections();
    fixture.detectChanges();
    expect(page.selectedId()).toBe('second');
    expect(page.defaultInvariantViolation()).toBe(false);
  });

  it('creates with an optional description, blocks duplicates, resets on success, and clears pending on error', () => {
    const pending = new Subject<CollectionSummary>();
    const created = collection('created', 'Tram collection', { description: 'Urban models' });
    api.createCollection.mockReturnValueOnce(pending.asObservable());
    page.newCollectionName = '  Tram collection  ';
    page.newCollectionDescription = '  Urban models  ';

    page.createCollection();
    page.createCollection();
    expect(api.createCollection).toHaveBeenCalledTimes(1);
    expect(api.createCollection).toHaveBeenCalledWith('Tram collection', 'Urban models');
    expect(page.collectionMutation()).toBe('create');

    rows = [...rows, created];
    pending.next(created);
    pending.complete();
    expect(page.collectionMutation()).toBeNull();
    expect(page.selectedId()).toBe('created');
    expect(page.newCollectionName).toBe('');
    expect(page.newCollectionDescription).toBe('');
    expect(page.status()).toBe('Collection created.');

    api.createCollection.mockReturnValueOnce(
      throwError(() => new Error('synthetic create failure')),
    );
    page.newCollectionName = 'Failed collection';
    page.createCollection();
    expect(page.collectionMutation()).toBeNull();
    expect(page.error()).toBe('Could not create collection.');
  });

  it('saves authoritative edit drafts, maps empty descriptions to null, and cancels stale edits', () => {
    page.selectCollection('second');
    page.toggleSettings();
    const pending = new Subject<CollectionSummary>();
    api.updateCollection.mockReturnValueOnce(pending.asObservable());
    page.collectionEditName = '  Rail transport  ';
    page.collectionEditDescription = '   ';

    page.saveCollection();
    page.saveCollection();
    expect(api.updateCollection).toHaveBeenCalledTimes(1);
    expect(api.updateCollection).toHaveBeenCalledWith('second', {
      name: 'Rail transport',
      description: null,
    });
    expect(page.collectionMutation()).toBe('update');

    rows = rows.map((row) =>
      row.id === 'second'
        ? { ...row, name: 'Rail transport', description: null, updated_at: '2026-08-28T12:00:00Z' }
        : row,
    );
    pending.next(rows[1]);
    pending.complete();
    expect(page.collectionEditName).toBe('Rail transport');
    expect(page.collectionEditDescription).toBe('');
    expect(page.status()).toBe('Collection details saved.');

    page.collectionEditName = 'Unsaved name';
    page.collectionEditDescription = 'Unsaved description';
    page.cancelCollectionEdit();
    expect(page.showSettings()).toBe(false);
    expect(page.collectionEditName).toBe('Rail transport');
    expect(page.collectionEditDescription).toBe('');

    page.toggleSettings();
    api.updateCollection.mockReturnValueOnce(
      throwError(() => new Error('synthetic update failure')),
    );
    page.collectionEditName = 'Failure';
    page.saveCollection();
    expect(page.collectionMutation()).toBeNull();
    expect(page.error()).toBe('Could not save collection details.');
  });

  it('handles default, archive, restore, and delete states with stable conflict messages', () => {
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    page.selectCollection('second');

    api.setDefault.mockReturnValueOnce(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 409,
            error: { detail: { code: 'COLLECTION_ARCHIVED_DEFAULT_FORBIDDEN' } },
          }),
      ),
    );
    page.setDefault();
    expect(page.error()).toBe('An archived collection cannot be the default. Restore it first.');
    expect(page.collectionMutation()).toBeNull();

    api.archiveCollection.mockReturnValueOnce(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 409,
            error: { detail: { code: 'COLLECTION_DEFAULT_ARCHIVE_FORBIDDEN' } },
          }),
      ),
    );
    page.archiveCollection();
    expect(page.error()).toBe(
      'The default collection cannot be archived. Choose another active default first.',
    );

    const archived = { ...rows[1], archived_at: '2026-08-28T12:00:00Z' };
    api.archiveCollection.mockReturnValueOnce(of(archived));
    rows = rows.map((row) => (row.id === 'second' ? archived : row));
    page.archiveCollection();
    expect(page.selectedId()).toBe('second');
    expect(page.status()).toBe('Collection archived.');

    const restored = { ...archived, archived_at: null };
    api.restoreCollection.mockReturnValueOnce(of(restored));
    rows = rows.map((row) => (row.id === 'second' ? restored : row));
    page.restoreCollection();
    expect(page.status()).toBe('Collection restored.');

    api.deleteCollection.mockReturnValueOnce(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 409,
            error: { detail: { code: 'COLLECTION_NOT_EMPTY' } },
          }),
      ),
    );
    page.deleteCollection();
    expect(page.error()).toContain('including former, archived or recently deleted items');

    api.deleteCollection.mockReturnValueOnce(of(undefined));
    rows = rows.filter((row) => row.id !== 'second');
    page.deleteCollection();
    expect(page.selectedId()).toBe('default');
    expect(page.showSettings()).toBe(false);
    expect(page.status()).toBe('Collection deleted.');
  });

  it('keeps archived collections visible for management but excludes them from Quick Add targets', () => {
    const toggle = fixture.nativeElement.querySelector('[aria-controls="new-collection-form"]');
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    expect(page.activeCollections().some((row) => row.id === 'archived')).toBe(false);

    const component = fixture.componentInstance as unknown as {
      showQuickAdd: { set(value: boolean): void };
    };
    component.showQuickAdd.set(true);
    fixture.detectChanges();
    const managementOptions = fixture.nativeElement.querySelectorAll('#collection option');
    const targetOptions = fixture.nativeElement.querySelectorAll('#quick-collection option');
    expect(managementOptions.length).toBe(3);
    expect(targetOptions.length).toBe(2);
  });

  it('submits Quick Add once, keeps its local pending state, and navigates with the returned item id', () => {
    const pending = new Subject<CollectionItem>();
    api.createItem.mockReturnValueOnce(pending.asObservable());
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    page.openQuickAdd();
    page.newItemName = '  New model  ';

    page.createItem();
    page.createItem();

    expect(api.createItem).toHaveBeenCalledTimes(1);
    expect(api.createItem).toHaveBeenCalledWith('default', 'New model');
    expect(page.quickAddPending()).toBe(true);
    expect(page.showQuickAdd()).toBe(true);

    pending.next(createdItem('authoritative-id'));
    pending.complete();

    expect(page.quickAddPending()).toBe(false);
    expect(page.newItemName).toBe('');
    expect(page.showQuickAdd()).toBe(false);
    expect(navigate).toHaveBeenCalledWith(['/items', 'authoritative-id']);
  });

  it('keeps a failed Quick Add draft and visible dialog error, then clears it for a successful retry', () => {
    api.createItem
      .mockReturnValueOnce(throwError(() => new Error('synthetic create failure')))
      .mockReturnValueOnce(of(createdItem('retry-id')));
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    page.openQuickAdd();
    page.newItemName = 'Retry model';

    page.createItem();
    fixture.detectChanges();

    expect(page.newItemName).toBe('Retry model');
    expect(page.showQuickAdd()).toBe(true);
    expect(page.quickAddError()).toBe('Could not save the item.');
    expect(fixture.nativeElement.querySelector('.quick-add [role="alert"]').textContent).toContain(
      'Could not save the item.',
    );

    page.createItem();
    expect(page.quickAddError()).toBe('');
    expect(page.showQuickAdd()).toBe(false);
  });

  it('focuses and contains Quick Add, closes on Escape, and returns focus to its trigger', async () => {
    const trigger = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: HTMLButtonElement) => button.textContent?.trim() === 'Quick Add',
    ) as HTMLButtonElement;
    page.newItemName = 'Focus model';
    trigger.focus();
    trigger.click();
    fixture.detectChanges();
    await fixture.whenStable();

    const dialog = fixture.nativeElement.querySelector('.quick-add') as HTMLElement;
    const close = dialog.querySelector('.close') as HTMLButtonElement;
    const name = dialog.querySelector('#quick-name') as HTMLInputElement;
    const submit = dialog.querySelector('button[type="submit"]') as HTMLButtonElement;
    expect(document.activeElement).toBe(name);

    close.focus();
    dialog.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true }),
    );
    expect(document.activeElement).toBe(submit);
    submit.focus();
    dialog.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }));
    expect(document.activeElement).toBe(close);

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    expect(page.showQuickAdd()).toBe(false);
    expect(document.activeElement).toBe(trigger);
  });

  it('does not invent a Quick Add target when the default invariant is malformed', () => {
    rows = rows.map((row) => ({ ...row, is_default: false }));
    page.loadCollections();
    page.openQuickAdd();
    page.newItemName = 'No target';

    page.createItem();

    expect(api.createItem).not.toHaveBeenCalled();
    expect(page.quickAddError()).toBe('Choose an active collection before saving the item.');
  });

  it('announces initial loading and keeps settings unavailable without a selected collection', async () => {
    const pending = new Subject<CollectionSummary[]>();
    api.listCollections.mockReturnValueOnce(pending.asObservable());
    fixture.destroy();
    fixture = TestBed.createComponent(CollectionsPage);
    page = fixture.componentInstance as unknown as PageHarness;
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Loading collections…');
    const settings = fixture.nativeElement.querySelector(
      '[aria-controls="collection-settings-panel"]',
    );
    expect(settings.disabled).toBe(true);

    pending.next(rows);
    pending.complete();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).not.toContain('Loading collections…');
  });
});
