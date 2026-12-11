import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, Subject } from 'rxjs';
import { vi } from 'vitest';

import { CollectionService, CollectionSummary, WishlistItem } from '../core/collection.service';
import { CatalogueItemReference, CatalogueService } from '../core/catalogue.service';
import { WishlistPage } from './wishlist-page';

const collections: CollectionSummary[] = [
  {
    id: 'default',
    name: 'My Collection',
    description: null,
    is_default: true,
    slug: 'my-collection',
    created_at: '2026-08-28T10:00:00Z',
    updated_at: '2026-08-28T10:00:00Z',
    archived_at: null,
    item_count: 1,
    duplicate_count: 0,
  },
  {
    id: 'archived',
    name: 'Archived shelf',
    description: 'Historical target',
    is_default: false,
    slug: 'archived-shelf',
    created_at: '2026-08-28T10:00:00Z',
    updated_at: '2026-08-28T11:00:00Z',
    archived_at: '2026-08-28T11:00:00Z',
    item_count: 0,
    duplicate_count: 0,
  },
];

const wishlistItem: WishlistItem = {
  id: 'wish-a',
  name: 'Wanted tram',
  manufacturer: null,
  model_number: null,
  article_number: null,
  series: null,
  scale: '1:43',
  desired_variant: null,
  desired_condition: null,
  maximum_price: null,
  currency: null,
  priority: 'normal',
  notes: null,
  target_collection_id: 'archived',
  catalogue_item_id: null,
  state: 'active',
  fulfilled_at: null,
  fulfilled_collection_item_id: null,
  dismissed_at: null,
  created_at: '2026-08-28T10:00:00Z',
  updated_at: '2026-08-28T10:00:00Z',
};

const catalogueItem = {
  id: 'catalogue-a',
  name: 'Wanted Catalogue model',
  manufacturer: { id: 'maker-a', name: 'Maker' },
  series: null,
  scale: null,
  article_number: null,
  issue_number: null,
} as CatalogueItemReference;

const exactWish: WishlistItem = {
  ...wishlistItem,
  id: 'catalogue-wish',
  catalogue_item_id: catalogueItem.id,
  series: 'A long special issue series name to keep readable',
  manufacturer: 'Maker',
  catalogue_preview: {
    issue_number: '42',
    image: {
      media_id: 'public-image',
      url: '/expired.webp',
      url_expires_at: '2020-01-01T00:00:00Z',
      media_type: 'image/webp',
      width: 320,
      height: 240,
      view_type: null,
      content_kind: 'prototype_illustration',
      prototype_granularity: 'exact_modification',
      alt_text: 'Exact Catalogue model',
      attribution_required: true,
      public_attribution: 'Public image credit',
    },
  },
};

interface WishlistHarness {
  catalogueManufacturerId: string;
  catalogueQuery: string;
  catalogueScaleId: string;
  catalogueSeriesId: string;
  name: string;
  search: string;
  desiredVariant: string;
  desiredCondition: string;
  maximumPrice: number | null;
  currency: string;
  targetCollectionId: string;
  dialogError: () => string;
  dialogPending: () => boolean;
  items: () => WishlistItem[];
  listError: () => string;
  page: () => number;
  pageCount: () => number;
  loading: () => boolean;
  showForm: () => boolean;
  unavailableTargetReset: () => boolean;
  edit(item: WishlistItem): void;
  load(): void;
  newItem(): void;
  save(): void;
  searchCatalogue(): void;
  selectCatalogueItem(item: CatalogueItemReference): void;
  startConversion(item: WishlistItem): void;
  chooseCreateMode(mode: 'catalogue' | 'manual'): void;
  goToPage(page: number): void;
  chooseState(state: 'active' | 'fulfilled' | 'dismissed'): void;
  applyFilters(): void;
}

describe('WishlistPage collection targets', () => {
  let fixture: ComponentFixture<WishlistPage>;
  let page: WishlistHarness;
  let api: {
    listCollections: ReturnType<typeof vi.fn>;
    listWishlist: ReturnType<typeof vi.fn>;
    updateWishlist: ReturnType<typeof vi.fn>;
    createWishlist: ReturnType<typeof vi.fn>;
    addCatalogueWishlist: ReturnType<typeof vi.fn>;
    personalSearch: ReturnType<typeof vi.fn>;
    convertWishlist: ReturnType<typeof vi.fn>;
    dismissWishlist: ReturnType<typeof vi.fn>;
    reactivateWishlist: ReturnType<typeof vi.fn>;
  };
  let catalogueApi: {
    listItems: ReturnType<typeof vi.fn>;
    listManufacturers: ReturnType<typeof vi.fn>;
    listManufacturerGroups: ReturnType<typeof vi.fn>;
    listSeries: ReturnType<typeof vi.fn>;
    listScales: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    api = {
      listCollections: vi.fn(() => of(collections)),
      listWishlist: vi.fn(() => of({ items: [wishlistItem], page: 1, page_size: 24, total: 1 })),
      updateWishlist: vi.fn(() => of({ ...wishlistItem, target_collection_id: null })),
      createWishlist: vi.fn(() => of(wishlistItem)),
      addCatalogueWishlist: vi.fn(() => of({ ...wishlistItem, catalogue_item_id: 'catalogue-a' })),
      personalSearch: vi.fn(() => of({ items: [], page: 1, page_size: 50, total: 0 })),
      convertWishlist: vi.fn(),
      dismissWishlist: vi.fn(() => of({ ...exactWish, state: 'dismissed' })),
      reactivateWishlist: vi.fn(() => of({ ...exactWish, state: 'active' })),
    };
    catalogueApi = {
      listItems: vi.fn(() => of({ items: [], page: 1, page_size: 20, total: 0 })),
      listManufacturers: vi.fn(() => of({ items: [], page: 1, page_size: 100, total: 0 })),
      listManufacturerGroups: vi.fn(() => of({ items: [], total: 0 })),
      listSeries: vi.fn(() => of({ items: [], page: 1, page_size: 100, total: 0 })),
      listScales: vi.fn(() => of({ items: [], page: 1, page_size: 100, total: 0 })),
    };
    await TestBed.configureTestingModule({
      imports: [WishlistPage],
      providers: [
        provideRouter([]),
        { provide: CollectionService, useValue: api },
        { provide: CatalogueService, useValue: catalogueApi },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(WishlistPage);
    page = fixture.componentInstance as unknown as WishlistHarness;
    fixture.detectChanges();
  });

  it('resets an archived edit preference without changing the record before submit', () => {
    page.edit(wishlistItem);
    fixture.detectChanges();

    expect(page.targetCollectionId).toBe('');
    expect(page.unavailableTargetReset()).toBe(true);
    expect(wishlistItem.target_collection_id).toBe('archived');
    expect(api.updateWishlist).not.toHaveBeenCalled();
    expect(fixture.nativeElement.textContent).toContain(
      'previous target is archived or unavailable',
    );

    page.save();
    expect(api.updateWishlist).toHaveBeenCalledWith(
      'wish-a',
      expect.objectContaining({ target_collection_id: null }),
    );
  });

  it('names the editor dialog and keeps failed drafts visible inside it', () => {
    const save = new Subject<WishlistItem>();
    api.createWishlist.mockReturnValue(save);
    page.newItem();
    page.chooseCreateMode('manual');
    page.name = 'Draft trolleybus';
    fixture.detectChanges();

    const dialog = fixture.nativeElement.querySelector('[role="dialog"]') as HTMLElement;
    const titleId = dialog.getAttribute('aria-labelledby');
    expect(titleId).toBe('wishlist-form-title');
    expect(fixture.nativeElement.querySelector(`#${titleId}`)?.textContent).toContain(
      'Add to Favourites',
    );

    page.save();
    page.save();
    expect(api.createWishlist).toHaveBeenCalledTimes(1);
    expect(page.dialogPending()).toBe(true);
    save.error(new Error('offline'));
    fixture.detectChanges();

    expect(page.showForm()).toBe(true);
    expect(page.name).toBe('Draft trolleybus');
    expect(page.dialogError()).toContain('Could not save');
    expect(dialog.querySelector('[role="alert"]')?.textContent).toContain('Could not save');
  });

  it('gives the conversion dialog a mode-correct accessible name', () => {
    page.startConversion({ ...wishlistItem, target_collection_id: 'default' });
    fixture.detectChanges();

    const dialog = fixture.nativeElement.querySelector('[role="dialog"]') as HTMLElement;
    expect(dialog.getAttribute('aria-labelledby')).toBe('wishlist-conversion-title');
    expect(fixture.nativeElement.querySelector('#wishlist-conversion-title').textContent).toContain(
      'Convert to owned item: Wanted tram',
    );
  });

  it('shows the exact preview, credit and series while an equally named manual wish has a placeholder', () => {
    api.listWishlist.mockReturnValueOnce(
      of({ items: [exactWish, wishlistItem], page: 1, page_size: 24, total: 2 }),
    );
    page.load();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const [linked, manual] = root.querySelectorAll('.wishlist-card');
    expect(linked.querySelector('img')?.getAttribute('src')).toBe('/expired.webp');
    expect(linked.querySelector('.card-maker')?.textContent).toContain('Maker');
    expect(linked.querySelector('.card-metadata')?.textContent).toContain('1:43 · #42');
    expect(linked.textContent).toContain(exactWish.series);
    expect(linked.textContent).toContain('Public image credit');
    expect(manual.querySelector('app-catalogue-media-placeholder')).not.toBeNull();
    expect(manual.querySelector('.card-image > img')).toBeNull();
    expect(catalogueApi.listItems).not.toHaveBeenCalled();
  });

  it('renews the applied Favourites page once for simultaneous image errors and bounds retries', () => {
    const preview = exactWish.catalogue_preview!;
    const second = {
      ...exactWish,
      id: 'second-wish',
      catalogue_item_id: 'second-catalogue-model',
      catalogue_preview: {
        ...preview,
        image: { ...preview.image!, url: '/second-expired.webp' },
      },
    };
    api.listWishlist.mockReturnValueOnce(
      of({ items: [exactWish, second], page: 1, page_size: 24, total: 2 }),
    );
    page.load();
    fixture.detectChanges();
    const refreshed = new Subject<{
      items: WishlistItem[];
      page: number;
      page_size: number;
      total: number;
    }>();
    api.listWishlist.mockReturnValueOnce(refreshed);
    const root = fixture.nativeElement as HTMLElement;
    for (const img of root.querySelectorAll('.card-image > img'))
      img.dispatchEvent(new Event('error'));
    expect(api.listWishlist).toHaveBeenCalledTimes(3); // initial list, explicit reload, renewal
    expect(api.listWishlist.mock.calls[2][0]).toEqual(api.listWishlist.mock.calls[1][0]);
    refreshed.next({
      items: [
        {
          ...exactWish,
          catalogue_preview: {
            ...preview,
            image: {
              ...preview.image!,
              url: '/renewed.webp',
              url_expires_at: '2099-01-01T00:00:00Z',
            },
          },
        },
        { ...second, catalogue_item_id: 'changed-link' },
      ],
      page: 1,
      page_size: 24,
      total: 2,
    });
    refreshed.complete();
    fixture.detectChanges();
    const renewed = root.querySelector('.card-image > img');
    expect(renewed?.getAttribute('src')).toBe('/renewed.webp');
    expect(root.querySelectorAll('.card-image > img')).toHaveLength(1);
    renewed?.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(root.querySelectorAll('.card-image app-catalogue-media-placeholder')).toHaveLength(2);
    expect(api.listWishlist).toHaveBeenCalledTimes(3);
    expect(catalogueApi.listItems).not.toHaveBeenCalled();
  });

  it('opens acquisition from the card and cancels without changing the wish', () => {
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.wishlist-card .actions .primary')!.click();
    fixture.detectChanges();
    const form = root.querySelector('[aria-labelledby="wishlist-conversion-title"]')!;
    form.querySelector<HTMLButtonElement>('footer button[type="button"]')!.click();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(api.convertWishlist).not.toHaveBeenCalled();
    expect(page.items()).toEqual([wishlistItem]);
  });

  it('keeps one primary add action in the active empty state', () => {
    api.listWishlist.mockReturnValueOnce(of({ items: [], page: 1, page_size: 24, total: 0 }));
    page.load();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const addActions = [...root.querySelectorAll<HTMLButtonElement>('button')].filter(
      (button) => button.textContent?.trim() === 'Add wanted model',
    );
    expect(addActions).toHaveLength(1);
    expect(root.textContent).toContain('choose an exact Catalogue record or add a model manually');
  });

  it('searches Catalogue with the selected common filters even without free text', () => {
    page.catalogueQuery = '';
    page.catalogueManufacturerId = 'maker-a';
    page.catalogueSeriesId = 'series-a';
    page.catalogueScaleId = 'scale-a';

    page.searchCatalogue();

    expect(catalogueApi.listItems).toHaveBeenCalledWith({
      q: undefined,
      manufacturerId: 'maker-a',
      seriesId: 'series-a',
      scaleId: 'scale-a',
      page: 1,
      pageSize: 24,
    });
  });

  it('persists every editable Catalogue-linked Favourites preference', () => {
    page.newItem();
    page.chooseCreateMode('catalogue');
    page.selectCatalogueItem(catalogueItem);
    page.desiredVariant = 'Red release';
    page.desiredCondition = 'boxed';
    page.maximumPrice = 1250;
    page.currency = 'RUB';

    page.save();

    expect(api.addCatalogueWishlist).toHaveBeenCalledWith(
      'catalogue-a',
      expect.objectContaining({
        desired_variant: 'Red release',
        desired_condition: 'boxed',
        maximum_price: 1250,
        currency: 'RUB',
      }),
    );
  });

  it('cancels stale Favourites requests and separates loading, failure, and empty states', () => {
    const stale = new Subject<{
      items: WishlistItem[];
      page: number;
      page_size: number;
      total: number;
    }>();
    const current = new Subject<{
      items: WishlistItem[];
      page: number;
      page_size: number;
      total: number;
    }>();
    api.listWishlist.mockReturnValueOnce(stale).mockReturnValueOnce(current);

    page.load();
    page.load();
    fixture.detectChanges();
    expect(page.loading()).toBe(true);
    expect(fixture.nativeElement.textContent).toContain('Loading Favourites');

    stale.next({ items: [wishlistItem], page: 1, page_size: 24, total: 1 });
    expect(page.items()).toEqual([]);
    current.error(new Error('offline'));
    fixture.detectChanges();

    expect(page.loading()).toBe(false);
    expect(page.listError()).toContain('Could not load Favourites');
    expect(fixture.nativeElement.textContent).not.toContain('No Favourites items in this view');
    expect(fixture.nativeElement.textContent).toContain('Retry');
  });

  it('uses the real wishlist UUID for a catalogue heart and keeps manual entries separate', () => {
    api.listWishlist.mockReturnValueOnce(
      of({ items: [exactWish, wishlistItem], page: 1, page_size: 12, total: 2 }),
    );
    page.load();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.wishlist-hero h1')?.textContent).toContain('My Favourites');
    expect(root.querySelector('.wishlist-grid .card-open-link')?.getAttribute('href')).toBe(
      '/catalogue/items/catalogue-a',
    );
    expect(root.querySelectorAll('.wishlist-grid .wishlist-card')).toHaveLength(1);
    expect(root.querySelectorAll('.manual-entries .wishlist-card')).toHaveLength(1);
    root.querySelector<HTMLButtonElement>('.wishlist-grid .favourite-toggle')!.click();
    expect(api.dismissWishlist).toHaveBeenCalledExactlyOnceWith(exactWish.id);
    expect(api.addCatalogueWishlist).not.toHaveBeenCalled();
    expect(catalogueApi.listItems).not.toHaveBeenCalled();
  });

  it('loads twelve entries per page and focuses the saved-model heading only after the requested page is rendered', async () => {
    api.listWishlist.mockReturnValueOnce(
      of({ items: [exactWish], page: 1, page_size: 12, total: 18 }),
    );
    page.load();
    fixture.detectChanges();
    const heading = fixture.nativeElement.querySelector('#saved-models-title') as HTMLElement;
    const focus = vi.spyOn(heading, 'focus');
    heading.scrollIntoView = vi.fn();
    const deferred = new Subject<{
      items: WishlistItem[];
      page: number;
      page_size: number;
      total: number;
    }>();
    api.listWishlist.mockReturnValueOnce(deferred);
    page.goToPage(2);
    fixture.detectChanges();
    expect(api.listWishlist).toHaveBeenLastCalledWith(
      expect.objectContaining({ state: 'active', page: 2, page_size: 12 }),
    );
    expect(focus).not.toHaveBeenCalled();
    expect(page.pageCount()).toBe(2);
    deferred.next({
      items: [{ ...exactWish, id: 'second-page-wish' }],
      page: 2,
      page_size: 12,
      total: 18,
    });
    deferred.complete();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(page.page()).toBe(2);
    expect(page.items()[0].id).toBe('second-page-wish');
    expect(focus).toHaveBeenCalledExactlyOnceWith({ preventScroll: true });
    expect(heading.scrollIntoView).toHaveBeenCalledExactlyOnceWith({
      block: 'start',
      behavior: 'auto',
    });
  });

  it('resets pagination when state changes and ignores a cancelled page response', () => {
    api.listWishlist.mockReturnValueOnce(
      of({ items: [exactWish], page: 1, page_size: 12, total: 30 }),
    );
    page.load();
    const stale = new Subject<{
      items: WishlistItem[];
      page: number;
      page_size: number;
      total: number;
    }>();
    api.listWishlist.mockReturnValueOnce(stale);
    page.goToPage(2);
    api.listWishlist.mockReturnValueOnce(of({ items: [], page: 1, page_size: 12, total: 0 }));
    page.chooseState('dismissed');
    stale.next({ items: [exactWish], page: 2, page_size: 12, total: 30 });
    expect(page.page()).toBe(1);
    expect(page.items()).toEqual([]);
    expect(api.listWishlist).toHaveBeenLastCalledWith(
      expect.objectContaining({ state: 'dismissed', page: 1, page_size: 12 }),
    );
  });

  it('paginates the applied search without silently applying an unfinished filter draft', () => {
    page.search = 'applied tram';
    api.listWishlist.mockReturnValueOnce(
      of({ items: [exactWish], page: 1, page_size: 12, total: 18 }),
    );
    page.applyFilters();
    page.search = 'unfinished bus';
    api.listWishlist.mockReturnValueOnce(
      of({ items: [exactWish], page: 2, page_size: 12, total: 18 }),
    );
    page.goToPage(2);
    expect(api.listWishlist).toHaveBeenLastCalledWith(
      expect.objectContaining({ q: 'applied tram', page: 2, page_size: 12 }),
    );
    expect(page.search).toBe('unfinished bus');
  });

  it('returns to the last available server page when a mutation empties the former final page', () => {
    api.listWishlist.mockReturnValueOnce(
      of({ items: [exactWish], page: 1, page_size: 12, total: 13 }),
    );
    page.load();
    api.listWishlist.mockReturnValueOnce(
      of({ items: [exactWish], page: 2, page_size: 12, total: 13 }),
    );
    page.goToPage(2);
    api.listWishlist
      .mockReturnValueOnce(of({ items: [], page: 2, page_size: 12, total: 12 }))
      .mockReturnValueOnce(of({ items: [wishlistItem], page: 1, page_size: 12, total: 12 }));
    page.load();
    expect(page.page()).toBe(1);
    expect(page.pageCount()).toBe(1);
    expect(page.items()).toEqual([wishlistItem]);
    expect(api.listWishlist).toHaveBeenLastCalledWith(
      expect.objectContaining({ page: 1, page_size: 12 }),
    );
  });
});
