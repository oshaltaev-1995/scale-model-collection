import { Component, computed, inject, input, output } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { Observable } from 'rxjs';

import {
  CatalogueItemPage,
  CatalogueItemQuery,
  catalogueMakerLabel,
  CatalogueItemReference,
} from '../core/catalogue.service';
import { CatalogueCollectActions } from './catalogue-collect-actions';
import { CatalogueGalleryImage } from './catalogue-gallery-image';

import { ReleaseFeatures } from '../core/release-features';

import { GarageAction } from '../shelf/garage-action';
import { CatalogueEditLink } from './catalogue-edit-link';

@Component({
  selector: 'app-catalogue-card',
  imports: [
    GarageAction,
    CatalogueEditLink,
    CatalogueCollectActions,
    CatalogueGalleryImage,
    RouterLink,
  ],
  styleUrl: './catalogue-card.scss',
  template: `
    <app-catalogue-edit-link [identity]="item().id" />
    <div class="card-preview">
      <a
        class="catalogue-card"
        [class.compact-vehicle-title]="compactVehicleTitle()"
        [attr.aria-label]="compactVehicleTitle() ? item().name : null"
        [state]="{ catalogueOrigin: router.url }"
        [routerLink]="['/catalogue/items', item().id]"
        [queryParams]="{ addToCollection: collectionIntent(), shelf: routeParams()?.get('shelf') }"
      >
        <span
          class="card-image"
          appCatalogueGalleryImage
          #photo="catalogueGalleryImage"
          [itemId]="item().id"
          [initialImage]="item().primary_image"
          [query]="query()"
          [refreshItems]="refreshItems()"
        ></span>
        <span class="card-body">
          <span class="card-maker">{{ catalogueMakerLabel(item()) }}</span>
          <strong [title]="item().name">{{ title() }}</strong>
          @if (meta()) {
            <span class="card-meta">{{ meta() }}</span>
          }
        </span>
      </a>
      @if (executionMatches().length) {
        <div class="card-matches">
          <span i18n="@@catalogueMatchedExecutions">Matched executions</span>
          <ul>
            @for (match of executionMatches(); track match.id) {
              <li>
                <a
                  [state]="{ catalogueOrigin: router.url }"
                  [routerLink]="['/catalogue/items', item().id]"
                  [queryParams]="{
                    execution: match.id,
                    addToCollection: collectionIntent(),
                    shelf: routeParams()?.get('shelf'),
                  }"
                  >{{ match.name }}</a
                >
              </li>
            }
          </ul>
        </div>
      }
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
    @if (!release.legacyWorkspaceEnabled) {
      <app-garage-action class="card-garage" [item]="item()" (collectionChanged)="created.emit()" />
    }
    <app-catalogue-collect-actions
      class="card-actions"
      [class.full-actions]="collectionIntent()"
      [item]="item()"
      [compact]="true"
      [favouritesOnly]="!collectionIntent()"
      (created)="created.emit()"
    />
  `,
})
export class CatalogueCard {
  protected readonly catalogueMakerLabel = catalogueMakerLabel;
  protected readonly release = inject(ReleaseFeatures);
  readonly item = input.required<CatalogueItemReference>();
  readonly showSeries = input(true);
  readonly compactVehicleTitle = input(false);
  readonly query = input.required<CatalogueItemQuery>();
  readonly refreshItems = input<(() => Observable<CatalogueItemPage>) | null>(null);
  readonly created = output<void>();
  protected readonly router = inject(Router);
  protected readonly route = inject(ActivatedRoute);
  protected readonly routeParams = toSignal(this.route.queryParamMap, {
    initialValue: this.route.snapshot?.queryParamMap,
  });

  protected readonly collectionIntent = computed(() =>
    this.release.personalCollectionsEnabled ? this.routeParams()?.get('addToCollection') : null,
  );

  protected readonly title = computed(() => {
    const item = this.item();
    if (!this.compactVehicleTitle()) return item.name;
    let vehicle = item.name;
    const prototype = item.prototype_model?.trim();
    // Imported prototype text is not necessarily localized. Only shorten a known
    // prefix of the displayed name; unknown names and meaningful hyphens stay intact.
    if (prototype && item.name.toLocaleLowerCase().startsWith(prototype.toLocaleLowerCase())) {
      const remainder = item.name.slice(prototype.length);
      if (!remainder || /^[\s·,;:—–()]/u.test(remainder)) {
        vehicle = item.name.slice(0, prototype.length);
      }
    }
    const colour = item.colour_name?.trim();
    if (colour) {
      for (const separator of [' · ', ' — ', ' – ', ', ']) {
        const suffix = separator + colour;
        if (vehicle.toLocaleLowerCase().endsWith(suffix.toLocaleLowerCase())) {
          const withoutColour = vehicle.slice(0, -suffix.length).trimEnd();
          if (withoutColour) vehicle = withoutColour;
          break;
        }
      }
    }
    // The homepage presents only the vehicle. Explicit descriptive separators
    // introduce release/colour qualifiers; internal model hyphens and slashes do not.
    const qualifier = vehicle.search(/\s+[—–]\s+|,\s+/u);
    return qualifier > 0 ? vehicle.slice(0, qualifier).trimEnd() : vehicle;
  });

  protected readonly executionMatches = computed(() => {
    if (!this.query().q?.trim()) return [];
    return [
      ...new Map(
        (this.item().matched_executions ?? [])
          .filter((match) => match.id && match.name?.trim())
          .map((match) => [match.id, match]),
      ).values(),
    ].slice(0, 5);
  });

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
