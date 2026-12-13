import { DatePipe } from '@angular/common';
import { Component, computed, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { catchError, finalize, of, Subscription } from 'rxjs';

import {
  CatalogueItemReference,
  CatalogueService,
  SARATOV_HISTORICAL_LINEAGE_GROUP,
} from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { conditionLabel } from '../core/condition-label';
import {
  ExchangeService,
  PublicExchangeOffer,
  PublicExchangeOfferPage,
} from '../core/exchange.service';
import { PublicProfileService } from '../core/public-profile.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { ExchangeMessageDialog } from '../messages/exchange-message-dialog';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';
import { PhotoViewer, PhotoViewerImage } from '../ui/photo-viewer';
import { CatalogueCollectActions } from './catalogue-collect-actions';

import { WorkspaceScope } from '../core/workspace-scope';
import { ReleaseFeatures } from '../core/release-features';

@Component({
  imports: [
    CatalogueCollectActions,
    CatalogueMediaPlaceholder,
    DatePipe,
    ExchangeMessageDialog,
    PhotoViewer,
    RouterLink,
  ],
  selector: 'app-catalogue-detail-page',
  styleUrl: './catalogue-detail-page.scss',
  templateUrl: './catalogue-detail-page.html',
})
export class CatalogueDetailPage implements OnInit, OnDestroy {
  protected readonly workspace = inject(WorkspaceScope);
  protected readonly release = inject(ReleaseFeatures);
  protected readonly conditionLabel = conditionLabel;
  private readonly api = inject(CatalogueService);
  protected readonly auth = inject(AuthService);
  private readonly exchange = inject(ExchangeService);
  private readonly profiles = inject(PublicProfileService);
  protected readonly capabilities = inject(RuntimeCapabilityService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private routeSubscription?: Subscription;
  private itemRequest?: Subscription;
  private offersRequest?: Subscription;
  private ownProfileRequest?: Subscription;
  private authRequest?: Subscription;
  private requestGeneration = 0;

  protected readonly item = signal<CatalogueItemReference | null>(null);
  protected readonly imageViewerOpen = signal(false);
  protected readonly viewerImages = computed<PhotoViewerImage[]>(() => {
    const record = this.item();
    const image = record?.primary_image;
    if (!record || !image) return [];
    const caption = [record.name, image.attribution_required ? image.public_attribution : null]
      .filter(Boolean)
      .join(' · ');
    return [{ id: image.media_id, src: image.url, alt: image.alt_text, caption }];
  });
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');
  protected readonly offers = signal<PublicExchangeOffer[]>([]);
  protected readonly offersTotal = signal(0);
  protected readonly offersCursor = signal<string | null>(null);
  protected readonly offersLoading = signal(false);
  protected readonly offersLoadingMore = signal(false);
  protected readonly offersError = signal('');
  protected readonly offersPageError = signal('');
  protected readonly ownHandle = signal<string | null>(null);
  protected readonly exchangeComposeOffer = signal<PublicExchangeOffer | null>(null);

  ngOnInit(): void {
    if (this.workspace.demo) {
      this.initializePage();
      return;
    }
    this.authRequest = this.auth.ensureInitialized().subscribe(() => this.initializePage());
  }

  private initializePage(): void {
    if (this.release.exchangeEnabled && !this.workspace.demo && this.auth.user()) {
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
    this.offersRequest?.unsubscribe();
    this.ownProfileRequest?.unsubscribe();
  }

  protected publicSectionKey(record: CatalogueItemReference): string | null {
    const key = record.catalogue_section?.key;
    return key === SARATOV_HISTORICAL_LINEAGE_GROUP ? 'saratov-lineage' : (key ?? null);
  }

  protected publicSectionName(record: CatalogueItemReference): string {
    return this.publicSectionKey(record) === 'saratov-lineage'
      ? $localize`:@@cataloguePublicMakerSaratov:Saratov line`
      : (record.catalogue_section?.display_name ?? '');
  }

  protected sectionTitle(record: CatalogueItemReference): string {
    if (this.publicSectionKey(record) === 'saratov-lineage') return this.publicSectionName(record);
    return (
      record.series?.display_name ||
      record.series?.name ||
      record.manufacturer.display_name ||
      record.manufacturer.name
    );
  }

  protected retry(): void {
    const id = this.route.snapshot.paramMap.get('catalogueItemId');
    if (id) this.load(id);
  }

  protected openImageViewer(event: Event): void {
    if (!this.item()?.primary_image) return;
    if (event.currentTarget instanceof HTMLElement) {
      event.currentTarget.focus({ preventScroll: true });
    }
    this.imageViewerOpen.set(true);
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
      this.release.exchangeEnabled &&
      offer.proposal_state === 'available' &&
      this.ownHandle() !== null &&
      this.ownHandle() !== offer.collector.handle
    );
  }

  protected openExchangeCompose(offer: PublicExchangeOffer): void {
    if (this.mayProposeExchange(offer)) this.exchangeComposeOffer.set(offer);
  }

  private load(id: string): void {
    this.imageViewerOpen.set(false);
    const generation = ++this.requestGeneration;
    this.itemRequest?.unsubscribe();
    this.offersRequest?.unsubscribe();
    this.item.set(null);
    this.error.set('');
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
            void this.router.navigate(
              this.workspace.link('/catalogue/items', item.merged_into_id),
              {
                replaceUrl: true,
              },
            );
            return;
          }
          this.item.set(item);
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
    if (!this.release.exchangeEnabled || this.workspace.demo || !this.auth.user()) return;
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
}
