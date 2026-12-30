import {
  Component,
  computed,
  DestroyRef,
  inject,
  Injectable,
  input,
  linkedSignal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { defer, finalize, Observable, shareReplay } from 'rxjs';

import {
  CatalogueItemPage,
  CatalogueItemQuery,
  CataloguePrimaryImage,
  CatalogueService,
} from '../core/catalogue.service';
import { CataloguePreview } from '../ui/catalogue-preview';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';

type ImageState =
  | { kind: 'image'; grant: CataloguePrimaryImage; refreshed: boolean }
  | { kind: 'refreshing' }
  | { kind: 'unavailable' }
  | { kind: 'absent' };

@Injectable({ providedIn: 'root' })
class CatalogueGalleryGrants {
  private readonly api = inject(CatalogueService);
  private readonly requests = new WeakMap<CatalogueItemQuery, Observable<CatalogueItemPage>>();

  refresh(
    query: CatalogueItemQuery,
    load?: (() => Observable<CatalogueItemPage>) | null,
  ): Observable<CatalogueItemPage> {
    const active = this.requests.get(query);
    if (active) return active;
    const request = defer(() => (load ? load() : this.api.listItems(query))).pipe(
      finalize(() => this.requests.delete(query)),
      shareReplay({ bufferSize: 1, refCount: true }),
    );
    this.requests.set(query, request);
    return request;
  }
}

@Component({
  // The existing span is the image frame, including the native image's aspect ratio.
  // eslint-disable-next-line @angular-eslint/component-selector
  selector: 'span[appCatalogueGalleryImage]',
  exportAs: 'catalogueGalleryImage',
  imports: [CataloguePreview, CatalogueMediaPlaceholder],
  template: `
    @let delivery = state();
    @if (delivery.kind === 'image') {
      <img
        [appCataloguePreview]="delivery.grant"
        [src]="delivery.grant.url"
        [alt]="delivery.grant.alt_text"
        [attr.width]="delivery.grant.width"
        [attr.height]="delivery.grant.height"
        loading="lazy"
        decoding="async"
        (error)="onImageError(delivery)"
      />
    } @else if (delivery.kind === 'refreshing') {
      <span role="status" i18n="@@ownerImageRefreshing">Updating image…</span>
    } @else if (delivery.kind === 'unavailable') {
      <span role="status" i18n="@@ownerImageUnavailable">Image unavailable</span>
    } @else {
      <app-catalogue-media-placeholder />
    }
  `,
  styles: `
    img {
      width: 100%;
      height: 100%;
      object-fit: contain;
    }
    span {
      padding: var(--ov-space-2);
      text-align: center;
      color: var(--smc-muted);
    }
  `,
})
export class CatalogueGalleryImage {
  private readonly grants = inject(CatalogueGalleryGrants);
  private readonly destroyRef = inject(DestroyRef);
  readonly itemId = input.required<string>();
  readonly initialImage = input<CataloguePrimaryImage | null>();
  readonly query = input.required<CatalogueItemQuery>();
  readonly refreshItems = input<(() => Observable<CatalogueItemPage>) | null>(null);

  protected readonly state = linkedSignal({
    source: () => ({ itemId: this.itemId(), image: this.initialImage(), query: this.query() }),
    computation: ({ image }): ImageState =>
      image ? { kind: 'image', grant: image, refreshed: false } : { kind: 'absent' },
  });
  readonly unavailable = computed(() => this.state().kind === 'unavailable');

  protected onImageError(failed: Extract<ImageState, { kind: 'image' }>): void {
    if (this.state() !== failed) return;
    if (failed.refreshed) {
      this.state.set({ kind: 'unavailable' });
      return;
    }
    this.refresh();
  }

  retry(): void {
    if (this.unavailable()) this.refresh();
  }

  private refresh(): void {
    const id = this.itemId();
    const pending: ImageState = { kind: 'refreshing' };
    this.state.set(pending);
    this.grants
      .refresh(this.query(), this.refreshItems())
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: ({ items }) => {
          if (this.state() !== pending) return;
          const image = items.find((item) => item.id === id)?.primary_image;
          this.state.set(
            image ? { kind: 'image', grant: image, refreshed: true } : { kind: 'absent' },
          );
        },
        error: () => {
          if (this.state() === pending) this.state.set({ kind: 'unavailable' });
        },
      });
  }
}
