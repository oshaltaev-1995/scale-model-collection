import { Location } from '@angular/common';
import { provideLocationMocks } from '@angular/common/testing';
import { signal, WritableSignal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import {
  ActivatedRoute,
  convertToParamMap,
  Navigation,
  NavigationEnd,
  provideRouter,
  Router,
} from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { BehaviorSubject, filter, firstValueFrom, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import {
  CatalogueManufacturerGroupPage,
  CatalogueOverview,
  CatalogueItemPage,
  CatalogueItemQuery,
  CataloguePrimaryImage,
  CatalogueService,
} from '../core/catalogue.service';
import { AuthService, AuthUser } from '../core/auth.service';
import { ReleaseFeatures } from '../core/release-features';
import { CollectionService } from '../core/collection.service';
import { CataloguePage } from './catalogue-page';
import { CatalogueFilterOptionsService } from '../core/catalogue-filter-options.service';
import { SearchablePickerOption } from '../ui/searchable-picker';
import { routes } from '../app.routes';

const item = {
  id: 'catalogue-a',
  manufacturer: { id: 'maker-a', name: 'Тантал', created_at: '', updated_at: '' },
  brand: null,
  series: {
    id: 'series-a',
    manufacturer_id: 'maker-a',
    name: 'Саратов',
    created_at: '',
    updated_at: '',
  },
  scale: { id: 'scale-a', denominator: 43, display_name: '1:43', created_at: '', updated_at: '' },
  name: 'Москвич-426',
  article_number: 'A1',
  issue_number: null,
  prototype_model: '426',
  colour_name: 'Green',
  release_date: null,
  created_at: '',
  updated_at: '',
  aliases: [],
  merged_into_id: null,
  merged_at: null,
  primary_image: null,
};

const galleryImage: CataloguePrimaryImage = {
  media_id: 'media-gallery',
  url: '/catalogue-gallery.webp',
  url_expires_at: '2026-10-16T04:00:00Z',
  media_type: 'image/webp',
  width: 960,
  height: 640,
  view_type: 'front',
  content_kind: 'prototype_illustration',
  prototype_granularity: 'exact_modification',
  alt_text: 'Тантал Москвич-426',
  attribution_required: false,
  public_attribution: null,
};

describe('CataloguePage', () => {
  let fixture: ComponentFixture<CataloguePage>;
  let queryParams: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let listItems: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    queryParams = new BehaviorSubject(convertToParamMap({ q: 'Москвич', page: '2' }));
    listItems = vi.fn(() =>
      of({ items: [item], page: 2, page_size: 12, total: 25 } as CatalogueItemPage),
    );
    await TestBed.configureTestingModule({
      imports: [CataloguePage],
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
        {
          provide: AuthService,
          useValue: {
            user: signal({ id: 'viewer' }),
            ensureInitialized: () => of({ id: 'viewer' }),
          },
        },
        {
          provide: ActivatedRoute,
          useValue: {
            queryParamMap: queryParams,
            snapshot: { queryParamMap: convertToParamMap({ q: 'Москвич', page: '2' }) },
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            getOverview: () =>
              of({
                manufacturer_count: 0,
                series_count: 0,
                item_count: 0,
                presentation_groups: [],
              }),
            listManufacturers: () =>
              of({
                items: [
                  {
                    id: 'deagostini-id',
                    name: 'DeAgostini',
                    display_name: 'DeAgostini',
                    logo_url: '/catalogue-logos/deagostini.webp',
                    item_count: 485,
                    series_count: 4,
                    created_at: '',
                    updated_at: '',
                  },
                  {
                    id: 'new-maker',
                    name: 'New Maker',
                    display_name: 'New Maker',
                    description: '  A range of scale models.  ',
                    item_count: 3,
                    series_count: 0,
                    created_at: '',
                    updated_at: '',
                  },
                  {
                    id: 'ist-models',
                    name: 'IST Models',
                    display_name: 'IST Models',
                    description: '   ',
                    item_count: 0,
                    series_count: 0,
                    is_catalogue_placeholder: true,
                    created_at: '',
                    updated_at: '',
                  },
                  ...Array.from({ length: 13 }, (_, index) => ({
                    id: `additional-maker-${index}`,
                    name: `Additional maker ${index}`,
                    item_count: 1,
                    series_count: 0,
                    created_at: '',
                    updated_at: '',
                  })),
                ],
                page: 1,
                page_size: 100,
                total: 16,
              }),
            listItems,
            listBrands: () =>
              of({
                items: [{ id: 'brand-a', name: 'GAZ' }],
                page: 1,
                page_size: 100,
                total: 1,
              }),
            listManufacturerGroups: () =>
              of({
                items: [
                  {
                    key: 'deagostini',
                    item_count: 485,
                    landing_manufacturer_id: 'deagostini-id',
                    description: 'A publisher of collector series.',
                    logo_url: '/catalogue-logos/deagostini.webp',
                  },
                  { key: 'nash-avtoprom', item_count: 505 },
                  { key: 'saratov-lineage', item_count: 52 },
                ],
                total: 3,
              }),
            listSeries: () => of({ items: [], page: 1, page_size: 100, total: 0 }),
            listScales: () => of({ items: [], page: 1, page_size: 100, total: 0 }),
            errorMessage: () => 'Catalogue unavailable',
          },
        },
        {
          provide: CollectionService,
          useValue: {
            addCatalogueWishlist: vi.fn(() => of({ state: 'active', id: 'wish-a' })),
            dismissWishlist: vi.fn(() => of({ state: 'dismissed', id: 'wish-a' })),
          },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CataloguePage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    TestBed.resetTestingModule();
  });

  it.each(['is_owner_admin', 'is_site_admin'])(
    'links the Saratov tile to its actual grouping for %s only',
    (role) => {
      queryParams.next(convertToParamMap({}));
      fixture.detectChanges();
      const root: HTMLElement = fixture.nativeElement;
      const card = root
        .querySelector('a[href="/catalogue/sections/saratov-lineage"]')!
        .closest('li')!;
      const link = () => card.querySelector('app-catalogue-edit-link a');
      expect(link()).toBeNull();
      const auth = TestBed.inject(AuthService) as unknown as {
        user: WritableSignal<Record<string, string | boolean> | null>;
      };
      auth.user.set({ id: 'viewer', [role]: true });
      fixture.detectChanges();
      const target = new URL(link()!.getAttribute('href')!, 'https://example.test');
      expect(target.pathname).toBe('/admin/catalogue-groupings');
      expect(target.searchParams.get('edit')).toBe('saratov-historical-lineage-v1');
      expect(link()!.getAttribute('aria-label')).toBe('Edit grouping');
      auth.user.set(null);
      fixture.detectChanges();
      expect(link()).toBeNull();
    },
  );

  it('ignores legacy collection intent/ownership in current web browse and search', async () => {
    fixture.destroy();
    Object.assign(TestBed.inject(ReleaseFeatures), { personalCollectionsEnabled: false });
    queryParams.next(
      convertToParamMap({ ownership: 'owned', addToCollection: 'legacy-collection' }),
    );
    listItems.mockClear();
    fixture = TestBed.createComponent(CataloguePage);
    fixture.detectChanges();
    await fixture.whenStable();
    expect(fixture.nativeElement.querySelector('#catalogue-model-browser')).toBeNull();
    queryParams.next(
      convertToParamMap({ q: 'GAZ', ownership: 'missing', addToCollection: 'legacy-collection' }),
    );
    fixture.detectChanges();
    expect(listItems).toHaveBeenLastCalledWith(
      expect.objectContaining({ q: 'GAZ', ownership: 'all' }),
    );
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('#catalogue-ownership')).toBeNull();
    expect(root.querySelector('button.primary')).toBeNull();
    expect(root.querySelector('a[href*="addToCollection"]')).toBeNull();
    expect(root.querySelector('.wishlist-action')).not.toBeNull();
  });

  it('opens the preserved search panel and focuses its field from header navigation', async () => {
    const input = fixture.nativeElement.querySelector('#catalogue-query') as HTMLInputElement;
    const scroll = vi.fn();
    Object.defineProperty(input, 'scrollIntoView', { configurable: true, value: scroll });
    queryParams.next(convertToParamMap({ focusSearch: 'true' }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(fixture.nativeElement.querySelector('app-catalogue-filter-toolbar details').open).toBe(
      true,
    );
    expect(document.activeElement).toBe(input);
    expect(scroll).toHaveBeenCalledExactlyOnceWith({ block: 'center', behavior: 'auto' });
  });

  it('waits for reference data before focusing a legacy search link without mixing in manufacturer cards', async () => {
    fixture.destroy();
    const api = TestBed.inject(CatalogueService);
    const overview = new Subject<CatalogueOverview>();
    const brands = new Subject<SearchablePickerOption[]>();
    api.getOverview = () => overview.asObservable();
    vi.spyOn(TestBed.inject(CatalogueFilterOptionsService), 'brands').mockReturnValue(
      brands.asObservable(),
    );
    queryParams.next(convertToParamMap({ focusSearch: 'true' }));
    fixture = TestBed.createComponent(CataloguePage);
    fixture.detectChanges();
    const input = fixture.nativeElement.querySelector('#catalogue-query') as HTMLInputElement;
    const focus = vi.spyOn(input, 'focus');
    const scroll = vi.fn(() => {
      expect(fixture.nativeElement.querySelector('.catalogue-overview')).toBeNull();
    });
    Object.defineProperty(input, 'scrollIntoView', { configurable: true, value: scroll });
    expect(scroll).not.toHaveBeenCalled();
    overview.next({
      manufacturer_count: 16,
      series_count: 0,
      item_count: 20,
      presentation_groups: [],
    });
    overview.complete();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(scroll).not.toHaveBeenCalled();
    brands.next([]);
    brands.complete();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(focus).toHaveBeenCalledExactlyOnceWith({ preventScroll: true });
    expect(scroll).toHaveBeenCalledExactlyOnceWith({ block: 'center', behavior: 'auto' });
    expect(document.activeElement).toBe(input);
  });

  it('does not replace history restoration when authentication readiness arrives after navigation ends', async () => {
    fixture.destroy();
    const authReady = new Subject<AuthUser | null>();
    TestBed.inject(AuthService).ensureInitialized = () => authReady.asObservable();
    const currentNavigation = vi.spyOn(TestBed.inject(Router), 'currentNavigation');
    currentNavigation.mockReturnValue({ trigger: 'popstate' } as Navigation);
    queryParams.next(convertToParamMap({ focusSearch: 'true' }));
    fixture = TestBed.createComponent(CataloguePage);
    fixture.detectChanges();
    currentNavigation.mockReturnValue(null);
    expect(fixture.nativeElement.querySelector('#catalogue-query')).toBeNull();
    const focus = vi.spyOn(HTMLInputElement.prototype, 'focus');
    authReady.next(null);
    authReady.complete();
    fixture.detectChanges();
    await fixture.whenStable();
    const input = fixture.nativeElement.querySelector('#catalogue-query') as HTMLInputElement;
    expect(input).not.toBeNull();
    expect(document.activeElement).not.toBe(input);
    expect(focus).not.toHaveBeenCalled();
    focus.mockRestore();
    currentNavigation.mockRestore();
  });

  it('keeps ordinary model cards focused on favourites with collection actions on their detail page', () => {
    expect(
      fixture.nativeElement.querySelector('app-catalogue-collect-actions button.primary'),
    ).toBeNull();
    expect(fixture.nativeElement.querySelector('.wishlist-action')).not.toBeNull();
    expect(
      fixture.nativeElement.querySelector('a[href="/catalogue/items/catalogue-a"]'),
    ).not.toBeNull();
  });

  it('labels the catalogue overview as manufacturers', () => {
    queryParams.next(convertToParamMap({}));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('#catalogue-makers-title')?.textContent?.trim()).toBe(
      'Manufacturers',
    );
    expect(root.querySelector('#catalogue-model-browser')).toBeNull();
    expect(root.querySelector('input[type="search"]')).toBeNull();
    expect(root.textContent).not.toContain('All models and search');
    expect(root.querySelector('.catalogue-header')?.textContent).toContain(
      'The catalogue brings together scale models of vehicles',
    );
    expect(root.querySelector('.catalogue-header')?.textContent).not.toContain('not a shop');
    expect(root.querySelector('.catalogue-header app-info-disclosure')).toBeNull();
    queryParams.next(convertToParamMap({ q: 'Moskvitch' }));
    fixture.detectChanges();
    expect(root.querySelector('.catalogue-overview')).toBeNull();
    const disclosure = root.querySelector<HTMLButtonElement>(
      '.catalogue-model-browser app-info-disclosure button',
    )!;
    expect(disclosure.getAttribute('aria-label')).toBe('About Catalogue illustrations');
    disclosure.click();
    fixture.detectChanges();
    const note = root.querySelector('.catalogue-model-browser .info-popover')?.textContent;
    expect(note?.replace(/\s+/g, ' ').trim()).toBe(
      'Catalogue illustrations are generated from photos of scale models. Some details may differ from your model.',
    );
  });

  it('focuses and scrolls the manufacturer heading only after a locally selected catalogue page renders', async () => {
    queryParams.next(convertToParamMap({}));
    fixture.detectChanges();
    await fixture.whenStable();
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const root = fixture.nativeElement as HTMLElement;
    const heading = root.querySelector<HTMLHeadingElement>('#catalogue-makers-title')!;
    const scroll = vi.fn(() => root.querySelector('.catalogue-overview-grid strong')?.textContent);
    Object.defineProperty(heading, 'scrollIntoView', { configurable: true, value: scroll });
    const focus = vi.spyOn(heading, 'focus');
    root.querySelector<HTMLButtonElement>('.catalogue-overview button[aria-label="Next"]')!.click();
    fixture.detectChanges();
    expect(scroll).not.toHaveBeenCalled();
    queryParams.next(convertToParamMap({ cataloguePage: '2' }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(document.activeElement).toBe(heading);
    expect(focus).toHaveBeenCalledExactlyOnceWith({ preventScroll: true });
    expect(scroll).toHaveBeenCalledExactlyOnceWith({ block: 'start', behavior: 'auto' });
    // Page one has three groups, three named makers and additional makers 0–8.
    expect(scroll).toHaveReturnedWith('Additional maker 9');
    queryParams.next(convertToParamMap({}));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(focus).toHaveBeenCalledTimes(1);
    expect(scroll).toHaveBeenCalledTimes(1);
  });

  it('uses the navigation label on maker cards without rewriting the full name', () => {
    const api = TestBed.inject(CatalogueService);
    api.listManufacturers = vi.fn(() =>
      of({
        items: [
          {
            id: 'kyiv-maker',
            name: 'Kyiv Toy Factory',
            display_name: 'Kyiv Toy Factory named after Vatutin',
            navigation_label: 'Kyiv Toy Factory',
            item_count: 1,
            series_count: 0,
            created_at: '',
            updated_at: '',
          },
        ],
        page: 1,
        page_size: 100,
        total: 1,
      }),
    );
    fixture.destroy();
    queryParams.next(convertToParamMap({}));
    fixture = TestBed.createComponent(CataloguePage);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const card = root.querySelector<HTMLAnchorElement>(
      '.catalogue-overview-grid a[href="/catalogue/manufacturers/kyiv-maker"]',
    );
    expect(card?.querySelector('strong')?.textContent?.trim()).toBe('Kyiv Toy Factory');
    expect(card?.textContent).not.toContain('named after Vatutin');
  });

  it.each([
    { phone: false, sizes: [15, 15, 5] },
    { phone: true, sizes: [10, 10, 7] },
  ])('paginates manufacturers without duplicates or gaps ($phone)', async ({ phone, sizes }) => {
    fixture.destroy();
    vi.stubGlobal('matchMedia', () => ({ matches: phone }));
    const api = TestBed.inject(CatalogueService);
    const total = sizes.reduce((sum, size) => sum + size, 0);
    // The catalogue includes three groups in addition to the individual manufacturers.
    const manufacturers = Array.from({ length: total - 3 }, (_, index) => ({
      id: `paged-maker-${index}`,
      name: `Paged maker ${index}`,
      item_count: 1,
      series_count: 0,
      created_at: '',
      updated_at: '',
    }));
    api.listManufacturers = () =>
      of({ items: manufacturers, page: 1, page_size: 100, total: manufacturers.length });
    queryParams.next(convertToParamMap({}));
    fixture = TestBed.createComponent(CataloguePage);
    fixture.detectChanges();
    await fixture.whenStable();
    const links: string[] = [];
    for (const [index, count] of sizes.entries()) {
      queryParams.next(convertToParamMap({ cataloguePage: String(index + 1) }));
      fixture.detectChanges();
      await fixture.whenStable();
      const root = fixture.nativeElement as HTMLElement;
      const cards = [...root.querySelectorAll<HTMLLIElement>('.catalogue-overview-grid > li')];
      expect(cards).toHaveLength(count);
      for (const card of cards) {
        expect(card.querySelector('strong')?.textContent?.trim()).toBeTruthy();
        links.push(card.querySelector('a')!.getAttribute('href')!);
      }
      expect(
        root.querySelector('.catalogue-overview [aria-current="page"]')?.textContent?.trim(),
      ).toBe(String(index + 1));
    }
    expect(links).toHaveLength(total);
    expect(new Set(links).size).toBe(total);
    expect(
      fixture.nativeElement.querySelector('.catalogue-overview button[aria-label="Next"]').disabled,
    ).toBe(true);
  });

  it('resizes a result page only across layout boundaries and preserves its first model', () => {
    fixture.destroy();
    const media = new EventTarget();
    vi.stubGlobal('matchMedia', () => media);
    const resize = (matches: boolean) => {
      media.dispatchEvent(Object.assign(new Event('change'), { matches }));
      fixture.detectChanges();
    };
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    listItems.mockClear();
    fixture = TestBed.createComponent(CataloguePage);
    fixture.detectChanges();
    expect(listItems).toHaveBeenLastCalledWith(expect.objectContaining({ page: 2, pageSize: 12 }));
    resize(true);
    expect(listItems).toHaveBeenLastCalledWith(expect.objectContaining({ page: 2, pageSize: 10 }));
    resize(true);
    expect(listItems).toHaveBeenCalledTimes(2);
    resize(false);
    expect(navigate).toHaveBeenCalledExactlyOnceWith(
      [],
      expect.objectContaining({
        queryParams: { page: null },
        queryParamsHandling: 'merge',
        replaceUrl: true,
      }),
    );
  });

  it('renders reference records and uses URL-backed server pagination', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Москвич-426');
    expect(root.textContent).toContain('Page 2 of 3');
    expect(listItems).toHaveBeenCalledWith(
      expect.objectContaining({ q: 'Москвич', page: 2, pageSize: 12 }),
    );
    expect(root.querySelector('a[href="/catalogue/items/catalogue-a"]')).not.toBeNull();
    expect(root.textContent).toContain('No Catalogue image yet');
    expect(root.textContent).toContain('Model manufacturer');
    expect(root.querySelector('.filters-row app-searchable-picker')).not.toBeNull();
    expect(root.textContent).not.toContain('Prototype marque');
    expect(root.querySelector('app-catalogue-media-placeholder')).not.toBeNull();
  });

  it('renders a gallery-sized card image without distorting its intrinsic ratio', () => {
    listItems.mockReturnValueOnce(
      of({
        items: [{ ...item, primary_image: galleryImage }],
        page: 1,
        page_size: 12,
        total: 1,
      } as CatalogueItemPage),
    );
    queryParams.next(convertToParamMap({ q: 'published' }));
    fixture.detectChanges();

    const image = (fixture.nativeElement as HTMLElement).querySelector(
      '.card-image img',
    ) as HTMLImageElement;
    expect(image.getAttribute('src')).toBe('/catalogue-gallery.webp');
    expect(image.getAttribute('width')).toBe('960');
    expect(image.getAttribute('height')).toBe('640');
    expect(image.getAttribute('loading')).toBe('lazy');
    expect(image.getAttribute('decoding')).toBe('async');
    expect(image.parentElement?.matches('span.card-image')).toBe(true);
  });

  it('coalesces late card failures into one refresh of the displayed page without navigating', () => {
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const pending = new Subject<CatalogueItemPage>();
    const second = {
      ...item,
      id: 'catalogue-b',
      name: 'Second model',
      primary_image: { ...galleryImage, media_id: 'media-b', url: '/gallery-b.webp' },
    };
    const displayedPage = {
      items: [{ ...item, primary_image: galleryImage }, second],
      page: 2,
      page_size: 12,
      total: 26,
    };
    listItems.mockReturnValueOnce(of(displayedPage)).mockReturnValueOnce(pending);
    queryParams.next(convertToParamMap({ q: 'published', maker: 'saratov-lineage', page: '2' }));
    fixture.detectChanges();
    listItems.mockClear();

    const root = fixture.nativeElement as HTMLElement;
    const oldImages = root.querySelectorAll<HTMLImageElement>('.card-image img[loading="lazy"]');
    expect(oldImages).toHaveLength(2);
    oldImages.forEach((img) => img.dispatchEvent(new Event('error')));
    fixture.detectChanges();
    expect(root.textContent).toContain('Updating image…');
    expect(listItems).toHaveBeenCalledTimes(1);
    expect(listItems).toHaveBeenCalledWith(
      expect.objectContaining({ q: 'published', manufacturerGroup: 'saratov-lineage', page: 2 }),
    );

    pending.next({
      ...displayedPage,
      items: [
        { ...item, primary_image: { ...galleryImage, url: '/renewed-a.webp' } },
        { ...second, primary_image: { ...second.primary_image, url: '/renewed-b.webp' } },
      ],
    });
    pending.complete();
    fixture.detectChanges();

    const urls = [...root.querySelectorAll('.card-image img[loading="lazy"]')].map((img) =>
      img.getAttribute('src'),
    );
    expect(urls).toEqual(['/renewed-a.webp', '/renewed-b.webp']);
    expect(root.textContent).toContain('Page 2 of 3');
    expect(navigate).not.toHaveBeenCalled();
  });

  it('stops after one automatic refresh and exposes a separate manual retry', () => {
    const displayedPage = {
      items: [{ ...item, primary_image: galleryImage }],
      page: 2,
      page_size: 12,
      total: 25,
    };
    listItems
      .mockReturnValueOnce(of(displayedPage))
      .mockReturnValueOnce(
        of({
          ...displayedPage,
          items: [{ ...item, primary_image: { ...galleryImage, url: '/renewed.webp' } }],
        }),
      )
      .mockReturnValueOnce(
        of({
          ...displayedPage,
          items: [{ ...item, primary_image: { ...galleryImage, url: '/manual.webp' } }],
        }),
      );
    queryParams.next(convertToParamMap({ page: '2' }));
    fixture.detectChanges();
    listItems.mockClear();
    const root = fixture.nativeElement as HTMLElement;

    root.querySelector('.card-image img')!.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    const renewed = root.querySelector('.card-image img')!;
    expect(renewed.getAttribute('src')).toBe('/renewed.webp');
    renewed.dispatchEvent(new Event('error'));
    renewed.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(listItems).toHaveBeenCalledTimes(1);
    expect(root.querySelector('.card-image img')).toBeNull();
    expect(root.querySelector('.card-image [role="status"]')?.textContent).toBe(
      'Image unavailable',
    );
    const retry = [...root.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Retry image',
    );
    expect(retry?.closest('a')).toBeNull();
    retry!.click();
    fixture.detectChanges();
    expect(listItems).toHaveBeenCalledTimes(2);
    expect(root.querySelector('.card-image img')?.getAttribute('src')).toBe('/manual.webp');
  });

  it('keeps a refresh failure local to the card and removes its URL when publication is revoked', () => {
    const displayedPage = {
      items: [{ ...item, primary_image: galleryImage }],
      page: 2,
      page_size: 12,
      total: 25,
    };
    listItems
      .mockReturnValueOnce(of(displayedPage))
      .mockReturnValueOnce(throwError(() => new Error('request failed')))
      .mockReturnValueOnce(of({ ...displayedPage, items: [item] }));
    queryParams.next(convertToParamMap({ page: '2' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector('.card-image img')!.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(root.querySelector('.card-image [role="status"]')?.textContent).toBe(
      'Image unavailable',
    );
    expect(root.textContent).toContain('Page 2 of 3');
    const retry = [...root.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Retry image',
    );
    retry!.click();
    fixture.detectChanges();

    expect(root.querySelector('.card-image img[loading="lazy"]')).toBeNull();
    expect(root.querySelector('app-catalogue-media-placeholder')).not.toBeNull();
    expect(root.textContent).not.toContain('Retry image');
    expect(root.textContent).toContain('Москвич-426');
  });

  it('discards image recovery when a later route response replaces the displayed page', () => {
    const pending = new Subject<CatalogueItemPage>();
    const pageOne = {
      items: [{ ...item, primary_image: galleryImage }],
      page: 1,
      page_size: 12,
      total: 26,
    };
    listItems
      .mockReturnValueOnce(of(pageOne))
      .mockReturnValueOnce(pending)
      .mockReturnValueOnce(
        of({
          ...pageOne,
          items: [{ ...item, primary_image: { ...galleryImage, url: '/page-two.webp' } }],
          page: 2,
        }),
      );
    queryParams.next(convertToParamMap({ q: 'same-model' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector('.card-image img')!.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    queryParams.next(convertToParamMap({ q: 'same-model', page: '2' }));
    fixture.detectChanges();
    pending.next(pageOne);
    pending.complete();
    fixture.detectChanges();

    expect(root.querySelector('.card-image img')?.getAttribute('src')).toBe('/page-two.webp');
    expect(root.textContent).toContain('Page 2 of 3');
  });

  it('asks guests to sign in from a chosen action instead of repeating invitations on cards', () => {
    const auth = TestBed.inject(AuthService) as unknown as {
      user: WritableSignal<Record<string, string> | null>;
    };
    auth.user.set(null);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('#catalogue-ownership')).toBeNull();
    expect(root.textContent).not.toContain('Sign in to use Favourites');
    (root.querySelector('.wishlist-action') as HTMLButtonElement).click();
    fixture.detectChanges();
    const prompt = root.querySelector('[role="dialog"]')!;
    expect(prompt.textContent).toContain('Sign in to use Favourites');
    expect(prompt.querySelector('a')?.getAttribute('href')).toMatch(/^\/login\?returnUrl=/);
  });

  it('exposes Wishlist state without relying on heart colour alone', () => {
    const button = (fixture.nativeElement as HTMLElement).querySelector(
      '.wishlist-action:not(.guest-wishlist-action)',
    ) as HTMLButtonElement;
    expect(button).not.toBeNull();
    expect(button.getAttribute('aria-pressed')).toBe('false');
    expect(button.querySelector('svg.wishlist-heart')?.getAttribute('fill')).toBe('none');

    button.click();
    fixture.detectChanges();
    expect(button.getAttribute('aria-pressed')).toBe('true');
    expect(button.querySelector('svg.wishlist-heart')?.getAttribute('fill')).toBe('currentColor');
  });

  it('creates one linked copy in the shown collection and keeps browsing available', async () => {
    const route = TestBed.inject(ActivatedRoute) as unknown as {
      snapshot: { queryParamMap: ReturnType<typeof convertToParamMap> };
    };
    route.snapshot.queryParamMap = convertToParamMap({ addToCollection: 'garage' });
    queryParams.next(convertToParamMap({ q: 'Москвич', page: '2', addToCollection: 'garage' }));
    fixture.detectChanges();
    const api = TestBed.inject(CollectionService);
    api.listCollections = vi.fn(() =>
      of([
        {
          id: 'garage',
          name: 'My Garage',
          is_default: true,
          archived_at: null,
          description: null,
          slug: 'my-garage',
          item_count: 0,
          duplicate_count: 0,
          created_at: '',
          updated_at: '',
        },
      ]),
    );
    api.createItem = vi.fn(() =>
      of({ id: 'physical-a' } as unknown as import('../core/collection.service').CollectionItem),
    );
    const root = fixture.nativeElement as HTMLElement;
    (
      root.querySelector('app-catalogue-collect-actions button.primary') as HTMLButtonElement
    ).click();
    fixture.detectChanges();
    const dialog = root.querySelector('[role="dialog"]')!;
    expect(dialog.querySelector('option[value="garage"]')?.textContent).toContain('My Garage');
    dialog.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(api.createItem).toHaveBeenCalledExactlyOnceWith('garage', item.name, item.id);
    expect(dialog.textContent).toContain('Added to My Garage.');
    expect(dialog.querySelector('a')?.getAttribute('href')).toBe('/items/physical-a?editDetails=1');
    (dialog.querySelector('.dialog-actions button') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(
      root.querySelector('a[href="/catalogue/items/catalogue-a?addToCollection=garage"]'),
    ).not.toBeNull();
    expect(
      root.querySelector('app-catalogue-collect-actions button.primary')?.textContent,
    ).toContain('Open my copies');
  });

  it('discards a pending owned-copy result when the account changes', () => {
    const route = TestBed.inject(ActivatedRoute) as unknown as {
      snapshot: { queryParamMap: ReturnType<typeof convertToParamMap> };
    };
    route.snapshot.queryParamMap = convertToParamMap({ addToCollection: 'garage' });
    queryParams.next(convertToParamMap({ q: 'Москвич', page: '2', addToCollection: 'garage' }));
    fixture.detectChanges();
    listItems.mockReturnValueOnce(
      of({ items: [{ ...item, owned: true }], page: 1, page_size: 12, total: 1 }),
    );
    queryParams.next(convertToParamMap({ q: item.name, addToCollection: 'garage' }));
    const api = TestBed.inject(CatalogueService);
    const response = new Subject<import('../core/catalogue.service').OwnedCatalogueCopies>();
    api.listOwnedCopies = vi.fn(() => response);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const primary = () =>
      root.querySelector<HTMLButtonElement>('app-catalogue-collect-actions button.primary')!;
    primary().click();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).not.toBeNull();
    const auth = TestBed.inject(AuthService) as unknown as {
      user: WritableSignal<Record<string, string> | null>;
    };
    auth.user.set({ id: 'next-viewer' });
    fixture.detectChanges();
    response.next({
      items: [
        {
          id: 'old-private-copy',
          name: 'Old private name',
          collection_name: 'old',
          created_at: '2026-11-15T00:00:00Z',
        },
      ],
      has_more: false,
    });
    response.complete();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(root.textContent).not.toContain('Old private name');
    expect(primary().textContent).toContain('Add to collection');
  });

  it('suppresses a superseded response after a query change', () => {
    const first = new Subject<CatalogueItemPage>();
    const second = new Subject<CatalogueItemPage>();
    listItems.mockReset();
    listItems.mockReturnValueOnce(first).mockReturnValueOnce(second);

    queryParams.next(convertToParamMap({ q: 'first' }));
    queryParams.next(convertToParamMap({ q: 'second' }));
    second.next({ items: [item], page: 1, page_size: 12, total: 1 });
    second.complete();
    first.next({
      items: [{ ...item, id: 'stale', name: 'Stale record' }],
      page: 1,
      page_size: 12,
      total: 1,
    });
    first.complete();
    fixture.detectChanges();

    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Москвич-426');
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('Stale record');
  });

  it('distinguishes loading, no-result, and failure/retry states', () => {
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const pending = new Subject<CatalogueItemPage>();
    listItems.mockReset();
    listItems.mockReturnValueOnce(pending);
    queryParams.next(convertToParamMap({ q: 'unknown' }));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Loading Catalogue records',
    );

    pending.next({ items: [], page: 1, page_size: 12, total: 0 });
    pending.complete();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('No matching records');
    const clear = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: HTMLButtonElement) => button.textContent?.trim() === 'Clear filters',
    ) as HTMLButtonElement;
    clear.click();
    expect(navigate).toHaveBeenCalledWith(['/catalogue'], {
      queryParams: { addToCollection: null },
    });

    listItems.mockReturnValueOnce(throwError(() => new Error('synthetic failure')));
    queryParams.next(convertToParamMap({ q: 'failure' }));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Catalogue unavailable');

    listItems.mockReturnValueOnce(
      of({ items: [item], page: 1, page_size: 12, total: 1 } as CatalogueItemPage),
    );
    const retry = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: HTMLButtonElement) => button.textContent?.trim() === 'Retry',
    ) as HTMLButtonElement;
    retry.click();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Москвич-426');

    listItems.mockReturnValueOnce(throwError(() => new Error('synthetic page failure')));
    queryParams.next(convertToParamMap({ page: '2' }));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Catalogue page unavailable',
    );

    listItems.mockReturnValueOnce(
      of({ items: [], page: 1, page_size: 12, total: 0 } as CatalogueItemPage),
    );
    queryParams.next(convertToParamMap({ page: '1' }));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('The Catalogue is empty');
  });

  it('collapses only the shared controls while leaving results and pagination available', async () => {
    const root = fixture.nativeElement as HTMLElement;
    const panel = root.querySelector<HTMLDetailsElement>('app-catalogue-filter-toolbar details')!;
    expect(panel.open).toBe(false);
    panel.open = false;
    panel.dispatchEvent(new Event('toggle'));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(panel.open).toBe(false);
    expect(root.querySelector('.catalogue-grid app-catalogue-card')).not.toBeNull();
    expect(root.querySelector('.catalogue-grid')?.closest('details')).toBeNull();
    expect(root.querySelector('app-catalogue-pagination')?.closest('details')).toBeNull();
    queryParams.next(convertToParamMap({ q: 'Moskvitch', page: '3' }));
    fixture.detectChanges();
    expect(panel.open).toBe(false);
    expect(root.querySelector('#catalogue-scale')).toBeNull();
    expect(root.querySelector('app-searchable-picker[label="Series"]')).toBeNull();
  });

  it('keeps filter state in the URL when applying filters', () => {
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    const input = fixture.nativeElement.querySelector('#catalogue-query') as HTMLInputElement;
    input.value = '  Volga  ';
    input.dispatchEvent(new Event('input'));
    const makerPicker = fixture.nativeElement.querySelector(
      'app-catalogue-filter-toolbar [catalogueManufacturerFilter]',
    );
    (makerPicker.querySelector('input') as HTMLInputElement).dispatchEvent(new FocusEvent('focus'));
    fixture.detectChanges();
    (makerPicker.querySelector('[role="option"]') as HTMLElement).click();
    fixture.detectChanges();
    (fixture.nativeElement.querySelector('form') as HTMLFormElement).dispatchEvent(
      new Event('submit'),
    );
    expect(navigate).toHaveBeenCalledWith(
      ['/catalogue'],
      expect.objectContaining({
        queryParams: expect.objectContaining({ q: 'Volga', manufacturer: 'deagostini-id' }),
      }),
    );
  });

  it('renders server-provided maker groups in the searchable picker and preserves URL sorting', () => {
    queryParams.next(convertToParamMap({ maker: 'deagostini', sort: 'article' }));
    fixture.detectChanges();

    const maker = fixture.nativeElement.querySelector(
      '[catalogueManufacturerFilter] input',
    ) as HTMLInputElement;
    maker.dispatchEvent(new FocusEvent('focus'));
    fixture.detectChanges();
    const pickerText = maker.closest('app-searchable-picker')?.textContent ?? '';
    expect(pickerText).toContain('DeAgostini');
    expect(pickerText).toContain('New Maker');
    expect(pickerText).not.toContain('IST Models');
    expect(pickerText).toContain('Nash Avtoprom (NAP)');
    expect(pickerText).toContain('Saratov line');
    expect(listItems).toHaveBeenLastCalledWith(
      expect.objectContaining({ manufacturerGroup: 'deagostini', sort: 'article' }),
    );
  });

  it('keeps descriptions out of manufacturer and section previews at every width', () => {
    queryParams.next(convertToParamMap({}));
    fixture.detectChanges();
    const grid = fixture.nativeElement.querySelector('.catalogue-overview-grid') as HTMLElement;
    expect(grid.querySelector('a[href="/catalogue/manufacturers/new-maker"]')).not.toBeNull();
    expect(grid.querySelector('a[href="/catalogue/manufacturers/deagostini-id"]')).not.toBeNull();
    expect(grid.textContent).not.toContain('A publisher of collector series.');
    expect(grid.textContent).not.toContain('A range of scale models.');
    expect(grid.querySelector('.catalogue-description')).toBeNull();
  });

  it('links public sections and manufacturers to their dedicated pages', () => {
    queryParams.next(convertToParamMap({}));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const deagostini = root.querySelector(
      'a[href="/catalogue/manufacturers/deagostini-id"]',
    ) as HTMLAnchorElement;
    expect(deagostini).not.toBeNull();
    expect(deagostini.querySelector('img')?.getAttribute('src')).toBe(
      '/catalogue-logos/deagostini.webp',
    );
    expect(root.querySelector('a[href="/catalogue/sections/nash-avtoprom"]')).not.toBeNull();
    expect(root.querySelector('a[href="/catalogue/sections/saratov-lineage"]')).not.toBeNull();
    expect(root.querySelector('a[href="/catalogue/manufacturers/new-maker"]')).not.toBeNull();
    const placeholder = root.querySelector(
      'a[href="/catalogue/manufacturers/ist-models"]',
    ) as HTMLAnchorElement;
    expect(placeholder).not.toBeNull();
    expect(placeholder.textContent).toContain('Coming soon');
    expect(placeholder.textContent).not.toContain('0 records');
    expect(placeholder.textContent).not.toContain('future verified records');
  });
});

describe('Catalogue section routes', () => {
  const groups = [
    {
      key: 'saratov-lineage',
      item_count: 52,
      logo_url: '/catalogue-logos/saratov.webp',
      description: 'Saratov manufacturers and their historic model families.',
    },
    {
      key: 'nash-avtoprom',
      item_count: 37,
      logo_url: '/catalogue-logos/nash.webp',
      description: 'A range of scale models.',
    },
  ];
  const paginated = (items: unknown[] = []) =>
    of({ items, page: 1, page_size: 100, total: items.length });
  let listItems: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    listItems = vi.fn((query: CatalogueItemQuery) =>
      of({
        items: [
          {
            ...item,
            manufacturer: { ...item.manufacturer, display_name: 'Tantal' },
            series: { ...item.series, display_name: 'Saratov numbered releases' },
          },
        ],
        page: query.page ?? 1,
        page_size: 12,
        total: groups.find((group) => group.key === query.manufacturerGroup)?.item_count ?? 89,
      }),
    );
    TestBed.configureTestingModule({
      providers: [
        {
          provide: ReleaseFeatures,
          useValue: {
            personalCollectionsEnabled: true,
            exchangeEnabled: false,
            socialEnabled: false,
            legacyWorkspaceEnabled: true,
          },
        },
        provideRouter(
          routes.filter(
            ({ path }) =>
              path === 'catalogue' ||
              path === 'catalogue/search' ||
              path?.startsWith('catalogue/sections/'),
          ),
        ),
        {
          provide: AuthService,
          useValue: { user: signal(null), ensureInitialized: () => of(null) },
        },
        provideLocationMocks(),
        { provide: CollectionService, useValue: {} },
        {
          provide: CatalogueService,
          useValue: {
            listItems,
            listBrands: () => paginated(),
            listSeries: () =>
              paginated([{ ...item.series, display_name: 'Saratov numbered releases' }]),
            listScales: () => paginated([item.scale]),
            listManufacturers: paginated,
            listManufacturerGroups: () => of({ items: groups, total: groups.length }),
            getOverview: () =>
              of({
                presentation_groups: [
                  {
                    key: 'saratov-historical-lineage-v1',
                    description: 'Editorial preparation details',
                  },
                ],
              }),
          },
        },
      ],
    });
  });

  it('waits for the section total before showing a catalogue count to guests', async () => {
    const pending = new Subject<CatalogueManufacturerGroupPage>();
    vi.spyOn(TestBed.inject(CatalogueService), 'listManufacturerGroups').mockReturnValue(pending);
    const harness = await RouterTestingHarness.create('/catalogue/sections/saratov-lineage');
    const root = harness.routeNativeElement!;
    expect(root.querySelector('h1')?.textContent).toContain('Saratov line');
    expect(root.querySelector('.section-count')).toBeNull();
    pending.next({ items: groups, total: groups.length });
    pending.complete();
    harness.detectChanges();
    expect(root.querySelector('.section-count')?.textContent).toContain(
      'In the Catalogue: 52 models',
    );
    expect(root.querySelector('.section-count .owned')).toBeNull();
  });

  it('keeps the dedicated search route separate from the manufacturer index, including an empty query', async () => {
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/catalogue/search', CataloguePage);
    const root = harness.routeNativeElement!;
    expect(root.querySelector('.catalogue-overview')).toBeNull();
    expect(root.querySelector('h1')?.textContent).toContain('Search Catalogue');
    expect(root.querySelector('#catalogue-query')).not.toBeNull();
    const input = root.querySelector<HTMLInputElement>('#catalogue-query')!;
    input.value = '  Volga  ';
    input.dispatchEvent(new Event('input'));
    root.querySelector('form')!.dispatchEvent(new Event('submit'));
    await harness.fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe('/catalogue/search?q=Volga');
    expect(harness.routeNativeElement!.querySelector('.catalogue-overview')).toBeNull();
    const clear = Array.from(harness.routeNativeElement!.querySelectorAll('button')).find(
      (button) => button.textContent?.trim() === 'Clear filters',
    )!;
    clear.click();
    await harness.fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe('/catalogue/search');
    expect(harness.routeNativeElement!.querySelector('#catalogue-query')).not.toBeNull();
    expect(harness.routeNativeElement!.querySelector('.catalogue-overview')).toBeNull();
  });

  it.each([
    ['maker=saratov-lineage', 'saratov-lineage', 'Saratov line', 52],
    ['maker=saratov-historical-lineage-v1', 'saratov-lineage', 'Saratov line', 52],
    ['group=saratov-historical-lineage-v1', 'saratov-lineage', 'Saratov line', 52],
    ['maker=nash-avtoprom', 'nash-avtoprom', 'Nash Avtoprom (NAP)', 37],
  ])('redirects %s before requesting the scoped page', async (legacy, key, title, total) => {
    const query = 'q=Moskvich&series=series-a&scale=scale-a&sort=article&page=2';
    const harness = await RouterTestingHarness.create(`/catalogue?${legacy}&${query}`);
    expect(TestBed.inject(Router).url).toBe(`/catalogue/sections/${key}?${query}`);
    const root = harness.routeNativeElement!;
    expect(root.querySelector('h1')?.textContent).toBe(title);
    expect(root.querySelector('.taxonomy-logo img')?.getAttribute('src')).toBe(
      groups.find((group) => group.key === key)?.logo_url,
    );
    expect(root.querySelector('.taxonomy-description')?.textContent).toBe(
      groups.find((group) => group.key === key)?.description,
    );
    const back = root.querySelector('.catalogue-breadcrumb a');
    expect(back?.getAttribute('href')).toBe('/catalogue');
    expect(back?.textContent?.trim()).toBe('Back to catalogue');
    expect(back?.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
    expect(root.querySelector('.catalogue-overview-grid')).toBeNull();
    expect(root.querySelector('.card-maker')?.textContent?.trim()).toBe('Tantal');
    expect(root.querySelector('.card-meta')?.textContent).toContain('Saratov numbered releases');
    expect(root.textContent).toContain(`Catalogue results: ${total}`);
    expect(listItems).toHaveBeenCalledTimes(1);
    expect(listItems).toHaveBeenCalledWith(
      expect.objectContaining({
        manufacturerGroup: key,
        seriesId: 'series-a',
        scaleId: 'scale-a',
        q: 'Moskvich',
        sort: 'article',
        page: 2,
      }),
    );
  });

  it.each(['q=Volga', 'brand=brand-a', 'page=2', 'scale=scale-a'])(
    'preserves a legacy factory-group model link with %s',
    async (filter) => {
      const harness = await RouterTestingHarness.create(
        `/catalogue?maker=soviet-factory-models&${filter}`,
      );
      expect(TestBed.inject(Router).url).toBe(
        `/catalogue/search?maker=soviet-factory-models&${filter}`,
      );
      expect(
        harness.routeNativeElement!.querySelector('app-catalogue-filter-toolbar'),
      ).not.toBeNull();
      expect(listItems).toHaveBeenLastCalledWith(
        expect.objectContaining({ manufacturerGroup: 'soviet-factory-models' }),
      );
    },
  );

  it('keeps factory-group model searches on the results route when filters change', async () => {
    const harness = await RouterTestingHarness.create(
      '/catalogue/search?maker=soviet-factory-models',
    );
    const root = harness.routeNativeElement!;
    const input = root.querySelector<HTMLInputElement>('#catalogue-query')!;
    input.value = 'Volga';
    input.dispatchEvent(new Event('input'));
    root.querySelector('form')!.dispatchEvent(new Event('submit'));
    await harness.fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe(
      '/catalogue/search?q=Volga&maker=soviet-factory-models',
    );
    expect(listItems).toHaveBeenLastCalledWith(
      expect.objectContaining({
        q: 'Volga',
        manufacturerGroup: 'soviet-factory-models',
        page: 1,
      }),
    );
    expect(harness.routeNativeElement!.querySelector('.catalogue-grid')).not.toBeNull();
  });

  it('keeps section scope on a direct URL, during pagination and after clearing filters', async () => {
    const sectionUrl = '/catalogue/sections/saratov-lineage';
    const harness = await RouterTestingHarness.create(`${sectionUrl}?q=Moskvich&page=2`);
    const router = TestBed.inject(Router);
    const root = harness.routeNativeElement!;
    expect(root.textContent).toContain('Page 2 of 5');
    expect(root.querySelector('.taxonomy-description')?.textContent).toBe(groups[0].description);
    expect(root.textContent).not.toContain('Editorial preparation details');
    expect(root.querySelector('app-catalogue-section-header app-info-disclosure')).toBeNull();

    root
      .querySelector<HTMLButtonElement>('app-catalogue-pagination button[aria-label="Next"]')!
      .click();
    await harness.fixture.whenStable();
    harness.detectChanges();
    expect(router.url).toBe(`${sectionUrl}?q=Moskvich&page=3`);
    expect(root.textContent).toContain('Page 3 of 5');
    const clear = Array.from(root.querySelectorAll('button')).find(
      (button) => button.textContent?.trim() === 'Clear filters',
    )!;
    clear.click();
    await harness.fixture.whenStable();
    harness.detectChanges();
    expect(router.url).toBe(sectionUrl);
    expect(root.textContent).toContain('Page 1 of 5');
    expect(listItems).toHaveBeenLastCalledWith(
      expect.objectContaining({ manufacturerGroup: 'saratov-lineage', q: '', page: 1 }),
    );
  });

  it('distinguishes an empty section from no search matches and restores models when cleared', async () => {
    listItems.mockImplementation((query: CatalogueItemQuery) =>
      of({ items: query.q ? [] : [item], page: 1, page_size: 12, total: query.q ? 0 : 1 }),
    );
    const sectionUrl = '/catalogue/sections/saratov-lineage';
    const harness = await RouterTestingHarness.create(
      `${sectionUrl}?q=VAZ&addToCollection=collection-a`,
    );
    const root = harness.routeNativeElement!;
    expect(root.querySelector('label[for="catalogue-query"]')?.textContent).toContain(
      'Search in this section',
    );
    expect(root.querySelector('.catalogue-state')?.textContent).toContain('No matching records');
    root.querySelector<HTMLButtonElement>('.catalogue-state button')!.click();
    await harness.fixture.whenStable();
    harness.detectChanges();
    expect(TestBed.inject(Router).url).toBe(`${sectionUrl}?addToCollection=collection-a`);
    expect(root.querySelector('.catalogue-state')).toBeNull();
    expect(root.querySelector('.catalogue-grid app-catalogue-card')).not.toBeNull();
    listItems.mockReturnValue(of({ items: [], page: 1, page_size: 12, total: 0 }));
    await harness.navigateByUrl(`${sectionUrl}?sort=title`, CataloguePage);
    expect(harness.routeNativeElement?.querySelector('.catalogue-state')?.textContent).toContain(
      'There are no models in this section yet.',
    );
    expect(
      harness.routeNativeElement?.querySelector('.catalogue-state')?.textContent,
    ).not.toContain('No matching records');
  });

  it('redirects a legacy link from the mounted browse page and restores browse with Back', async () => {
    const browse = '/catalogue?q=original';
    const section = '/catalogue/sections/nash-avtoprom?page=2';
    const router = TestBed.inject(Router);
    router.setUpLocationChangeListener();
    const harness = await RouterTestingHarness.create(browse);

    await harness.navigateByUrl('/catalogue?maker=nash-avtoprom&page=2', CataloguePage);
    expect(router.url).toBe(section);
    expect(harness.routeNativeElement?.querySelector('h1')?.textContent).toBe(
      'Nash Avtoprom (NAP)',
    );
    expect(listItems).toHaveBeenCalledTimes(2);

    const back = firstValueFrom(
      router.events.pipe(filter((event) => event instanceof NavigationEnd)),
    );
    TestBed.inject(Location).back();
    await back;
    harness.detectChanges();
    expect(router.url).toBe(browse);
    expect(harness.routeNativeElement?.querySelector('h1')?.textContent).toBe('Search Catalogue');
    expect(listItems).toHaveBeenLastCalledWith(
      expect.objectContaining({ q: 'original', manufacturerGroup: '', page: 1 }),
    );
  });
});
