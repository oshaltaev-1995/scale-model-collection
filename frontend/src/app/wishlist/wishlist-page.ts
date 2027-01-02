import {
  afterNextRender,
  Component,
  computed,
  effect,
  untracked,
  ElementRef,
  HostListener,
  inject,
  Injector,
  OnDestroy,
  OnInit,
  signal,
  viewChild,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { finalize, of, Subscription, switchMap } from 'rxjs';

import { CataloguePagination } from '../catalogue/catalogue-pagination';
import { CataloguePrimaryImage } from '../core/catalogue.service';
import { CollectionService, WishlistItem } from '../core/collection.service';
import { injectPhoneLayout, pageForSize, PHONE_PAGE_SIZE } from '../ui/phone-layout';
import { CataloguePreview } from '../ui/catalogue-preview';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { WishlistDialog } from './wishlist-dialog';

@Component({
  imports: [
    CataloguePreview,
    CatalogueMediaPlaceholder,
    CataloguePagination,
    DialogFocusDirective,
    RouterLink,
    WishlistDialog,
  ],
  selector: 'app-wishlist-page',
  styleUrl: './wishlist-page.scss',
  templateUrl: './wishlist-page.html',
})
export class WishlistPage implements OnInit, OnDestroy {
  private readonly api = inject(CollectionService);
  private readonly injector = inject(Injector);
  private readonly savedModelsHeading = viewChild<ElementRef<HTMLElement>>('savedModelsHeading');
  private focusAfterLoad = false;
  private wishlistRequest?: Subscription;
  private previewRequest?: Subscription;
  private removalRequest?: Subscription;
  private wishlistRequestGeneration = 0;
  private readonly renewedPreviewUrls = new Set<string>();
  protected readonly failedPreviewUrls = signal<ReadonlySet<string>>(new Set());
  protected readonly items = signal<WishlistItem[]>([]);
  protected readonly catalogueItems = computed(() =>
    this.items().filter((item) => item.catalogue_item_id && item.state === 'active'),
  );
  protected readonly loading = signal(false);
  protected readonly listError = signal('');
  protected readonly removing = signal<WishlistItem | null>(null);
  protected readonly dialogError = signal('');
  protected readonly dialogPending = signal(false);
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  private readonly phone = injectPhoneLayout();
  private readonly pageSize = signal(this.phone() ? PHONE_PAGE_SIZE : 12);
  protected readonly pageCount = computed(() =>
    Math.max(1, Math.ceil(this.total() / this.pageSize())),
  );

  constructor() {
    effect(() => {
      const size = this.phone() ? PHONE_PAGE_SIZE : 12;
      // Do not replace the selected item while its removal is being confirmed.
      if (this.removing() || this.pageSize() === size) return;
      untracked(() => this.load());
    });
  }

  ngOnInit(): void {
    this.load();
  }

  ngOnDestroy(): void {
    this.wishlistRequestGeneration += 1;
    this.wishlistRequest?.unsubscribe();
    this.previewRequest?.unsubscribe();
    this.removalRequest?.unsubscribe();
  }

  protected goToPage(page: number): void {
    if (this.removing()) return;
    const target = Math.max(1, Math.min(this.pageCount(), page));
    if (target === this.page()) return;
    this.page.set(target);
    this.focusAfterLoad = true;
    this.load();
  }

  protected load(): void {
    const size = this.phone() ? PHONE_PAGE_SIZE : 12;
    if (this.pageSize() !== size) {
      this.page.set(pageForSize(this.page(), this.pageSize(), size));
      this.pageSize.set(size);
    }
    const generation = ++this.wishlistRequestGeneration;
    this.wishlistRequest?.unsubscribe();
    this.previewRequest?.unsubscribe();
    this.renewedPreviewUrls.clear();
    this.failedPreviewUrls.set(new Set());
    this.items.set([]);
    this.loading.set(true);
    this.listError.set('');
    this.wishlistRequest = this.api
      .listWishlist(this.query())
      .pipe(
        switchMap((result) => {
          const lastPage = Math.max(1, Math.ceil(result.total / this.pageSize()));
          if (generation === this.wishlistRequestGeneration && this.page() > lastPage) {
            this.page.set(lastPage);
            return this.api.listWishlist(this.query());
          }
          return of(result);
        }),
        finalize(() => {
          if (generation === this.wishlistRequestGeneration) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (result) => {
          if (generation !== this.wishlistRequestGeneration) return;
          this.items.set(result.items);
          this.total.set(result.total);
          this.page.set(result.page);
          if (!this.focusAfterLoad) return;
          this.focusAfterLoad = false;
          afterNextRender(
            () => {
              if (generation !== this.wishlistRequestGeneration) return;
              const heading = this.savedModelsHeading()?.nativeElement;
              heading?.focus({ preventScroll: true });
              heading?.scrollIntoView?.({ block: 'start', behavior: 'auto' });
            },
            { injector: this.injector },
          );
        },
        error: () => {
          if (generation !== this.wishlistRequestGeneration) return;
          this.listError.set($localize`:@@wishlistLoadError:Could not load Favourites.`);
        },
      });
  }

  private query(): Parameters<CollectionService['listWishlist']>[0] {
    return { state: 'active', catalogue_only: true, page: this.page(), page_size: this.pageSize() };
  }

  protected displayName(item: WishlistItem): string {
    return (item.catalogue_item_id && item.catalogue_display_name?.trim()) || item.name;
  }

  protected displayManufacturer(item: WishlistItem): string | null {
    return (item.catalogue_item_id && item.catalogue_manufacturer?.trim()) || item.manufacturer;
  }

  protected imageAlt(item: WishlistItem, image: CataloguePrimaryImage): string {
    const name = item.catalogue_item_id && item.catalogue_display_name?.trim();
    return name
      ? [item.catalogue_manufacturer?.trim(), name].filter(Boolean).join(' ')
      : image.alt_text;
  }

  protected wishlistCardMetadata(item: WishlistItem): string {
    const issue = item.catalogue_preview?.issue_number;
    return [item.scale, issue ? '#' + issue : item.model_number || item.article_number]
      .filter(Boolean)
      .join(' · ');
  }

  protected onPreviewError(item: WishlistItem, image: CataloguePrimaryImage): void {
    if (!this.items().includes(item) || this.failedPreviewUrls().has(image.url)) return;
    this.failedPreviewUrls.update((failed) => new Set([...failed, image.url]));
    if (this.previewRequest && !this.previewRequest.closed) return;
    const expired = Date.parse(image.url_expires_at) <= Date.now();
    if (this.renewedPreviewUrls.has(image.url) && !expired) return;
    const generation = this.wishlistRequestGeneration;
    this.previewRequest = this.api.listWishlist(this.query()).subscribe({
      next: ({ items }) => {
        if (generation !== this.wishlistRequestGeneration) return;
        const byId = new Map(items.map((row) => [row.id, row]));
        const failed = new Set<string>();
        this.renewedPreviewUrls.clear();
        this.items.update((rows) =>
          rows.map((row) => {
            const refreshed = byId.get(row.id);
            const preview =
              refreshed?.catalogue_item_id === row.catalogue_item_id
                ? (refreshed?.catalogue_preview ?? null)
                : null;
            const grant = preview?.image;
            if (grant) {
              this.renewedPreviewUrls.add(grant.url);
              if (
                this.failedPreviewUrls().has(grant.url) ||
                Date.parse(grant.url_expires_at) <= Date.now()
              )
                failed.add(grant.url);
            }
            const sameCatalogueItem = refreshed?.catalogue_item_id === row.catalogue_item_id;
            return {
              ...row,
              catalogue_preview: preview,
              catalogue_display_name: sameCatalogueItem ? refreshed?.catalogue_display_name : null,
              catalogue_manufacturer: sameCatalogueItem ? refreshed?.catalogue_manufacturer : null,
              catalogue_series: sameCatalogueItem ? refreshed?.catalogue_series : null,
            };
          }),
        );
        this.failedPreviewUrls.set(failed);
      },
      error: () => undefined,
    });
  }

  protected removalLabel(itemName: string): string {
    return $localize`:@@removeWishlistContext:Remove Favourites item ${itemName}:ITEM_NAME:`;
  }

  protected requestRemoval(item: WishlistItem): void {
    if (this.removing() || !this.catalogueItems().some((row) => row.id === item.id)) return;
    this.dialogError.set('');
    this.removing.set(item);
  }

  protected cancelRemoval(): void {
    if (this.dialogPending()) return;
    this.removing.set(null);
    this.dialogError.set('');
  }

  @HostListener('document:keydown.escape')
  protected onEscape(): void {
    if (this.removing()) this.cancelRemoval();
  }

  protected confirmRemoval(event?: Event): void {
    const item = this.removing();
    if (!item || this.dialogPending() || !this.catalogueItems().some((row) => row.id === item.id))
      return;
    this.dialogError.set('');
    if (event?.currentTarget instanceof HTMLElement) event.currentTarget.focus();
    this.dialogPending.set(true);
    this.removalRequest = this.api
      .dismissWishlist(item.id)
      .pipe(finalize(() => this.dialogPending.set(false)))
      .subscribe({
        next: () => {
          this.removing.set(null);
          this.focusAfterLoad = true;
          this.load();
        },
        error: () =>
          this.dialogError.set(
            $localize`:@@wishlistRemoveError:Could not remove this Favourites item.`,
          ),
      });
  }
}
