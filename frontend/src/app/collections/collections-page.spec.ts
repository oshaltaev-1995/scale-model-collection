import { Location } from '@angular/common';
import { provideLocationMocks } from '@angular/common/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { Component } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import {
  ActivatedRoute,
  convertToParamMap,
  NavigationEnd,
  provideRouter,
  Router,
} from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { filter, firstValueFrom, Subject, of, take, throwError } from 'rxjs';
import { vi } from 'vitest';

import { CollectionItem, CollectionService, CollectionSummary } from '../core/collection.service';
import { CatalogueService } from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { OnboardingService } from '../core/onboarding.service';
import { NavigationScrollService } from '../core/navigation-scroll.service';
import { CollectionReturnContextService } from '../core/collection-return-context.service';
import { CollectionsPage } from './collections-page';

@Component({ template: '<h1>Physical item route</h1>' })
class NavigatorItemRouteTarget {}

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
    catalogue_item_id: null,
    name: 'New model',
    lifecycle_status: 'owned',
    holding_role: 'collection',
    vehicle_type: null,
    prototype_brand: null,
    prototype_model: null,
    model_manufacturer: null,
    model_number: null,
    issue_number: null,
    article_number: null,
    series: null,
    scale: null,
    colour: null,
    colour_hex: null,
    production_date: null,
    condition: null,
    category_id: null,
    description: null,
    private_notes: null,
    archived_at: null,
    deleted_at: null,
    purge_after: null,
    deletion_generation_id: null,
    updated_at: '2026-10-30T10:00:00Z',
    primary_media_id: null,
    primary_thumbnail_url: null,
    primary_thumbnail_expires_at: null,
    display_image: null,
    display_delivery_state: 'none',
    personal_media_state: 'none',
    personal_media_summary: { ready_count: 0, processing_count: 0, failed_count: 0 },
  };
}

interface PageHarness {
  items: () => CollectionItem[];
  selectedId: () => string;
  scopeMode: () => 'selected' | 'all';
  scopeCollectionIds: () => string[];
  scopeDraftMode: 'selected' | 'all';
  scopeDraftCollectionIds: string[];
  loading: () => boolean;
  itemsError: () => string;
  total: () => number;
  page: { (): number; set(value: number): void };
  section: () => 'collection' | 'duplicate' | 'former' | 'archive' | 'deleted';
  collectionMutation: () => string | null;
  defaultInvariantViolation: () => boolean;
  status: () => string;
  error: () => string;
  quickAddError: () => string;
  quickAddPending: () => boolean;
  showQuickAdd: () => boolean;
  gettingStarted: { set(value: boolean): void };
  showCollectionForm: () => boolean;
  showSettings: () => boolean;
  newCollectionName: string;
  newItemName: string;
  newCollectionDescription: string;
  collectionEditName: string;
  collectionEditDescription: string;
  search: string;
  appliedSearch: string;
  filterManufacturer: string;
  filterBrand: string;
  filterSeries: string;
  filterScale: string;
  filterVehicleType: string;
  filterCategoryId: string;
  appliedFilterCategoryId: string;
  filterLifecycle: string;
  filterTagIds: string[];
  appliedFilterTagIds: string[];
  filterAcquiredFrom: string;
  filterAcquiredTo: string;
  filterAcquiredYear: string;
  filterProducedFrom: string;
  filterProducedTo: string;
  filterProducedYear: string;
  filterAcquisitionDateState: string;
  filterProductionDateState: string;
  filterModelNumberExact: string;
  filterIssueNumberExact: string;
  filterSeller: string;
  filterSellerState: string;
  filterPriceMin: string;
  filterPriceMax: string;
  filterPriceCurrency: string;
  filterPriceState: string;
  filterAcquisitionState: string;
  filterError: () => string;
  sortBy: string;
  sortDirection: string;
  activeCollections(): CollectionSummary[];
  openScopeChooser(): void;
  cancelScopeChooser(): void;
  setScopeDraftCollection(id: string, checked: boolean): void;
  applyScopeDraft(): void;
  loadCollections(preferredId?: string): void;
  selectCollection(id: string): void;
  chooseSection(section: 'collection' | 'duplicate' | 'former' | 'archive' | 'deleted'): void;
  applySearch(): void;
  clearSearch(): void;
  applyFilters(): void;
  setAcquisitionYear(value: string): void;
  setProductionYear(value: string): void;
  resetFilters(): void;
  setTagFilter(id: string, checked: boolean): void;
  changeSortKey(
    value:
      | 'name'
      | 'created_at'
      | 'manufacturer'
      | 'model_number'
      | 'production_date'
      | 'acquisition_date'
      | 'acquisition_price'
      | 'seller',
  ): void;
  changeSortDirection(value: 'asc' | 'desc'): void;
  loadItems(): void;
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
  categoryNameLabel(name: string): string;
  characteristicNameLabel(name: string): string;
  createCollectionShareLink(): void;
  revokeCollectionShareLink(): void;
  returnContextKey: () => string;
  rememberItemReturn(itemId: string): void;
  activeFilterChips(): { key: string; label: string }[];
  removeFilterChip(key: string): void;
  softDelete(item: CollectionItem): void;
  restore(item: CollectionItem): void;
}

describe('CollectionsPage collection management', () => {
  let fixture: ComponentFixture<CollectionsPage>;
  let page: PageHarness;
  let rows: CollectionSummary[];
  let routeStub: { snapshot: { queryParamMap: ReturnType<typeof convertToParamMap> } };
  let gettingStarted: boolean;
  let routeQuery: Record<string, string | number>;
  let onboardingStub: { complete: ReturnType<typeof vi.fn> };
  let navigationScrollStub: { restorePosition: ReturnType<typeof vi.fn> };
  let api: {
    listCollections: ReturnType<typeof vi.fn>;
    listItems: ReturnType<typeof vi.fn>;
    listScopedItems: ReturnType<typeof vi.fn>;
    listScopeCategories: ReturnType<typeof vi.fn>;
    getItem: ReturnType<typeof vi.fn>;
    listCategories: ReturnType<typeof vi.fn>;
    listDefinitions: ReturnType<typeof vi.fn>;
    listTags: ReturnType<typeof vi.fn>;
    createCollection: ReturnType<typeof vi.fn>;
    createItem: ReturnType<typeof vi.fn>;
    updateCollection: ReturnType<typeof vi.fn>;
    setDefault: ReturnType<typeof vi.fn>;
    archiveCollection: ReturnType<typeof vi.fn>;
    restoreCollection: ReturnType<typeof vi.fn>;
    deleteCollection: ReturnType<typeof vi.fn>;
    getCollectionShowcase: ReturnType<typeof vi.fn>;
    setCollectionShowcase: ReturnType<typeof vi.fn>;
    getShareLinkState: ReturnType<typeof vi.fn>;
    createShareLink: ReturnType<typeof vi.fn>;
    revokeShareLink: ReturnType<typeof vi.fn>;
    regenerateShareLink: ReturnType<typeof vi.fn>;
    softDeleteItem: ReturnType<typeof vi.fn>;
    restoreItem: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    gettingStarted = false;
    routeQuery = {};
    routeStub = {
      snapshot: {
        get queryParamMap() {
          return convertToParamMap({
            ...routeQuery,
            ...(gettingStarted ? { gettingStarted: 1 } : {}),
          });
        },
      },
    };
    onboardingStub = { complete: vi.fn() };
    navigationScrollStub = { restorePosition: vi.fn() };
    rows = [
      collection('default', 'My Collection', { is_default: true }),
      collection('second', 'Railway models', { description: 'Rail transport' }),
      collection('archived', 'Archived shelf', { archived_at: '2026-08-28T11:00:00Z' }),
    ];
    api = {
      listCollections: vi.fn(() => of(rows)),
      listItems: vi.fn(() => of({ items: [], page: 1, page_size: 24, total: 0 })),
      listScopedItems: vi.fn((scope: 'selected' | 'all', collectionIds: string[]) =>
        of({
          items: (scope === 'all'
            ? rows
            : rows.filter((row) => collectionIds.includes(row.id))
          ).map((row) => ({
            ...createdItem(`item-${row.id}`),
            collection_id: row.id,
            collection_name: row.name,
          })),
          page: 1,
          page_size: 24,
          total: scope === 'all' ? rows.length : collectionIds.length,
          collection_count: scope === 'all' ? rows.length : collectionIds.length,
          duplicate_count: 0,
        }),
      ),
      listScopeCategories: vi.fn(() => of([])),
      getItem: vi.fn((id: string) => of(createdItem(id))),
      listCategories: vi.fn(() => of([])),
      listDefinitions: vi.fn(() => of([])),
      listTags: vi.fn(() =>
        of([
          { id: 'tag-a', name: 'Favourite', ...timestamps, usage_count: 2 },
          { id: 'tag-b', name: 'СССР', ...timestamps, usage_count: 1 },
        ]),
      ),
      createCollection: vi.fn(() => of(rows[1])),
      createItem: vi.fn(() => of(createdItem())),
      updateCollection: vi.fn(() => of(rows[1])),
      setDefault: vi.fn(() => of(rows[1])),
      archiveCollection: vi.fn(() => of(rows[1])),
      restoreCollection: vi.fn(() => of(rows[1])),
      deleteCollection: vi.fn(() => of(undefined)),
      getCollectionShowcase: vi.fn(() =>
        of({
          visibility: 'private',
          effectively_public: false,
          reason: 'resource_private',
          updated_at: timestamps.updated_at,
          image_mode: 'catalogue_only',
          slug: 'my-collection',
          profile_handle: 'owner-43',
          public_item_count: 7,
          private_item_count: 12,
          selected_photo_item_count: 2,
          active_share_link_count: 1,
        }),
      ),
      setCollectionShowcase: vi.fn(() =>
        of({
          visibility: 'public',
          effectively_public: true,
          reason: 'public_eligible',
          updated_at: '2026-09-18T11:00:00Z',
        }),
      ),
      getShareLinkState: vi.fn(() =>
        of({
          target_type: 'collection',
          active: false,
          token_hint: null,
          created_at: null,
          updated_at: null,
        }),
      ),
      createShareLink: vi.fn(() =>
        of({
          target_type: 'collection',
          active: true,
          token_hint: '12345678',
          created_at: timestamps.created_at,
          updated_at: timestamps.updated_at,
          share_path: '/s/abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQ',
        }),
      ),
      revokeShareLink: vi.fn(() =>
        of({
          target_type: 'collection',
          active: false,
          token_hint: null,
          created_at: null,
          updated_at: null,
        }),
      ),
      regenerateShareLink: vi.fn(),
      softDeleteItem: vi.fn((item: CollectionItem) =>
        of({
          ...item,
          deleted_at: '2026-10-30T11:00:00Z',
          purge_after: '2026-11-29T11:00:00Z',
          deletion_generation_id: '11111111-1111-4111-8111-111111111111',
        }),
      ),
      restoreItem: vi.fn((item: CollectionItem) =>
        of({ ...item, deleted_at: null, purge_after: null }),
      ),
    };
    await TestBed.configureTestingModule({
      imports: [CollectionsPage],
      providers: [
        provideRouter([]),
        { provide: CollectionService, useValue: api },
        { provide: CatalogueService, useValue: { getItem: vi.fn(() => of(null)) } },
        {
          provide: ActivatedRoute,
          useValue: routeStub,
        },
        { provide: AuthService, useValue: { user: () => ({ id: 'collector-a' }) } },
        { provide: OnboardingService, useValue: onboardingStub },
        { provide: NavigationScrollService, useValue: navigationScrollStub },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CollectionsPage);
    page = fixture.componentInstance as unknown as PageHarness;
    fixture.detectChanges();
  });

  afterEach(() => vi.restoreAllMocks());

  it('selects only the real default, reports malformed data, and clears the warning after repair', () => {
    expect(fixture.nativeElement.querySelector('.view-switch')?.getAttribute('role')).toBe('group');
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

  it('saves visibility and image mode together then links to the public projection', async () => {
    page.toggleSettings();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Visitors cannot open this showcase');
    expect(fixture.nativeElement.textContent).toContain('Active share links keep working');
    expect(fixture.nativeElement.querySelector('a[href*="/u/owner-43/"]')).toBeNull();

    const select = (fixture.nativeElement as HTMLElement).querySelector<HTMLSelectElement>(
      '#collection-visibility',
    )!;
    expect(select.labels?.[0]?.textContent?.trim()).toBe('Visibility');
    select.value = 'public';
    select.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    const photographs = (fixture.nativeElement as HTMLElement).querySelector<HTMLInputElement>(
      '[name="showcaseImages"][value="selected_photos"]',
    )!;
    photographs.click();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('This showcase will show 7 models');
    expect(fixture.nativeElement.textContent).toContain('It will leave 12 models off');
    expect(api.setCollectionShowcase).not.toHaveBeenCalled();

    api.getCollectionShowcase.mockReturnValueOnce(
      of({
        visibility: 'public',
        effectively_public: true,
        reason: 'public_eligible',
        updated_at: '2026-09-18T11:00:00Z',
        image_mode: 'selected_photos',
        slug: 'my-collection',
        profile_handle: 'owner-43',
        public_item_count: 7,
        private_item_count: 12,
        selected_photo_item_count: 2,
        active_share_link_count: 1,
      }),
    );
    (fixture.nativeElement as HTMLElement)
      .querySelector<HTMLButtonElement>('app-collection-showcase-settings button[type="submit"]')!
      .click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(api.setCollectionShowcase).toHaveBeenCalledWith(
      'default',
      'public',
      'selected_photos',
      timestamps.updated_at,
    );
    const preview = fixture.nativeElement.querySelector(
      'a[href="/u/owner-43/collections/my-collection?preview=default"]',
    );
    expect(preview?.textContent).toContain('View as a visitor');
    expect(fixture.nativeElement.textContent).toContain(
      'Models with photos selected for this showcase: 2',
    );
  });

  it('creates a Collection share link only after the live-sharing warning is visible', () => {
    page.toggleSettings();
    fixture.detectChanges();
    const share = (fixture.nativeElement as HTMLElement).querySelector<HTMLElement>(
      '[aria-labelledby="collection-share-heading"]',
    )!;
    expect(share.textContent).toContain('active items you add later');
    expect(share.textContent).toContain('never shows personal photos, prices');
    expect(share.textContent).toContain('does not hide content');
    expect(api.createShareLink).not.toHaveBeenCalled();
    share.querySelector<HTMLButtonElement>('button')!.click();
    fixture.detectChanges();
    expect(api.createShareLink).toHaveBeenCalledWith('collections', 'default');
    expect(fixture.nativeElement.querySelector('#collection-share-url').value).toContain('/s/');
    expect(rows[0].visibility).not.toBe('public');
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

  it('applies multiple user Tags, resets the page, preserves them across Collections, and clears them', () => {
    page.page.set(4);
    page.setTagFilter('tag-a', true);
    page.setTagFilter('tag-b', true);
    page.applyFilters();

    expect(page.appliedFilterTagIds).toEqual(['tag-a', 'tag-b']);
    expect(page.page()).toBe(1);
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({ tag_ids: ['tag-a', 'tag-b'], page: 1 }),
    );

    page.selectCollection('second');
    expect(page.filterTagIds).toEqual(['tag-a', 'tag-b']);
    expect(page.appliedFilterTagIds).toEqual(['tag-a', 'tag-b']);
    page.resetFilters();
    expect(page.filterTagIds).toEqual([]);
    expect(page.appliedFilterTagIds).toEqual([]);
  });

  it('restores bounded collection, filters, page and focus context after returning from an item', async () => {
    const item = createdItem('return-item');
    api.listItems.mockImplementation((_collectionId: string, options: { page: number }) =>
      of({ items: [item], page: options.page, page_size: 24, total: 60 }),
    );
    page.selectCollection('second');
    page.search = 'Moskvich';
    page.applySearch();
    page.filterScale = '1:43';
    page.filterTagIds = ['tag-a'];
    page.applyFilters();
    page.changeSortKey('model_number');
    page.page.set(3);
    page.loadItems();
    fixture.detectChanges();
    page.rememberItemReturn(item.id);
    const key = page.returnContextKey();

    fixture.destroy();
    routeQuery = { returnContext: key };
    fixture = TestBed.createComponent(CollectionsPage);
    page = fixture.componentInstance as unknown as PageHarness;
    fixture.detectChanges();
    await new Promise((resolve) => setTimeout(resolve));

    expect(page.selectedId()).toBe('second');
    expect(page.page()).toBe(3);
    expect(page.appliedSearch).toBe('Moskvich');
    expect(page.appliedFilterTagIds).toEqual(['tag-a']);
    expect(page.sortBy).toBe('model_number');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'second',
      expect.objectContaining({ q: 'Moskvich', scale: '1:43', tag_ids: ['tag-a'], page: 3 }),
    );
    expect(navigationScrollStub.restorePosition).toHaveBeenCalledWith([0, expect.any(Number)]);
  });

  it('lets a saved return section override a stale section query parameter', async () => {
    page.chooseSection('duplicate');
    page.rememberItemReturn('duplicate-item');
    const key = page.returnContextKey();
    fixture.destroy();
    routeQuery = { returnContext: key, section: 'collection' };

    fixture = TestBed.createComponent(CollectionsPage);
    page = fixture.componentInstance as unknown as PageHarness;
    fixture.detectChanges();
    await new Promise((resolve) => setTimeout(resolve));

    expect(page.section()).toBe('duplicate');
  });

  it('keeps earlier browser-history return snapshots immutable', async () => {
    const contexts = TestBed.inject(CollectionReturnContextService);
    page.search = 'First visit';
    page.applySearch();
    page.rememberItemReturn('item-first');
    const firstKey = page.returnContextKey();
    fixture.destroy();
    routeQuery = { returnContext: firstKey };

    fixture = TestBed.createComponent(CollectionsPage);
    page = fixture.componentInstance as unknown as PageHarness;
    fixture.detectChanges();
    await new Promise((resolve) => setTimeout(resolve));
    expect(page.returnContextKey()).not.toBe(firstKey);
    expect(contexts.read(page.returnContextKey(), 'collector-a')?.search).toBe('First visit');
    page.search = 'Second visit';
    page.applySearch();
    page.rememberItemReturn('item-second');

    expect(contexts.read(firstKey, 'collector-a')?.search).toBe('First visit');
    expect(contexts.read(page.returnContextKey(), 'collector-a')?.search).toBe('Second visit');
  });

  it('clamps a stale return page and focuses the stable heading when the item no longer matches', async () => {
    page.page.set(4);
    page.rememberItemReturn('filtered-out-item');
    const key = page.returnContextKey();
    fixture.destroy();
    api.listItems.mockImplementation((_collectionId: string, options: { page: number }) =>
      of({ items: [], page: options.page, page_size: 24, total: 0 }),
    );
    api.listItems.mockClear();
    routeQuery = { returnContext: key };

    fixture = TestBed.createComponent(CollectionsPage);
    page = fixture.componentInstance as unknown as PageHarness;
    fixture.detectChanges();
    await new Promise((resolve) => setTimeout(resolve));

    expect(api.listItems.mock.calls.map(([, options]) => options.page)).toEqual([4, 1]);
    expect(page.page()).toBe(1);
    expect(document.activeElement).toBe(
      fixture.nativeElement.querySelector('[data-collection-heading]'),
    );
  });

  it('renders a typed Catalogue fallback without treating it as a private gallery photo', () => {
    const fallback: CollectionItem = {
      ...createdItem('fallback-item'),
      catalogue_item_id: 'catalogue-a',
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-media-a',
        content_kind: 'photograph',
        url: '/catalogue-thumbnail.webp',
        url_expires_at: '2026-10-29T20:00:00Z',
        media_type: 'image/webp',
        width: 320,
        height: 240,
        alt_text: 'Catalogue reference for New model',
        public_attribution: null,
        attribution_required: false,
        is_primary: null,
      },
      display_delivery_state: 'ready',
    };
    api.listItems.mockReturnValueOnce(of({ items: [fallback], page: 1, page_size: 24, total: 1 }));
    page.loadItems();
    fixture.detectChanges();

    const image = fixture.nativeElement.querySelector('.item-card img') as HTMLImageElement;
    expect(image.getAttribute('src')).toBe('/catalogue-thumbnail.webp');
    expect(fixture.nativeElement.textContent).not.toContain('Catalogue photograph');
    expect(fixture.nativeElement.querySelector('.owner-image-source')).toBeNull();
    expect(fixture.nativeElement.querySelector('.card-photo')?.tagName).toBe('DIV');
  });

  it('renders only an explicitly required public credit for a displayed Catalogue image', () => {
    const credited: CollectionItem = {
      ...createdItem('credited-item'),
      catalogue_item_id: 'catalogue-a',
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-media-credit',
        content_kind: 'prototype_illustration',
        url: '/credited.webp',
        url_expires_at: '2026-10-29T20:00:00Z',
        media_type: 'image/webp',
        width: 320,
        height: 240,
        alt_text: 'Credited Catalogue artwork',
        public_attribution: 'Illustration © Named Artist',
        attribution_required: true,
        is_primary: null,
      },
      display_delivery_state: 'ready',
    };
    api.listItems.mockReturnValueOnce(of({ items: [credited], page: 1, page_size: 24, total: 1 }));
    page.loadItems();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Illustration © Named Artist');
    expect(fixture.nativeElement.textContent).not.toContain('Catalogue illustration');
    expect(fixture.nativeElement.textContent).not.toContain('rights_basis');
  });

  it('distinguishes an unavailable known source from true absence and retries explicitly', () => {
    const unavailable: CollectionItem = {
      ...createdItem('unavailable-item'),
      catalogue_item_id: 'catalogue-a',
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-media-unavailable',
        content_kind: 'prototype_illustration',
        url: null,
        url_expires_at: null,
        media_type: 'image/webp',
        width: 320,
        height: 240,
        alt_text: 'Unavailable Catalogue artwork',
        public_attribution: null,
        attribution_required: false,
        is_primary: null,
      },
      display_delivery_state: 'unavailable',
    };
    const refreshed: CollectionItem = {
      ...unavailable,
      display_image: {
        ...unavailable.display_image!,
        url: '/available-after-retry.webp',
        url_expires_at: '2026-10-29T21:00:00Z',
      },
      display_delivery_state: 'ready',
    };
    api.listItems.mockReturnValueOnce(
      of({ items: [unavailable], page: 1, page_size: 24, total: 1 }),
    );
    api.getItem.mockReturnValueOnce(of(refreshed));
    page.loadItems();
    fixture.detectChanges();

    const unavailablePlaceholder = fixture.nativeElement.querySelector(
      '.gallery-grid .photo-placeholder',
    ) as HTMLElement;
    expect(unavailablePlaceholder.getAttribute('aria-label')).toBe('Image unavailable');
    expect(unavailablePlaceholder.textContent).toContain('Image unavailable');
    (unavailablePlaceholder.querySelector('button') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(
      fixture.nativeElement.querySelector('img[src="/available-after-retry.webp"]'),
    ).not.toBeNull();

    api.listItems.mockReturnValueOnce(
      of({ items: [createdItem('empty-item')], page: 1, page_size: 24, total: 1 }),
    );
    page.loadItems();
    fixture.detectChanges();
    const emptyPlaceholder = fixture.nativeElement.querySelector(
      '.gallery-grid .photo-placeholder',
    ) as HTMLElement;
    expect(emptyPlaceholder.getAttribute('aria-label')).toBe('No photo');
    expect(emptyPlaceholder.querySelector('button')).toBeNull();
  });

  it('refreshes one failed image with item, link, media, and request-generation fencing', () => {
    const first: CollectionItem = {
      ...createdItem('recover-item'),
      catalogue_item_id: 'catalogue-a',
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-media-a',
        content_kind: 'prototype_illustration',
        url: '/expired.webp',
        url_expires_at: '2026-10-29T18:00:00Z',
        media_type: 'image/webp',
        width: 320,
        height: 240,
        alt_text: 'Catalogue illustration',
        public_attribution: null,
        attribution_required: false,
        is_primary: null,
      },
      display_delivery_state: 'ready',
    };
    const refreshed = {
      ...first,
      display_image: { ...first.display_image!, url: '/refreshed.webp' },
    };
    api.listItems.mockReturnValueOnce(of({ items: [first], page: 1, page_size: 24, total: 1 }));
    api.getItem.mockReturnValueOnce(of(refreshed));
    page.loadItems();
    fixture.detectChanges();
    (fixture.nativeElement.querySelector('.item-card img') as HTMLImageElement).dispatchEvent(
      new Event('error'),
    );
    fixture.detectChanges();

    expect(api.getItem).toHaveBeenCalledWith('recover-item', 'thumbnail');
    expect(
      (fixture.nativeElement.querySelector('.item-card img') as HTMLImageElement).getAttribute(
        'src',
      ),
    ).toBe('/refreshed.webp');
  });

  it('bounds automatic recovery across a renewed grant and leaves an explicit retry', () => {
    const first: CollectionItem = {
      ...createdItem('bounded-recovery-item'),
      catalogue_item_id: 'catalogue-a',
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-media-a',
        content_kind: 'prototype_illustration',
        url: '/bounded-expired.webp',
        url_expires_at: '2026-10-29T18:00:00Z',
        media_type: 'image/webp',
        width: 320,
        height: 240,
        alt_text: 'Catalogue illustration',
        public_attribution: null,
        attribution_required: false,
        is_primary: null,
      },
      display_delivery_state: 'ready',
    };
    const renewed: CollectionItem = {
      ...first,
      display_image: {
        ...first.display_image!,
        url: '/bounded-renewed.webp',
        url_expires_at: '2026-10-29T19:00:00Z',
      },
    };
    const retried: CollectionItem = {
      ...first,
      display_image: {
        ...first.display_image!,
        url: '/bounded-manual-retry.webp',
        url_expires_at: '2026-10-29T20:00:00Z',
      },
    };
    api.listItems.mockReturnValueOnce(of({ items: [first], page: 1, page_size: 24, total: 1 }));
    api.getItem.mockReturnValueOnce(of(renewed)).mockReturnValueOnce(of(retried));
    page.loadItems();
    fixture.detectChanges();

    (fixture.nativeElement.querySelector('.item-card img') as HTMLImageElement).dispatchEvent(
      new Event('error'),
    );
    fixture.detectChanges();
    const renewedImage = fixture.nativeElement.querySelector(
      'img[src="/bounded-renewed.webp"]',
    ) as HTMLImageElement;
    expect(renewedImage).not.toBeNull();

    renewedImage.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(api.getItem).toHaveBeenCalledTimes(1);
    const unavailable = fixture.nativeElement.querySelector(
      '.gallery-grid .photo-placeholder',
    ) as HTMLElement;
    expect(unavailable.textContent).toContain('Image unavailable');

    (unavailable.querySelector('button') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(api.getItem).toHaveBeenCalledTimes(2);
    expect(
      fixture.nativeElement.querySelector('img[src="/bounded-manual-retry.webp"]'),
    ).not.toBeNull();
  });

  it('ignores a late recovery failure after a newer URL for the same media is loaded', () => {
    const expired: CollectionItem = {
      ...createdItem('recover-race-item'),
      catalogue_item_id: 'catalogue-a',
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-media-a',
        content_kind: 'prototype_illustration',
        url: '/expired-race.webp',
        url_expires_at: '2026-10-29T18:00:00Z',
        media_type: 'image/webp',
        width: 320,
        height: 240,
        alt_text: 'Catalogue illustration',
        public_attribution: null,
        attribution_required: false,
        is_primary: null,
      },
      display_delivery_state: 'ready',
    };
    const fresh: CollectionItem = {
      ...expired,
      display_image: {
        ...expired.display_image!,
        url: '/fresh-race.webp',
        url_expires_at: '2026-10-29T19:00:00Z',
      },
    };
    const recovery = new Subject<CollectionItem>();
    api.listItems
      .mockReturnValueOnce(of({ items: [expired], page: 1, page_size: 24, total: 1 }))
      .mockReturnValueOnce(of({ items: [fresh], page: 1, page_size: 24, total: 1 }));
    api.getItem.mockReturnValueOnce(recovery.asObservable());
    page.loadItems();
    fixture.detectChanges();
    (fixture.nativeElement.querySelector('.item-card img') as HTMLImageElement).dispatchEvent(
      new Event('error'),
    );
    page.loadItems();
    fixture.detectChanges();
    recovery.error(new Error('late expired recovery failure'));
    fixture.detectChanges();

    expect(
      (fixture.nativeElement.querySelector('.item-card img') as HTMLImageElement).getAttribute(
        'src',
      ),
    ).toBe('/fresh-race.webp');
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
      openScopeChooser(): void;
    };
    component.showQuickAdd.set(true);
    component.openScopeChooser();
    fixture.detectChanges();
    const managementOptions = fixture.nativeElement.querySelectorAll(
      '#collection-scope-chooser .scope-choice-list input[type="checkbox"]',
    );
    const targetOptions = fixture.nativeElement.querySelectorAll('#quick-collection option');
    expect(managementOptions.length).toBe(3);
    expect(targetOptions.length).toBe(2);
  });

  it('applies selected and All scopes only after confirmation and keeps Cancel non-destructive', () => {
    api.listScopedItems.mockClear();
    page.openScopeChooser();
    page.setScopeDraftCollection('second', true);
    expect(page.scopeCollectionIds()).toEqual(['default']);
    expect(api.listScopedItems).not.toHaveBeenCalled();

    page.cancelScopeChooser();
    expect(page.scopeCollectionIds()).toEqual(['default']);
    page.openScopeChooser();
    page.setScopeDraftCollection('second', true);
    page.applyScopeDraft();

    expect(page.scopeMode()).toBe('selected');
    expect(page.scopeCollectionIds()).toEqual(['default', 'second']);
    expect(page.selectedId()).toBe('');
    expect(api.listScopedItems).toHaveBeenLastCalledWith(
      'selected',
      ['default', 'second'],
      expect.objectContaining({ page: 1, page_size: 24 }),
    );
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('My Collection');
    expect(fixture.nativeElement.textContent).toContain('Railway models');

    page.openScopeChooser();
    page.scopeDraftMode = 'all';
    page.applyScopeDraft();
    expect(page.scopeMode()).toBe('all');
    expect(page.scopeCollectionIds()).toEqual([]);
    expect(api.listScopedItems).toHaveBeenLastCalledWith(
      'all',
      [],
      expect.objectContaining({ page: 1 }),
    );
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
    expect(api.createItem).toHaveBeenCalledWith('default', 'New model', undefined);
    expect(page.quickAddPending()).toBe(true);
    expect(page.showQuickAdd()).toBe(true);

    pending.next(createdItem('authoritative-id'));
    pending.complete();

    expect(page.quickAddPending()).toBe(false);
    expect(page.newItemName).toBe('');
    expect(page.showQuickAdd()).toBe(false);
    expect(navigate).toHaveBeenCalledWith(['/items', 'authoritative-id'], {
      queryParams: { added: 1, returnContext: page.returnContextKey() },
    });
  });

  it('completes onboarding only after an authoritative first-item success', () => {
    gettingStarted = true;
    page.gettingStarted.set(true);
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    api.createItem.mockReturnValueOnce(of(createdItem('first-item')));
    page.newItemName = 'First model';

    page.createItem();

    expect(onboardingStub.complete).toHaveBeenCalledWith('collector-a', 'manual');
    expect(navigate).toHaveBeenCalledWith(['/items', 'first-item'], {
      queryParams: { added: 1, firstSuccess: 1, returnContext: page.returnContextKey() },
    });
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
      (button: HTMLButtonElement) => button.textContent?.trim() === 'Add manually',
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

  it('labels advanced Collection controls and exposes a complete roving tab pattern', () => {
    api.listCategories.mockReturnValue(
      of([
        {
          id: 'category-a',
          collection_id: 'default',
          name: 'Rail vehicles',
          sort_order: 0,
          is_active: true,
        },
      ]),
    );
    api.listDefinitions.mockReturnValue(
      of([
        {
          id: 'definition-a',
          collection_id: 'default',
          name: 'Depot',
          value_type: 'text',
          options: null,
          sort_order: 0,
          is_active: true,
        },
      ]),
    );
    fixture.destroy();
    fixture = TestBed.createComponent(CollectionsPage);
    page = fixture.componentInstance as unknown as PageHarness;
    fixture.detectChanges();
    page.toggleSettings();
    fixture.detectChanges();

    expect(
      fixture.nativeElement.querySelector('#new-category-name').labels[0].textContent,
    ).toContain('New category name');
    expect(
      fixture.nativeElement.querySelector('#new-characteristic-name').labels[0].textContent,
    ).toContain('Characteristic name');
    expect(
      fixture.nativeElement.querySelector('#new-characteristic-type').labels[0].textContent,
    ).toContain('Characteristic type');
    expect(page.categoryNameLabel('Rail vehicles')).toContain('Rail vehicles');
    expect(page.characteristicNameLabel('Depot')).toContain('Depot');

    const tabs = [...fixture.nativeElement.querySelectorAll('[role="tab"]')] as HTMLElement[];
    expect(tabs.filter((tab) => tab.getAttribute('tabindex') === '0')).toHaveLength(1);
    expect(tabs.filter((tab) => tab.getAttribute('aria-selected') === 'true')).toHaveLength(1);
    const panel = fixture.nativeElement.querySelector('[role="tabpanel"]') as HTMLElement;
    expect(panel.getAttribute('aria-labelledby')).toBe(tabs[0].id);

    page.chooseSection('duplicate');
    fixture.detectChanges();
    expect(panel.getAttribute('aria-labelledby')).toBe('state-tab-duplicate');
    expect(tabs[1].getAttribute('tabindex')).toBe('0');
  });

  it('applies search and filter drafts on page one with typed brand, series, and lifecycle state', () => {
    api.listItems.mockClear();
    page.page.set(4);
    page.search = '  private model  ';
    page.applySearch();
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({ q: 'private model', page: 1 }),
    );

    page.page.set(3);
    page.filterManufacturer = ' Example Works ';
    page.filterBrand = ' Volga ';
    page.filterSeries = ' Classic ';
    page.filterScale = ' H0 ';
    page.filterVehicleType = ' Railway ';
    page.applyFilters();
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({
        manufacturer: 'Example Works',
        brand: 'Volga',
        series: 'Classic',
        scale: 'H0',
        vehicle_type: 'Railway',
        page: 1,
      }),
    );

    page.chooseSection('former');
    page.page.set(2);
    page.filterLifecycle = 'disposed';
    page.applyFilters();
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({ view: 'former', lifecycle: 'disposed', page: 1 }),
    );
  });

  it('parses a canonical navigator URL before the first item request', async () => {
    fixture.destroy();
    routeQuery = {
      collection: 'second',
      section: 'duplicate',
      q: 'Moskvich',
      sort: 'seller',
      direction: 'asc',
      page: 3,
      view: 'table',
      issue_number_exact: '007',
      seller: 'Alpha Shop',
      acquisition_state: 'present',
    };
    api.listItems.mockClear();
    api.listItems.mockReturnValue(of({ items: [], page: 3, page_size: 24, total: 72 }));
    fixture = TestBed.createComponent(CollectionsPage);
    page = fixture.componentInstance as unknown as PageHarness;
    fixture.detectChanges();
    await fixture.whenStable();

    expect(page.selectedId()).toBe('second');
    expect(page.section()).toBe('duplicate');
    expect(page.page()).toBe(3);
    expect(page.sortBy).toBe('seller');
    expect(api.listItems).toHaveBeenCalledTimes(1);
    expect(api.listItems).toHaveBeenCalledWith(
      'second',
      expect.objectContaining({
        role: 'duplicate',
        q: 'Moskvich',
        issue_number_exact: '007',
        seller: 'Alpha Shop',
        acquisition_state: 'present',
        sort_by: 'seller',
        sort_direction: 'asc',
        page: 3,
      }),
    );
  });

  it('preserves a historical former filter during unrelated edits without offering it as a new filter', async () => {
    fixture.destroy();
    routeQuery = { collection: 'second', section: 'former', lifecycle: 'disposed' };
    api.listItems.mockClear();
    fixture = TestBed.createComponent(CollectionsPage);
    page = fixture.componentInstance as unknown as PageHarness;
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const lifecycle = (fixture.nativeElement as HTMLElement).querySelector<HTMLSelectElement>(
      '#filter-lifecycle',
    )!;
    expect(lifecycle.value).toBe('disposed');
    expect(lifecycle.selectedOptions[0]?.textContent?.trim()).toBe('Other disposition');
    expect([...lifecycle.options].map((option) => option.value)).not.toContain('lost');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'second',
      expect.objectContaining({ view: 'former', lifecycle: 'disposed' }),
    );

    page.filterManufacturer = 'Historic studio';
    page.applyFilters();
    expect(api.listItems).toHaveBeenLastCalledWith(
      'second',
      expect.objectContaining({ manufacturer: 'Historic studio', lifecycle: 'disposed' }),
    );
    lifecycle.value = '';
    lifecycle.dispatchEvent(new Event('change', { bubbles: true }));
    page.applyFilters();
    fixture.detectChanges();
    expect([...lifecycle.options].map((option) => option.value)).toEqual([
      '',
      'sold',
      'exchanged',
      'gifted',
    ]);
    expect(api.listItems).toHaveBeenLastCalledWith(
      'second',
      expect.objectContaining({ lifecycle: undefined }),
    );
  });

  it('applies advanced navigator filters together, validates currency, and removes chips', () => {
    api.listItems.mockClear();
    page.filterAcquiredFrom = '2020-01-01';
    page.filterAcquiredTo = '2020-12-31';
    page.filterProducedFrom = '1980-01-01';
    page.filterProducedTo = '1990-12-31';
    page.filterAcquisitionDateState = 'known';
    page.filterProductionDateState = 'known';
    page.filterModelNumberExact = 'A2';
    page.filterIssueNumberExact = '007';
    page.filterSeller = 'Alpha Shop';
    page.filterSellerState = 'present';
    page.filterPriceMin = '0';
    page.filterPriceMax = '1500.50';
    page.filterPriceCurrency = 'rub';
    page.filterPriceState = 'present';
    page.filterAcquisitionState = 'present';
    page.applyFilters();

    expect(page.filterError()).toBe('');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({
        acquired_from: '2020-01-01',
        acquired_to: '2020-12-31',
        produced_from: '1980-01-01',
        produced_to: '1990-12-31',
        acquisition_date_state: 'known',
        production_date_state: 'known',
        model_number_exact: 'A2',
        issue_number_exact: '007',
        seller: 'Alpha Shop',
        seller_state: 'present',
        price_min: '0',
        price_max: '1500.50',
        price_currency: 'RUB',
        price_state: 'present',
        acquisition_state: 'present',
        page: 1,
      }),
    );
    expect(page.activeFilterChips().map((chip) => chip.key)).toContain('issueNumberExact');
    page.removeFilterChip('price');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({ price_min: '', price_max: '', price_currency: '' }),
    );

    const calls = api.listItems.mock.calls.length;
    page.filterPriceMin = '1';
    page.filterPriceCurrency = '';
    page.applyFilters();
    expect(page.filterError()).toContain('currency');
    expect(api.listItems).toHaveBeenCalledTimes(calls);
  });

  it('keeps search, scope and sort primary while advanced filters stay disclosed', () => {
    const root = fixture.nativeElement as HTMLElement;
    const filters = root.querySelector('details.filters') as HTMLDetailsElement;

    expect(
      root.querySelector('.scope-summary [aria-controls="collection-scope-chooser"]'),
    ).not.toBeNull();
    expect(root.querySelector('.toolbar-primary #search')).not.toBeNull();
    expect(root.querySelector('.toolbar-secondary #sort')).not.toBeNull();
    expect(filters).not.toBeNull();
    expect(filters.open).toBe(false);
    expect(filters.querySelector('summary')?.textContent).toContain('Filters');
  });

  it('keeps compatible missing acquisition facets and null-safe seller/date sorts', () => {
    api.listItems.mockClear();
    page.filterAcquisitionState = 'missing';
    page.filterAcquisitionDateState = 'missing';
    page.filterSellerState = 'missing';
    page.filterPriceState = 'missing';
    page.applyFilters();

    expect(page.filterError()).toBe('');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({
        acquisition_state: 'missing',
        acquisition_date_state: 'missing',
        seller_state: 'missing',
        price_state: 'missing',
      }),
    );

    page.changeSortKey('seller');
    expect(page.sortBy).toBe('seller');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({ acquisition_state: 'missing', sort_by: 'seller' }),
    );
    page.changeSortKey('acquisition_date');
    expect(page.sortBy).toBe('acquisition_date');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({ acquisition_state: 'missing', sort_by: 'acquisition_date' }),
    );
  });

  it('opens collapsed filters and focuses currency before price sorting', async () => {
    const filters = fixture.nativeElement.querySelector('.filters') as HTMLDetailsElement;
    const sort = fixture.nativeElement.querySelector('#sort') as HTMLSelectElement;
    expect(filters.open).toBe(false);

    sort.value = 'acquisition_price';
    sort.dispatchEvent(new Event('change', { bubbles: true }));
    fixture.detectChanges();
    await new Promise((resolve) => setTimeout(resolve));

    expect(filters.open).toBe(true);
    expect(page.sortBy).toBe('created_at');
    expect(sort.value).toBe('created_at');
    expect(page.filterError()).toContain('currency');
    expect(document.activeElement).toBe(
      fixture.nativeElement.querySelector('#filter-price-currency'),
    );

    const currency = fixture.nativeElement.querySelector(
      '#filter-price-currency',
    ) as HTMLInputElement;
    currency.value = 'RUB';
    currency.dispatchEvent(new Event('input', { bubbles: true }));
    const apply = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Apply filters',
    ) as HTMLButtonElement | undefined;
    apply?.click();
    fixture.detectChanges();
    page.changeSortKey('acquisition_price');

    expect(page.filterError()).toBe('');
    expect(page.sortBy).toBe('acquisition_price');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({ price_currency: 'RUB', sort_by: 'acquisition_price' }),
    );
  });

  it('expands year shortcuts to inclusive calendar-year boundaries', () => {
    api.listItems.mockClear();
    page.setAcquisitionYear('2021');
    page.setProductionYear('1990');
    page.applyFilters();

    expect(page.filterAcquiredFrom).toBe('2021-01-01');
    expect(page.filterAcquiredTo).toBe('2021-12-31');
    expect(page.filterProducedFrom).toBe('1990-01-01');
    expect(page.filterProducedTo).toBe('1990-12-31');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({
        acquired_from: '2021-01-01',
        acquired_to: '2021-12-31',
        produced_from: '1990-01-01',
        produced_to: '1990-12-31',
      }),
    );
  });

  it('uses sensible sort defaults, honors direction, and resets filter state', () => {
    api.listItems.mockClear();
    page.page.set(3);
    page.changeSortKey('name');
    expect(page.sortDirection).toBe('asc');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({ sort_by: 'name', sort_direction: 'asc', page: 1 }),
    );

    page.changeSortKey('model_number');
    expect(page.sortDirection).toBe('asc');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({ sort_by: 'model_number', sort_direction: 'asc', page: 1 }),
    );

    page.page.set(2);
    page.changeSortDirection('desc');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({ sort_by: 'model_number', sort_direction: 'desc', page: 1 }),
    );

    page.filterBrand = 'Brand';
    page.applyFilters();
    page.resetFilters();
    expect(page.filterBrand).toBe('');
    expect(api.listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({ brand: '', series: '', page: 1 }),
    );
  });

  it('shows three first-item options with collection context and hides the browse toolbar', () => {
    const root = fixture.nativeElement as HTMLElement;
    const actions = root.querySelector('.empty-actions');
    expect(root.querySelector<HTMLElement>('.toolbar')?.hidden).toBe(true);
    expect(root.querySelector<HTMLElement>('.storage-mode-note')?.hidden).toBe(true);
    expect(actions?.querySelector('button')?.textContent).toContain('Add manually');
    expect(actions?.querySelector('a[href="/catalogue?addToCollection=default"]')).not.toBeNull();
    expect(actions?.querySelector('a[href="/transfers?collectionId=default"]')).not.toBeNull();
  });

  it('distinguishes filtered-zero from a genuinely empty collection and clears search', () => {
    page.search = 'missing';
    page.applySearch();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('No matching items');
    expect(fixture.nativeElement.textContent).not.toContain('Add manually');

    page.clearSearch();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('No items here yet');
    expect(fixture.nativeElement.textContent).toContain('Add manually');
  });

  it('publishes only the latest collection request and keeps its loading generation authoritative', () => {
    const oldRequest = new Subject<{
      items: CollectionItem[];
      page: number;
      page_size: number;
      total: number;
    }>();
    const newRequest = new Subject<{
      items: CollectionItem[];
      page: number;
      page_size: number;
      total: number;
    }>();
    api.listItems
      .mockReturnValueOnce(oldRequest.asObservable())
      .mockReturnValueOnce(newRequest.asObservable());

    page.filterCategoryId = 'default-category';
    page.appliedFilterCategoryId = 'default-category';
    page.selectCollection('second');
    expect(page.loading()).toBe(true);
    expect(page.filterCategoryId).toBe('');
    expect(page.appliedFilterCategoryId).toBe('');
    page.selectCollection('default');
    newRequest.next({
      items: [{ ...createdItem('newer'), name: 'Current result' }],
      page: 1,
      page_size: 24,
      total: 1,
    });
    newRequest.complete();
    oldRequest.next({
      items: [{ ...createdItem('older'), name: 'Stale result' }],
      page: 1,
      page_size: 24,
      total: 1,
    });
    oldRequest.error(new Error('stale failure'));

    expect(page.loading()).toBe(false);
    expect(page.items().map((item) => item.name)).toEqual(['Current result']);
    expect(page.itemsError()).toBe('');
    expect(page.selectedId()).toBe('default');
  });

  it('fences obsolete selected-scope results, errors and finalizers after switching to All', () => {
    const selectedRequest = new Subject<{
      items: CollectionItem[];
      page: number;
      page_size: number;
      total: number;
      collection_count: number;
      duplicate_count: number;
    }>();
    const allRequest = new Subject<{
      items: CollectionItem[];
      page: number;
      page_size: number;
      total: number;
      collection_count: number;
      duplicate_count: number;
    }>();
    api.listScopedItems
      .mockReturnValueOnce(selectedRequest.asObservable())
      .mockReturnValueOnce(allRequest.asObservable());

    page.scopeDraftMode = 'selected';
    page.scopeDraftCollectionIds = ['default', 'second'];
    page.applyScopeDraft();
    expect(page.loading()).toBe(true);
    expect(page.items()).toEqual([]);

    page.scopeDraftMode = 'all';
    page.scopeDraftCollectionIds = [];
    page.applyScopeDraft();
    expect(page.scopeMode()).toBe('all');
    expect(page.loading()).toBe(true);

    selectedRequest.next({
      items: [{ ...createdItem('stale-selected'), name: 'Stale selected result' }],
      page: 1,
      page_size: 24,
      total: 1,
      collection_count: 1,
      duplicate_count: 0,
    });
    selectedRequest.error(new Error('obsolete selected failure'));
    expect(page.items()).toEqual([]);
    expect(page.loading()).toBe(true);
    expect(page.itemsError()).toBe('');

    allRequest.next({
      items: [{ ...createdItem('current-all'), name: 'Current All result' }],
      page: 1,
      page_size: 24,
      total: 1,
      collection_count: 1,
      duplicate_count: 0,
    });
    allRequest.complete();
    expect(page.loading()).toBe(false);
    expect(page.items().map((item) => item.name)).toEqual(['Current All result']);
    expect(page.itemsError()).toBe('');
  });

  it('shows a scoped loading/error state and recovers through retry', () => {
    const pending = new Subject<{
      items: CollectionItem[];
      page: number;
      page_size: number;
      total: number;
    }>();
    api.listItems.mockReturnValueOnce(pending.asObservable());
    page.selectCollection('second');
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Loading items…');

    pending.error(new Error('synthetic list failure'));
    fixture.detectChanges();
    expect(page.itemsError()).toBe('Could not load items.');
    expect(fixture.nativeElement.querySelector('[role="alert"]').textContent).toContain('Retry');

    api.listItems.mockReturnValueOnce(
      of({
        items: [{ ...createdItem('retry'), name: 'Recovered' }],
        page: 1,
        page_size: 24,
        total: 1,
      }),
    );
    const retry = Array.from(
      fixture.nativeElement.querySelectorAll('button') as NodeListOf<HTMLButtonElement>,
    ).find((button) => button.textContent?.trim() === 'Retry');
    expect(retry).toBeTruthy();
    retry!.click();
    fixture.detectChanges();
    expect(page.itemsError()).toBe('');
    expect(fixture.nativeElement.textContent).toContain('Recovered');
  });

  it('adopts a confirmed list removal before a failed read refresh', () => {
    const archived = {
      ...createdItem('archived-item'),
      lifecycle_status: 'sold' as const,
      archived_at: '2026-10-01T10:00:00Z',
    };
    api.listItems.mockReturnValueOnce(of({ items: [archived], page: 1, page_size: 24, total: 1 }));
    page.chooseSection('archive');
    expect(page.items().map((item) => item.id)).toEqual(['archived-item']);
    api.listItems.mockReturnValueOnce(throwError(() => new Error('refresh failed')));
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);

    page.softDelete(archived);

    expect(page.items()).toEqual([]);
    expect(page.total()).toBe(0);
    expect(page.itemsError()).toBe('Could not load items.');
    expect(api.listCollections).toHaveBeenCalledTimes(1);
  });

  it('adopts a confirmed list restore before a failed read refresh', () => {
    const deleted = {
      ...createdItem('deleted-item'),
      deleted_at: '2026-10-30T11:00:00Z',
      purge_after: '2099-11-29T11:00:00Z',
      deletion_generation_id: '33333333-3333-4333-8333-333333333333',
    };
    api.listItems.mockReturnValueOnce(of({ items: [deleted], page: 1, page_size: 24, total: 1 }));
    page.chooseSection('deleted');
    expect(page.items().map((item) => item.id)).toEqual(['deleted-item']);
    api.listItems.mockReturnValueOnce(throwError(() => new Error('refresh failed')));

    page.restore(deleted);

    expect(page.items()).toEqual([]);
    expect(page.total()).toBe(0);
    expect(page.itemsError()).toBe('Could not load items.');
    expect(api.listCollections).toHaveBeenCalledTimes(1);
  });

  it('ignores delayed removal success and error after navigating to another Collection', () => {
    const item = { ...createdItem('item-a'), collection_id: 'default' };
    const delayedSuccess = new Subject<CollectionItem>();
    api.softDeleteItem.mockReturnValueOnce(delayedSuccess.asObservable());
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    page.softDelete(item);

    page.selectCollection('second');
    page.page.set(7);
    page.collectionEditName = 'Unsaved B settings';
    delayedSuccess.next({
      ...item,
      deleted_at: '2026-10-30T11:00:00Z',
      purge_after: '2026-11-29T11:00:00Z',
    });
    delayedSuccess.complete();

    expect(page.selectedId()).toBe('second');
    expect(page.page()).toBe(7);
    expect(page.collectionEditName).toBe('Unsaved B settings');
    expect(page.error()).toBe('');

    const delayedError = new Subject<CollectionItem>();
    api.softDeleteItem.mockReturnValueOnce(delayedError.asObservable());
    page.softDelete({ ...item, id: 'item-a-error' });
    page.selectCollection('default');
    page.collectionEditName = 'Unsaved A settings';
    delayedError.error(new Error('obsolete mutation failure'));

    expect(page.collectionEditName).toBe('Unsaved A settings');
    expect(page.error()).toBe('');
  });

  it('ignores a delayed removal outcome after the Collections page is destroyed', () => {
    const delayed = new Subject<CollectionItem>();
    const item = { ...createdItem('destroyed-item'), collection_id: 'default' };
    api.softDeleteItem.mockReturnValueOnce(delayed.asObservable());
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    page.softDelete(item);
    fixture.destroy();

    delayed.next({ ...item, deleted_at: '2026-10-30T11:00:00Z' });
    delayed.complete();

    expect(api.listCollections).toHaveBeenCalledTimes(1);
    expect(page.error()).toBe('');
  });

  it('does not advertise Restore after the authoritative recovery deadline', () => {
    const expired = {
      ...createdItem('expired-item'),
      deleted_at: '2026-08-01T10:00:00Z',
      purge_after: '2026-08-31T10:00:00Z',
      deletion_generation_id: '22222222-2222-4222-8222-222222222222',
    };
    api.listItems.mockReturnValueOnce(of({ items: [expired], page: 1, page_size: 24, total: 1 }));
    page.chooseSection('deleted');
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Recovery period ended');
    expect(
      [...fixture.nativeElement.querySelectorAll('button')].some(
        (button: HTMLButtonElement) => button.textContent?.trim() === 'Restore',
      ),
    ).toBe(false);
  });
});

describe('CollectionsPage real Router navigator state', () => {
  async function configureNavigatorApi() {
    const listItems = vi.fn(
      (
        collectionId: string,
        options: {
          page: number;
          q?: string;
          category_id?: string;
          role?: string;
        },
      ) =>
        of({
          items: [
            {
              ...createdItem(`${collectionId}-${options.category_id || 'all'}`),
              collection_id: collectionId,
              name: `${collectionId}:${options.category_id || 'all'}`,
            },
          ],
          page: options.page,
          page_size: 24,
          total: 49,
        }),
    );
    const api = {
      listCollections: vi.fn(() =>
        of([
          collection('collection-a', 'Collection A', { is_default: true }),
          collection('collection-b', 'Collection B'),
        ]),
      ),
      listItems,
      listScopedItems: vi.fn(
        (scope: 'selected' | 'all', collectionIds: string[], options: { page: number }) =>
          of({
            items: (scope === 'all' ? ['collection-a', 'collection-b'] : collectionIds).map(
              (collectionId) => ({
                ...createdItem(`${collectionId}-all`),
                collection_id: collectionId,
                collection_name: collectionId === 'collection-a' ? 'Collection A' : 'Collection B',
                name: `${collectionId}:all`,
              }),
            ),
            page: options.page,
            page_size: 24,
            total: scope === 'all' ? 2 : collectionIds.length,
            collection_count: scope === 'all' ? 2 : collectionIds.length,
            duplicate_count: 0,
          }),
      ),
      listCategories: vi.fn((collectionId: string) =>
        of([
          {
            id: collectionId === 'collection-a' ? 'category-a' : 'category-b',
            collection_id: collectionId,
            name: collectionId === 'collection-a' ? 'Category A' : 'Category B',
            sort_order: 0,
            is_active: true,
          },
        ]),
      ),
      listScopeCategories: vi.fn(() => of([])),
      listDefinitions: vi.fn(() => of([])),
      listTags: vi.fn(() => of([])),
      getItem: vi.fn((id: string) => of(createdItem(id))),
      softDeleteItem: vi.fn((item: CollectionItem) =>
        of<CollectionItem>({ ...item, deleted_at: '2026-10-30T11:00:00Z' }),
      ),
      restoreItem: vi.fn((item: CollectionItem) =>
        of<CollectionItem>({ ...item, deleted_at: null }),
      ),
    };
    await TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'collections', component: CollectionsPage },
          { path: 'items/:itemId', component: NavigatorItemRouteTarget },
        ]),
        provideLocationMocks(),
        { provide: CollectionService, useValue: api },
        { provide: CatalogueService, useValue: { getItem: vi.fn() } },
        { provide: AuthService, useValue: { user: () => ({ id: 'router-collector' }) } },
        { provide: OnboardingService, useValue: { complete: vi.fn() } },
        { provide: NavigationScrollService, useValue: { restorePosition: vi.fn() } },
      ],
    }).compileComponents();
    TestBed.inject(Router).setUpLocationChangeListener();
    return { api, listItems };
  }

  async function waitForNavigation(action: () => void): Promise<void> {
    const router = TestBed.inject(Router);
    const done = firstValueFrom(
      router.events.pipe(
        filter((event): event is NavigationEnd => event instanceof NavigationEnd),
        take(1),
      ),
    );
    action();
    await done;
  }

  afterEach(() => {
    sessionStorage.clear();
    TestBed.resetTestingModule();
  });

  it('loads the canonical URL first and restores the applied list across real route changes', async () => {
    const listItems = vi.fn(
      (
        _collectionId: string,
        options: {
          page: number;
          q?: string;
          issue_number_exact?: string;
          seller?: string;
        },
      ) =>
        of({
          items: [{ ...createdItem('router-item'), name: 'Router item' }],
          page: options.page,
          page_size: 24,
          total: 49,
        }),
    );
    const api = {
      listCollections: vi.fn(() =>
        of([collection('default', 'Router Collection', { is_default: true })]),
      ),
      listItems,
      listCategories: vi.fn(() => of([])),
      listDefinitions: vi.fn(() => of([])),
      listTags: vi.fn(() => of([])),
      getItem: vi.fn((id: string) => of(createdItem(id))),
    };
    await TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'collections', component: CollectionsPage },
          { path: 'items/:itemId', component: NavigatorItemRouteTarget },
        ]),
        { provide: CollectionService, useValue: api },
        { provide: CatalogueService, useValue: { getItem: vi.fn() } },
        { provide: AuthService, useValue: { user: () => ({ id: 'router-collector' }) } },
        { provide: OnboardingService, useValue: { complete: vi.fn() } },
        { provide: NavigationScrollService, useValue: { restorePosition: vi.fn() } },
      ],
    }).compileComponents();

    const initialUrl =
      '/collections?collection=default&section=collection&q=Router%20item' +
      '&issue_number_exact=01&sort=name&direction=asc&page=2&view=table';
    const harness = await RouterTestingHarness.create(initialUrl);
    harness.detectChanges();

    expect(listItems).toHaveBeenCalledTimes(1);
    expect(listItems).toHaveBeenNthCalledWith(
      1,
      'default',
      expect.objectContaining({
        q: 'Router item',
        issue_number_exact: '01',
        sort_by: 'name',
        sort_direction: 'asc',
        page: 2,
      }),
    );
    const location = TestBed.inject(Location);
    expect(location.path()).toContain('issue_number_exact=01');
    expect(location.path()).toContain('page=2');

    const details = harness.routeNativeElement?.querySelector<HTMLDetailsElement>('.filters');
    expect(details).toBeTruthy();
    details!.open = true;
    harness.detectChanges();
    const seller = harness.routeNativeElement?.querySelector<HTMLInputElement>('#filter-seller');
    expect(seller).toBeTruthy();
    seller!.value = 'Route Seller';
    seller!.dispatchEvent(new Event('input', { bubbles: true }));
    harness.detectChanges();
    expect(listItems).toHaveBeenCalledTimes(1);

    const apply = [...(harness.routeNativeElement?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.trim() === 'Apply filters',
    ) as HTMLButtonElement;
    apply.click();
    harness.detectChanges();
    expect(listItems).toHaveBeenCalledTimes(2);
    expect(listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({ seller: 'Route Seller', page: 1 }),
    );
    expect(location.path()).toContain('seller=Route%20Seller');

    const sellerChip = [...(harness.routeNativeElement?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.includes('Route Seller'),
    ) as HTMLButtonElement;
    expect(sellerChip).toBeTruthy();
    sellerChip.click();
    harness.detectChanges();
    expect(listItems).toHaveBeenCalledTimes(3);
    expect(location.path()).not.toContain('seller=');
    const returnUrl = location.path();

    const itemLink = harness.routeNativeElement?.querySelector<HTMLAnchorElement>(
      '[data-collection-item-link="router-item"]',
    );
    expect(itemLink).toBeTruthy();
    const router = TestBed.inject(Router);
    const itemNavigation = firstValueFrom(
      router.events.pipe(
        filter((event): event is NavigationEnd => event instanceof NavigationEnd),
        take(1),
      ),
    );
    itemLink!.click();
    await itemNavigation;
    harness.detectChanges();
    expect(router.url).toContain('/items/router-item');

    await harness.navigateByUrl(returnUrl, CollectionsPage);
    harness.detectChanges();
    expect(router.url).toContain('/collections');
    expect(listItems).toHaveBeenLastCalledWith(
      'default',
      expect.objectContaining({
        q: 'Router item',
        issue_number_exact: '01',
        seller: '',
        page: 1,
      }),
    );

    await harness.navigateByUrl('/items/router-item', NavigatorItemRouteTarget);
    harness.detectChanges();
    expect(router.url).toContain('/items/router-item');
    expect(harness.routeNativeElement?.textContent).toContain('Physical item route');
  });

  it('replays collection-only Back and Forward changes against the actual target collection', async () => {
    const { listItems } = await configureNavigatorApi();
    const aUrl =
      '/collections?collection=collection-a&section=collection&acquisition_state=missing' +
      '&acquisition_date_state=missing&seller_state=missing&price_state=missing' +
      '&sort=seller&direction=asc&page=1&view=gallery';
    const bUrl =
      '/collections?collection=collection-b&section=collection&acquisition_state=missing' +
      '&acquisition_date_state=missing&seller_state=missing&price_state=missing' +
      '&sort=seller&direction=asc&page=1&view=gallery';
    const harness = await RouterTestingHarness.create(aUrl);
    harness.detectChanges();
    expect(listItems).toHaveBeenLastCalledWith(
      'collection-a',
      expect.objectContaining({
        acquisition_state: 'missing',
        acquisition_date_state: 'missing',
        seller_state: 'missing',
        price_state: 'missing',
        page: 1,
        sort_by: 'seller',
      }),
    );

    await harness.navigateByUrl(bUrl, CollectionsPage);
    harness.detectChanges();
    expect(listItems).toHaveBeenLastCalledWith(
      'collection-b',
      expect.objectContaining({ acquisition_state: 'missing', page: 1, sort_by: 'seller' }),
    );
    expect(harness.routeNativeElement?.textContent).toContain('collection-b:all');

    const location = TestBed.inject(Location);
    await waitForNavigation(() => location.back());
    harness.detectChanges();
    expect(TestBed.inject(Router).url).toContain('collection=collection-a');
    expect(listItems).toHaveBeenLastCalledWith(
      'collection-a',
      expect.objectContaining({ acquisition_state: 'missing', page: 1, sort_by: 'seller' }),
    );
    expect(harness.routeNativeElement?.textContent).toContain('collection-a:all');

    await waitForNavigation(() => location.forward());
    harness.detectChanges();
    expect(TestBed.inject(Router).url).toContain('collection=collection-b');
    expect(listItems).toHaveBeenLastCalledWith(
      'collection-b',
      expect.objectContaining({ acquisition_state: 'missing', page: 1, sort_by: 'seller' }),
    );
    expect(harness.routeNativeElement?.textContent).toContain('collection-b:all');
  });

  it('fences a delayed removal through A to B, Back and Forward route reuse', async () => {
    const { api, listItems } = await configureNavigatorApi();
    const aUrl =
      '/collections?collection=collection-a&section=collection&sort=name&direction=asc&page=1&view=gallery';
    const bUrl =
      '/collections?collection=collection-b&section=collection&sort=name&direction=asc&page=2&view=gallery';
    const harness = await RouterTestingHarness.create(aUrl);
    harness.detectChanges();
    const delayed = new Subject<CollectionItem>();
    api.softDeleteItem.mockReturnValueOnce(delayed.asObservable());
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    const page = harness.routeDebugElement!.componentInstance as PageHarness;
    const item = { ...createdItem('collection-a-all'), collection_id: 'collection-a' };
    page.softDelete(item);

    await harness.navigateByUrl(bUrl, CollectionsPage);
    harness.detectChanges();
    const location = TestBed.inject(Location);
    await waitForNavigation(() => location.back());
    harness.detectChanges();
    await waitForNavigation(() => location.forward());
    harness.detectChanges();
    const callsBeforeOutcome = listItems.mock.calls.length;

    delayed.next({ ...item, deleted_at: '2026-10-30T11:00:00Z' });
    delayed.complete();
    harness.detectChanges();

    expect(TestBed.inject(Router).url).toContain('collection=collection-b');
    expect(TestBed.inject(Router).url).toContain('page=2');
    expect(harness.routeNativeElement?.textContent).toContain('collection-b:all');
    expect(listItems).toHaveBeenCalledTimes(callsBeforeOutcome);
  });

  it('replays each collection-local category without an intermediate unfiltered request', async () => {
    const { listItems } = await configureNavigatorApi();
    const aUrl =
      '/collections?collection=collection-a&section=collection&category_id=category-a&sort=name&direction=asc&page=1&view=gallery';
    const bUrl =
      '/collections?collection=collection-b&section=collection&category_id=category-b&sort=name&direction=asc&page=1&view=gallery';
    const harness = await RouterTestingHarness.create(aUrl);
    harness.detectChanges();

    await harness.navigateByUrl(bUrl, CollectionsPage);
    harness.detectChanges();
    const location = TestBed.inject(Location);
    listItems.mockClear();

    await waitForNavigation(() => location.back());
    harness.detectChanges();
    expect(listItems).toHaveBeenCalledTimes(1);
    expect(listItems).toHaveBeenCalledWith(
      'collection-a',
      expect.objectContaining({ category_id: 'category-a' }),
    );
    expect(harness.routeNativeElement?.textContent).toContain('collection-a:category-a');

    listItems.mockClear();
    await waitForNavigation(() => location.forward());
    harness.detectChanges();
    expect(listItems).toHaveBeenCalledTimes(1);
    expect(listItems).toHaveBeenCalledWith(
      'collection-b',
      expect.objectContaining({ category_id: 'category-b' }),
    );
    expect(harness.routeNativeElement?.textContent).toContain('collection-b:category-b');
  });

  it('drives one, selected-many, All and Back through the actual scope controls', async () => {
    const { api, listItems } = await configureNavigatorApi();
    const harness = await RouterTestingHarness.create(
      '/collections?collection=collection-a&section=collection&sort=name&direction=asc&page=1&view=gallery',
    );
    harness.detectChanges();
    expect(listItems).toHaveBeenLastCalledWith(
      'collection-a',
      expect.objectContaining({ page: 1 }),
    );

    const change = harness.routeNativeElement?.querySelector<HTMLButtonElement>(
      '[aria-controls="collection-scope-chooser"]',
    );
    change!.click();
    harness.detectChanges();
    const second = harness.routeNativeElement?.querySelector<HTMLInputElement>(
      '[data-collection-id="collection-b"]',
    );
    second!.checked = true;
    second!.dispatchEvent(new Event('change', { bubbles: true }));
    const apply = [...(harness.routeNativeElement?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.trim() === 'Apply scope',
    ) as HTMLButtonElement;
    apply.click();
    harness.detectChanges();

    expect(api.listScopedItems).toHaveBeenLastCalledWith(
      'selected',
      ['collection-a', 'collection-b'],
      expect.objectContaining({ page: 1 }),
    );
    const location = TestBed.inject(Location);
    expect(location.path()).toContain('scope=selected');
    expect(location.path().match(/collection=/gu)).toHaveLength(2);
    expect(harness.routeNativeElement?.textContent).toContain('collection-a:all');
    expect(harness.routeNativeElement?.textContent).toContain('collection-b:all');

    change!.click();
    harness.detectChanges();
    const all = harness.routeNativeElement?.querySelector<HTMLInputElement>(
      'input[name="scopeMode"][value="all"]',
    );
    all!.checked = true;
    all!.dispatchEvent(new Event('change', { bubbles: true }));
    const applyAll = [...(harness.routeNativeElement?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.trim() === 'Apply scope',
    ) as HTMLButtonElement;
    applyAll.click();
    harness.detectChanges();
    expect(api.listScopedItems).toHaveBeenLastCalledWith(
      'all',
      [],
      expect.objectContaining({ page: 1 }),
    );
    expect(location.path()).toContain('scope=all');
    expect(location.path()).not.toContain('collection=');

    await waitForNavigation(() => location.back());
    harness.detectChanges();
    expect(api.listScopedItems).toHaveBeenLastCalledWith(
      'selected',
      ['collection-a', 'collection-b'],
      expect.objectContaining({ page: 1 }),
    );
  });

  it('rejects an incompatible canonical scope without falling back to All', async () => {
    const { api, listItems } = await configureNavigatorApi();
    const harness = await RouterTestingHarness.create(
      '/collections?scope=all&collection=collection-a&section=collection',
    );
    harness.detectChanges();
    expect(listItems).not.toHaveBeenCalled();
    expect(api.listScopedItems).not.toHaveBeenCalled();
    expect(harness.routeNativeElement?.textContent).toContain(
      'requested Collection scope is unavailable',
    );
  });

  it('keeps a contradictory scope invalid across recovery controls until explicit Apply', async () => {
    const { api, listItems } = await configureNavigatorApi();
    const invalidUrl = '/collections?scope=all&collection=collection-a&section=collection';
    const harness = await RouterTestingHarness.create(invalidUrl);
    harness.detectChanges();
    const location = TestBed.inject(Location);

    const invalidAlert = harness.routeNativeElement?.querySelector<HTMLElement>('[role="alert"]');
    expect(invalidAlert?.textContent).toContain('requested Collection scope is unavailable');
    const invalidRetry = [...(invalidAlert?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.trim() === 'Retry',
    ) as HTMLButtonElement | undefined;
    invalidRetry?.click();
    harness.detectChanges();

    const refresh = [...(harness.routeNativeElement?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.trim() === 'Refresh results',
    ) as HTMLButtonElement;
    const clear = [...(harness.routeNativeElement?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.trim() === 'Clear',
    ) as HTMLButtonElement;
    refresh.click();
    clear.click();
    const table = [...(harness.routeNativeElement?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.trim() === 'Table',
    ) as HTMLButtonElement;
    table.click();
    const search = harness.routeNativeElement?.querySelector<HTMLInputElement>('#search');
    search!.value = 'must not run';
    search!.dispatchEvent(new Event('input', { bubbles: true }));
    search!.closest('form')!.dispatchEvent(new Event('submit', { bubbles: true }));
    harness.detectChanges();

    expect(listItems).not.toHaveBeenCalled();
    expect(api.listScopedItems).not.toHaveBeenCalled();
    expect(location.path()).toContain('scope=all');
    expect(location.path()).toContain('collection=collection-a');
    expect(location.path()).not.toContain('must%20not%20run');
    expect(location.path()).not.toContain('view=table');
    expect(harness.routeNativeElement?.textContent).toContain(
      'requested Collection scope is unavailable',
    );

    const change = harness.routeNativeElement?.querySelector<HTMLButtonElement>(
      '[aria-controls="collection-scope-chooser"]',
    );
    change!.click();
    harness.detectChanges();
    const first = harness.routeNativeElement?.querySelector<HTMLInputElement>(
      '[data-collection-id="collection-a"]',
    );
    first!.checked = true;
    first!.dispatchEvent(new Event('change', { bubbles: true }));
    harness.detectChanges();
    const apply = [...(harness.routeNativeElement?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.trim() === 'Apply scope',
    ) as HTMLButtonElement;
    apply.click();
    harness.detectChanges();

    expect(listItems).toHaveBeenCalledTimes(1);
    expect(listItems).toHaveBeenCalledWith(
      'collection-a',
      expect.objectContaining({ page: 1, role: 'collection' }),
    );
    expect(location.path()).toContain('scope=selected');
    expect(location.path()).toContain('collection=collection-a');
    expect(location.path()).not.toContain('scope=all');
  });

  it('keeps empty, malformed and unavailable selected requests invalid without a fallback', async () => {
    const { api, listItems } = await configureNavigatorApi();
    const harness = await RouterTestingHarness.create(
      '/collections?scope=selected&section=collection',
    );
    harness.detectChanges();
    expect(harness.routeNativeElement?.textContent).toContain(
      'requested Collection scope is unavailable',
    );

    for (const requested of ['not-a-collection-id', 'foreign-collection']) {
      await harness.navigateByUrl(
        `/collections?scope=selected&collection=${requested}&section=collection`,
        CollectionsPage,
      );
      harness.detectChanges();
      expect(TestBed.inject(Router).url).toContain(`collection=${requested}`);
      expect(harness.routeNativeElement?.textContent).toContain(
        'requested Collection scope is unavailable',
      );
      expect(harness.routeNativeElement?.textContent).toContain('Choose Collections');
    }

    expect(listItems).not.toHaveBeenCalled();
    expect(api.listScopedItems).not.toHaveBeenCalled();
  });

  it('does not let an oversized requested scope retry the default and blocks a 51-choice draft', async () => {
    const { api, listItems } = await configureNavigatorApi();
    const ids = Array.from({ length: 51 }, (_, index) => `collection-${index}`);
    api.listCollections.mockReturnValue(
      of(
        ids.map((id, index) => collection(id, `Collection ${index}`, { is_default: index === 0 })),
      ),
    );
    const invalidUrl = `/collections?scope=selected&${ids
      .map((id) => `collection=${id}`)
      .join('&')}&section=collection`;
    const harness = await RouterTestingHarness.create(invalidUrl);
    harness.detectChanges();
    const location = TestBed.inject(Location);

    const retry = [...(harness.routeNativeElement?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.trim() === 'Retry',
    ) as HTMLButtonElement | undefined;
    retry?.click();
    harness.detectChanges();
    expect(listItems).not.toHaveBeenCalled();
    expect(api.listScopedItems).not.toHaveBeenCalled();
    expect(location.path().match(/collection=/gu)).toHaveLength(51);

    const change = harness.routeNativeElement?.querySelector<HTMLButtonElement>(
      '[aria-controls="collection-scope-chooser"]',
    );
    change!.click();
    harness.detectChanges();
    for (const checkbox of harness.routeNativeElement?.querySelectorAll<HTMLInputElement>(
      '#collection-scope-chooser input[type="checkbox"]',
    ) ?? []) {
      checkbox.checked = true;
      checkbox.dispatchEvent(new Event('change', { bubbles: true }));
    }
    harness.detectChanges();
    const apply = [...(harness.routeNativeElement?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.trim() === 'Apply scope',
    ) as HTMLButtonElement;
    expect(apply.disabled).toBe(true);
    expect(harness.routeNativeElement?.textContent).toContain('Choose no more than 50 collections');
    expect(api.listScopedItems).not.toHaveBeenCalled();
  });

  it('reloads valid A after an invalid URL even when A has the previous semantic signature', async () => {
    const { api, listItems } = await configureNavigatorApi();
    const validUrl =
      '/collections?scope=selected&collection=collection-a&section=collection&sort=name&direction=asc&page=1&view=gallery';
    const invalidUrl =
      '/collections?scope=all&collection=collection-a&section=collection&sort=name&direction=asc&page=1&view=gallery';
    const harness = await RouterTestingHarness.create(validUrl);
    harness.detectChanges();
    expect(listItems).toHaveBeenCalledTimes(1);

    await harness.navigateByUrl(invalidUrl, CollectionsPage);
    harness.detectChanges();
    expect(harness.routeNativeElement?.textContent).toContain(
      'requested Collection scope is invalid',
    );
    expect(listItems).toHaveBeenCalledTimes(1);
    expect(api.listScopedItems).not.toHaveBeenCalled();

    const location = TestBed.inject(Location);
    await waitForNavigation(() => location.back());
    harness.detectChanges();
    expect(TestBed.inject(Router).url).toContain('scope=selected');
    expect(listItems).toHaveBeenCalledTimes(2);
    expect(harness.routeNativeElement?.textContent).toContain('collection-a:all');

    await waitForNavigation(() => location.forward());
    harness.detectChanges();
    expect(TestBed.inject(Router).url).toContain('scope=all');
    expect(TestBed.inject(Router).url).toContain('collection=collection-a');
    expect(harness.routeNativeElement?.textContent).toContain(
      'requested Collection scope is invalid',
    );
    expect(listItems).toHaveBeenCalledTimes(2);
  });

  it('fences category metadata completion after invalid navigation and after destruction', async () => {
    const { api, listItems } = await configureNavigatorApi();
    const firstMetadata = new Subject<
      {
        id: string;
        collection_id: string;
        name: string;
        sort_order: number;
        is_active: boolean;
      }[]
    >();
    api.listCategories.mockReturnValueOnce(firstMetadata.asObservable());
    const validUrl =
      '/collections?scope=selected&collection=collection-a&section=collection&category_id=category-a';
    const harness = await RouterTestingHarness.create(validUrl);
    harness.detectChanges();
    expect(listItems).not.toHaveBeenCalled();

    const invalidUrl = '/collections?scope=all&collection=collection-a&section=collection';
    await harness.navigateByUrl(invalidUrl, CollectionsPage);
    harness.detectChanges();
    firstMetadata.next([
      {
        id: 'category-a',
        collection_id: 'collection-a',
        name: 'Category A',
        sort_order: 0,
        is_active: true,
      },
    ]);
    firstMetadata.complete();
    harness.detectChanges();
    expect(listItems).not.toHaveBeenCalled();
    expect(api.listScopedItems).not.toHaveBeenCalled();
    expect(harness.routeNativeElement?.textContent).toContain(
      'requested Collection scope is invalid',
    );

    const secondMetadata = new Subject<
      {
        id: string;
        collection_id: string;
        name: string;
        sort_order: number;
        is_active: boolean;
      }[]
    >();
    api.listCategories.mockReturnValueOnce(secondMetadata.asObservable());
    await harness.navigateByUrl(validUrl, CollectionsPage);
    harness.detectChanges();
    const itemNavigation = harness.navigateByUrl('/items/left-page', NavigatorItemRouteTarget);
    await itemNavigation;
    harness.detectChanges();
    const pathAfterLeave = TestBed.inject(Location).path();
    secondMetadata.next([]);
    secondMetadata.complete();
    expect(listItems).not.toHaveBeenCalled();
    expect(TestBed.inject(Location).path()).toBe(pathAfterLeave);
    expect(harness.routeNativeElement?.textContent).toContain('Physical item route');
  });

  it('fences stale category success, error and finalization after switching to another scope', async () => {
    const { api, listItems } = await configureNavigatorApi();
    const oldMetadata = new Subject<
      {
        id: string;
        collection_id: string;
        name: string;
        sort_order: number;
        is_active: boolean;
      }[]
    >();
    api.listCategories.mockReturnValueOnce(oldMetadata.asObservable());
    const harness = await RouterTestingHarness.create(
      '/collections?scope=selected&collection=collection-a&section=collection',
    );
    harness.detectChanges();
    expect(listItems).not.toHaveBeenCalled();

    await harness.navigateByUrl(
      '/collections?scope=selected&collection=collection-b&section=collection',
      CollectionsPage,
    );
    harness.detectChanges();
    expect(listItems).toHaveBeenCalledTimes(1);
    expect(listItems).toHaveBeenLastCalledWith(
      'collection-b',
      expect.objectContaining({ page: 1 }),
    );

    oldMetadata.next([
      {
        id: 'category-a',
        collection_id: 'collection-a',
        name: 'Old category',
        sort_order: 0,
        is_active: true,
      },
    ]);
    oldMetadata.error(new Error('obsolete metadata failure'));
    harness.detectChanges();

    expect(TestBed.inject(Router).url).toContain('collection=collection-b');
    expect(harness.routeNativeElement?.textContent).toContain('collection-b:all');
    expect(listItems).toHaveBeenCalledTimes(1);
    expect(harness.routeNativeElement?.textContent).not.toContain('Old category');
  });

  it('ignores an old collection-list completion after a newer valid scope is active', async () => {
    const { api, listItems } = await configureNavigatorApi();
    const oldCollections = new Subject<CollectionSummary[]>();
    api.listCollections.mockReturnValueOnce(oldCollections.asObservable());
    const aUrl = '/collections?scope=selected&collection=collection-a&section=collection';
    const bUrl = '/collections?scope=selected&collection=collection-b&section=collection';
    const harness = await RouterTestingHarness.create(aUrl);
    harness.detectChanges();

    await harness.navigateByUrl(bUrl, CollectionsPage);
    harness.detectChanges();
    oldCollections.next([
      collection('collection-a', 'Collection A', { is_default: true }),
      collection('collection-b', 'Collection B'),
    ]);
    oldCollections.complete();
    harness.detectChanges();

    expect(TestBed.inject(Router).url).toContain('collection=collection-b');
    expect(listItems).not.toHaveBeenCalledWith(
      'collection-a',
      expect.objectContaining({ page: 1 }),
    );
    expect(api.listScopedItems).not.toHaveBeenCalledWith(
      'selected',
      ['collection-a'],
      expect.anything(),
    );
  });

  it('canonicalizes UUID scope values before ownership validation and requests', async () => {
    const firstId = '123e4567-e89b-42d3-a456-426614174000';
    const secondId = '123e4567-e89b-42d3-a456-426614174001';
    const { api, listItems } = await configureNavigatorApi();
    api.listCollections.mockReturnValue(
      of([
        collection(firstId, 'Collection A', { is_default: true }),
        collection(secondId, 'Collection B'),
      ]),
    );
    const harness = await RouterTestingHarness.create(
      `/collections?scope=selected&collection=${firstId.toUpperCase()}&collection=${firstId}&collection=${secondId}&section=collection`,
    );
    harness.detectChanges();

    expect(listItems).not.toHaveBeenCalled();
    expect(api.listScopedItems).toHaveBeenCalledTimes(1);
    expect(api.listScopedItems).toHaveBeenCalledWith(
      'selected',
      [firstId, secondId],
      expect.objectContaining({ page: 1 }),
    );
    const location = TestBed.inject(Location);
    expect(location.path().match(/collection=/gu)).toHaveLength(2);
    expect(location.path()).not.toContain(firstId.toUpperCase());
  });

  it('rejects oversized selected scopes before requesting any items', async () => {
    const { api, listItems } = await configureNavigatorApi();
    const ids = Array.from({ length: 51 }, (_, index) => `collection-${index}`);
    api.listCollections.mockReturnValue(
      of(
        ids.map((id, index) => collection(id, `Collection ${index}`, { is_default: index === 0 })),
      ),
    );
    const query = ids.map((id) => `collection=${id}`).join('&');
    const harness = await RouterTestingHarness.create(
      `/collections?scope=selected&${query}&section=collection`,
    );
    harness.detectChanges();

    expect(listItems).not.toHaveBeenCalled();
    expect(api.listScopedItems).not.toHaveBeenCalled();
    expect(harness.routeNativeElement?.textContent).toContain(
      'requested Collection scope is unavailable',
    );
  });

  it('restores a valid legacy return snapshot but lets a genuine canonical URL win', async () => {
    const { listItems } = await configureNavigatorApi();
    const contexts = TestBed.inject(CollectionReturnContextService);
    const key = contexts.createKey();
    contexts.save(key, {
      version: 1,
      userId: 'router-collector',
      savedAt: Date.now(),
      collectionId: 'collection-a',
      section: 'duplicate',
      view: 'table',
      page: 2,
      pageSize: 24,
      search: 'Legacy snapshot',
      sortBy: 'model_number',
      sortDirection: 'asc',
      filters: { categoryId: 'category-a' },
      tagIds: [],
      scrollY: 120,
      focusItemId: 'legacy-item',
    });

    const harness = await RouterTestingHarness.create(
      `/collections?collectionId=collection-a&section=collection&returnContext=${key}`,
    );
    harness.detectChanges();
    expect(listItems).toHaveBeenLastCalledWith(
      'collection-a',
      expect.objectContaining({
        role: 'duplicate',
        q: 'Legacy snapshot',
        category_id: 'category-a',
        page: 2,
      }),
    );

    await harness.navigateByUrl(
      `/collections?collection=collection-b&section=collection&q=Canonical&sort=name&direction=asc&page=1&view=gallery&returnContext=${key}`,
      CollectionsPage,
    );
    harness.detectChanges();
    expect(listItems).toHaveBeenLastCalledWith(
      'collection-b',
      expect.objectContaining({ role: 'collection', q: 'Canonical', page: 1 }),
    );
    expect(harness.routeNativeElement?.textContent).toContain('collection-b:all');
  });
});
