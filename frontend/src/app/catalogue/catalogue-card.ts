import { Component, computed, inject, input, output } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { CatalogueItemQuery, CatalogueItemReference } from '../core/catalogue.service';
import { CatalogueCollectActions } from './catalogue-collect-actions';
import { CatalogueGalleryImage } from './catalogue-gallery-image';

import { WorkspaceScope } from '../core/workspace-scope';

@Component({
  selector: 'app-catalogue-card',
  imports: [CatalogueCollectActions, CatalogueGalleryImage, RouterLink],
  styleUrl: './catalogue-card.scss',
  template: `
    <div class="card-preview">
      <a
        class="catalogue-card"
        [routerLink]="workspace.link('/catalogue/items', item().id)"
        [queryParams]="{ addToCollection: route.snapshot?.queryParamMap.get('addToCollection') }"
      >
        <span
          class="card-image"
          appCatalogueGalleryImage
          #photo="catalogueGalleryImage"
          [itemId]="item().id"
          [initialImage]="item().primary_image"
          [query]="query()"
        ></span>
        <span class="card-body">
          <span class="card-maker">{{
            item().manufacturer.display_name || item().manufacturer.name
          }}</span>
          <strong>{{ item().name }}</strong>
          @if (meta()) {
            <span class="card-meta">{{ meta() }}</span>
          }
        </span>
      </a>
      @if (photo.unavailable()) {
        <button
          type="button"
          class="card-retry"
          (click)="photo.retry()"
          i18n="@@catalogueGalleryRetryImage"
        >
          Retry image
        </button>
      }
    </div>
    <app-catalogue-collect-actions
      class="card-actions"
      [item]="item()"
      [compact]="true"
      (created)="created.emit()"
    />
  `,
})
export class CatalogueCard {
  protected readonly workspace = inject(WorkspaceScope);
  readonly item = input.required<CatalogueItemReference>();
  readonly showSeries = input(true);
  readonly query = input.required<CatalogueItemQuery>();
  readonly created = output<void>();
  protected readonly route = inject(ActivatedRoute);

  protected readonly meta = computed(() => {
    const item = this.item();
    return [
      this.showSeries() && (item.series?.display_name || item.series?.name),
      item.scale?.display_name,
      item.issue_number ? `#${item.issue_number}` : item.article_number,
    ]
      .filter(Boolean)
      .join(' · ');
  });
}
