import { Location } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { provideLocationMocks } from '@angular/common/testing';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { NavigationEnd, provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { filter, firstValueFrom, Observable, of, Subject, take, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AnalyticsRequest, AnalyticsResponse, AnalyticsService } from '../core/analytics.service';
import { CollectionService, CollectionSummary } from '../core/collection.service';
import { AnalyticsPage } from './analytics-page';

const COLLECTION_A = '00000000-0000-4000-8000-000000000001';
const COLLECTION_B = '00000000-0000-4000-8000-000000000002';
const FOREIGN_COLLECTION = '00000000-0000-4000-8000-000000000003';

const defaultCollection: CollectionSummary = {
  id: COLLECTION_A,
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
  id: COLLECTION_B,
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

@Component({ template: '<p>Left Analytics</p>' })
class OtherPage {}

interface AnalyticsHarness {
  report: () => AnalyticsResponse | null;
  reportLoading: () => boolean;
  reportError: () => string;
  collectionsLoading: () => boolean;
  collectionsError: () => string;
  scopeRecoveryRequired: () => boolean;
  scopeChooserOpen: () => boolean;
  scope: 'all' | 'collection' | 'selected';
  collectionId: string;
  selectedCollectionIds: string[];
  period: 'month' | 'year';
  valuationScope: 'curated' | 'duplicates' | 'owned';
  applyDraft(): void;
  openScopeChooser(): void;
  cancelScopeChooser(): void;
  setSelectedDraftCollection(collectionId: string, checked: boolean): void;
  retryReport(): void;
  retryCollections(): void;
}

describe('AnalyticsPage', () => {
  let analyticsApi: { summary: ReturnType<typeof vi.fn> };
  let collectionApi: { listCollections: ReturnType<typeof vi.fn> };

  async function configure(
    summary: (request: AnalyticsRequest) => Observable<AnalyticsResponse> = () =>
      of(analyticsReport()),
    collections: () => Observable<CollectionSummary[]> = () =>
      of([defaultCollection, archivedCollection]),
  ): Promise<void> {
    analyticsApi.summary.mockImplementation(summary);
    collectionApi.listCollections.mockImplementation(collections);
    await TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'analytics', component: AnalyticsPage },
          { path: 'other', component: OtherPage },
        ]),
        provideLocationMocks(),
        { provide: AnalyticsService, useValue: analyticsApi },
        { provide: CollectionService, useValue: collectionApi },
      ],
    }).compileComponents();
    TestBed.inject(Router).setUpLocationChangeListener();
  }

  async function createHarness(
    initialUrl = '/analytics',
    summary?: (request: AnalyticsRequest) => Observable<AnalyticsResponse>,
    collections?: () => Observable<CollectionSummary[]>,
  ): Promise<RouterTestingHarness> {
    await configure(summary, collections);
    const harness = await RouterTestingHarness.create(initialUrl);
    harness.detectChanges();
    return harness;
  }

  function page(harness: RouterTestingHarness): AnalyticsHarness {
    return harness.routeDebugElement?.componentInstance as AnalyticsHarness;
  }

  async function waitForNavigation(action: () => void): Promise<void> {
    const router = TestBed.inject(Router);
    const complete = firstValueFrom(
      router.events.pipe(
        filter((event): event is NavigationEnd => event instanceof NavigationEnd),
        take(1),
      ),
    );
    action();
    await complete;
  }

  beforeEach(() => {
    analyticsApi = { summary: vi.fn() };
    collectionApi = { listCollections: vi.fn() };
  });

  afterEach(() => {
    vi.restoreAllMocks();
    TestBed.resetTestingModule();
  });

  it('loads the canonical All report and renders the existing report sections', async () => {
    const report = new Subject<AnalyticsResponse>();
    const collections = new Subject<CollectionSummary[]>();
    const harness = await createHarness(
      '/analytics',
      () => report,
      () => collections,
    );

    expect(page(harness).reportLoading()).toBe(true);
    expect(page(harness).collectionsLoading()).toBe(true);
    expect(harness.routeNativeElement?.textContent).toContain('Loading analytics…');
    expect(TestBed.inject(Location).path()).toBe(
      '/analytics?scope=all&period=year&valuation_scope=curated',
    );

    collections.next([defaultCollection, archivedCollection]);
    collections.complete();
    report.next(analyticsReport());
    report.complete();
    harness.detectChanges();

    expect(harness.routeNativeElement?.textContent).toContain('Recent model');
    expect(harness.routeNativeElement?.textContent).toContain('Missing manufacturer');
    expect(harness.routeNativeElement?.textContent).toContain('Personal series labels');
  });

  it('loads a selected deep link first, normalizes IDs, and never flashes an All request', async () => {
    const selected = analyticsReport({
      scope: {
        kind: 'selected',
        collection_id: null,
        collection_name: null,
        collections: [
          { id: COLLECTION_A, name: 'My Collection' },
          { id: COLLECTION_B, name: 'Long archived shelf' },
        ],
      },
      filters: { period: 'month', valuation_scope: 'owned' },
    });
    const harness = await createHarness(
      `/analytics?scope=selected&collection=${COLLECTION_B}&collection=${COLLECTION_A}` +
        `&collection=${COLLECTION_A}&period=month&valuation_scope=owned`,
      () => of(selected),
    );

    expect(analyticsApi.summary).toHaveBeenCalledTimes(1);
    expect(analyticsApi.summary).toHaveBeenCalledWith({
      scope: 'selected',
      collectionIds: [COLLECTION_A, COLLECTION_B],
      period: 'month',
      valuationScope: 'owned',
    });
    expect(TestBed.inject(Location).path()).toContain(
      `collection=${COLLECTION_A}&collection=${COLLECTION_B}`,
    );
    expect(harness.routeNativeElement?.textContent).toContain('2 collections selected');
  });

  it('keeps draft controls separate until Apply and Cancel restores applied state', async () => {
    const harness = await createHarness();
    const component = page(harness);
    component.period = 'month';
    component.valuationScope = 'duplicates';
    harness.detectChanges();
    expect(analyticsApi.summary).toHaveBeenCalledTimes(1);
    expect(harness.routeNativeElement?.textContent).toContain('Yearly');

    component.openScopeChooser();
    component.scope = 'selected';
    component.setSelectedDraftCollection(COLLECTION_A, true);
    component.cancelScopeChooser();
    expect(component.scope).toBe('all');
    expect(component.selectedCollectionIds).toEqual([]);

    component.period = 'month';
    component.valuationScope = 'duplicates';
    await waitForNavigation(() => component.applyDraft());
    harness.detectChanges();
    expect(analyticsApi.summary).toHaveBeenCalledTimes(2);
    expect(analyticsApi.summary).toHaveBeenLastCalledWith({
      scope: 'all',
      period: 'month',
      valuationScope: 'duplicates',
    });
  });

  it('preserves pending settings when the chooser opens and applies its scope draft', async () => {
    const harness = await createHarness();
    const component = page(harness);
    component.period = 'month';
    component.valuationScope = 'owned';

    component.openScopeChooser();
    expect(component.period).toBe('month');
    expect(component.valuationScope).toBe('owned');
    component.scope = 'selected';
    component.setSelectedDraftCollection(COLLECTION_A, true);
    component.setSelectedDraftCollection(COLLECTION_B, true);

    component.openScopeChooser();
    expect(component.period).toBe('month');
    expect(component.valuationScope).toBe('owned');
    expect(component.selectedCollectionIds).toEqual([COLLECTION_A, COLLECTION_B]);

    await waitForNavigation(() => component.applyDraft());
    harness.detectChanges();
    expect(analyticsApi.summary).toHaveBeenLastCalledWith({
      scope: 'selected',
      collectionIds: [COLLECTION_A, COLLECTION_B],
      period: 'month',
      valuationScope: 'owned',
    });
  });

  it('discards only chooser scope edits on Cancel, Close, and Escape', async () => {
    const harness = await createHarness();
    const component = page(harness);
    const appliedUrl = TestBed.inject(Location).path();
    component.period = 'month';
    component.valuationScope = 'duplicates';

    component.openScopeChooser();
    component.scope = 'selected';
    component.setSelectedDraftCollection(COLLECTION_A, true);
    component.cancelScopeChooser();
    expect(component.scope).toBe('all');
    expect(component.period).toBe('month');
    expect(component.valuationScope).toBe('duplicates');

    component.openScopeChooser();
    component.scope = 'collection';
    component.collectionId = COLLECTION_B;
    harness.detectChanges();
    harness.routeNativeElement
      ?.querySelector<HTMLButtonElement>('#analytics-scope-chooser header button')
      ?.click();
    harness.detectChanges();
    expect(component.scope).toBe('all');
    expect(component.period).toBe('month');
    expect(component.valuationScope).toBe('duplicates');

    component.openScopeChooser();
    component.scope = 'selected';
    component.setSelectedDraftCollection(COLLECTION_B, true);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    harness.detectChanges();
    expect(component.scopeChooserOpen()).toBe(false);
    expect(component.scope).toBe('all');
    expect(component.period).toBe('month');
    expect(component.valuationScope).toBe('duplicates');
    expect(TestBed.inject(Location).path()).toBe(appliedUrl);
    expect(analyticsApi.summary).toHaveBeenCalledTimes(1);
  });

  it('applies settings for a server-confirmed scope while Collection choices are pending or failed', async () => {
    const choices = new Subject<CollectionSummary[]>();
    const summary = vi.fn((request: AnalyticsRequest) =>
      of(
        analyticsReport({
          scope: {
            kind: 'selected',
            collection_id: null,
            collection_name: null,
            collections: [
              { id: COLLECTION_A, name: defaultCollection.name },
              { id: COLLECTION_B, name: archivedCollection.name },
            ],
          },
          filters: { period: request.period, valuation_scope: request.valuationScope },
        }),
      ),
    );
    const harness = await createHarness(
      `/analytics?scope=selected&collection=${COLLECTION_A}&collection=${COLLECTION_B}` +
        '&period=year&valuation_scope=curated',
      summary,
      () => choices,
    );
    const component = page(harness);

    component.period = 'month';
    component.valuationScope = 'owned';
    component.applyDraft();
    await vi.waitFor(() => expect(summary).toHaveBeenCalledTimes(2));
    expect(summary).toHaveBeenLastCalledWith({
      scope: 'selected',
      collectionIds: [COLLECTION_A, COLLECTION_B],
      period: 'month',
      valuationScope: 'owned',
    });

    choices.error(new Error('choices unavailable'));
    harness.detectChanges();
    expect(component.collectionsError()).toContain('Could not load collection choices');
    component.period = 'year';
    component.valuationScope = 'duplicates';
    component.applyDraft();
    await vi.waitFor(() => expect(summary).toHaveBeenCalledTimes(3));
    expect(summary).toHaveBeenLastCalledWith({
      scope: 'selected',
      collectionIds: [COLLECTION_A, COLLECTION_B],
      period: 'year',
      valuationScope: 'duplicates',
    });
  });

  it('applies settings for a confirmed single-Collection scope after choices fail', async () => {
    const summary = vi.fn((request: AnalyticsRequest) =>
      of(
        analyticsReport({
          scope: {
            kind: 'collection',
            collection_id: COLLECTION_A,
            collection_name: defaultCollection.name,
          },
          filters: { period: request.period, valuation_scope: request.valuationScope },
        }),
      ),
    );
    const harness = await createHarness(
      `/analytics?scope=collection&collection=${COLLECTION_A}` +
        '&period=year&valuation_scope=curated',
      summary,
      () => throwError(() => new Error('choices unavailable')),
    );
    const component = page(harness);
    component.period = 'month';
    component.valuationScope = 'owned';
    component.applyDraft();

    await vi.waitFor(() => expect(summary).toHaveBeenCalledTimes(2));
    expect(summary).toHaveBeenLastCalledWith({
      scope: 'collection',
      collectionId: COLLECTION_A,
      period: 'month',
      valuationScope: 'owned',
    });
    expect(component.collectionsError()).toContain('Could not load collection choices');
  });

  it('shows main-page validation when an unconfirmed scope cannot be validated', async () => {
    const pendingChoices = new Subject<CollectionSummary[]>();
    const harness = await createHarness(
      `/analytics?scope=selected&collection=${COLLECTION_A}&collection=${COLLECTION_B}` +
        '&period=year&valuation_scope=curated',
      () => throwError(() => new Error('temporary report failure')),
      () => pendingChoices,
    );
    const component = page(harness);
    component.period = 'month';
    component.applyDraft();
    harness.detectChanges();

    expect(analyticsApi.summary).toHaveBeenCalledTimes(1);
    const mainError = harness.routeNativeElement?.querySelector(
      '.analytics-filters [role="alert"]',
    );
    expect(mainError?.textContent).toContain('Collection choices are still loading');
    expect(component.scopeChooserOpen()).toBe(false);
  });

  it('keeps the applied selected count truthful with pending or partial choice metadata', async () => {
    const choices = new Subject<CollectionSummary[]>();
    const selected = analyticsReport({
      scope: {
        kind: 'selected',
        collection_id: null,
        collection_name: null,
        collections: [
          { id: COLLECTION_A, name: defaultCollection.name },
          { id: COLLECTION_B, name: archivedCollection.name },
        ],
      },
    });
    const harness = await createHarness(
      `/analytics?scope=selected&collection=${COLLECTION_A}&collection=${COLLECTION_B}` +
        '&period=year&valuation_scope=curated',
      () => of(selected),
      () => choices,
    );

    const summary = (): string | null =>
      harness.routeNativeElement?.querySelector('.scope-control strong')?.textContent?.trim() ??
      null;
    expect(summary()).toBe('2 collections selected');

    choices.next([defaultCollection]);
    harness.detectChanges();
    expect(summary()).toBe('2 collections selected');
  });

  it('rejects a new unconfirmed chooser selection with visible feedback', async () => {
    const harness = await createHarness();
    const component = page(harness);
    component.openScopeChooser();
    component.scope = 'selected';
    component.setSelectedDraftCollection(FOREIGN_COLLECTION, true);
    component.applyDraft();
    harness.detectChanges();

    expect(analyticsApi.summary).toHaveBeenCalledTimes(1);
    expect(component.scopeChooserOpen()).toBe(true);
    expect(
      harness.routeNativeElement?.querySelector('#analytics-scope-chooser [role="alert"]')
        ?.textContent,
    ).toContain('requested Analytics scope is invalid');
  });

  it('keeps a syntactically invalid scope rejected until explicit valid Apply', async () => {
    const invalidUrl = `/analytics?scope=all&collection=${COLLECTION_A}&period=year&valuation_scope=curated`;
    const harness = await createHarness(invalidUrl);
    const component = page(harness);
    expect(analyticsApi.summary).not.toHaveBeenCalled();
    expect(component.scopeRecoveryRequired()).toBe(true);
    expect(harness.routeNativeElement?.textContent).toContain(
      'requested Analytics scope is invalid',
    );
    expect(TestBed.inject(Location).path()).toBe(invalidUrl);

    component.retryReport();
    expect(analyticsApi.summary).not.toHaveBeenCalled();
    component.openScopeChooser();
    component.scope = 'selected';
    component.setSelectedDraftCollection(COLLECTION_A, true);
    await waitForNavigation(() => component.applyDraft());
    harness.detectChanges();

    expect(analyticsApi.summary).toHaveBeenCalledTimes(1);
    expect(analyticsApi.summary).toHaveBeenCalledWith({
      scope: 'selected',
      collectionIds: [COLLECTION_A],
      period: 'year',
      valuationScope: 'curated',
    });
  });

  it('does not let a late Collection-choice response authorize an invalid report', async () => {
    const choices = new Subject<CollectionSummary[]>();
    const harness = await createHarness(
      '/analytics?scope=selected&period=year&valuation_scope=curated',
      () => of(analyticsReport()),
      () => choices,
    );
    expect(page(harness).scopeRecoveryRequired()).toBe(true);
    choices.next([defaultCollection]);
    choices.complete();
    harness.detectChanges();
    expect(analyticsApi.summary).not.toHaveBeenCalled();
    expect(harness.routeNativeElement?.textContent).toContain(
      'requested Analytics scope is invalid',
    );
  });

  it('rejects malformed URLs and blocks a 51-choice draft without truncation', async () => {
    const choices = Array.from({ length: 51 }, (_, index) => ({
      ...defaultCollection,
      id: `10000000-0000-4000-8000-${String(index + 1).padStart(12, '0')}`,
      name: `Collection ${index + 1}`,
      is_default: index === 0,
    }));
    const harness = await createHarness(
      '/analytics?scope=selected&collection=not-a-uuid&period=year&valuation_scope=curated',
      () => of(analyticsReport()),
      () => of(choices),
    );
    expect(analyticsApi.summary).not.toHaveBeenCalled();
    expect(page(harness).scopeRecoveryRequired()).toBe(true);

    page(harness).openScopeChooser();
    page(harness).scope = 'selected';
    for (const collection of choices) {
      page(harness).setSelectedDraftCollection(collection.id, true);
    }
    harness.detectChanges();
    expect(harness.routeNativeElement?.textContent).toContain('51 / 50');
    expect(harness.routeNativeElement?.textContent).toContain('Choose no more than 50 Collections');
    const apply = [...(harness.routeNativeElement?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.trim() === 'Apply',
    ) as HTMLButtonElement;
    expect(apply.disabled).toBe(true);
    expect(analyticsApi.summary).not.toHaveBeenCalled();
  });

  it('does not reload an equivalent selected set whose duplicate order changes', async () => {
    const initial =
      `/analytics?scope=selected&collection=${COLLECTION_A}&collection=${COLLECTION_B}` +
      '&period=year&valuation_scope=curated';
    const harness = await createHarness(initial);
    expect(analyticsApi.summary).toHaveBeenCalledTimes(1);

    await harness.navigateByUrl(
      `/analytics?scope=selected&collection=${COLLECTION_B}&collection=${COLLECTION_A}` +
        `&collection=${COLLECTION_A}&period=year&valuation_scope=curated`,
      AnalyticsPage,
    );
    harness.detectChanges();
    expect(analyticsApi.summary).toHaveBeenCalledTimes(1);
    expect(TestBed.inject(Location).path()).toContain(
      `collection=${COLLECTION_A}&collection=${COLLECTION_B}`,
    );
  });

  it('keeps an unavailable set authoritative but sanitizes an explicit recovery draft', async () => {
    const unavailable = new HttpErrorResponse({ status: 404 });
    const selected = analyticsReport({
      scope: {
        kind: 'selected',
        collection_id: null,
        collection_name: null,
        collections: [{ id: COLLECTION_A, name: defaultCollection.name }],
      },
    });
    const summary = vi
      .fn()
      .mockReturnValueOnce(throwError(() => unavailable))
      .mockReturnValueOnce(of(selected));
    const harness = await createHarness(
      `/analytics?scope=selected&collection=${FOREIGN_COLLECTION}&period=year&valuation_scope=curated`,
      summary,
    );
    harness.detectChanges();
    expect(page(harness).scopeRecoveryRequired()).toBe(true);
    expect(harness.routeNativeElement?.textContent).toContain('scope is unavailable');
    expect(harness.routeNativeElement?.textContent).toContain('Choose Collections');
    expect(harness.routeNativeElement?.textContent).not.toContain('Try again');

    page(harness).openScopeChooser();
    expect(page(harness).selectedCollectionIds).toEqual([]);
    page(harness).setSelectedDraftCollection(COLLECTION_A, true);
    await waitForNavigation(() => page(harness).applyDraft());
    harness.detectChanges();

    expect(summary).toHaveBeenCalledTimes(2);
    expect(summary).toHaveBeenLastCalledWith({
      scope: 'selected',
      collectionIds: [COLLECTION_A],
      period: 'year',
      valuationScope: 'curated',
    });
    expect(page(harness).scopeRecoveryRequired()).toBe(false);
  });

  it('retries a transient failure with the exact applied request', async () => {
    const selected = analyticsReport({
      scope: {
        kind: 'selected',
        collection_id: null,
        collection_name: null,
        collections: [{ id: COLLECTION_A, name: 'My Collection' }],
      },
    });
    const summary = vi
      .fn()
      .mockReturnValueOnce(throwError(() => new Error('temporary')))
      .mockReturnValueOnce(of(selected));
    const request = `/analytics?scope=selected&collection=${COLLECTION_A}&period=year&valuation_scope=curated`;
    const harness = await createHarness(request, summary);
    expect(harness.routeNativeElement?.textContent).toContain('Could not load analytics');

    page(harness).retryReport();
    harness.detectChanges();
    expect(summary).toHaveBeenCalledTimes(2);
    expect(summary.mock.calls[0]).toEqual(summary.mock.calls[1]);
    expect(harness.routeNativeElement?.textContent).toContain('Recent model');
  });

  it('fences an obsolete report across scope/settings navigation', async () => {
    const oldReport = new Subject<AnalyticsResponse>();
    const latestReport = new Subject<AnalyticsResponse>();
    let requestCount = 0;
    const harness = await createHarness(
      `/analytics?scope=collection&collection=${COLLECTION_A}&period=year&valuation_scope=curated`,
      () => (requestCount++ === 0 ? oldReport.asObservable() : latestReport.asObservable()),
    );

    await harness.navigateByUrl(
      `/analytics?scope=selected&collection=${COLLECTION_B}&period=month&valuation_scope=owned`,
      AnalyticsPage,
    );
    oldReport.next(
      analyticsReport({
        scope: { kind: 'collection', collection_id: COLLECTION_A, collection_name: 'Old A' },
      }),
    );
    oldReport.error(new Error('obsolete'));
    expect(page(harness).report()).toBeNull();
    expect(page(harness).reportLoading()).toBe(true);

    const latest = analyticsReport({
      scope: {
        kind: 'selected',
        collection_id: null,
        collection_name: null,
        collections: [{ id: COLLECTION_B, name: 'Latest B' }],
      },
      filters: { period: 'month', valuation_scope: 'owned' },
    });
    latestReport.next(latest);
    latestReport.complete();
    harness.detectChanges();
    expect(page(harness).report()).toEqual(latest);
    expect(page(harness).reportError()).toBe('');
  });

  it('recovers valid A after invalid navigation and preserves Back/Forward meaning', async () => {
    const valid = `/analytics?scope=collection&collection=${COLLECTION_A}&period=year&valuation_scope=curated`;
    const invalid = `/analytics?scope=all&collection=${COLLECTION_A}&period=year&valuation_scope=curated`;
    const harness = await createHarness(valid);
    expect(analyticsApi.summary).toHaveBeenCalledTimes(1);

    await harness.navigateByUrl(invalid, AnalyticsPage);
    harness.detectChanges();
    expect(page(harness).scopeRecoveryRequired()).toBe(true);
    expect(analyticsApi.summary).toHaveBeenCalledTimes(1);

    const location = TestBed.inject(Location);
    await waitForNavigation(() => location.back());
    harness.detectChanges();
    expect(page(harness).scopeRecoveryRequired()).toBe(false);
    expect(analyticsApi.summary).toHaveBeenCalledTimes(2);

    await waitForNavigation(() => location.forward());
    harness.detectChanges();
    expect(page(harness).scopeRecoveryRequired()).toBe(true);
    expect(analyticsApi.summary).toHaveBeenCalledTimes(2);
  });

  it('prevents late report completion from changing a destroyed page', async () => {
    const held = new Subject<AnalyticsResponse>();
    const harness = await createHarness('/analytics', () => held);
    await harness.navigateByUrl('/other', OtherPage);
    held.next(analyticsReport());
    held.complete();
    expect(analyticsApi.summary).toHaveBeenCalledTimes(1);
    expect(harness.routeNativeElement?.textContent).toContain('Left Analytics');
  });

  it('shows selected-Favourites meaning and distinguishes same-name Collection choices', async () => {
    const sameNameB = { ...archivedCollection, name: defaultCollection.name };
    const selected = analyticsReport({
      scope: {
        kind: 'selected',
        collection_id: null,
        collection_name: null,
        collections: [
          { id: COLLECTION_A, name: defaultCollection.name },
          { id: COLLECTION_B, name: sameNameB.name },
        ],
      },
    });
    selected.overview.wishlist.scope = 'target_collections';
    const harness = await createHarness(
      `/analytics?scope=selected&collection=${COLLECTION_A}&collection=${COLLECTION_B}` +
        '&period=year&valuation_scope=curated',
      () => of(selected),
      () => of([defaultCollection, sameNameB]),
    );
    page(harness).openScopeChooser();
    harness.detectChanges();
    expect(harness.routeNativeElement?.textContent).toContain(COLLECTION_A.slice(0, 8));
    expect(harness.routeNativeElement?.textContent).toContain(COLLECTION_B.slice(0, 8));

    const info = harness.routeNativeElement?.querySelector<HTMLButtonElement>(
      'button[aria-label="About Favourites analytics"]',
    );
    info?.click();
    harness.detectChanges();
    expect(harness.routeNativeElement?.textContent).toContain(
      'only Favourites entries explicitly targeting one of these Collections',
    );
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
    const harness = await createHarness(
      '/analytics',
      () => of(empty),
      () => of([]),
    );
    expect(harness.routeNativeElement?.textContent).toContain('No current items added yet');
    expect(harness.routeNativeElement?.textContent).not.toContain('NaN');
  });

  it('keeps historical lifecycle counts distinct from main state and exact disposition events', async () => {
    const report = analyticsReport();
    report.overview.state.lost = 2;
    report.overview.state.disposed = 3;
    report.dispositions.recorded_count = 2;
    report.dispositions.by_type = [
      { key: 'lost', count: 1 },
      { key: 'other', count: 1 },
    ];
    const harness = await createHarness('/analytics', () => of(report));
    const root = harness.routeNativeElement as HTMLElement;
    const grid = root.querySelector('[data-testid="analytics-state-grid"]')!;
    expect(
      [...grid.querySelectorAll('[data-state]')].map((metric) => [
        metric.getAttribute('data-state'),
        metric.querySelector('dd')?.textContent,
      ]),
    ).toEqual([
      ['curated', '4'],
      ['duplicates', '1'],
      ['sold', '1'],
      ['exchanged', '0'],
      ['gifted', '0'],
      ['archived', '1'],
    ]);
    const dispositions = root.querySelector('details[aria-labelledby="disposition-title"]')!;
    expect(
      [...dispositions.querySelectorAll('.ranked-list li')].map((row) => row.textContent?.trim()),
    ).toEqual(['Loss1', 'Other disposition1']);
    const historic = dispositions.querySelector('.compact-metrics')!;
    expect([...historic.querySelectorAll('dt, dd')].map((entry) => entry.textContent)).toEqual([
      'Reported lost',
      '2',
      'Other disposition',
      '3',
    ]);
    expect(root.querySelector<HTMLElement>('.table-scroll')?.tabIndex).toBe(0);
  });

  it('shows the four newest rows by default and preserves links to the remaining returned items', async () => {
    const report = analyticsReport();
    report.recent_additions = Array.from({ length: 8 }, (_, index) => ({
      ...report.recent_additions[0],
      id: `item-${index + 1}`,
      name: `Recent model ${index + 1}`,
    }));
    const harness = await createHarness('/analytics', () => of(report));
    const root = harness.routeNativeElement as HTMLElement;
    const recent = root.querySelector('section[aria-labelledby="recent-additions-title"]')!;
    const initial = recent.querySelectorAll(':scope > ul > li > span > a');
    expect([...initial].map((link) => link.textContent)).toEqual([
      'Recent model 1',
      'Recent model 2',
      'Recent model 3',
      'Recent model 4',
    ]);
    const overflow = recent.querySelector('details')!;
    expect(overflow.open).toBe(false);
    overflow.open = true;
    expect([...overflow.querySelectorAll('a')].map((link) => link.getAttribute('href'))).toEqual([
      '/items/item-5',
      '/items/item-6',
      '/items/item-7',
      '/items/item-8',
    ]);
  });

  it('uses singular and plural report sentences for quantitative date and price messages', async () => {
    const report = analyticsReport();
    report.acquisitions.insufficient_date_count = 1;
    report.acquisitions.purchases_without_recorded_price = 2;
    report.valuations.current.insufficient_date_item_count = 3;
    const harness = await createHarness('/analytics', () => of(report));
    const content = harness.routeNativeElement?.textContent;
    expect(content).toContain('1 acquisition is outside the chart');
    expect(content).toContain('2 purchases have no recorded price.');
    expect(content).toContain('3 current valuations have dates too imprecise for the trend.');
  });
});
