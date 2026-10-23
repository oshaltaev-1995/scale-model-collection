import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Observable, Subject, of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AnalyticsRequest, AnalyticsResponse, AnalyticsService } from '../core/analytics.service';
import { CollectionService, CollectionSummary } from '../core/collection.service';
import { AnalyticsPage } from './analytics-page';

const defaultCollection: CollectionSummary = {
  id: 'collection-default',
  name: 'My Collection',
  description: null,
  is_default: true,
  slug: 'my-collection',
  created_at: '2026-08-29T10:00:00Z',
  updated_at: '2026-08-29T10:00:00Z',
  archived_at: null,
  item_count: 4,
  duplicate_count: 1,
};

const archivedCollection: CollectionSummary = {
  ...defaultCollection,
  id: 'collection-archived',
  name: 'Long archived shelf',
  is_default: false,
  slug: 'long-archived-shelf',
  archived_at: '2026-08-29T11:00:00Z',
};

const emptyDistribution = { values: [], unknown_count: 0, other_count: 0 };

function analyticsReport(
  input: Partial<Pick<AnalyticsResponse, 'scope' | 'filters' | 'recent_additions'>> = {},
): AnalyticsResponse {
  return {
    scope: input.scope ?? { kind: 'all', collection_id: null, collection_name: null },
    filters: input.filters ?? { period: 'year', valuation_scope: 'curated' },
    overview: {
      state: {
        curated: 4,
        duplicates: 1,
        sold: 1,
        exchanged: 0,
        gifted: 0,
        lost: 0,
        disposed: 0,
        archived: 1,
      },
      wishlist: { scope: 'user', active: 2, high_priority: 1, fulfilled: 1, dismissed: 0 },
    },
    recent_additions: input.recent_additions ?? [
      {
        id: 'item-recent',
        collection_id: defaultCollection.id,
        collection_name: defaultCollection.name,
        name: 'Recent model',
        holding_role: 'collection',
        created_at: '2026-08-29T12:00:00Z',
      },
    ],
    missing_metadata: {
      population_count: 5,
      missing_manufacturer: 1,
      missing_scale: 2,
      no_acquisition: 3,
      no_usable_photo: 4,
    },
    acquisitions: {
      recorded_count: 1,
      by_type: [{ key: 'purchase', count: 1 }],
      by_period: [{ period: '2026', count: 1 }],
      insufficient_date_count: 0,
      purchase_spending: [],
      purchase_spending_by_period: [],
      undated_purchase_spending: [],
      purchases_without_recorded_price: 0,
      sellers: emptyDistribution,
      sources: emptyDistribution,
    },
    dispositions: {
      recorded_count: 0,
      by_type: [],
      by_period: [],
      insufficient_date_count: 0,
      sale_proceeds: [],
      sale_proceeds_by_period: [],
      undated_sale_proceeds: [],
      sales_without_recorded_proceeds: 0,
    },
    composition: {
      manufacturers: emptyDistribution,
      prototype_brands: emptyDistribution,
      series: emptyDistribution,
      scales: emptyDistribution,
      vehicle_types: emptyDistribution,
      conditions: emptyDistribution,
      holding_roles: emptyDistribution,
      lifecycles: emptyDistribution,
      collections: [],
      categories: [],
    },
    valuations: {
      scope: 'curated',
      current: {
        totals: [],
        valued_item_count: 0,
        valued_items_by_currency: [],
        insufficient_date_current: [],
        insufficient_date_item_count: 0,
      },
      trend: [],
      trend_item_counts: [],
    },
    history: { custom_events_by_type: [] },
  };
}

interface AnalyticsHarness {
  report: () => AnalyticsResponse | null;
  reportLoading: () => boolean;
  reportError: () => string;
  collectionsLoading: () => boolean;
  collectionsError: () => string;
  scope: 'all' | 'collection';
  collectionId: string;
  period: 'month' | 'year';
  valuationScope: 'curated' | 'duplicates' | 'owned';
  load(input?: AnalyticsRequest): void;
  loadCollections(): void;
  retryReport(): void;
  retryCollections(): void;
}

describe('AnalyticsPage', () => {
  let fixture: ComponentFixture<AnalyticsPage>;
  let page: AnalyticsHarness;
  let analyticsApi: { summary: ReturnType<typeof vi.fn> };
  let collectionApi: { listCollections: ReturnType<typeof vi.fn> };

  async function createPage(
    summary: Observable<AnalyticsResponse> = of(analyticsReport()),
    collections: Observable<CollectionSummary[]> = of([defaultCollection, archivedCollection]),
  ): Promise<void> {
    analyticsApi.summary.mockReturnValue(summary);
    collectionApi.listCollections.mockReturnValue(collections);
    await TestBed.configureTestingModule({
      imports: [AnalyticsPage],
      providers: [
        provideRouter([]),
        { provide: AnalyticsService, useValue: analyticsApi },
        { provide: CollectionService, useValue: collectionApi },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(AnalyticsPage);
    page = fixture.componentInstance as unknown as AnalyticsHarness;
    fixture.detectChanges();
  }

  beforeEach(() => {
    analyticsApi = { summary: vi.fn() };
    collectionApi = { listCollections: vi.fn() };
  });

  afterEach(() => vi.restoreAllMocks());

  it('renders independent initial loading and the successful completion metrics', async () => {
    const summary = new Subject<AnalyticsResponse>();
    const collections = new Subject<CollectionSummary[]>();
    await createPage(summary, collections);

    expect(page.reportLoading()).toBe(true);
    expect(page.collectionsLoading()).toBe(true);
    expect(fixture.nativeElement.textContent).toContain('Loading analytics…');
    expect(fixture.nativeElement.textContent).toContain('Loading collections…');

    collections.next([defaultCollection, archivedCollection]);
    collections.complete();
    summary.next(analyticsReport());
    summary.complete();
    fixture.detectChanges();

    expect(page.reportLoading()).toBe(false);
    expect(page.collectionsLoading()).toBe(false);
    expect(fixture.nativeElement.textContent).toContain('Recent model');
    expect(fixture.nativeElement.textContent).toContain('Missing manufacturer');
    expect(fixture.nativeElement.textContent).toContain('No usable photo');
    expect(fixture.nativeElement.textContent).toContain('Recorded scale-model manufacturers');
    expect(fixture.nativeElement.textContent).toContain('Personal series labels');
    expect(fixture.nativeElement.textContent).toContain('linked Catalogue identities');
  });

  it('retries report and Collection-list failures independently', async () => {
    analyticsApi.summary
      .mockReturnValueOnce(throwError(() => new Error('report failed')))
      .mockReturnValueOnce(of(analyticsReport()));
    collectionApi.listCollections
      .mockReturnValueOnce(throwError(() => new Error('collections failed')))
      .mockReturnValueOnce(of([defaultCollection, archivedCollection]));
    await createPage();

    expect(page.reportError()).toContain('Could not load analytics');
    expect(page.collectionsError()).toContain('Could not load collection choices');
    page.retryCollections();
    page.retryReport();
    fixture.detectChanges();

    expect(collectionApi.listCollections).toHaveBeenCalledTimes(2);
    expect(analyticsApi.summary).toHaveBeenCalledTimes(2);
    expect(page.collectionsError()).toBe('');
    expect(page.reportError()).toBe('');
    expect(page.report()?.recent_additions[0].name).toBe('Recent model');
  });

  it('allows only the latest request success, error, and finalize to publish', async () => {
    await createPage();
    const oldRequest = new Subject<AnalyticsResponse>();
    const newRequest = new Subject<AnalyticsResponse>();
    analyticsApi.summary
      .mockReturnValueOnce(oldRequest.asObservable())
      .mockReturnValueOnce(newRequest.asObservable());

    page.period = 'month';
    page.load();
    page.valuationScope = 'owned';
    page.load();
    expect(page.reportLoading()).toBe(true);
    expect(page.report()).toBeNull();

    oldRequest.next(analyticsReport({ filters: { period: 'month', valuation_scope: 'curated' } }));
    oldRequest.error(new Error('stale failure'));
    expect(page.reportLoading()).toBe(true);
    expect(page.reportError()).toBe('');

    const latest = analyticsReport({ filters: { period: 'month', valuation_scope: 'owned' } });
    newRequest.next(latest);
    newRequest.complete();
    expect(page.reportLoading()).toBe(false);
    expect(page.report()).toEqual(latest);
  });

  it('uses applied response labels and never presents an old report during a failed refresh', async () => {
    await createPage();
    page.period = 'month';
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Yearly');
    expect(fixture.nativeElement.textContent).not.toContain('Monthly');

    analyticsApi.summary.mockReturnValueOnce(throwError(() => new Error('new request failed')));
    page.load();
    fixture.detectChanges();
    expect(page.report()).toBeNull();
    expect(fixture.nativeElement.textContent).not.toContain('Recent model');
    expect(fixture.nativeElement.textContent).toContain('Could not load analytics');
  });

  it('marks archived choices and explains selected-Collection Wishlist scope', async () => {
    const selected = analyticsReport({
      scope: {
        kind: 'collection',
        collection_id: archivedCollection.id,
        collection_name: archivedCollection.name,
      },
    });
    selected.overview.wishlist.scope = 'target_collection';
    await createPage(of(selected));
    page.scope = 'collection';
    page.collectionId = archivedCollection.id;
    analyticsApi.summary.mockReturnValueOnce(of(selected));
    page.load();
    fixture.detectChanges();

    const options = [...fixture.nativeElement.querySelectorAll('option')].map(
      (option: HTMLOptionElement) => option.textContent,
    );
    expect(options.some((label) => label?.includes('Long archived shelf — Archived'))).toBe(true);
    (
      fixture.nativeElement.querySelector(
        'button[aria-label="About Wishlist analytics"]',
      ) as HTMLButtonElement
    ).click();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain(
      'Wishlist entries whose preferred target is this Collection',
    );
  });

  it('renders top-eight, unknown, and hidden-value counts without claiming exhaustiveness', async () => {
    const report = analyticsReport();
    report.composition.manufacturers = {
      values: Array.from({ length: 10 }, (_, index) => ({
        key: `Maker ${index + 1}`,
        count: 1,
      })),
      unknown_count: 3,
      other_count: 2,
    };
    await createPage(of(report));
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Top 8');
    expect(fixture.nativeElement.textContent).toContain('3 unknown');
    expect(fixture.nativeElement.textContent).toContain('4 items across other recorded values');
    expect(fixture.nativeElement.textContent).not.toContain('Maker 9');
  });

  it('renders a finite useful empty-account state', async () => {
    const empty = analyticsReport({ recent_additions: [] });
    empty.overview.state = {
      curated: 0,
      duplicates: 0,
      sold: 0,
      exchanged: 0,
      gifted: 0,
      lost: 0,
      disposed: 0,
      archived: 0,
    };
    empty.missing_metadata = {
      population_count: 0,
      missing_manufacturer: 0,
      missing_scale: 0,
      no_acquisition: 0,
      no_usable_photo: 0,
    };
    empty.acquisitions.by_period = [];
    await createPage(of(empty));
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('No current items added yet');
    expect(fixture.nativeElement.textContent).not.toContain('NaN');
    expect(fixture.nativeElement.querySelector('[role="alert"]')).toBeNull();
  });
});
