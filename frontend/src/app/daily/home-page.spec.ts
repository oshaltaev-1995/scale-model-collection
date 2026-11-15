import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Subject, of } from 'rxjs';
import { vi } from 'vitest';

import {
  CollectionItem,
  CollectionService,
  CollectionSummary,
  PersonalSearchPage,
  PersonalSearchResult,
} from '../core/collection.service';
import { HomePage } from './home-page';
import { AuthService } from '../core/auth.service';
import { CatalogueService } from '../core/catalogue.service';
import { FeedService } from '../core/feed.service';
import { OnboardingService } from '../core/onboarding.service';

const defaultCollection: CollectionSummary = {
  id: 'collection-a',
  name: 'My Collection',
  description: null,
  is_default: true,
  slug: 'my-collection',
  archived_at: null,
  item_count: 13,
  duplicate_count: 0,
  created_at: '2026-08-28T10:00:00Z',
  updated_at: '2026-08-28T10:00:00Z',
};

function searchResult(id: string, name: string): PersonalSearchResult {
  return {
    id,
    collection_id: defaultCollection.id,
    catalogue_item_id: null,
    collection_name: defaultCollection.name,
    name,
    model_manufacturer: 'Example Works',
    model_number: null,
    article_number: null,
    scale: '1:43',
    holding_role: 'collection',
    lifecycle_status: 'owned',
    archived_at: null,
    primary_thumbnail_url: null,
    primary_thumbnail_expires_at: null,
    display_image: null,
    display_delivery_state: 'none',
    personal_media_state: 'none',
    personal_media_summary: { ready_count: 0, processing_count: 0, failed_count: 0 },
  };
}

function searchPage(
  items: PersonalSearchResult[],
  page = 1,
  total = items.length,
): PersonalSearchPage {
  return { items, page, page_size: 12, total };
}

function imageResult(id: string, url: string, urlExpiresAt: string): PersonalSearchResult {
  return {
    ...searchResult(id, 'Shared Home result'),
    catalogue_item_id: 'catalogue-a',
    display_image: {
      source: 'catalogue',
      media_id: 'catalogue-media-a',
      content_kind: 'prototype_illustration',
      url,
      url_expires_at: urlExpiresAt,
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
}

interface HomeHarness {
  collectionsLoading: () => boolean;
  collectionsError: () => string;
  results: () => PersonalSearchResult[];
  searchLoading: () => boolean;
  searchError: () => string;
  total: () => number;
  page: () => number;
  query: string;
  appliedQuery: string;
  selectedTagIds: string[];
  appliedTagIds: string[];
  applySearch(): void;
  clearSearch(): void;
  loadSearch(): void;
  loadDashboard(): void;
  setTagFilter(id: string, checked: boolean): void;
  clearTagFilters(): void;
  previousSearchPage(): void;
  nextSearchPage(): void;
  loadCollections(): void;
}

describe('HomePage personal search', () => {
  let fixture: ComponentFixture<HomePage>;
  let page: HomeHarness;
  let api: {
    listCollections: ReturnType<typeof vi.fn>;
    personalSearch: ReturnType<typeof vi.fn>;
    listTags: ReturnType<typeof vi.fn>;
    getItem: ReturnType<typeof vi.fn>;
  };
  let onboarding: {
    loadState: ReturnType<typeof vi.fn>;
    dismiss: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    api = {
      listCollections: vi.fn(() => of([defaultCollection])),
      personalSearch: vi.fn(() => of(searchPage([searchResult('item-1', 'First result')], 1, 13))),
      listTags: vi.fn(() =>
        of([
          {
            id: 'tag-a',
            name: 'Favourite',
            created_at: '2026-08-28T10:00:00Z',
            updated_at: '2026-08-28T10:00:00Z',
            usage_count: 2,
          },
        ]),
      ),
      getItem: vi.fn((id: string) =>
        of({
          ...searchResult(id, 'Refreshed result'),
          display_image: null,
          display_delivery_state: 'none',
        }),
      ),
    };
    onboarding = { loadState: vi.fn(() => of({ outcome: 'completed' })), dismiss: vi.fn() };
    await TestBed.configureTestingModule({
      imports: [HomePage],
      providers: [
        provideRouter([]),
        { provide: CollectionService, useValue: api },
        {
          provide: CatalogueService,
          useValue: {
            listProgress: vi.fn(() => of({ items: [] })),
            listItems: vi.fn(() => of({ items: [], page: 1, page_size: 6, total: 0 })),
          },
        },
        {
          provide: FeedService,
          useValue: { list: vi.fn(() => of({ items: [], next_cursor: null })) },
        },
        { provide: AuthService, useValue: { user: () => ({ id: 'collector-a' }) } },
        {
          provide: OnboardingService,
          useValue: onboarding,
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(HomePage);
    page = fixture.componentInstance as unknown as HomeHarness;
    fixture.detectChanges();
  });

  afterEach(() => vi.restoreAllMocks());

  it('keeps the first four recent additions visible and reveals the rest without another request', () => {
    const items = Array.from({ length: 6 }, (_, index) =>
      searchResult(`recent-${index}`, `Model ${index + 1}`),
    );
    api.personalSearch.mockReturnValue(of(searchPage(items)));
    fixture.destroy();
    fixture = TestBed.createComponent(HomePage);
    fixture.detectChanges();
    expect(api.personalSearch).toHaveBeenCalledWith({ page: 1, page_size: 8, sort: 'created' });
    const root = fixture.nativeElement as HTMLElement;
    const disclosure = root.querySelector<HTMLButtonElement>('[aria-controls="home-recent-list"]');
    expect(root.querySelectorAll('#home-recent-list a')).toHaveLength(4);
    expect(disclosure?.getAttribute('aria-expanded')).toBe('false');
    const calls = api.personalSearch.mock.calls.length;
    disclosure?.click();
    fixture.detectChanges();
    expect(root.querySelectorAll('#home-recent-list a')).toHaveLength(6);
    expect(disclosure?.getAttribute('aria-expanded')).toBe('true');
    expect(api.personalSearch).toHaveBeenCalledTimes(calls);
  });

  it('reaches results after the first twelve and preserves collection context', () => {
    api.personalSearch.mockReturnValueOnce(
      of(searchPage([searchResult('item-13', 'Thirteenth result')], 2, 13)),
    );
    page.nextSearchPage();
    fixture.detectChanges();

    expect(api.personalSearch).toHaveBeenLastCalledWith({ q: '', page: 2, page_size: 12 });
    expect(page.page()).toBe(2);
    expect(page.total()).toBe(13);
    expect(fixture.nativeElement.textContent).toContain('Thirteenth result');
    expect(fixture.nativeElement.textContent).toContain('My Collection');

    api.personalSearch.mockReturnValueOnce(
      of(searchPage([searchResult('item-1', 'First result')], 1, 13)),
    );
    page.previousSearchPage();
    expect(page.page()).toBe(1);
  });

  it('resets a new query to page one and supports clear search', () => {
    api.personalSearch.mockClear();
    page.query = '  locomotive  ';
    page.applySearch();
    expect(api.personalSearch).toHaveBeenLastCalledWith({
      q: 'locomotive',
      page: 1,
      page_size: 12,
    });
    expect(page.appliedQuery).toBe('locomotive');

    page.clearSearch();
    expect(page.query).toBe('');
    expect(page.appliedQuery).toBe('');
    expect(api.personalSearch).toHaveBeenLastCalledWith({ q: '', page: 1, page_size: 12 });
  });

  it('shapes owner-wide multi-Tag filtering and clears it independently', () => {
    page.setTagFilter('tag-a', true);
    page.setTagFilter('tag-b', true);
    page.applySearch();
    expect(api.personalSearch).toHaveBeenLastCalledWith({
      q: '',
      tag_ids: ['tag-a', 'tag-b'],
      page: 1,
      page_size: 12,
    });
    page.clearTagFilters();
    expect(page.selectedTagIds).toEqual([]);
    expect(page.appliedTagIds).toEqual([]);
    expect(api.personalSearch).toHaveBeenLastCalledWith({ q: '', page: 1, page_size: 12 });
  });

  it('allows only the latest search response, failure, and finalize to publish', () => {
    const oldRequest = new Subject<PersonalSearchPage>();
    const newRequest = new Subject<PersonalSearchPage>();
    api.personalSearch
      .mockReturnValueOnce(oldRequest.asObservable())
      .mockReturnValueOnce(newRequest.asObservable());

    page.query = 'old';
    page.applySearch();
    page.query = 'new';
    page.applySearch();
    expect(page.searchLoading()).toBe(true);

    newRequest.next(searchPage([searchResult('new', 'Newest result')], 1, 1));
    newRequest.complete();
    oldRequest.next(searchPage([searchResult('old', 'Stale result')], 1, 1));
    oldRequest.error(new Error('stale failure'));

    expect(page.searchLoading()).toBe(false);
    expect(page.searchError()).toBe('');
    expect(page.results().map((item) => item.name)).toEqual(['Newest result']);
  });

  it('shows the Catalogue source and refreshes an expired search thumbnail once', () => {
    const result: PersonalSearchResult = {
      ...searchResult('catalogue-result', 'Catalogue fallback'),
      catalogue_item_id: 'catalogue-a',
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-media-a',
        content_kind: 'prototype_illustration',
        url: '/expired-catalogue.webp',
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
      ...result,
      display_image: { ...result.display_image!, url: '/fresh-catalogue.webp' },
    };
    api.personalSearch.mockReturnValueOnce(of(searchPage([result], 1, 1)));
    api.getItem.mockReturnValueOnce(of(refreshed));
    page.loadSearch();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).not.toContain('Catalogue illustration');
    expect(fixture.nativeElement.querySelector('.owner-image-source')).toBeNull();

    (fixture.nativeElement.querySelector('.result img') as HTMLImageElement).dispatchEvent(
      new Event('error'),
    );
    fixture.detectChanges();
    expect(api.getItem).toHaveBeenCalledWith('catalogue-result', 'thumbnail');
    expect(
      (fixture.nativeElement.querySelector('.result img') as HTMLImageElement).getAttribute('src'),
    ).toBe('/fresh-catalogue.webp');
  });

  it('keeps ordinary OMA artwork quiet and shows only an explicitly required credit', () => {
    const credited: PersonalSearchResult = {
      ...searchResult('credited-home-item', 'Credited model'),
      catalogue_item_id: 'catalogue-a',
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-media-credit',
        content_kind: 'prototype_illustration',
        url: '/credited-home.webp',
        url_expires_at: '2026-10-29T20:00:00Z',
        media_type: 'image/webp',
        width: 320,
        height: 240,
        alt_text: 'Credited Catalogue illustration',
        public_attribution: 'Artwork © Named Artist',
        attribution_required: true,
        is_primary: null,
      },
      display_delivery_state: 'ready',
    };
    api.personalSearch.mockReturnValue(of(searchPage([credited], 1, 1)));
    fixture.destroy();
    fixture = TestBed.createComponent(HomePage);
    page = fixture.componentInstance as unknown as HomeHarness;
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Artwork © Named Artist');
    expect(fixture.nativeElement.textContent).not.toContain('Catalogue illustration');
    expect(fixture.nativeElement.textContent).not.toContain('rights_basis');
  });

  it('distinguishes known delivery failure from a genuinely absent image', () => {
    const unavailable: PersonalSearchResult = {
      ...searchResult('unavailable-home-item', 'Unavailable model'),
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
        alt_text: 'Unavailable Catalogue illustration',
        public_attribution: null,
        attribution_required: false,
        is_primary: null,
      },
      display_delivery_state: 'unavailable',
    };
    api.personalSearch.mockReturnValue(
      of(searchPage([unavailable, searchResult('empty', 'Empty')], 1, 2)),
    );
    fixture.destroy();
    fixture = TestBed.createComponent(HomePage);
    page = fixture.componentInstance as unknown as HomeHarness;
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Image unavailable');
    expect(fixture.nativeElement.querySelector('[aria-label="Image unavailable"]')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('[aria-label="No photo"]')).not.toBeNull();
  });

  it('shares one recovery across duplicate Home occurrences and updates both on success', () => {
    const duplicated: PersonalSearchResult = {
      ...searchResult('shared-result', 'Shared Home result'),
      catalogue_item_id: 'catalogue-a',
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-media-a',
        content_kind: 'prototype_illustration',
        url: '/shared-expired.webp',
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
    const refreshed: PersonalSearchResult = {
      ...duplicated,
      display_image: {
        ...duplicated.display_image!,
        url: '/shared-fresh.webp',
        url_expires_at: '2026-10-29T19:00:00Z',
      },
    };
    const recovery = new Subject<CollectionItem>();
    api.personalSearch.mockReturnValue(of(searchPage([duplicated], 1, 1)));
    api.getItem.mockReturnValueOnce(recovery.asObservable());
    fixture.destroy();
    fixture = TestBed.createComponent(HomePage);
    page = fixture.componentInstance as unknown as HomeHarness;
    fixture.detectChanges();
    const failedImages = fixture.nativeElement.querySelectorAll(
      'img[src="/shared-expired.webp"]',
    ) as NodeListOf<HTMLImageElement>;
    expect(failedImages).toHaveLength(2);
    failedImages[0].dispatchEvent(new Event('error'));
    failedImages[1].dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(api.getItem).toHaveBeenCalledTimes(1);
    recovery.next(refreshed as unknown as CollectionItem);
    recovery.complete();
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelectorAll('img[src="/shared-fresh.webp"]')).toHaveLength(2);
  });

  it('keeps a refreshed Search image visible when an older shared recovery fails', () => {
    const stale = imageResult('search-refresh-race', '/stale-shared.webp', '2026-10-29T18:00:00Z');
    const freshSearch = imageResult(
      'search-refresh-race',
      '/fresh-search.webp',
      '2026-10-29T19:00:00Z',
    );
    const recovery = new Subject<CollectionItem>();
    api.personalSearch.mockReturnValue(of(searchPage([stale], 1, 1)));
    api.getItem.mockReturnValueOnce(recovery.asObservable());
    fixture.destroy();
    fixture = TestBed.createComponent(HomePage);
    page = fixture.componentInstance as unknown as HomeHarness;
    fixture.detectChanges();

    const staleRecent = fixture.nativeElement.querySelector(
      '.home-card-list img[src="/stale-shared.webp"]',
    ) as HTMLImageElement;
    staleRecent.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(api.getItem).toHaveBeenCalledTimes(1);

    api.personalSearch.mockReturnValueOnce(of(searchPage([freshSearch], 1, 1)));
    page.loadSearch();
    fixture.detectChanges();
    expect(
      fixture.nativeElement.querySelector('.result img[src="/fresh-search.webp"]'),
    ).not.toBeNull();

    recovery.error(new Error('stale recovery failed'));
    fixture.detectChanges();

    expect(
      fixture.nativeElement.querySelector('.home-card-list .image-unavailable'),
    ).not.toBeNull();
    expect(
      fixture.nativeElement.querySelector('.result img[src="/fresh-search.webp"]'),
    ).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.result .image-unavailable')).toBeNull();
  });

  it('keeps a refreshed Recent image visible when an older shared recovery fails', () => {
    const stale = imageResult(
      'recent-refresh-race',
      '/stale-recent-shared.webp',
      '2026-10-29T18:00:00Z',
    );
    const freshRecent = imageResult(
      'recent-refresh-race',
      '/fresh-recent.webp',
      '2026-10-29T19:00:00Z',
    );
    const recovery = new Subject<CollectionItem>();
    api.personalSearch.mockReturnValue(of(searchPage([stale], 1, 1)));
    api.getItem.mockReturnValueOnce(recovery.asObservable());
    fixture.destroy();
    fixture = TestBed.createComponent(HomePage);
    page = fixture.componentInstance as unknown as HomeHarness;
    fixture.detectChanges();

    const staleSearch = fixture.nativeElement.querySelector(
      '.result img[src="/stale-recent-shared.webp"]',
    ) as HTMLImageElement;
    staleSearch.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    api.personalSearch.mockReturnValueOnce(of(searchPage([freshRecent], 1, 1)));
    page.loadDashboard();
    fixture.detectChanges();
    expect(
      fixture.nativeElement.querySelector('.home-card-list img[src="/fresh-recent.webp"]'),
    ).not.toBeNull();

    recovery.error(new Error('stale recovery failed'));
    fixture.detectChanges();

    expect(api.getItem).toHaveBeenCalledTimes(1);
    expect(
      fixture.nativeElement.querySelector('.home-card-list img[src="/fresh-recent.webp"]'),
    ).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.home-card-list .image-unavailable')).toBeNull();
    expect(fixture.nativeElement.querySelector('.result .image-unavailable')).not.toBeNull();
  });

  it('does not let a failed renewed Recent image hide an independently refreshed Search image', () => {
    const stale = imageResult(
      'late-success-race',
      '/late-success-stale.webp',
      '2026-10-29T18:00:00Z',
    );
    const freshSearch = imageResult(
      'late-success-race',
      '/late-success-search.webp',
      '2026-10-29T19:00:00Z',
    );
    const renewed = imageResult(
      'late-success-race',
      '/late-success-recent.webp',
      '2026-10-29T19:05:00Z',
    );
    const recovery = new Subject<CollectionItem>();
    api.personalSearch.mockReturnValue(of(searchPage([stale], 1, 1)));
    api.getItem.mockReturnValueOnce(recovery.asObservable());
    fixture.destroy();
    fixture = TestBed.createComponent(HomePage);
    page = fixture.componentInstance as unknown as HomeHarness;
    fixture.detectChanges();

    const staleRecent = fixture.nativeElement.querySelector(
      '.home-card-list img[src="/late-success-stale.webp"]',
    ) as HTMLImageElement;
    staleRecent.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    api.personalSearch.mockReturnValueOnce(of(searchPage([freshSearch], 1, 1)));
    page.loadSearch();
    fixture.detectChanges();
    recovery.next(renewed as unknown as CollectionItem);
    recovery.complete();
    fixture.detectChanges();

    const renewedRecent = fixture.nativeElement.querySelector(
      '.home-card-list img[src="/late-success-recent.webp"]',
    ) as HTMLImageElement;
    renewedRecent.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(api.getItem).toHaveBeenCalledTimes(1);
    expect(
      fixture.nativeElement.querySelector('.home-card-list .image-unavailable'),
    ).not.toBeNull();
    expect(
      fixture.nativeElement.querySelector('.result img[src="/late-success-search.webp"]'),
    ).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.result .image-unavailable')).toBeNull();
  });

  it('marks both still-current duplicate occurrences unavailable after one shared failure', () => {
    const duplicated = imageResult(
      'shared-error-result',
      '/shared-error.webp',
      '2026-10-29T18:00:00Z',
    );
    const recovery = new Subject<CollectionItem>();
    api.personalSearch.mockReturnValue(of(searchPage([duplicated], 1, 1)));
    api.getItem.mockReturnValueOnce(recovery.asObservable());
    fixture.destroy();
    fixture = TestBed.createComponent(HomePage);
    page = fixture.componentInstance as unknown as HomeHarness;
    fixture.detectChanges();

    const failedImage = fixture.nativeElement.querySelector(
      '.home-card-list img[src="/shared-error.webp"]',
    ) as HTMLImageElement;
    failedImage.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    recovery.error(new Error('shared recovery failed'));
    fixture.detectChanges();

    expect(api.getItem).toHaveBeenCalledTimes(1);
    expect(fixture.nativeElement.querySelectorAll('[aria-label="Image unavailable"]')).toHaveLength(
      2,
    );
  });

  it('bounds one automatic recovery across duplicate Home occurrences after grant renewal', () => {
    const duplicated: PersonalSearchResult = {
      ...searchResult('bounded-home-result', 'Bounded Home result'),
      catalogue_item_id: 'catalogue-a',
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-media-a',
        content_kind: 'prototype_illustration',
        url: '/bounded-home-expired.webp',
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
    const renewed: PersonalSearchResult = {
      ...duplicated,
      display_image: {
        ...duplicated.display_image!,
        url: '/bounded-home-renewed.webp',
        url_expires_at: '2026-10-29T19:00:00Z',
      },
    };
    const secondOccurrence: PersonalSearchResult = {
      ...duplicated,
      display_image: {
        ...duplicated.display_image!,
        url: '/bounded-home-other-transport.webp',
        url_expires_at: '2026-10-29T18:05:00Z',
      },
    };
    api.personalSearch
      .mockReturnValueOnce(of(searchPage([duplicated], 1, 1)))
      .mockReturnValueOnce(of(searchPage([secondOccurrence], 1, 1)));
    api.getItem.mockReturnValueOnce(of(renewed as unknown as CollectionItem));
    fixture.destroy();
    fixture = TestBed.createComponent(HomePage);
    page = fixture.componentInstance as unknown as HomeHarness;
    fixture.detectChanges();

    const initialImage = fixture.nativeElement.querySelector(
      'img[src="/bounded-home-expired.webp"]',
    ) as HTMLImageElement;
    expect(initialImage).not.toBeNull();
    expect(
      fixture.nativeElement.querySelector('img[src="/bounded-home-other-transport.webp"]'),
    ).not.toBeNull();
    initialImage.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    const renewedImages = fixture.nativeElement.querySelectorAll(
      'img[src="/bounded-home-renewed.webp"]',
    ) as NodeListOf<HTMLImageElement>;
    expect(renewedImages).toHaveLength(2);
    renewedImages[0].dispatchEvent(new Event('error'));
    renewedImages[1].dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(api.getItem).toHaveBeenCalledTimes(1);
    expect(fixture.nativeElement.querySelectorAll('[aria-label="Image unavailable"]')).toHaveLength(
      2,
    );
  });

  it('renders loading, recoverable error, empty, and result-count states', () => {
    const pending = new Subject<PersonalSearchPage>();
    api.personalSearch.mockReturnValueOnce(pending.asObservable());
    page.query = 'failure';
    page.applySearch();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Searching items…');

    pending.error(new Error('synthetic failure'));
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="alert"]').textContent).toContain('Retry');

    api.personalSearch.mockReturnValueOnce(of(searchPage([], 1, 0)));
    page.loadSearch();
    fixture.detectChanges();
    expect(page.searchError()).toBe('');
    expect(fixture.nativeElement.textContent).toContain('No matching items in your collections.');
    expect(fixture.nativeElement.textContent).toContain('Results: 0');
  });

  it('does not present the default Collection count before loading settles and offers Retry', () => {
    const pending = new Subject<CollectionSummary[]>();
    api.listCollections.mockReturnValueOnce(pending.asObservable());
    fixture.destroy();
    fixture = TestBed.createComponent(HomePage);
    page = fixture.componentInstance as unknown as HomeHarness;
    fixture.detectChanges();

    expect(page.collectionsLoading()).toBe(true);
    expect(fixture.nativeElement.textContent).toContain('Loading default collection…');
    expect(fixture.nativeElement.textContent).not.toContain('Collection: 13');

    api.listCollections.mockReturnValueOnce(of([defaultCollection]));
    pending.error(new Error('offline'));
    fixture.detectChanges();
    expect(page.collectionsError()).toBe('Could not load collections.');
    expect(
      fixture.nativeElement.querySelector('.collection-summary [role="alert"]'),
    ).not.toBeNull();

    page.loadCollections();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.collection-stats').textContent).toContain('13');
    expect(fixture.nativeElement.querySelector('.collection-stats').textContent).toContain(
      'Collection',
    );
  });

  it('keeps an empty collector on Home and offers an optional account-backed introduction', () => {
    api.listCollections.mockReturnValueOnce(
      of([{ ...defaultCollection, item_count: 0, duplicate_count: 0 }]),
    );
    onboarding.loadState.mockReturnValueOnce(of(null));
    fixture.destroy();
    fixture = TestBed.createComponent(HomePage);
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('New to OMA VERSTAS?');
    expect(fixture.nativeElement.querySelector('a[href="/getting-started"]')).not.toBeNull();
    expect(onboarding.loadState).toHaveBeenCalledWith('collector-a');
  });
});
