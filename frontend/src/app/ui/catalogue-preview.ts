import { Directive, computed, input } from '@angular/core';
import type { OwnerDisplayImage } from '../core/collection.service';

type PreviewImage = Pick<OwnerDisplayImage, 'content_kind' | 'url' | 'zoom_url'> &
  Partial<Pick<OwnerDisplayImage, 'source'>>;

function isIllustration(image: PreviewImage | null | undefined): boolean {
  return image?.content_kind === 'prototype_illustration' && image.source !== 'personal';
}

/** The signed rendition is part of the image itself. Older offline editions only have url. */
export function catalogueViewerUrl(image: PreviewImage): string {
  return (isIllustration(image) && image.zoom_url) || image.url || '';
}

/** Only preview surfaces use this directive. The full viewer keeps browser image actions. */
@Directive({
  selector: '[appCataloguePreview]',
  host: {
    '[class.catalogue-illustration]': 'illustration()',
    '[style.-webkit-touch-callout]': "illustration() ? 'none' : null",
    '(contextmenu)': 'onPreviewAction($event)',
    '(dragstart)': 'onPreviewAction($event)',
  },
})
export class CataloguePreview {
  readonly appCataloguePreview = input.required<PreviewImage | null | undefined>();
  protected readonly illustration = computed(() => isIllustration(this.appCataloguePreview()));

  protected onPreviewAction(event: Event): void {
    if (this.illustration()) event.preventDefault();
  }
}
