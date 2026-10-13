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
  protected readonly wordmark = computed(() =>
    this.theme.effective() === 'dark'
      ? 'brand/oma-verstas-wordmark-light.svg'
      : 'brand/oma-verstas-wordmark-dark.svg',
  );
}
