import { Component, computed, inject, input } from '@angular/core';

import { ThemeService } from '../core/theme.service';

@Component({
  selector: 'app-catalogue-media-placeholder',
  styleUrl: './catalogue-media-placeholder.scss',
  templateUrl: './catalogue-media-placeholder.html',
})
export class CatalogueMediaPlaceholder {
  private readonly theme = inject(ThemeService);

  readonly variant = input<'card' | 'detail'>('card');
  readonly state = input<'missing' | 'choose-colour' | 'loading' | 'error'>('missing');
  protected readonly message = computed(() => {
    if (this.state() === 'choose-colour')
      return $localize`:@@catalogueChooseModelColour:Choose a model colour`;
    if (this.state() === 'loading') return $localize`:@@catalogueImageRefreshing:Loading image…`;
    if (this.state() === 'error')
      return $localize`:@@catalogueImageUnavailable:We couldn't load this image.`;
    return $localize`:@@catalogueMediaNotPublished:No Catalogue image yet`;
  });
  protected readonly wordmark = computed(() =>
    this.theme.effective() === 'dark'
      ? 'brand/oma-verstas-wordmark-light.svg'
      : 'brand/oma-verstas-wordmark-dark.svg',
  );
}
