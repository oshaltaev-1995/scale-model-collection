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

const provenance = {
  requested_catalogue_item_id: 'catalogue-a',
  catalogue_item_id: 'catalogue-a',
  summary: {
    fact_count: 1,
    supported_fact_count: 1,
    unsupported_fact_count: 0,
    conflicting_fact_count: 0,
    multiple_source_fact_count: 0,
    assertion_count: 1,
    truncated: false,
  },
  facts: [
    {
      fact_key: 'name',
      current_value: 'Москвич-426',
      status: 'supported' as const,
      supporting_source_count: 1,
      evidence: [],
    },
  ],
  specialized_evidence: {
    variants: 0,
    article_assignments: 0,
    price_evidence: 0,
    production_assignments: 0,
  },
  media_provenance_separate: true,
};

describe('CatalogueDetailPage', () => {
  let fixture: ComponentFixture<CatalogueDetailPage>;
  let params: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let getItem: ReturnType<typeof vi.fn>;
  let isNotFound: ReturnType<typeof vi.fn>;
  let listCatalogueOffers: ReturnType<typeof vi.fn>;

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
            snapshot: { paramMap: convertToParamMap({ catalogueItemId: item.id }) },
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            getItem,
            getProvenance: () => of(provenance),
            isNotFound,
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

  afterEach(() => TestBed.resetTestingModule());

  it('renders public facts and provenance without a contribution entry point', async () => {
    await configure({ ...record, brand: { id: 'brand-a', name: 'Москвич' } });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('h1')?.textContent).toContain('Москвич-426');
    expect(root.textContent).toContain('not a sale listing');
    expect(root.textContent).toContain('1:43');
    expect(root.textContent).toContain('Scale-model maker / publisher');
    expect(root.textContent).toContain('Prototype marque');
    expect(root.textContent).toContain('Catalogue image under review');
    expect(root.querySelector('app-catalogue-media-placeholder')).not.toBeNull();
    expect(root.textContent).toContain('Supported');
    expect(root.textContent).toContain('Original name');
    expect(root.querySelector('details:not([open])')).not.toBeNull();
    expect(root.querySelector('a[href*="catalogue/contributions"]')).toBeNull();
    expect(root.textContent).not.toContain('Suggest a correction');
    expect(root.textContent).toContain('No collectors have marked this model for exchange yet.');
    expect(listCatalogueOffers).toHaveBeenCalledWith('catalogue-a', undefined);
  });

  it('retains the original source assertion when the public display title differs', async () => {
    await configure({ ...record, name: 'Moskvich-426 station wagon' });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('h1')?.textContent).toContain('Moskvich-426 station wagon');
    const nameFact = Array.from(root.querySelectorAll('details.fact-row')).find((fact) =>
      fact.textContent?.includes('Original name'),
    );
    expect(nameFact?.textContent).toContain('Москвич-426');
    expect(nameFact?.textContent).toContain('Supported');
    expect(nameFact?.textContent).not.toContain('Moskvich-426 station wagon');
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
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Prototype illustration');
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('.catalogue-image-credit'),
    ).toBeNull();
    expect(
      (fixture.nativeElement as HTMLElement).querySelector('app-info-disclosure'),
    ).not.toBeNull();
  });

  it('separates Owner image management from explicit upload with a safe return route', async () => {
    await configure(record);
    fixture.detectChanges();
    await fixture.whenStable();
    const auth = TestBed.inject(AuthService);
    auth.user.update((user) => (user ? { ...user, is_owner_admin: true } : user));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const action = root.querySelector<HTMLAnchorElement>('.detail-image .image-edit-action')!;
    expect(action.textContent).toContain('Manage image');
    expect(action.getAttribute('href')).toBe(
      '/catalogue/manage/items/catalogue-a?return=%2Fcatalogue%2Fitems%2Fcatalogue-a',
    );
    const upload = root.querySelector<HTMLAnchorElement>('.detail-image .image-upload-action')!;
    expect(upload.textContent).toContain('Upload a new image');
    expect(upload.getAttribute('href')).toBe(
      '/catalogue/manage/items/catalogue-a?image=upload&return=%2Fcatalogue%2Fitems%2Fcatalogue-a',
    );
    auth.user.update((user) => (user ? { ...user, is_owner_admin: false } : user));
    fixture.detectChanges();
    expect(root.querySelector('.image-edit-action')).toBeNull();
    expect(root.querySelector('.image-upload-action')).toBeNull();
  });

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

  it('keeps the Wishlist heart separate from its label in neutral and active states', async () => {
    await configure(record);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const button = [...root.querySelectorAll('.detail-actions button')].find((candidate) =>
      candidate.textContent?.includes('Add to Wishlist'),
    ) as HTMLButtonElement;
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
    expect(button.textContent).toContain('In Wishlist');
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
    expect(
      root.querySelector(
        '[data-catalogue-fact="manufacturer"] a[href="/catalogue/manufacturers/tantal"]',
      ),
    ).not.toBeNull();
    expect(
      root.querySelector('[data-catalogue-fact="series"] a[href="/catalogue/series/numbered"]'),
    ).not.toBeNull();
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
    expect(listCatalogueOffers).not.toHaveBeenCalled();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Sign in to add to your collection or Wishlist');
    expect(root.textContent).toContain('Sign in to view exchange offers from collectors.');
    expect(root.textContent).not.toContain(
      'No collectors have marked this model for exchange yet.',
    );
    expect(root.querySelector('a[href^="/login"]')).not.toBeNull();
  });

  it('returns grouped Saratov records to the authoritative public section', async () => {
    await configure({
      ...record,
      series: {
        id: 'radon-series',
        manufacturer_id: 'maker-a',
        name: 'Radon',
        created_at: '',
        updated_at: '',
      },
      catalogue_section: { key: 'saratov-lineage', display_name: 'Saratov line' },
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(
      root.querySelector('a[href="/catalogue/sections/saratov-lineage"]')?.textContent,
    ).toContain('Saratov line');
    expect(root.querySelector('a[href="/catalogue/series/radon-series"]')).toBeNull();
    expect(root.textContent).toContain('Тантал');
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
