import { CataloguePreview } from '../ui/catalogue-preview';
import { Component, computed, input, output, signal } from '@angular/core';

import type { CataloguePrimaryImage } from '../core/catalogue.service';
import type { PublicSelectedPhoto } from '../core/public-collection.service';

/** A failed or revoked public photo may only fall back to the legal Catalogue projection. */
@Component({
  selector: 'app-public-showcase-image',
  imports: [CataloguePreview],
  template: `
    @if (current(); as image) {
      <img
        [appCataloguePreview]="image.catalogue"
        [src]="image.url"
        [alt]="image.alt"
        [attr.width]="image.width"
        [attr.height]="image.height"
        [loading]="eager() ? 'eager' : 'lazy'"
        decoding="async"
        (error)="failed(image.url)"
      />
    } @else {
      <span class="placeholder" i18n="@@noPublicImage">No public image</span>
    }
  `,
  styles: `
    :host {
      display: grid;
      width: 100%;
      height: 100%;
      min-width: 0;
      min-height: 0;
      place-items: center;
    }
    img {
      display: block;
      width: 100%;
      height: 100%;
      min-width: 0;
      min-height: 0;
      object-fit: contain;
    }
    .placeholder {
      padding: var(--ov-space-3);
      color: var(--smc-muted);
      text-align: center;
    }
  `,
})
export class PublicShowcaseImage {
  readonly photo = input<PublicSelectedPhoto | null>();
  readonly catalogue = input<CataloguePrimaryImage | null>();
  readonly name = input.required<string>();
  readonly eager = input(false);
  readonly imageUnavailable = output<string>();
  private readonly unavailable = signal(new Set<string>());

  protected readonly current = computed(() => {
    const unavailable = this.unavailable();
    const photo = this.photo();
    if (photo && !unavailable.has(photo.url))
      return { ...photo, alt: this.name(), catalogue: null };
    const catalogue = this.catalogue();
    if (catalogue && !unavailable.has(catalogue.url)) {
      return { ...catalogue, alt: catalogue.alt_text || this.name(), catalogue };
    }
    return null;
  });

  protected failed(url: string): void {
    this.unavailable.update((previous) => new Set(previous).add(url));
    this.imageUnavailable.emit(url);
  }
}
