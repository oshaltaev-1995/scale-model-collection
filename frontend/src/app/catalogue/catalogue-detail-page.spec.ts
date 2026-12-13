import { signal, WritableSignal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { vi } from 'vitest';

import {
  CatalogueItemReference,
  CataloguePrimaryImage,
  CatalogueService,
} from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { ReleaseFeatures } from '../core/release-features';
import { CollectionService } from '../core/collection.service';
import { ExchangeService, PublicExchangeOfferPage } from '../core/exchange.service';
import { PublicProfileService } from '../core/public-profile.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { CatalogueDetailPage } from './catalogue-detail-page';

const record: CatalogueItemReference = {
  id: 'catalogue-a',
  manufacturer: { id: 'maker-a', name: 'Тантал', created_at: '', updated_at: '' },
  brand: { id: 'brand-a', name: 'Москвич' },
  series: null,
  scale: { id: 'scale-a', denominator: 43, display_name: '1:43', created_at: '', updated_at: '' },
  name: 'Москвич-426',
  article_number: 'A1',
  issue_number: null,
  prototype_model: '426',
  colour_name: null,
  release_date: '1970-01-01',
  created_at: '',
  updated_at: '',
  aliases: ['Moskvich 426'],
  merged_into_id: null,
  merged_at: null,
  primary_image: null,
};

const detailImage: CataloguePrimaryImage = {
  media_id: 'media-detail',
  url: '/catalogue-detail.webp',
  url_expires_at: '2026-10-16T04:00:00Z',
  media_type: 'image/webp',
  width: 1536,
  height: 1024,
  view_type: 'front',
  content_kind: 'prototype_illustration',
  prototype_granularity: 'exact_modification',
  alt_text: 'Тантал Москвич-426',
  attribution_required: false,
  public_attribution: null,
};

describe('CatalogueDetailPage', () => {
  let fixture: ComponentFixture<CatalogueDetailPage>;
  let params: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let getItem: ReturnType<typeof vi.fn>;
  let isNotFound: ReturnType<typeof vi.fn>;
  let listCatalogueOffers: ReturnType<typeof vi.fn>;
  let originalOverflow: string;

  beforeEach(() => {
    originalOverflow = document.body.style.overflow;
  });

  async function configure(
    item: CatalogueItemReference = record,
    exchangeResult = of<PublicExchangeOfferPage>({ items: [], total: 0, next_cursor: null }),
  ): Promise<void> {
    params = new BehaviorSubject(convertToParamMap({ catalogueItemId: item.id }));
    getItem = vi.fn(() => of(item));
    isNotFound = vi.fn(() => false);
    listCatalogueOffers = vi.fn(() => exchangeResult);
    await TestBed.configureTestingModule({
      imports: [CatalogueDetailPage],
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
            paramMap: params,
            snapshot: {
              paramMap: convertToParamMap({ catalogueItemId: item.id }),
              queryParamMap: convertToParamMap({}),
            },
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            getItem,
            getProvenance: vi.fn(),
            isNotFound,
            errorMessage: () => 'Catalogue unavailable',
          },
        },
        {
          provide: CollectionService,
          useValue: {
            addCatalogueWishlist: vi.fn(() => of({ state: 'active', id: 'wish-a' })),
            dismissWishlist: vi.fn(() => of({ state: 'dismissed', id: 'wish-a' })),
            listCollections: vi.fn(() => of([])),
            createItem: vi.fn(),
          },
        },
        {
          provide: ExchangeService,
          useValue: {
            listCatalogueOffers,
            publicErrorMessage: () => 'Exchange unavailable',
          },
        },
        {
          provide: PublicProfileService,
          useValue: {
            getOwn: () =>
              of({ status: 'active', handle: 'viewer', display_name: 'Viewer', updated_at: '' }),
          },
        },
        {
          provide: RuntimeCapabilityService,
          useValue: { messagingExchangeEnabled: signal(true), load: () => of(true) },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueDetailPage);
  }

  afterEach(() => {
    TestBed.resetTestingModule();
    document.body.style.overflow = originalOverflow;
  });

  it.each(['guest', 'user', 'owner'])(
    'keeps personal collection and exchange closed for current-web %s despite legacy query/capability',
    async (role) => {
      await configure({ ...record, owned: true });
      Object.assign(TestBed.inject(ReleaseFeatures), {
        personalCollectionsEnabled: false,
        exchangeEnabled: false,
        socialEnabled: false,
        legacyWorkspaceEnabled: false,
      });
      const user = TestBed.inject(AuthService).user as WritableSignal<unknown>;
      user.set(role === 'guest' ? null : { id: 'viewer', is_owner_admin: role === 'owner' });
      Object.assign(TestBed.inject(ActivatedRoute).snapshot, {
        queryParamMap: convertToParamMap({ addToCollection: 'legacy-collection' }),
      });
      const ownProfile = vi.spyOn(TestBed.inject(PublicProfileService), 'getOwn');
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelector('.detail-actions app-catalogue-collect-actions')).toBeNull();
      expect(root.querySelector('app-catalogue-collect-actions button.primary')).toBeNull();
      expect(root.querySelector('.exchange-section')).toBeNull();
      expect(root.querySelector('.detail-image .wishlist-action')).not.toBeNull();
      expect(
        root.querySelector('a[href^="/collections"], a[href^="/items"], a[href^="/u/"]'),
      ).toBeNull();
      expect(ownProfile).not.toHaveBeenCalled();
      expect(listCatalogueOffers).not.toHaveBeenCalled();
      expect(TestBed.inject(CollectionService).listCollections).not.toHaveBeenCalled();
      expect(TestBed.inject(CollectionService).createItem).not.toHaveBeenCalled();
      const actions = fixture.componentInstance as unknown as {
        retryOffers(): void;
        loadMoreOffers(): void;
      };
      actions.retryOffers();
      actions.loadMoreOffers();
      expect(listCatalogueOffers).not.toHaveBeenCalled();
    },
  );

  it('renders public model facts without technical provenance or a contribution entry point', async () => {
    await configure({ ...record, brand: { id: 'brand-a', name: 'Москвич' } });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('h1')?.textContent).toContain('Москвич-426');
    expect(root.textContent).toContain('1:43');
    expect(root.textContent).toContain('Scale-model maker / publisher');
    expect(root.textContent).toContain('Prototype marque');
    expect(root.textContent).toContain('No Catalogue image yet');
    expect(root.querySelector('app-catalogue-media-placeholder')).not.toBeNull();
    expect(root.querySelector('.provenance')).toBeNull();
    expect(root.textContent).not.toContain('Sources and provenance');
    expect(root.textContent).not.toContain('Original name');
    expect(TestBed.inject(CatalogueService).getProvenance).not.toHaveBeenCalled();
    expect(root.querySelector('.detail-image-zoom')).toBeNull();
    expect(root.querySelector('a[href*="catalogue/contributions"]')).toBeNull();
    expect(root.textContent).not.toContain('Suggest a correction');
    expect(root.textContent).toContain('No collectors have marked this model for exchange yet.');
    expect(listCatalogueOffers).toHaveBeenCalledWith('catalogue-a', undefined);
  });

  it('renders the available model facts as an accessible two-column table', async () => {
    await configure({ ...record, prototype_production_years: '1967–1976' });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const table = root.querySelector<HTMLTableElement>('.facts table')!;
    expect(table).not.toBeNull();
    expect(table.getAttribute('aria-labelledby')).toBe('catalogue-facts-title');
    expect(root.querySelector('#catalogue-facts-title')?.textContent?.trim()).toBe(
      'Model information',
    );
    expect(
      [...table.querySelectorAll('thead th[scope="col"]')].map((cell) => cell.textContent?.trim()),
    ).toEqual(['Specification', 'Details']);
    const rows = [...table.querySelectorAll('tbody tr')];
    expect(rows.length).toBeGreaterThan(1);
    for (const row of rows) {
      expect(row.querySelector('th[scope="row"]')?.textContent?.trim()).toBeTruthy();
      expect(row.querySelector('td')?.textContent?.trim()).toBeTruthy();
    }
    expect(table.textContent).toContain('Тантал');
    expect(table.textContent).toContain('Москвич');
    expect(table.textContent).toContain('1:43');
    expect(table.textContent).toContain('A1');
    expect(table.textContent).toContain('1967–1976');
    expect(table.textContent).toContain('Moskvich 426');
    expect(root.querySelector('h1')?.textContent).toBe(record.name);
    expect(root.querySelector('.detail-section-header h2')?.textContent).toContain(
      record.manufacturer.name,
    );
  });

  it('omits unavailable optional facts without inventing values or series links', async () => {
    await configure({
      ...record,
      brand: null,
      scale: null,
      article_number: null,
      issue_number: null,
      prototype_model: null,
      prototype_production_years: null,
      colour_name: null,
      release_date: null,
      aliases: [],
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const table = root.querySelector<HTMLTableElement>('.facts table')!;
    expect(table.querySelectorAll('tbody tr')).toHaveLength(1);
    expect(table.querySelector('[data-catalogue-fact="manufacturer"] td')?.textContent).toContain(
      'Тантал',
    );
    expect(table.querySelector('[data-catalogue-fact="series"]')).toBeNull();
    expect(table.textContent).not.toMatch(/undefined|null|1:43/u);
    expect(
      [...root.querySelectorAll('.detail-breadcrumbs a')].map((link) => link.getAttribute('href')),
    ).toEqual(['/catalogue', '/catalogue/manufacturers/maker-a']);
  });

  it('renders the detail derivative at its intrinsic dimensions without eager fallback requests', async () => {
    await configure({ ...record, primary_image: detailImage });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const image = (fixture.nativeElement as HTMLElement).querySelector(
      '.detail-image img',
    ) as HTMLImageElement;
    expect(image.getAttribute('src')).toBe('/catalogue-detail.webp');
    expect(image.getAttribute('width')).toBe('1536');
    expect(image.getAttribute('height')).toBe('1024');
    expect(image.getAttribute('decoding')).toBe('async');
    expect(image.getAttribute('fetchpriority')).toBe('high');
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain(
      'Catalogue illustration',
    );
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain(
      'Prototype illustration',
    );
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('.detail-image-caption'),
    ).toBeNull();
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('.catalogue-image-credit'),
    ).toBeNull();
    expect((fixture.nativeElement as HTMLElement).querySelector('app-info-disclosure')).toBeNull();
  });

  it.each(['Escape', 'close', 'backdrop'] as const)(
    'opens the existing detail image for guests and closes via %s with focus and scroll restored',
    async (method) => {
      await configure({ ...record, primary_image: detailImage });
      TestBed.inject(AuthService).user.set(null);
      document.body.style.overflow = 'clip';
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      const trigger = root.querySelector<HTMLButtonElement>('.detail-image-zoom')!;
      expect(trigger.getAttribute('aria-label')).toBe('Enlarge image');
      expect(trigger.getAttribute('aria-haspopup')).toBe('dialog');
      expect(trigger.querySelector('.wishlist-action')).toBeNull();
      expect(root.querySelector('.detail-image-favourite')).not.toBeNull();
      trigger.click();
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
      const dialog = root.querySelector<HTMLElement>('.photo-viewer[role="dialog"]')!;
      const close = dialog.querySelector<HTMLButtonElement>('.viewer-close')!;
      expect(dialog.getAttribute('aria-modal')).toBe('true');
      expect(dialog.querySelector('img')?.getAttribute('src')).toBe(detailImage.url);
      expect(dialog.querySelector('img')?.getAttribute('alt')).toBe(detailImage.alt_text);
      expect(getItem).toHaveBeenCalledTimes(1);
      expect(TestBed.inject(CatalogueService).getProvenance).not.toHaveBeenCalled();
      expect(document.body.style.overflow).toBe('hidden');
      expect(document.activeElement).toBe(close);
      for (const shiftKey of [false, true]) {
        const tab = new KeyboardEvent('keydown', {
          key: 'Tab',
          shiftKey,
          bubbles: true,
          cancelable: true,
        });
        close.dispatchEvent(tab);
        expect(tab.defaultPrevented).toBe(true);
        expect(document.activeElement).toBe(close);
      }
      dialog.querySelector('img')!.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
      fixture.detectChanges();
      expect(root.querySelector('.photo-viewer')).not.toBeNull();
      if (method === 'Escape')
        document.dispatchEvent(
          new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }),
        );
      else if (method === 'close') close.click();
      else
        root
          .querySelector('.photo-viewer-backdrop')!
          .dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
      fixture.detectChanges();
      await fixture.whenStable();
      expect(root.querySelector('.photo-viewer')).toBeNull();
      expect(document.body.style.overflow).toBe('clip');
      expect(document.activeElement).toBe(trigger);
    },
  );

  it('keeps required image credit in the enlarged view and closes it on catalogue navigation', async () => {
    await configure({
      ...record,
      primary_image: {
        ...detailImage,
        attribution_required: true,
        public_attribution: 'Permitted archive credit',
      },
    });
    fixture.detectChanges();
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.detail-image-zoom')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('.photo-viewer figcaption')?.textContent).toContain(record.name);
    expect(root.querySelector('.photo-viewer figcaption')?.textContent).toContain(
      'Permitted archive credit',
    );
    getItem.mockReturnValueOnce(
      of({ ...record, id: 'catalogue-b', name: 'Another model', primary_image: detailImage }),
    );
    params.next(convertToParamMap({ catalogueItemId: 'catalogue-b' }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('.photo-viewer')).toBeNull();
    expect(document.body.style.overflow).toBe(originalOverflow);
    expect(root.querySelector('h1')?.textContent).toBe('Another model');
    expect(getItem).toHaveBeenCalledTimes(2);
    expect(TestBed.inject(CatalogueService).getProvenance).not.toHaveBeenCalled();
  });

  it.each([{ image: null }, { image: detailImage }])(
    'keeps one Owner model editor entry point without a separate image action',
    async ({ image }) => {
      await configure({ ...record, primary_image: image });
      fixture.detectChanges();
      await fixture.whenStable();
      const auth = TestBed.inject(AuthService);
      auth.user.update((user) => (user ? { ...user, is_owner_admin: true } : user));
      fixture.detectChanges();
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelectorAll('.detail-image a')).toHaveLength(0);
      const actions = root.querySelectorAll<HTMLAnchorElement>('.detail-actions a');
      expect(actions).toHaveLength(1);
      expect(actions[0]?.textContent?.trim()).toBe('Edit model');
      expect(actions[0]?.getAttribute('href')).toBe(
        '/catalogue/manage/items/catalogue-a?edit=1&return=%2Fcatalogue%2Fitems%2Fcatalogue-a',
      );
      expect(root.textContent).not.toContain('Change image');
      expect(root.textContent).not.toContain('Add image');
      auth.user.update((user) => (user ? { ...user, is_owner_admin: false } : user));
      fixture.detectChanges();
      expect(root.querySelector('.image-edit-action')).toBeNull();
      expect(root.querySelector('.detail-actions a')).toBeNull();
    },
  );

  it('keeps explicit image credit in the caption flow instead of covering the artwork', async () => {
    await configure({
      ...record,
      primary_image: {
        ...detailImage,
        content_kind: 'photograph',
        prototype_granularity: null,
        attribution_required: true,
        public_attribution: 'Archive image · permitted credit',
      },
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const credit = root.querySelector('.detail-image-caption .catalogue-image-credit');
    expect(credit?.textContent).toContain('Archive image · permitted credit');
    expect(root.querySelector('.detail-image-frame .catalogue-image-credit')).toBeNull();
    expect(root.querySelector('.image-kind-label')).toBeNull();
  });

  it('keeps the Favourites heart separate from its label in neutral and active states', async () => {
    await configure(record);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const button = root.querySelector<HTMLButtonElement>(
      '.detail-image app-catalogue-collect-actions .wishlist-action',
    )!;
    expect(root.querySelectorAll('.wishlist-action')).toHaveLength(1);
    expect(root.querySelector('.detail-actions .wishlist-action')).toBeNull();
    expect(button).toBeTruthy();
    expect(button.querySelectorAll(':scope > span')).toHaveLength(2);
    expect(button.querySelector('span[aria-hidden="true"]')?.textContent).toBe('♡');
    expect(button.classList.contains('active')).toBe(false);
    expect(button.getAttribute('aria-pressed')).toBe('false');

    button.click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(button.querySelector('span[aria-hidden="true"]')?.textContent).toBe('♥');
    expect(button.textContent).toContain('In Favourites');
    expect(button.classList.contains('active')).toBe(true);
    expect(button.getAttribute('aria-pressed')).toBe('true');
  });

  it('links the visible maker and series facts to their canonical Catalogue destinations', async () => {
    await configure({
      ...record,
      manufacturer: { ...record.manufacturer, public_slug: 'tantal' },
      series: {
        id: 'series-a',
        manufacturer_id: 'maker-a',
        name: 'Numbered',
        public_slug: 'numbered',
        created_at: '',
        updated_at: '',
      },
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(
      root.querySelector('.record-maker[href="/catalogue/manufacturers/tantal"]'),
    ).not.toBeNull();
    expect(root.querySelector('.detail-section-header h2')?.textContent).toContain('Numbered');
    expect(
      root.querySelector(
        '[data-catalogue-fact="manufacturer"] a[href="/catalogue/manufacturers/tantal"]',
      ),
    ).not.toBeNull();
    expect(
      root.querySelector('[data-catalogue-fact="series"] a[href="/catalogue/series/numbered"]'),
    ).not.toBeNull();
    expect(
      [...root.querySelectorAll('.detail-breadcrumbs a')].map((link) => link.getAttribute('href')),
    ).toEqual(['/catalogue', '/catalogue/manufacturers/tantal', '/catalogue/series/numbered']);
  });

  it('loads a guest detail without private profile calls and offers sign-in actions', async () => {
    await configure(record);
    const auth = TestBed.inject(AuthService) as unknown as {
      user: WritableSignal<Record<string, string> | null>;
    };
    auth.user.set(null);
    const profiles = TestBed.inject(PublicProfileService);
    const getOwn = vi.spyOn(profiles, 'getOwn');

    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(getOwn).not.toHaveBeenCalled();
    expect(TestBed.inject(CatalogueService).getProvenance).not.toHaveBeenCalled();
    expect(listCatalogueOffers).not.toHaveBeenCalled();
    const root = fixture.nativeElement as HTMLElement;
    expect(
      root.querySelector('app-catalogue-collect-actions button.primary')?.textContent,
    ).toContain('Add to collection');
    expect(root.textContent).toContain('Sign in to view exchange offers from collectors.');
    expect(root.textContent).not.toContain(
      'No collectors have marked this model for exchange yet.',
    );
    expect(root.querySelector('a[href^="/login"]')).not.toBeNull();
  });

  it.each([
    { action: '.detail-actions button.primary', title: 'Sign in to add to your collection' },
    { action: '.detail-image .wishlist-action', title: 'Sign in to use Favourites' },
  ])(
    'opens the guest sign-in dialog for $title without private collection requests',
    async ({ action, title }) => {
      await configure(record);
      TestBed.inject(AuthService).user.set(null);
      const router = TestBed.inject(Router);
      vi.spyOn(router, 'url', 'get').mockReturnValue(
        '/catalogue/items/catalogue-a?addToCollection=collection-a',
      );
      const collections = TestBed.inject(CollectionService);
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();

      const root = fixture.nativeElement as HTMLElement;
      root.querySelector<HTMLButtonElement>(action)!.click();
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
      const dialog = root.querySelector<HTMLElement>('.collect-dialog[role="dialog"]')!;
      expect(dialog).not.toBeNull();
      expect(dialog.querySelector('h2')?.textContent?.trim()).toBe(title);
      expect(dialog.querySelector('a[href^="/login"]')?.getAttribute('href')).toBe(
        '/login?returnUrl=%2Fcatalogue%2Fitems%2Fcatalogue-a%3FaddToCollection%3Dcollection-a',
      );
      expect(collections.listCollections).not.toHaveBeenCalled();
      expect(collections.createItem).not.toHaveBeenCalled();
      expect(collections.addCatalogueWishlist).not.toHaveBeenCalled();
      expect(collections.dismissWishlist).not.toHaveBeenCalled();
    },
  );

  it.each(['saratov-lineage', 'saratov-historical-lineage-v1'])(
    'uses the short Saratov section label for the canonical %s grouping',
    async (sectionKey) => {
      await configure({
        ...record,
        series: {
          id: 'radon-series',
          manufacturer_id: 'maker-a',
          name: 'Radon',
          created_at: '',
          updated_at: '',
        },
        catalogue_section: { key: sectionKey, display_name: 'Saratov historical lineage' },
      });
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();

      const root = fixture.nativeElement as HTMLElement;
      expect(
        root.querySelector('a[href="/catalogue/sections/saratov-lineage"]')?.textContent,
      ).toContain('Saratov line');
      expect(root.querySelector('a[href="/catalogue/series/radon-series"]')).toBeNull();
      expect(root.querySelector('.detail-section-title h2')?.textContent?.trim()).toBe(
        'Saratov line',
      );
      expect(root.querySelector('.record-maker-heading')?.textContent?.trim()).toBe('Тантал');
      expect(root.querySelector('[data-catalogue-fact=manufacturer] td')?.textContent?.trim()).toBe(
        'Тантал',
      );
      expect(root.querySelector('[data-catalogue-fact=series] td')?.textContent?.trim()).toBe(
        'Radon',
      );
      expect(root.textContent).not.toContain('Saratov historical lineage');
      expect(
        [...root.querySelectorAll('.detail-breadcrumbs a')].map((link) =>
          link.getAttribute('href'),
        ),
      ).toEqual(['/catalogue', '/catalogue/sections/saratov-lineage']);
    },
  );

  it('does not rename user-entered maker or series labels outside the canonical Saratov section', async () => {
    await configure({
      ...record,
      manufacturer: { ...record.manufacturer, display_name: 'Saratov historical lineage workshop' },
      series: {
        id: 'authored-series',
        manufacturer_id: 'maker-a',
        name: 'Saratov historical lineage',
        created_at: '',
        updated_at: '',
      },
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.detail-section-title h2')?.textContent?.trim()).toBe(
      'Saratov historical lineage',
    );
    expect(root.querySelector('.record-maker-heading')?.textContent?.trim()).toBe(
      'Saratov historical lineage workshop',
    );
    expect(root.querySelector('a[href="/catalogue/sections/saratov-lineage"]')).toBeNull();
  });

  it('renders safe collector rows and appends cursor pages without marketplace wording', async () => {
    const list = vi
      .fn()
      .mockReturnValueOnce(
        of({ items: [offer('offer-a', 'item-a')], total: 2, next_cursor: 'next' }),
      )
      .mockReturnValueOnce(
        of({ items: [offer('offer-b', 'item-b')], total: 2, next_cursor: null }),
      );
    await configure(record);
    listCatalogueOffers.mockImplementation(list);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Collector One');
    expect(root.textContent).toContain('@collector-one');
    expect(root.textContent).toContain('2available for exchange');
    expect(root.querySelector('a[href="/u/collector-one"]')).not.toBeNull();
    expect(root.querySelector('a[href="/u/collector-one/items/item-a"]')).not.toBeNull();
    expect(root.textContent).toContain('Propose exchange');
    const exchangeSection = root.querySelector('.exchange-section') as HTMLElement;
    expect(exchangeSection.textContent?.toLowerCase()).not.toContain('seller');
    expect(exchangeSection.textContent?.toLowerCase()).not.toContain('listing');

    const loadMore = [...root.querySelectorAll('button')].find((button) =>
      button.textContent?.includes('Load more'),
    ) as HTMLButtonElement;
    loadMore.click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(listCatalogueOffers).toHaveBeenLastCalledWith('catalogue-a', 'next');
    expect(root.textContent).toContain('Physical item-b');
  });

  it('keeps a blocked-pair offer visible while disabling its messaging action', async () => {
    await configure(
      record,
      of({
        items: [
          { ...offer('offer-blocked', 'item-blocked'), proposal_state: 'messaging_unavailable' },
        ],
        total: 1,
        next_cursor: null,
      }),
    );
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Physical item-blocked');
    expect(root.textContent).not.toContain('Propose exchange');
    expect(root.textContent).toContain(
      'Exchange messaging is unavailable between these collectors.',
    );
  });

  it('adopts the backend-provided canonical identity for a merged record', async () => {
    await configure({ ...record, id: 'retired-a', merged_into_id: 'canonical-b' });
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    fixture.detectChanges();
    await fixture.whenStable();
    expect(navigate).toHaveBeenCalledWith(['/catalogue/items', 'canonical-b'], {
      replaceUrl: true,
    });
    expect(listCatalogueOffers).not.toHaveBeenCalled();
  });

  it('renders a safe not-found state without leaking a record', async () => {
    await configure();
    getItem.mockReturnValueOnce(throwError(() => new Error('synthetic not found')));
    isNotFound.mockReturnValue(true);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Catalogue record not found');
    expect(root.textContent).not.toContain('Москвич-426');
  });
});

function offer(offerId: string, itemId: string) {
  return {
    offer_id: offerId,
    offered_at: '2026-10-05T10:00:00Z',
    proposal_state: 'available' as const,
    collector: { handle: 'collector-one', display_name: 'Collector One' },
    item: {
      public_id: itemId,
      name: `Physical ${itemId}`,
      condition: 'excellent',
      catalogue: {
        id: 'catalogue-a',
        name: 'Москвич-426',
        manufacturer: 'Тантал',
        brand: 'Москвич',
        series: 'Numbered',
        scale: '1:43',
        primary_image: null,
      },
    },
  };
}
