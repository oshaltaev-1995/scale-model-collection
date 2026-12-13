import { DatePipe } from '@angular/common';
import {
  afterNextRender,
  Component,
  computed,
  DestroyRef,
  ElementRef,
  inject,
  Injector,
  input,
  linkedSignal,
  output,
  untracked,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize, Subscription } from 'rxjs';

import { AuthService } from '../core/auth.service';
import {
  CatalogueItemReference,
  CatalogueService,
  OwnedCatalogueCopy,
} from '../core/catalogue.service';
import {
  activeCollectionChoices,
  actualDefaultCollection,
  CollectionService,
  CollectionSummary,
} from '../core/collection.service';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';

type CollectDialog = 'add' | 'copies' | 'saved' | 'sign-in-collection' | 'sign-in-wishlist' | null;
interface CollectContext {
  viewerId: string | undefined;
  itemId: string;
}

import { WorkspaceScope } from '../core/workspace-scope';
import { ReleaseFeatures } from '../core/release-features';

@Component({
  selector: 'app-catalogue-collect-actions',
  imports: [DatePipe, DialogFocusDirective, RouterLink],
  styleUrl: './catalogue-collect-actions.scss',
  templateUrl: './catalogue-collect-actions.html',
})
export class CatalogueCollectActions {
  protected readonly workspace = inject(WorkspaceScope);
  protected readonly release = inject(ReleaseFeatures);
  readonly item = input.required<CatalogueItemReference>();
  readonly compact = input(false);
  readonly favouritesOnly = input(false);
  readonly collectionOnly = input(false);
  readonly presentation = input<'default' | 'detail'>('default');
  readonly created = output<void>();
  protected readonly auth = inject(AuthService);
  protected readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(CatalogueService);
  private readonly collectionsApi = inject(CollectionService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly injector = inject(Injector);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private request?: Subscription;
  private readonly viewerId = computed(() => this.workspace.collectorId(this.auth.user()?.id));
  private readonly itemId = computed(() => this.item().id);
  private readonly actionContext = computed<CollectContext>(() => ({
    viewerId: this.viewerId(),
    itemId: this.itemId(),
  }));
  private readonly projectedViewer = linkedSignal({
    source: this.item,
    computation: () => untracked(() => this.workspace.collectorId(this.auth.user()?.id)),
  });
  private readonly projectionApplies = computed(() =>
    Boolean(
      this.workspace.collectorId(this.auth.user()?.id) &&
      this.workspace.collectorId(this.auth.user()?.id) === this.projectedViewer(),
    ),
  );
  private readonly madeCopy = this.scoped(false);

  protected readonly dialog = this.scoped<CollectDialog>(null);
  protected readonly loading = this.scoped(false);
  protected readonly saving = this.scoped(false);
  protected readonly error = this.scoped('');
  protected readonly choices = this.scoped<CollectionSummary[]>([]);
  protected readonly destination = this.scoped('');
  protected readonly copies = this.scoped<OwnedCatalogueCopy[]>([]);
  protected readonly copyPage = this.scoped(1);
  protected readonly moreCopies = this.scoped(false);
  protected readonly saved = this.scoped<{ id: string; collectionName: string } | null>(null);
  protected readonly owned = computed(() =>
    Boolean(
      this.release.personalCollectionsEnabled &&
      (this.saved() || (this.projectionApplies() && this.item().owned)),
    ),
  );
  protected readonly wishlist = this.scoped<{ id: string; active: boolean } | null>(null);
  protected readonly wishlistActive = computed(
    () =>
      this.wishlist()?.active ??
      (this.projectionApplies() && this.item().wishlist_state === 'active'),
  );
  protected readonly wishlistBusy = this.scoped(false);
  protected readonly wishlistError = this.scoped('');
  protected readonly wishlistLabel = computed(() =>
    this.wishlistActive()
      ? $localize`:@@catalogueInWishlist:In Favourites`
      : $localize`:@@catalogueAddWishlist:Add to Favourites`,
  );

  private scoped<T>(initial: T) {
    return linkedSignal({ source: this.actionContext, computation: () => initial });
  }

  private isCurrent(context: CollectContext): boolean {
    return this.actionContext() === context;
  }

  protected signIn(action: 'collection' | 'wishlist'): void {
    if (action === 'collection' && !this.release.personalCollectionsEnabled) return;
    this.error.set('');
    this.dialog.set(action === 'collection' ? 'sign-in-collection' : 'sign-in-wishlist');
  }

  protected signInReturnUrl(): string {
    const url = this.router.parseUrl(this.router.url);
    if (!this.release.personalCollectionsEnabled) {
      delete url.queryParams['addToCollection'];
      delete url.queryParams['ownership'];
    }
    return this.router.serializeUrl(url);
  }

  protected toggleWishlist(): void {
    const userId = this.workspace.collectorId(this.auth.user()?.id);
    if (!userId) {
      this.signIn('wishlist');
      return;
    }
    if (this.wishlistBusy()) return;
    const context = this.actionContext();
    const wishlistId =
      this.wishlist()?.id ?? (this.projectionApplies() ? this.item().wishlist_item_id : null);
    const command =
      this.wishlistActive() && wishlistId
        ? this.collectionsApi.dismissWishlist(wishlistId)
        : this.collectionsApi.addCatalogueWishlist(this.item().id);
    this.wishlistBusy.set(true);
    this.wishlistError.set('');
    command
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (this.isCurrent(context)) this.wishlistBusy.set(false);
        }),
      )
      .subscribe({
        next: (wish) => {
          if (this.isCurrent(context)) {
            this.wishlist.set({ id: wish.id, active: wish.state === 'active' });
          }
        },
        error: () => {
          if (this.isCurrent(context)) {
            this.wishlistError.set(
              $localize`:@@catalogueWishlistError:Could not update this Favourites item.`,
            );
          }
        },
      });
  }

  protected openAdd(): void {
    if (!this.release.personalCollectionsEnabled) return;
    if (!this.workspace.collectorId(this.auth.user()?.id)) {
      this.signIn('collection');
      return;
    }
    this.choices.set([]);
    this.destination.set('');
    this.dialog.set('add');
    this.loadCollections();
  }

  protected loadCollections(): void {
    if (!this.release.personalCollectionsEnabled) return;
    this.request?.unsubscribe();
    this.error.set('');
    this.loading.set(true);
    const context = this.actionContext();
    const requested = this.route.snapshot.queryParamMap.get('addToCollection');
    this.request = this.collectionsApi
      .listCollections()
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (this.isCurrent(context)) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (collections) => {
          if (!this.isCurrent(context)) return;
          const choices = activeCollectionChoices(collections);
          const target =
            choices.find(({ id }) => id === requested) ?? actualDefaultCollection(choices);
          this.choices.set(choices);
          this.destination.set(target?.id ?? '');
        },
        error: () => {
          if (this.isCurrent(context)) {
            this.error.set(
              $localize`:@@catalogueCollectLoadCollectionsFailed:Could not load your collections.`,
            );
          }
        },
      });
  }

  protected save(event: Event): void {
    event.preventDefault();
    if (!this.release.personalCollectionsEnabled) return;
    const userId = this.workspace.collectorId(this.auth.user()?.id);
    const target = this.choices().find((choice) => choice.id === this.destination());
    if (!userId || !target || this.saving()) return;
    const context = this.actionContext();
    this.error.set('');
    this.saving.set(true);
    this.collectionsApi
      .createItem(target.id, this.item().name, this.item().id)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (this.isCurrent(context)) this.saving.set(false);
        }),
      )
      .subscribe({
        next: (item) => {
          if (!this.isCurrent(context)) return;
          this.madeCopy.set(true);
          this.saved.set({ id: item.id, collectionName: target.name });
          this.dialog.set('saved');
          afterNextRender(
            () => {
              if (this.isCurrent(context)) {
                this.host.nativeElement
                  .querySelector<HTMLElement>('[data-catalogue-collect-saved-focus]')
                  ?.focus();
              }
            },
            { injector: this.injector },
          );
        },
        error: () => {
          if (this.isCurrent(context)) {
            this.error.set($localize`:@@itemCreateError:Could not save the item.`);
          }
        },
      });
  }

  protected openCopies(): void {
    if (!this.release.personalCollectionsEnabled) return;
    this.dialog.set('copies');
    this.copies.set([]);
    this.copyPage.set(1);
    this.moreCopies.set(false);
    this.loadCopies(1);
  }

  protected loadCopies(page: number): void {
    if (!this.release.personalCollectionsEnabled) return;
    this.request?.unsubscribe();
    this.error.set('');
    this.loading.set(true);
    this.copyPage.set(page);
    const context = this.actionContext();
    this.request = this.api
      .listOwnedCopies(this.item().id, page)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (this.isCurrent(context)) this.loading.set(false);
        }),
      )
      .subscribe({
        next: ({ items, has_more }) => {
          if (!this.isCurrent(context)) return;
          this.copies.set(items);
          this.moreCopies.set(has_more && page < 1000);
        },
        error: () => {
          if (this.isCurrent(context)) {
            this.error.set(
              $localize`:@@catalogueCollectLoadCopiesFailed:Could not find your copies.`,
            );
          }
        },
      });
  }

  protected close(event?: Event): void {
    if (event instanceof KeyboardEvent && event.key !== 'Escape') return;
    if (this.saving()) return;
    event?.preventDefault();
    this.request?.unsubscribe();
    this.dialog.set(null);
    if (this.madeCopy()) {
      this.madeCopy.set(false);
      this.created.emit();
    }
  }
}
