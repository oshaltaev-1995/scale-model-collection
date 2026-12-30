import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueSeries, CatalogueService } from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { CatalogueFilterOptionsService } from '../core/catalogue-filter-options.service';
import { CatalogueFilterToolbar } from './catalogue-filter-toolbar';
import { ReleaseFeatures } from '../core/release-features';
import { CollectionService } from '../core/collection.service';
import { CatalogueSeriesPage } from './series-page';

const manufacturer = { id: 'maker-a', name: 'DeAgostini', created_at: '', updated_at: '' };
const series: CatalogueSeries = {
  id: 'series-a',
  manufacturer_id: 'maker-a',
  name: 'Автолегенды СССР',
  display_name: 'Autolegends USSR',
  description: '150 numbered issues and 3 taxi specials.',
  catalogue_completeness: 'complete',
  release_state: 'completed',
  expected_item_count: 153,
  logo_url: '/catalogue-logos/autolegends.webp',
  created_at: '',
  updated_at: '',
};

describe('CatalogueSeriesPage', () => {
  let fixture: ComponentFixture<CatalogueSeriesPage>;
  let query: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let listItems: ReturnType<typeof vi.fn>;
  let brands: ReturnType<typeof vi.fn>;
  let counts: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    counts = vi.fn(() => of({ groups: {}, manufacturers: {}, series: { 'series-a': 2 } }));
    brands = vi.fn(() => of([{ value: 'brand-gaz', label: 'GAZ' }]));
    query = new BehaviorSubject(convertToParamMap({ page: '2' }));
    listItems = vi.fn(() => of({ items: [], page: 2, page_size: 12, total: 153 }));
    await TestBed.configureTestingModule({
      imports: [CatalogueSeriesPage],
      providers: [
        provideRouter([]),
        {
          provide: ReleaseFeatures,
          useValue: {
            personalCollectionsEnabled: true,
            exchangeEnabled: true,
            socialEnabled: true,
            legacyWorkspaceEnabled: true,
          },
        },
        { provide: CatalogueFilterOptionsService, useValue: { brands } },
        {
          provide: AuthService,
          useValue: {
            user: signal({ id: 'viewer' }),
            ensureInitialized: () => of({ id: 'viewer' }),
          },
        },
        {
          provide: CollectionService,
          useValue: { addWishlistCatalogueItem: vi.fn(), removeWishlistCatalogueItem: vi.fn() },
        },
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: new BehaviorSubject(convertToParamMap({ seriesId: 'series-a' })),
            queryParamMap: query,
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            getSeries: () => of({ series, manufacturer, item_count: 153 }),
            collectionCounts: counts,
            getSeriesProgress: () =>
              of({
                scope_kind: 'series',
                scope_key: 'series-a',
                label: 'Автолегенды СССР',
                route: '/catalogue/series/series-a',
                revision_number: 1,
                published_at: '2026-10-21T00:00:00Z',
                complete: false,
                ongoing: true,
                total_positions: 153,
                owned_positions: 2,
                missing_positions: 151,
              }),
            listItems,
            errorMessage: () => 'Unavailable',
          },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueSeriesPage);
    fixture.detectChanges();
  });

  it('loads a deep-linked server page and exposes all-page navigation', () => {
    expect(listItems).toHaveBeenCalledWith({
      seriesId: 'series-a',
      q: '',
      sort: 'catalogue',
      ownership: 'all',
      page: 2,
      pageSize: 12,
    });
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('app-catalogue-section-header h1')?.textContent).toBe(
      series.display_name,
    );
    expect(root.querySelector('.taxonomy-logo img')?.getAttribute('src')).toBe(series.logo_url);
    expect(root.textContent).toContain('Page 2 of 13');
    expect(root.querySelector('.section-count')?.textContent).toContain(
      'In the Catalogue: 153 models',
    );
    expect(root.querySelector('.series-progress')?.textContent).toContain(
      'In my collection: 2 of 153',
    );
  });

  function webPage(params: Record<string, string> = {}) {
    fixture.destroy();
    Object.assign(TestBed.inject(ReleaseFeatures), {
      personalCollectionsEnabled: false,
      legacyWorkspaceEnabled: false,
    });
    query.next(convertToParamMap(params));
    listItems.mockClear();
    fixture = TestBed.createComponent(CatalogueSeriesPage);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('shows private progress on web without enabling legacy collection controls', () => {
    const progress = vi.spyOn(TestBed.inject(CatalogueService), 'getSeriesProgress');
    const root = webPage({ ownership: 'owned', addToCollection: 'legacy-collection', q: 'GAZ' });
    expect(root.querySelector('#series-ownership')).toBeNull();
    expect(root.querySelector('.series-progress')).toBeNull();
    expect(progress).not.toHaveBeenCalled();
    expect(counts).toHaveBeenCalledTimes(1);
    expect(root.querySelector('progress')?.value).toBe(2);
    expect(root.querySelector('progress')?.max).toBe(153);
    expect(listItems).toHaveBeenLastCalledWith(
      expect.objectContaining({ ownership: 'all', q: 'GAZ' }),
    );
    expect(root.querySelector('a[href*="addToCollection"]')).toBeNull();
    const nav = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    root.querySelector<HTMLButtonElement>('button.missing')!.click();
    expect(nav).toHaveBeenCalledWith(
      [],
      expect.objectContaining({
        queryParams: expect.objectContaining({ page: null, q: 'GAZ', ownership: 'missing' }),
      }),
    );
    query.next(convertToParamMap({ ownership: 'missing', q: 'GAZ' }));
    fixture.detectChanges();
    expect(listItems).toHaveBeenLastCalledWith(
      expect.objectContaining({ ownership: 'missing_from_collection', q: 'GAZ' }),
    );
    expect(root.querySelector('button.missing')?.textContent).toContain('Show all issues');
    expect(counts).toHaveBeenCalledTimes(1);
    root.querySelector<HTMLButtonElement>('button.missing')!.click();
    expect(nav).toHaveBeenLastCalledWith(
      [],
      expect.objectContaining({
        queryParams: expect.objectContaining({ page: null, ownership: null }),
      }),
    );
  });

  it('returns to all issues only when the unfiltered missing list is exhausted', () => {
    listItems.mockReturnValue(of({ items: [], page: 1, page_size: 12, total: 0 }));
    const nav = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    webPage({ ownership: 'missing', q: 'GAZ' });
    expect(nav).not.toHaveBeenCalled();
    query.next(convertToParamMap({ ownership: 'missing', brand: 'brand-a' }));
    fixture.detectChanges();
    expect(nav).not.toHaveBeenCalled();
    query.next(convertToParamMap({ ownership: 'missing' }));
    fixture.detectChanges();
    expect(nav).toHaveBeenCalledWith(
      [],
      expect.objectContaining({ queryParams: { ownership: null, page: null }, replaceUrl: true }),
    );
  });

  it('shows counts but never offers missing issues for open, unchecked or mismatched series', () => {
    for (const change of [
      { release_state: 'ongoing' as const },
      { catalogue_completeness: 'unknown' as const },
      { expected_item_count: 152 },
    ]) {
      vi.spyOn(TestBed.inject(CatalogueService), 'getSeries').mockReturnValue(
        of({ series: { ...series, ...change }, manufacturer, item_count: 153 }),
      );
      const root = webPage({ ownership: 'missing' });
      expect(root.querySelector('.listed')?.textContent).toContain('In the Catalogue: 153 models');
      expect(root.querySelector('.owned')?.textContent).toContain('In my collection: 2 models');
      expect(root.querySelector('.listed svg')).not.toBeNull();
      expect(root.querySelector('.owned app-garage-icon')).not.toBeNull();
      expect(root.querySelector('progress,button.missing')).toBeNull();
      expect(listItems).toHaveBeenLastCalledWith(expect.objectContaining({ ownership: 'all' }));
    }
  });

  it('keeps guest requests public and hides counts as soon as the viewer signs out', () => {
    const root = webPage();
    const user = TestBed.inject(AuthService).user as unknown as { set(value: null): void };
    user.set(null);
    fixture.detectChanges();
    expect(root.querySelector('progress,.owned,button.missing')).toBeNull();
    counts.mockClear();
    webPage({ ownership: 'missing' });
    expect(counts).not.toHaveBeenCalled();
    expect(listItems).toHaveBeenLastCalledWith(expect.objectContaining({ ownership: 'all' }));
  });

  it('shows completion without a redundant action and never presents failed counts as zero', () => {
    counts.mockReturnValueOnce(of({ groups: {}, manufacturers: {}, series: { 'series-a': 153 } }));
    const root = webPage();
    expect(root.querySelector('progress')?.value).toBe(153);
    expect(root.querySelector('.complete')?.textContent).toContain('Series complete');
    expect(root.querySelector('button.missing')).toBeNull();
    counts.mockReturnValueOnce(throwError(() => new Error('unavailable')));
    const fallback = webPage();
    expect(fallback.querySelector('progress,.owned')).toBeNull();
    expect(fallback.querySelector('.section-count')?.textContent).toContain('153 models');
  });

  it('shows no matches for submitted query or collection filters and a separate unfiltered empty state', () => {
    listItems.mockReturnValue(of({ items: [], page: 1, page_size: 12, total: 0 }));
    query.next(convertToParamMap({ q: 'VAZ', ownership: 'missing' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('label[for="series-query"]')?.textContent).toContain(
      'Search in this section',
    );
    expect(root.querySelector('.empty')?.textContent).toContain('No matching records');
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    root.querySelector<HTMLButtonElement>('.empty button')!.click();
    expect(navigate).toHaveBeenLastCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: {
        q: null,
        brand: null,
        sort: null,
        page: null,
        series: null,
        scale: null,
        ownership: null,
      },
      queryParamsHandling: 'merge',
    });
    TestBed.inject(CatalogueService).getSeries = vi.fn(() =>
      of({ series, manufacturer, item_count: 0 }),
    );
    query.next(convertToParamMap({}));
    fixture.detectChanges();
    expect(root.querySelector('.empty')?.textContent).toContain(
      'There are no models in this section yet.',
    );
    expect(root.querySelector('.empty button')).toBeNull();
  });

  it('keeps the source page, filters and parent context in model creation and maker navigation', () => {
    const auth = TestBed.inject(AuthService) as unknown as {
      user: { set(value: { id: string; is_owner_admin: boolean }): void };
    };
    auth.user.set({ id: 'owner', is_owner_admin: true });
    query.next(
      convertToParamMap({
        page: '2',
        q: 'GAZ',
        fromGroup: 'soviet-factory-models',
        groupPage: '2',
        addToCollection: 'collection-a',
      }),
    );
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const creation = root.querySelector<HTMLAnchorElement>('app-catalogue-section-actions a')!;
    const target = new URL(creation.getAttribute('href')!, 'https://example.test');
    expect(target.searchParams.get('manufacturer')).toBe(manufacturer.id);
    expect(target.searchParams.get('series')).toBe(series.id);
    const back = new URL(target.searchParams.get('return')!, 'https://example.test');
    expect(back.pathname).toBe('/catalogue/series/series-a');
    expect(Object.fromEntries(back.searchParams)).toEqual({
      page: '2',
      q: 'GAZ',
      fromGroup: 'soviet-factory-models',
      groupPage: '2',
      addToCollection: 'collection-a',
    });
    const maker = root.querySelectorAll<HTMLAnchorElement>('.breadcrumbs a')[1];
    expect(maker.getAttribute('href')).toBe(
      '/catalogue/manufacturers/maker-a?fromGroup=soviet-factory-models&groupPage=2&addToCollection=collection-a',
    );
  });

  it('shows the description directly without an information button or repeated release summary', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.taxonomy-description')?.textContent).toBe(series.description);
    expect(root.querySelector('app-catalogue-section-header app-info-disclosure')).toBeNull();
    expect(root.querySelector('.taxonomy-description')?.textContent).not.toContain(
      'The series has ended',
    );
  });

  it('refreshes a late card image with the displayed series filters and page', () => {
    const record = {
      id: 'record-a',
      name: 'Model A',
      manufacturer,
      series,
      primary_image: { url: '/series-stale.webp', alt_text: 'Model A' },
    };
    const page = { items: [record], page: 2, page_size: 12, total: 38 };
    listItems.mockReturnValueOnce(of(page)).mockReturnValueOnce(
      of({
        ...page,
        items: [{ ...record, primary_image: { ...record.primary_image, url: '/series-new.webp' } }],
      }),
    );
    query.next(
      convertToParamMap({ q: 'published model', sort: 'article', ownership: 'owned', page: '2' }),
    );
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector('.item-grid img[loading="lazy"]')!.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(listItems).toHaveBeenLastCalledWith({
      seriesId: 'series-a',
      q: 'published model',
      sort: 'article',
      ownership: 'owned',
      page: 2,
      pageSize: 12,
    });
    expect(root.querySelector('.item-grid img[loading="lazy"]')?.getAttribute('src')).toBe(
      '/series-new.webp',
    );
    expect(root.textContent).toContain('Page 2 of 4');
    expect(root.querySelector('.series-progress')?.textContent).toContain(
      'In my collection: 2 of 153',
    );
  });

  it('keeps paging in the route query state', () => {
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const next = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: HTMLButtonElement) => button.getAttribute('aria-label') === 'Next',
    ) as HTMLButtonElement;
    next.click();
    expect(navigate).toHaveBeenCalledWith(
      [],
      expect.objectContaining({ queryParams: { page: 3 }, queryParamsHandling: 'merge' }),
    );
  });

  it('keeps model cards and paging outside collapsed filters across query reloads', () => {
    const record = { id: 'model-a', name: 'Visible model', manufacturer, series };
    listItems.mockReturnValue(of({ items: [record], page: 2, page_size: 12, total: 153 }));
    query.next(convertToParamMap({ page: '2' }));
    fixture.detectChanges();
    const toolbar = fixture.debugElement.query(By.directive(CatalogueFilterToolbar))
      .componentInstance as CatalogueFilterToolbar;
    expect(toolbar.expanded).toBe(false);
    expect(toolbar.hasContextFilters).toBe(true);
    expect(fixture.nativeElement.querySelector('#series-ownership')).not.toBeNull();
    toolbar.expandedChange.emit(false);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.series-records > .item-grid app-catalogue-card')).not.toBeNull();
    expect(root.querySelector('.series-records > app-catalogue-pagination')?.textContent).toContain(
      'Page 2 of 13',
    );
    query.next(convertToParamMap({ page: '3' }));
    fixture.detectChanges();
    expect(
      fixture.debugElement.query(By.directive(CatalogueFilterToolbar)).componentInstance.expanded,
    ).toBe(false);
    expect(root.querySelector('.item-grid app-catalogue-card')).not.toBeNull();
  });

  it('combines brand with series and collection status, preserving route context when clearing filters', () => {
    query.next(
      convertToParamMap({
        brand: 'brand-gaz',
        q: ' van ',
        sort: 'article',
        ownership: 'missing',
        page: '3',
        series: 'legacy-series',
        scale: 'legacy-scale',
        addToCollection: 'collection-a',
      }),
    );
    fixture.detectChanges();
    expect(listItems).toHaveBeenLastCalledWith({
      seriesId: 'series-a',
      brandId: 'brand-gaz',
      q: ' van ',
      sort: 'article',
      ownership: 'missing',
      page: 3,
      pageSize: 12,
    });
    const toolbar = fixture.debugElement.query(By.directive(CatalogueFilterToolbar))
      .componentInstance as CatalogueFilterToolbar;
    expect(toolbar.brandOptions).toEqual([{ value: 'brand-gaz', label: 'GAZ' }]);
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    toolbar.sortChange.emit('title');
    expect(navigate).toHaveBeenLastCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: {
        q: 'van',
        brand: 'brand-gaz',
        sort: 'title',
        ownership: 'missing',
        page: null,
      },
      queryParamsHandling: 'merge',
    });
    toolbar.cleared.emit();
    expect(navigate).toHaveBeenLastCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: {
        q: null,
        brand: null,
        sort: null,
        ownership: null,
        page: null,
        series: null,
        scale: null,
      },
      queryParamsHandling: 'merge',
    });
    fixture.detectChanges();
    expect(toolbar.brandId).toBe('');
    expect(toolbar.sort).toBe('catalogue');
    expect(
      (fixture.nativeElement.querySelector('#series-ownership') as HTMLSelectElement).value,
    ).toBe('all');
  });

  it('does not block series models or progress when brand options fail, and retries separately', () => {
    fixture.destroy();
    brands.mockReturnValueOnce(throwError(() => new Error('brands unavailable')));
    const record = { id: 'model-a', name: 'Visible model', manufacturer, series };
    listItems.mockReturnValue(of({ items: [record], page: 2, page_size: 12, total: 153 }));
    fixture = TestBed.createComponent(CatalogueSeriesPage);
    fixture.detectChanges();
    const toolbar = fixture.debugElement.query(By.directive(CatalogueFilterToolbar))
      .componentInstance as CatalogueFilterToolbar;
    expect(toolbar.filtersError).toBe('Unavailable');
    expect(toolbar.filtersLoading).toBe(false);
    expect(fixture.nativeElement.querySelector('.item-grid app-catalogue-card')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.series-progress')?.textContent).toContain(
      'In my collection: 2 of 153',
    );
    const itemRequests = listItems.mock.calls.length;
    toolbar.retryFilters.emit();
    fixture.detectChanges();
    expect(toolbar.filtersError).toBe('');
    expect(toolbar.brandOptions).toEqual([{ value: 'brand-gaz', label: 'GAZ' }]);
    expect(listItems).toHaveBeenCalledTimes(itemRequests);
  });

  it('keeps ownership filtering unavailable for anonymous visitors', () => {
    fixture.destroy();
    TestBed.inject(AuthService).user.set(null);
    query.next(convertToParamMap({ ownership: 'owned', brand: 'brand-gaz' }));
    fixture = TestBed.createComponent(CatalogueSeriesPage);
    fixture.detectChanges();
    const toolbar = fixture.debugElement.query(By.directive(CatalogueFilterToolbar))
      .componentInstance as CatalogueFilterToolbar;
    expect(toolbar.hasContextFilters).toBe(false);
    expect(fixture.nativeElement.querySelector('#series-ownership')).toBeNull();
    expect(listItems).toHaveBeenLastCalledWith({
      seriesId: 'series-a',
      brandId: 'brand-gaz',
      q: '',
      sort: 'catalogue',
      ownership: 'all',
      page: 1,
      pageSize: 12,
    });
  });
});
