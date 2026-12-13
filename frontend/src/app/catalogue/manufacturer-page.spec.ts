import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueService } from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { CatalogueFilterOptionsService } from '../core/catalogue-filter-options.service';
import { CatalogueFilterToolbar } from './catalogue-filter-toolbar';
import { CollectionService } from '../core/collection.service';
import { CatalogueManufacturerPage } from './manufacturer-page';

const manufacturer = {
  id: 'maker-a',
  name: 'DeAgostini',
  logo_url: '/catalogue-logos/deagostini.webp',
  created_at: '',
  updated_at: '',
};
const series = {
  id: 'series-a',
  manufacturer_id: 'maker-a',
  name: 'Autolegends USSR',
  item_count: 310,
  created_at: '',
  updated_at: '',
};
const expandedSeries = [
  ['best', 'Автолегенды СССР — Лучшее'],
  ['sport', 'Автолегенды СССР. Спецвыпуск «Спорт»'],
  ['militia', 'Автолегенды СССР — Милиция СССР'],
  ['socstran', 'Автолегенды СССР и Соцстран'],
  ['specials', 'Автолегенды СССР. Спецвыпуски'],
  ['uaz', 'Автолегенды СССР. УАЗ на службе'],
].map(([id, name], index) => ({
  ...series,
  id: `series-${id}`,
  name,
  display_name: name,
  item_count: [148, 9, 11, 133, 4, 8][index],
  logo_url: `https://media.example.test/${id}.webp`,
}));

describe('CatalogueManufacturerPage', () => {
  let fixture: ComponentFixture<CatalogueManufacturerPage>;
  let listItems: ReturnType<typeof vi.fn>;
  let brands: ReturnType<typeof vi.fn>;

  let query: BehaviorSubject<ReturnType<typeof convertToParamMap>>;

  beforeEach(async () => {
    brands = vi.fn(() => of([{ value: 'brand-gaz', label: 'GAZ' }]));
    query = new BehaviorSubject(convertToParamMap({ page: '4' }));
    listItems = vi.fn(() => of({ items: [], page: 4, page_size: 12, total: 310 }));
    await TestBed.configureTestingModule({
      imports: [CatalogueManufacturerPage],
      providers: [
        provideRouter([]),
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
            paramMap: new BehaviorSubject(convertToParamMap({ manufacturerId: 'maker-a' })),
            queryParamMap: query,
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            getManufacturer: () => of({ manufacturer, series: [], item_count: 641 }),
            listItems,
            errorMessage: () => 'Unavailable',
          },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueManufacturerPage);
    fixture.detectChanges();
  });

  it('does not silently truncate a large manufacturer page', () => {
    expect(listItems).toHaveBeenCalledWith({
      manufacturerId: 'maker-a',
      q: '',
      sort: 'catalogue',
      page: 4,
      pageSize: 12,
    });
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('app-catalogue-section-header h1')?.textContent).toBe('DeAgostini');
    expect(root.querySelector('.taxonomy-logo img')?.getAttribute('src')).toBe(
      manufacturer.logo_url,
    );
    expect(root.textContent).toContain('Page 4 of 26');
    expect(root.textContent).toContain('In the Catalogue: 641 models');
    expect(root.querySelector('.breadcrumbs')).toBeNull();
  });

  it('refreshes a late card image with the displayed manufacturer filters and page', () => {
    const record = {
      id: 'record-a',
      name: 'Model A',
      manufacturer,
      series,
      primary_image: { url: '/manufacturer-stale.webp', alt_text: 'Model A' },
    };
    const page = { items: [record], page: 4, page_size: 12, total: 310 };
    listItems.mockReturnValueOnce(of(page)).mockReturnValueOnce(
      of({
        ...page,
        items: [{ ...record, primary_image: { ...record.primary_image, url: '/maker-new.webp' } }],
      }),
    );
    query.next(convertToParamMap({ q: 'published model', sort: 'title', page: '4' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector('.item-grid img[loading="lazy"]')!.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(listItems).toHaveBeenLastCalledWith({
      manufacturerId: 'maker-a',
      q: 'published model',
      sort: 'title',
      page: 4,
      pageSize: 12,
    });
    expect(root.querySelector('.item-grid img[loading="lazy"]')?.getAttribute('src')).toBe(
      '/maker-new.webp',
    );
    expect(root.textContent).toContain('Page 4 of 26');
  });

  it('renders series as the only maker browser, without duplicate model filters or requests', () => {
    TestBed.inject(CatalogueService).getManufacturer = vi.fn(() =>
      of({ manufacturer, series: [series, ...expandedSeries], item_count: 641 }),
    );
    listItems.mockClear();
    query.next(convertToParamMap({ q: 'old maker search', page: '4' }));
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    const cards = [...element.querySelectorAll<HTMLAnchorElement>('.taxonomy-cards a')];
    expect(cards).toHaveLength(7);
    expect(element.querySelector('.model-browser')).toBeNull();
    expect(element.querySelector('app-catalogue-filter-toolbar')).toBeNull();
    expect(element.querySelector('.item-grid')).toBeNull();
    expect(listItems).not.toHaveBeenCalled();
    for (const expected of expandedSeries) {
      const card = cards.find((value) => value.textContent?.includes(expected.name));
      expect(card).toBeDefined();
      expect(card?.querySelector('img')?.src).toBe(expected.logo_url);
      expect(card?.textContent).toContain(String(expected.item_count));
    }
  });

  it('keeps the full maker heading while a navigation container opens models directly', () => {
    const api = TestBed.inject(CatalogueService);
    api.getManufacturer = vi.fn(() =>
      of({
        manufacturer: {
          ...manufacturer,
          name: 'Kyiv Toy Factory',
          display_name: 'Kyiv Toy Factory named after Vatutin',
          navigation_label: 'Kyiv Toy Factory',
        },
        item_count: 1,
        series: [],
      }),
    );
    fixture.destroy();
    query.next(convertToParamMap({}));
    fixture = TestBed.createComponent(CatalogueManufacturerPage);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('app-catalogue-section-header h1')?.textContent).toBe(
      'Kyiv Toy Factory named after Vatutin',
    );
    expect(root.querySelector('.maker-series')).toBeNull();
    expect(root.querySelector('.model-browser')?.tagName).toBe('SECTION');
    expect(
      fixture.debugElement.query(By.directive(CatalogueFilterToolbar)).componentInstance.expanded,
    ).toBe(true);
    expect(listItems).toHaveBeenLastCalledWith({
      manufacturerId: 'maker-a',
      q: '',
      sort: 'catalogue',
      page: 1,
      pageSize: 12,
    });
  });
  it.each([false, true])(
    'groups first-series and model creation under Models without an empty Series section (placeholder=%s)',
    (placeholder) => {
      const auth = TestBed.inject(AuthService) as unknown as {
        user: { set(value: { id: string; is_owner_admin: boolean }): void };
      };
      auth.user.set({ id: 'owner', is_owner_admin: true });
      TestBed.inject(CatalogueService).getManufacturer = vi.fn(() =>
        of({
          manufacturer: { ...manufacturer, is_catalogue_placeholder: placeholder },
          series: [],
          item_count: placeholder ? 0 : 641,
        }),
      );
      query.next(convertToParamMap({}));
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelector('.maker-series')).toBeNull();
      expect(root.textContent).not.toContain('No series yet.');
      const creationLinks = [
        ...root.querySelectorAll<HTMLAnchorElement>(
          '.model-browser .list-heading-actions app-catalogue-section-actions a',
        ),
      ];
      expect(creationLinks.map((link) => link.textContent?.trim())).toEqual([
        'Create a series',
        'Add a model',
      ]);
      const [createSeries, createModel] = creationLinks;
      const seriesTarget = new URL(createSeries.getAttribute('href')!, 'https://example.test');
      expect(Object.fromEntries(seriesTarget.searchParams)).toEqual({
        kind: 'series',
        create: '1',
        manufacturer: 'maker-a',
        return: '/catalogue/manufacturers/maker-a',
      });
      const modelTarget = new URL(createModel.getAttribute('href')!, 'https://example.test');
      expect(modelTarget.pathname).toBe('/catalogue/manage/items/new');
      expect(modelTarget.searchParams.get('manufacturer')).toBe('maker-a');
      expect(
        root.querySelector('app-catalogue-section-header app-catalogue-section-actions'),
      ).toBeNull();
      expect(
        root.querySelector('.taxonomy-title a[aria-label="Edit manufacturer"]'),
      ).not.toBeNull();
      expect(root.querySelector('app-catalogue-filter-toolbar')).not.toBeNull();
    },
  );

  it('keeps contextual model creation for an Owner with series without restoring the duplicate model browser', () => {
    const auth = TestBed.inject(AuthService) as unknown as {
      user: { set(value: { id: string; is_owner_admin: boolean }): void };
    };
    auth.user.set({ id: 'owner', is_owner_admin: true });
    TestBed.inject(CatalogueService).getManufacturer = vi.fn(() =>
      of({ manufacturer, series: [series, ...expandedSeries], item_count: 641 }),
    );
    listItems.mockClear();
    query.next(convertToParamMap({}));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const createModel = root.querySelector<HTMLAnchorElement>(
      '.maker-model-management app-catalogue-section-actions a',
    )!;
    const target = new URL(createModel.getAttribute('href')!, 'https://example.test');
    expect(target.pathname).toBe('/catalogue/manage/items/new');
    expect(target.searchParams.get('manufacturer')).toBe('maker-a');
    expect(root.querySelector('.maker-model-management h2')?.textContent?.trim()).toBe('Models');
    expect(root.querySelector('.model-browser')).toBeNull();
    expect(root.querySelector('app-catalogue-filter-toolbar')).toBeNull();
    expect(root.querySelector('.item-grid')).toBeNull();
    expect(listItems).not.toHaveBeenCalled();
  });

  it('paginates all series without truncating later catalogues', () => {
    const api = TestBed.inject(CatalogueService);
    api.getManufacturer = vi.fn(() =>
      of({
        manufacturer,
        item_count: 20,
        series: Array.from({ length: 20 }, (_, index) => ({
          ...series,
          id: `page-series-${index}`,
          name: `Series ${index}`,
        })),
      }),
    );
    query.next(convertToParamMap({ seriesPage: '2' }));
    fixture.detectChanges();
    const cards = [
      ...fixture.nativeElement.querySelectorAll('.taxonomy-cards a'),
    ] as HTMLAnchorElement[];
    expect(cards).toHaveLength(8);
    expect(cards[0].getAttribute('href')).toBe('/catalogue/series/page-series-12');
    expect(cards[7].getAttribute('href')).toBe('/catalogue/series/page-series-19');
  });

  it('moves to the models heading only after the explicitly requested page has loaded and rendered', async () => {
    const record = { id: 'page-five-model', name: 'Page five model', manufacturer };
    const pending = new Subject<{
      items: (typeof record)[];
      page: number;
      page_size: number;
      total: number;
    }>();
    listItems.mockReturnValueOnce(pending.asObservable());
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const originalScroll = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'scrollIntoView');
    const scroll = vi.fn();
    Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', {
      configurable: true,
      value: scroll,
    });
    const focus = vi.spyOn(HTMLElement.prototype, 'focus');
    try {
      const root = fixture.nativeElement as HTMLElement;
      root.querySelector<HTMLButtonElement>('.model-browser button[aria-label="Next"]')!.click();
      fixture.detectChanges();
      expect(navigate).toHaveBeenCalledWith([], {
        relativeTo: TestBed.inject(ActivatedRoute),
        queryParams: { page: 5 },
        queryParamsHandling: 'merge',
      });
      expect(focus).not.toHaveBeenCalled();
      query.next(convertToParamMap({ page: '5' }));
      fixture.detectChanges();
      expect(root.querySelector('#maker-records-title')).toBeNull();
      expect(scroll).not.toHaveBeenCalled();
      pending.next({ items: [record], page: 5, page_size: 12, total: 310 });
      pending.complete();
      fixture.detectChanges();
      await fixture.whenStable();
      expect(root.querySelector('.item-grid a')?.getAttribute('href')).toBe(
        '/catalogue/items/page-five-model',
      );
      expect(document.activeElement).toBe(root.querySelector('#maker-records-title'));
      expect(focus).toHaveBeenCalledExactlyOnceWith({ preventScroll: true });
      expect(scroll).toHaveBeenCalledExactlyOnceWith({ block: 'start', behavior: 'auto' });
    } finally {
      focus.mockRestore();
      if (originalScroll)
        Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', originalScroll);
      else Reflect.deleteProperty(HTMLElement.prototype, 'scrollIntoView');
    }
  });

  it('leaves initial deep links and history navigation alone, including abandoning a pending pager request', async () => {
    fixture.destroy();
    query.next(convertToParamMap({ page: '5' }));
    listItems.mockImplementation((request: { page?: number }) =>
      of({ items: [], page: request.page ?? 1, page_size: 12, total: 310 }),
    );
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const originalScroll = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'scrollIntoView');
    const scroll = vi.fn();
    Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', {
      configurable: true,
      value: scroll,
    });
    const focus = vi.spyOn(HTMLElement.prototype, 'focus');
    try {
      fixture = TestBed.createComponent(CatalogueManufacturerPage);
      fixture.detectChanges();
      await fixture.whenStable();
      expect(focus).not.toHaveBeenCalled();
      expect(scroll).not.toHaveBeenCalled();
      for (const page of ['3', '5']) {
        query.next(convertToParamMap({ page }));
        fixture.detectChanges();
        await fixture.whenStable();
      }
      expect(focus).not.toHaveBeenCalled();
      expect(scroll).not.toHaveBeenCalled();
      const abandoned = new Subject<{
        items: never[];
        page: number;
        page_size: number;
        total: number;
      }>();
      listItems.mockReturnValueOnce(abandoned.asObservable());
      const root = fixture.nativeElement as HTMLElement;
      root.querySelector<HTMLButtonElement>('.model-browser button[aria-label="Next"]')!.click();
      query.next(convertToParamMap({ page: '6' }));
      fixture.detectChanges();
      query.next(convertToParamMap({ page: '5' }));
      fixture.detectChanges();
      await fixture.whenStable();
      expect(abandoned.observed).toBe(false);
      abandoned.next({ items: [], page: 6, page_size: 12, total: 310 });
      fixture.detectChanges();
      await fixture.whenStable();
      expect(root.querySelector('.model-browser app-catalogue-pagination')?.textContent).toContain(
        'Page 5 of 26',
      );
      expect(focus).not.toHaveBeenCalled();
      expect(scroll).not.toHaveBeenCalled();
    } finally {
      focus.mockRestore();
      if (originalScroll)
        Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', originalScroll);
      else Reflect.deleteProperty(HTMLElement.prototype, 'scrollIntoView');
    }
  });

  it('waits for the new series cards to render before moving focus, and leaves history navigation alone', async () => {
    const detail = {
      manufacturer,
      item_count: 20,
      series: Array.from({ length: 20 }, (_, index) => ({
        ...series,
        id: `page-series-${index}`,
        name: `Series ${index}`,
      })),
    };
    const pending = new Subject<typeof detail>();
    const getManufacturer = vi.fn(() => of(detail));
    TestBed.inject(CatalogueService).getManufacturer = getManufacturer;
    query.next(convertToParamMap({ seriesPage: '1' }));
    fixture.detectChanges();
    getManufacturer.mockReturnValueOnce(pending.asObservable());
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const originalScroll = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'scrollIntoView');
    const scroll = vi.fn();
    Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', {
      configurable: true,
      value: scroll,
    });
    const focus = vi.spyOn(HTMLElement.prototype, 'focus');
    try {
      const root = fixture.nativeElement as HTMLElement;
      root.querySelector<HTMLButtonElement>('.maker-series button[aria-label="Next"]')!.click();
      fixture.detectChanges();
      expect(scroll).not.toHaveBeenCalled();
      query.next(convertToParamMap({ seriesPage: '2' }));
      fixture.detectChanges();
      expect(root.querySelector('#maker-series-title')).toBeNull();
      expect(scroll).not.toHaveBeenCalled();
      pending.next(detail);
      pending.complete();
      fixture.detectChanges();
      await fixture.whenStable();
      expect(root.querySelector('.taxonomy-cards a')?.getAttribute('href')).toBe(
        '/catalogue/series/page-series-12',
      );
      expect(document.activeElement).toBe(root.querySelector('#maker-series-title'));
      expect(focus).toHaveBeenCalledExactlyOnceWith({ preventScroll: true });
      expect(scroll).toHaveBeenCalledExactlyOnceWith({ block: 'start', behavior: 'auto' });
      query.next(convertToParamMap({ seriesPage: '1' }));
      fixture.detectChanges();
      await fixture.whenStable();
      expect(focus).toHaveBeenCalledTimes(1);
      expect(scroll).toHaveBeenCalledTimes(1);
    } finally {
      focus.mockRestore();
      if (originalScroll)
        Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', originalScroll);
      else Reflect.deleteProperty(HTMLElement.prototype, 'scrollIntoView');
    }
  });

  it('keeps models and pagination visible when filters are collapsed, including after paging', () => {
    const record = { id: 'model-a', name: 'Visible model', manufacturer };
    listItems.mockReturnValue(of({ items: [record], page: 4, page_size: 12, total: 310 }));
    query.next(convertToParamMap({ page: '4' }));
    fixture.detectChanges();
    const toolbar = fixture.debugElement.query(By.directive(CatalogueFilterToolbar))
      .componentInstance as CatalogueFilterToolbar;
    toolbar.expandedChange.emit(false);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.model-browser')?.tagName).toBe('SECTION');
    expect(root.querySelector('.item-grid app-catalogue-card')).not.toBeNull();
    expect(root.querySelector('.model-browser app-catalogue-pagination')?.textContent).toContain(
      'Page 4 of 26',
    );
    query.next(convertToParamMap({ page: '5' }));
    fixture.detectChanges();
    expect(
      fixture.debugElement.query(By.directive(CatalogueFilterToolbar)).componentInstance.expanded,
    ).toBe(false);
    expect(root.querySelector('.item-grid app-catalogue-card')).not.toBeNull();
  });

  it('combines the global brand selection with manufacturer scope and resets only filter query state', () => {
    query.next(
      convertToParamMap({
        brand: 'brand-gaz',
        q: ' van ',
        sort: 'title',
        page: '3',
        series: 'legacy-series',
        scale: 'legacy-scale',
        addToCollection: 'collection-a',
      }),
    );
    fixture.detectChanges();
    expect(listItems).toHaveBeenLastCalledWith({
      manufacturerId: 'maker-a',
      brandId: 'brand-gaz',
      q: ' van ',
      sort: 'title',
      page: 3,
      pageSize: 12,
    });
    const toolbar = fixture.debugElement.query(By.directive(CatalogueFilterToolbar))
      .componentInstance as CatalogueFilterToolbar;
    expect(toolbar.brandOptions).toEqual([{ value: 'brand-gaz', label: 'GAZ' }]);
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    toolbar.brandIdChange.emit('brand-vaz');
    expect(navigate).toHaveBeenLastCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: { q: 'van', brand: 'brand-vaz', sort: 'title', page: null },
      queryParamsHandling: 'merge',
    });
    toolbar.cleared.emit();
    expect(navigate).toHaveBeenLastCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: { q: null, brand: null, sort: null, page: null, series: null, scale: null },
      queryParamsHandling: 'merge',
    });
    fixture.detectChanges();
    expect(toolbar.brandId).toBe('');
    expect(toolbar.search).toBe('');
    expect(toolbar.sort).toBe('catalogue');
  });

  it('keeps manufacturer models usable when brand options fail and retries the options independently', () => {
    fixture.destroy();
    brands.mockReturnValueOnce(throwError(() => new Error('brands unavailable')));
    const record = { id: 'model-a', name: 'Visible model', manufacturer };
    listItems.mockReturnValue(of({ items: [record], page: 4, page_size: 12, total: 310 }));
    fixture = TestBed.createComponent(CatalogueManufacturerPage);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const toolbar = fixture.debugElement.query(By.directive(CatalogueFilterToolbar))
      .componentInstance as CatalogueFilterToolbar;
    expect(toolbar.filtersError).toBe('Unavailable');
    expect(toolbar.filtersLoading).toBe(false);
    expect(root.querySelector('.item-grid app-catalogue-card')).not.toBeNull();
    const itemRequests = listItems.mock.calls.length;
    toolbar.retryFilters.emit();
    fixture.detectChanges();
    expect(toolbar.filtersError).toBe('');
    expect(toolbar.brandOptions).toEqual([{ value: 'brand-gaz', label: 'GAZ' }]);
    expect(listItems).toHaveBeenCalledTimes(itemRequests);
  });
});
