import { DatePipe } from '@angular/common';
import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { catchError, finalize, of, Subscription } from 'rxjs';

import {
  CatalogueFactProvenance,
  CatalogueItemProvenance,
  CatalogueItemReference,
  CatalogueService,
} from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { CollectionService } from '../core/collection.service';
import { conditionLabel } from '../core/condition-label';
import { localizedCountNoun } from '../core/localized-count';
import {
  ExchangeService,
  PublicExchangeOffer,
  PublicExchangeOfferPage,
} from '../core/exchange.service';
import { PublicProfileService } from '../core/public-profile.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { ExchangeMessageDialog } from '../messages/exchange-message-dialog';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';
import { InfoDisclosure } from '../ui/info-disclosure';

@Component({
  imports: [CatalogueMediaPlaceholder, DatePipe, ExchangeMessageDialog, InfoDisclosure, RouterLink],
  selector: 'app-catalogue-detail-page',
  styleUrl: './catalogue-detail-page.scss',
  templateUrl: './catalogue-detail-page.html',
})
export class CatalogueDetailPage implements OnInit, OnDestroy {
  protected readonly conditionLabel = conditionLabel;
  protected readonly assertionNoun = (count: number): string =>
    localizedCountNoun(count, 'assertion');
  private readonly api = inject(CatalogueService);
  protected readonly auth = inject(AuthService);
  private readonly collectionsApi = inject(CollectionService);
  private readonly exchange = inject(ExchangeService);
  private readonly profiles = inject(PublicProfileService);
  protected readonly capabilities = inject(RuntimeCapabilityService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private routeSubscription?: Subscription;
  private itemRequest?: Subscription;
  private provenanceRequest?: Subscription;
  private offersRequest?: Subscription;
  private ownProfileRequest?: Subscription;
  private authRequest?: Subscription;
  private requestGeneration = 0;

  protected readonly item = signal<CatalogueItemReference | null>(null);
  protected readonly provenance = signal<CatalogueItemProvenance | null>(null);
  protected readonly loading = signal(true);
  protected readonly provenanceLoading = signal(false);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');
  protected readonly provenanceError = signal('');
  protected readonly offers = signal<PublicExchangeOffer[]>([]);
  protected readonly offersTotal = signal(0);
  protected readonly offersCursor = signal<string | null>(null);
  protected readonly offersLoading = signal(false);
  protected readonly offersLoadingMore = signal(false);
  protected readonly offersError = signal('');
  protected readonly offersPageError = signal('');
  protected readonly ownHandle = signal<string | null>(null);
  protected readonly exchangeComposeOffer = signal<PublicExchangeOffer | null>(null);
  protected readonly wishlistBusy = signal(false);
  protected readonly wishlistError = signal('');

  ngOnInit(): void {
    this.authRequest = this.auth.ensureInitialized().subscribe(() => this.initializePage());
  }

  private initializePage(): void {
    if (this.auth.user()) {
      this.ownProfileRequest = this.profiles
        .getOwn()
        .pipe(catchError(() => of(null)))
        .subscribe((profile) =>
          this.ownHandle.set(profile?.status === 'active' ? profile.handle : null),
        );
    }
    this.routeSubscription = this.route.paramMap.subscribe((params) => {
      const id = params.get('catalogueItemId');
      if (id) this.load(id);
    });
  }

  ngOnDestroy(): void {
    this.requestGeneration += 1;
    this.routeSubscription?.unsubscribe();
    this.authRequest?.unsubscribe();
    this.itemRequest?.unsubscribe();
    this.provenanceRequest?.unsubscribe();
    this.offersRequest?.unsubscribe();
    this.ownProfileRequest?.unsubscribe();
  }

  protected retry(): void {
    const id = this.route.snapshot.paramMap.get('catalogueItemId');
    if (id) this.load(id);
  }

  protected retryProvenance(): void {
    const current = this.item();
    if (current) this.loadProvenance(current.id, this.requestGeneration);
  }

  protected retryOffers(): void {
    const current = this.item();
    if (current) this.loadOffers(current.id, this.requestGeneration, false);
  }

  protected loadMoreOffers(): void {
    const current = this.item();
    if (current && this.offersCursor() && !this.offersLoadingMore()) {
      this.loadOffers(current.id, this.requestGeneration, true);
    }
  }

  protected offerIdentity(offer: PublicExchangeOffer): string {
    return [
      offer.item.catalogue.manufacturer,
      offer.item.catalogue.series,
      offer.item.catalogue.scale,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  protected offerItemLinkLabel(offer: PublicExchangeOffer): string {
    return $localize`:@@exchangeViewPhysicalItemLabel:View physical item: ${offer.item.name}:ITEM_NAME:`;
  }

  protected mayProposeExchange(offer: PublicExchangeOffer): boolean {
    return (
      offer.proposal_state === 'available' &&
      this.ownHandle() !== null &&
      this.ownHandle() !== offer.collector.handle
    );
  }

  protected openExchangeCompose(offer: PublicExchangeOffer): void {
    if (this.mayProposeExchange(offer)) this.exchangeComposeOffer.set(offer);
  }

  protected toggleWishlist(): void {
    const current = this.item();
    if (!current || this.wishlistBusy()) return;
    if (!this.auth.user()) {
      void this.router.navigate(['/login'], {
        queryParams: { returnUrl: this.router.url },
      });
      return;
    }
    this.wishlistBusy.set(true);
    this.wishlistError.set('');
    const request =
      current.wishlist_state === 'active' && current.wishlist_item_id
        ? this.collectionsApi.dismissWishlist(current.wishlist_item_id)
        : this.collectionsApi.addCatalogueWishlist(current.id);
    request.pipe(finalize(() => this.wishlistBusy.set(false))).subscribe({
      next: (wishlist) =>
        this.item.update((record) =>
          record
            ? {
                ...record,
                wishlist_state: wishlist.state,
                wishlist_item_id: wishlist.id,
              }
            : record,
        ),
      error: () =>
        this.wishlistError.set(
          $localize`:@@catalogueWishlistError:Could not update this Wishlist item.`,
        ),
    });
  }

  protected factLabel(key: string): string {
    const labels: Record<string, string> = {
      manufacturer: $localize`:@@catalogueFactManufacturer:Scale-model maker / publisher`,
      brand: $localize`:@@catalogueFactBrand:Prototype marque`,
      series: $localize`:@@catalogueFactSeries:Series`,
      scale: $localize`:@@catalogueFactScale:Scale`,
      name: $localize`:@@catalogueFactName:Original name`,
      article_number: $localize`:@@catalogueFactArticle:Article`,
      issue_number: $localize`:@@catalogueFactIssue:Issue`,
      prototype_model: $localize`:@@catalogueFactPrototype:Prototype`,
      colour_name: $localize`:@@catalogueFactColour:Colour`,
      release_date: $localize`:@@catalogueFactReleaseDate:Release date`,
      alias: $localize`:@@catalogueFactAlias:Alias`,
    };
    return labels[key] ?? key.replaceAll('_', ' ');
  }

  protected factValue(fact: CatalogueFactProvenance): string {
    const value = fact.current_value;
    if (value === null || value === undefined || value === '') return '—';
    if (Array.isArray(value)) return value.map(String).join(', ');
    if (typeof value === 'object') return JSON.stringify(value);
    return String(value);
  }

  protected factStatus(status: CatalogueFactProvenance['status']): string {
    const labels: Record<CatalogueFactProvenance['status'], string> = {
      verified: $localize`:@@catalogueStatusVerified:Verified`,
      strong: $localize`:@@catalogueStatusStrong:Strong evidence`,
      supported: $localize`:@@catalogueStatusSupported:Supported`,
      uncertain: $localize`:@@catalogueStatusUncertain:Uncertain`,
      conflicting: $localize`:@@catalogueStatusConflicting:Conflicting`,
      unsupported: $localize`:@@catalogueStatusUnsupported:No source attached`,
    };
    return labels[status];
  }

  protected originLabel(origin: string): string {
    const labels: Record<string, string> = {
      external_dataset: $localize`:@@catalogueOriginDataset:External dataset`,
      manufacturer_documentation: $localize`:@@catalogueOriginManufacturer:Manufacturer documentation`,
      packaging: $localize`:@@catalogueOriginPackaging:Packaging`,
      collector_reference: $localize`:@@catalogueOriginCollector:Collector reference`,
      reviewed_user_contribution: $localize`:@@catalogueOriginContribution:Reviewed contribution`,
      curated_historical_evidence: $localize`:@@catalogueOriginHistorical:Curated historical evidence`,
      operator_curation: $localize`:@@catalogueOriginOperator:Operator curation`,
      derived_from_existing_source: $localize`:@@catalogueOriginDerived:Derived from existing source`,
      other: $localize`:@@catalogueOriginOther:Other reviewed source`,
    };
    return labels[origin] ?? origin.replaceAll('_', ' ');
  }

  private load(id: string): void {
    const generation = ++this.requestGeneration;
    this.itemRequest?.unsubscribe();
    this.provenanceRequest?.unsubscribe();
    this.offersRequest?.unsubscribe();
    this.item.set(null);
    this.provenance.set(null);
    this.error.set('');
    this.provenanceError.set('');
    this.resetOffers();
    this.notFound.set(false);
    this.loading.set(true);
    this.itemRequest = this.api
      .getItem(id)
      .pipe(
        finalize(() => {
          if (generation === this.requestGeneration) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (item) => {
          if (generation !== this.requestGeneration) return;
          if (item.merged_into_id && item.merged_into_id !== item.id) {
            void this.router.navigate(['/catalogue/items', item.merged_into_id], {
              replaceUrl: true,
            });
            return;
          }
          this.item.set(item);
          this.loadProvenance(item.id, generation);
          this.loadOffers(item.id, generation, false);
        },
        error: (error) => {
          if (generation !== this.requestGeneration) return;
          if (this.api.isNotFound(error)) this.notFound.set(true);
          else this.error.set(this.api.errorMessage(error));
        },
      });
  }

  private resetOffers(): void {
    this.offers.set([]);
    this.offersTotal.set(0);
    this.offersCursor.set(null);
    this.offersLoading.set(false);
    this.offersLoadingMore.set(false);
    this.offersError.set('');
    this.offersPageError.set('');
  }

  private loadOffers(id: string, generation: number, append: boolean): void {
    if (!this.auth.user()) return;
    this.offersRequest?.unsubscribe();
    const cursor = append ? (this.offersCursor() ?? undefined) : undefined;
    if (append) {
      this.offersLoadingMore.set(true);
      this.offersPageError.set('');
    } else {
      this.offersLoading.set(true);
      this.offersError.set('');
    }
    this.offersRequest = this.exchange
      .listCatalogueOffers(id, cursor)
      .pipe(
        finalize(() => {
          if (generation !== this.requestGeneration) return;
          this.offersLoading.set(false);
          this.offersLoadingMore.set(false);
        }),
      )
      .subscribe({
        next: (page: PublicExchangeOfferPage) => {
          if (generation !== this.requestGeneration || this.item()?.id !== id) return;
          this.offers.set(append ? [...this.offers(), ...page.items] : page.items);
          this.offersTotal.set(page.total);
          this.offersCursor.set(page.next_cursor);
        },
        error: () => {
          if (generation !== this.requestGeneration || this.item()?.id !== id) return;
          const message = this.exchange.publicErrorMessage();
          if (append) this.offersPageError.set(message);
          else this.offersError.set(message);
        },
      });
  }

  private loadProvenance(id: string, generation: number): void {
    this.provenanceRequest?.unsubscribe();
    this.provenanceLoading.set(true);
    this.provenanceError.set('');
    this.provenanceRequest = this.api
      .getProvenance(id)
      .pipe(
        finalize(() => {
          if (generation === this.requestGeneration) this.provenanceLoading.set(false);
        }),
      )
      .subscribe({
        next: (provenance) => {
          if (generation === this.requestGeneration) this.provenance.set(provenance);
        },
        error: () => {
          if (generation === this.requestGeneration) {
            this.provenanceError.set(
              $localize`:@@catalogueDetailProvenanceUnavailable:Provenance unavailable`,
            );
          }
        },
      });
  }
}
