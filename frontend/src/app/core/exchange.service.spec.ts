import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { ExchangeService } from './exchange.service';

describe('ExchangeService', () => {
  let service: ExchangeService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(ExchangeService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('wraps owner GET, PUT, and DELETE without sending owner identity', () => {
    service.getOwnerState('item/a').subscribe();
    enableCapability(http);
    const get = http.expectOne('/api/v1/items/item%2Fa/exchange-offer');
    expect(get.request.method).toBe('GET');
    get.flush(ownerState(false));

    service.offer('item/a').subscribe();
    const put = http.expectOne('/api/v1/items/item%2Fa/exchange-offer');
    expect(put.request.method).toBe('PUT');
    expectEmptyJson(put.request);
    put.flush(ownerState(true));

    service.withdraw('item/a').subscribe();
    const remove = http.expectOne('/api/v1/items/item%2Fa/exchange-offer');
    expect(remove.request.method).toBe('DELETE');
    expectEmptyJson(remove.request);
    remove.flush(ownerState(false));
  });

  it('loads Catalogue and profile pages with bounded opaque cursor pagination', () => {
    service.listCatalogueOffers('catalogue/a').subscribe();
    enableCapability(http);
    const catalogue = http.expectOne(
      (request) => request.url === '/api/v1/catalogue/items/catalogue%2Fa/exchange-offers',
    );
    expect(catalogue.request.params.get('limit')).toBe('12');
    expect(catalogue.request.params.has('cursor')).toBe(false);
    catalogue.flush({ items: [], total: 0, next_cursor: null });

    service.listProfileOffers('collector/a', 'opaque+cursor').subscribe();
    const profile = http.expectOne(
      (request) => request.url === '/api/v1/public-profiles/collector%2Fa/exchange-offers',
    );
    expect(profile.request.params.get('cursor')).toBe('opaque+cursor');
    profile.flush({ items: [], total: 0, next_cursor: null });
  });

  it('maps only public Item 404 to a neutral no-offer result', () => {
    let result: unknown = 'pending';
    service.getPublicItemOffer('collector', 'item').subscribe((value) => (result = value));
    enableCapability(http);
    http
      .expectOne('/api/v1/public-profiles/collector/items/item/exchange-offer')
      .flush(
        { detail: { code: 'PUBLIC_RESOURCE_NOT_FOUND' } },
        { status: 404, statusText: 'Not found' },
      );
    expect(result).toBeNull();
  });

  it('does not neutralize non-404 public Item failures', () => {
    let status = 0;
    service.getPublicItemOffer('collector', 'item').subscribe({
      error: (error: HttpErrorResponse) => (status = error.status),
    });
    enableCapability(http);
    http
      .expectOne('/api/v1/public-profiles/collector/items/item/exchange-offer')
      .flush({}, { status: 503, statusText: 'Unavailable' });
    expect(status).toBe(503);
  });

  it('maps inactive lifecycle mutation conflicts to a concise owner explanation', () => {
    expect(
      service.ownerErrorMessage(
        new HttpErrorResponse({
          status: 409,
          error: { detail: { code: 'EXCHANGE_OFFER_ITEM_NOT_ACTIVE' } },
        }),
      ),
    ).toContain('can no longer');
  });

  it('fails closed without calling Exchange endpoints when capability is off', () => {
    let result: unknown;
    service.listCatalogueOffers('catalogue').subscribe((value) => (result = value));
    http.expectOne('/api/v1/runtime-capabilities').flush({ messaging_exchange_enabled: false });
    expect(result).toEqual({ items: [], total: 0, next_cursor: null });
    http.expectNone('/api/v1/catalogue/items/catalogue/exchange-offers');
  });
});

function enableCapability(http: HttpTestingController): void {
  http.expectOne('/api/v1/runtime-capabilities').flush({ messaging_exchange_enabled: true });
}

function ownerState(offered: boolean) {
  return {
    offered,
    effectively_public: offered,
    reason: offered ? 'public_eligible' : 'no_offer',
    offer: null,
  };
}

function expectEmptyJson(request: {
  body: unknown;
  headers: { get(name: string): string | null };
}) {
  expect(request.body).toEqual({});
  expect(request.headers.get('Content-Type')).toBe('application/json');
}
