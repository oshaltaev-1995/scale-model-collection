import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { catchError, Observable, of, switchMap, throwError } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import type { CataloguePrimaryImage } from './catalogue.service';
import { EMPTY_JSON_REQUEST_OPTIONS, JSON_REQUEST_OPTIONS } from './json-request-options';
import { RuntimeCapabilityService } from './runtime-capability.service';

export type ExchangeOfferReason =
  | 'no_offer'
  | 'public_eligible'
  | 'item_private'
  | 'item_archived'
  | 'item_deleted'
  | 'item_not_owned'
  | 'catalogue_link_missing'
  | 'catalogue_item_unavailable'
  | 'owner_unavailable'
  | 'public_profile_unavailable';

export interface OwnerExchangeOfferState {
  offered: boolean;
  effectively_public: boolean;
  reason: ExchangeOfferReason;
  offer: {
    id: string;
    created_at: string;
    updated_at: string;
  } | null;
}

export interface PublicExchangeOffer {
  presentation?: { description: string; photos: string[] };
  offer_id: string;
  offered_at: string;
  proposal_state: 'available' | 'sign_in' | 'self' | 'messaging_unavailable';
  collector: {
    handle: string;
    display_name: string;
  };
  item: {
    public_id: string;
    name: string;
    condition: string | null;
    catalogue: {
      id: string;
      name: string;
      manufacturer: string;
      brand: string | null;
      series: string | null;
      scale: string | null;
      primary_image: CataloguePrimaryImage | null;
    };
  };
}

export interface PublicExchangeOfferPage {
  items: PublicExchangeOffer[];
  total: number;
  next_cursor: string | null;
}

@Injectable({ providedIn: 'root' })
export class ExchangeService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);
  private readonly capabilities = inject(RuntimeCapabilityService);

  getOwnerState(itemId: string): Observable<OwnerExchangeOfferState> {
    return this.whenEnabled(
      () =>
        this.http.get<OwnerExchangeOfferState>(
          `${this.apiBase}/items/${encodeURIComponent(itemId)}/exchange-offer`,
        ),
      this.disabledOwnerState(),
    );
  }

  publish(
    itemId: string,
    data: {
      description: string;
      photo_ids: string[];
      publish_item: true;
      expected_updated_at: string;
    },
  ): Observable<OwnerExchangeOfferState> {
    return this.http.post<OwnerExchangeOfferState>(
      this.apiBase + '/items/' + encodeURIComponent(itemId) + '/exchange-listing',
      data,
      JSON_REQUEST_OPTIONS,
    );
  }
  offer(itemId: string): Observable<OwnerExchangeOfferState> {
    return this.whenEnabled(
      () =>
        this.http.put<OwnerExchangeOfferState>(
          `${this.apiBase}/items/${encodeURIComponent(itemId)}/exchange-offer`,
          {},
          JSON_REQUEST_OPTIONS,
        ),
      this.disabledOwnerState(),
    );
  }

  withdraw(itemId: string): Observable<OwnerExchangeOfferState> {
    return this.whenEnabled(
      () =>
        this.http.delete<OwnerExchangeOfferState>(
          `${this.apiBase}/items/${encodeURIComponent(itemId)}/exchange-offer`,
          EMPTY_JSON_REQUEST_OPTIONS,
        ),
      this.disabledOwnerState(),
    );
  }

  listCatalogueOffers(
    catalogueItemId: string,
    cursor?: string,
  ): Observable<PublicExchangeOfferPage> {
    return this.whenEnabled(
      () =>
        this.list(
          `${this.apiBase}/catalogue/items/${encodeURIComponent(catalogueItemId)}/exchange-offers`,
          cursor,
        ),
      this.disabledPage(),
    );
  }

  listProfileOffers(handle: string, cursor?: string): Observable<PublicExchangeOfferPage> {
    return this.whenEnabled(
      () =>
        this.list(
          `${this.apiBase}/public-profiles/${encodeURIComponent(handle)}/exchange-offers`,
          cursor,
        ),
      this.disabledPage(),
    );
  }

  getPublicItemOffer(handle: string, publicItemId: string): Observable<PublicExchangeOffer | null> {
    return this.whenEnabled(
      () =>
        this.http
          .get<PublicExchangeOffer>(
            `${this.apiBase}/public-profiles/${encodeURIComponent(handle)}/items/${encodeURIComponent(publicItemId)}/exchange-offer`,
          )
          .pipe(
            catchError((error: unknown) =>
              this.isNeutralNotFound(error) ? of(null) : throwError(() => error),
            ),
          ),
      null,
    );
  }

  isNeutralNotFound(error: unknown): boolean {
    return error instanceof HttpErrorResponse && error.status === 404;
  }

  ownerErrorMessage(error: unknown): string {
    const code = this.errorCode(error);
    if (code === 'EXCHANGE_OFFER_ITEM_NOT_ACTIVE') {
      return $localize`:@@exchangeOwnerInactiveError:This item can no longer be marked for exchange.`;
    }
    return $localize`:@@exchangeOwnerMutationError:Exchange status could not be changed. Try again.`;
  }

  publicErrorMessage(): string {
    return $localize`:@@exchangePublicLoadError:Exchange availability could not be loaded. Try again.`;
  }

  private list(url: string, cursor?: string): Observable<PublicExchangeOfferPage> {
    let params = new HttpParams().set('limit', 12);
    if (cursor) params = params.set('cursor', cursor);
    return this.http.get<PublicExchangeOfferPage>(url, { params });
  }

  private errorCode(error: unknown): string {
    return error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
      ? error.error.detail.code
      : '';
  }

  private whenEnabled<T>(request: () => Observable<T>, disabled: T): Observable<T> {
    return this.capabilities
      .load()
      .pipe(switchMap((enabled) => (enabled ? request() : of(disabled))));
  }

  private disabledOwnerState(): OwnerExchangeOfferState {
    return { offered: false, effectively_public: false, reason: 'no_offer', offer: null };
  }

  private disabledPage(): PublicExchangeOfferPage {
    return { items: [], total: 0, next_cursor: null };
  }
}
