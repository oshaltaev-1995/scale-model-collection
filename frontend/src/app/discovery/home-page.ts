import { Component, computed, effect, inject, OnDestroy, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { finalize, map, Subscription } from 'rxjs';

import { CatalogueCard } from '../catalogue/catalogue-card';
import { AuthService } from '../core/auth.service';
import {
  CatalogueItemQuery,
  CatalogueManufacturer,
  CatalogueManufacturerGroup,
  catalogueSectionKey,
  CatalogueService,
} from '../core/catalogue.service';
import { CatalogueDiscovery, DiscoveryService } from './discovery.service';

type DiscoveryCatalogue =
  | { kind: 'manufacturer'; key: string; value: CatalogueManufacturer }
  | { kind: 'group'; key: string; value: CatalogueManufacturerGroup };

@Component({
  selector: 'app-discovery-home-page',
  imports: [RouterLink, CatalogueCard],
  templateUrl: './home-page.html',
  styleUrl: './home-page.scss',
})
export class DiscoveryHomePage implements OnDestroy {
  private readonly api = inject(DiscoveryService);
  private readonly auth = inject(AuthService);
  private readonly catalogue = inject(CatalogueService);
  private request?: Subscription;
  private readonly logoRequests = new Map<string, Subscription>();
  private readonly attemptedLogoRecovery = new Set<string>();
  protected readonly data = signal<CatalogueDiscovery | null>(null);
  protected readonly catalogues = computed<DiscoveryCatalogue[]>(() => [
    ...(this.data()?.manufacturer_groups ?? []).map((value) => ({
      kind: 'group' as const,
      key: `group:${value.key}`,
      value,
    })),
    ...(this.data()?.manufacturers ?? []).map((value) => ({
      kind: 'manufacturer' as const,
      key: value.id,
      value,
    })),
  ]);
  protected readonly loading = signal(true);
  protected readonly error = signal(false);
  protected readonly unavailableLogos = signal<ReadonlySet<string>>(new Set());
  protected readonly itemQuery: CatalogueItemQuery = {};
  protected readonly refreshPopularModels = () =>
    this.api.getHome().pipe(
      map((data) => ({
        items: data.popular_models,
        page: 1,
        page_size: data.popular_models.length,
        total: data.popular_models.length,
      })),
    );

  constructor() {
    effect(() => {
      // Re-project owned/favourite state when the current viewer changes.
      this.auth.user();
      this.data.set(null);
      this.load();
    });
  }

  protected load(): void {
    this.request?.unsubscribe();
    this.clearLogoRequests();
    this.loading.set(true);
    this.error.set(false);
    this.request = this.api
      .getHome()
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (data) => {
          this.data.set(data);
          this.unavailableLogos.set(new Set());
        },
        error: () => this.error.set(true),
      });
  }

  protected catalogueName(catalogue: DiscoveryCatalogue): string {
    if (catalogue.kind === 'manufacturer')
      return (
        catalogue.value.navigation_label || catalogue.value.display_name || catalogue.value.name
      );
    const group = catalogue.value;
    if (group.key === 'saratov-lineage') {
      return $localize`:@@cataloguePublicMakerSaratov:Saratov line`;
    }
    if (group.key === 'nash-avtoprom') {
      return group.display_name || $localize`:@@cataloguePublicMakerNap:Nash Avtoprom (NAP)`;
    }
    return group.display_name || group.name || group.key;
  }

  protected catalogueLink(catalogue: DiscoveryCatalogue): string[] {
    if (catalogue.kind === 'manufacturer') {
      return ['/catalogue/manufacturers', catalogue.value.public_slug || catalogue.value.id];
    }
    const group = catalogue.value;
    if (catalogueSectionKey(group.key)) return ['/catalogue/sections', group.key];
    if (group.landing_manufacturer_id)
      return ['/catalogue/manufacturers', group.landing_manufacturer_id];
    return ['/catalogue'];
  }

  protected modelCount(count: number): string {
    if (count === 1) return $localize`:@@discoverySingleModel:1 model in catalogue`;
    return $localize`:@@discoveryModelCount:${count}:MODEL_COUNT: models in catalogue`;
  }

  protected logoUnavailable(catalogue: DiscoveryCatalogue): void {
    const id = catalogue.key;
    const failedUrl = catalogue.value.logo_url;
    const stillCurrent = () =>
      this.catalogues().some((entry) => entry.key === id && entry.value.logo_url === failedUrl);
    const unavailable = () => {
      if (stillCurrent()) this.unavailableLogos.update((ids) => new Set([...ids, id]));
    };
    if (this.attemptedLogoRecovery.has(id)) {
      unavailable();
      return;
    }
    this.attemptedLogoRecovery.add(id);
    if (catalogue.kind === 'group') {
      const request = this.catalogue.listManufacturerGroups().subscribe({
        next: (fresh) => {
          if (!stillCurrent()) return;
          const replacement = fresh.items.find((group) => group.key === catalogue.value.key);
          if (!replacement?.logo_url || replacement.logo_url === failedUrl) {
            unavailable();
            return;
          }
          this.data.update((data) =>
            data
              ? {
                  ...data,
                  manufacturer_groups: data.manufacturer_groups?.map((group) =>
                    group.key === replacement.key ? replacement : group,
                  ),
                }
              : data,
          );
        },
        error: unavailable,
      });
      this.logoRequests.set(id, request);
      return;
    }
    const request = this.catalogue.getManufacturer(catalogue.value.id).subscribe({
      next: (fresh) => {
        if (!stillCurrent()) return;
        if (!fresh.manufacturer.logo_url || fresh.manufacturer.logo_url === failedUrl) {
          unavailable();
          return;
        }
        this.data.update((data) =>
          data
            ? {
                ...data,
                manufacturers: data.manufacturers.map((maker) =>
                  maker.id === id
                    ? {
                        ...maker,
                        logo_url: fresh.manufacturer.logo_url,
                        logo_source_url: fresh.manufacturer.logo_source_url,
                        logo_attribution: fresh.manufacturer.logo_attribution,
                      }
                    : maker,
                ),
              }
            : data,
        );
      },
      error: unavailable,
    });
    this.logoRequests.set(id, request);
  }

  protected scroll(track: HTMLElement, direction: -1 | 1): void {
    const maximum = Math.max(0, track.scrollWidth - track.clientWidth);
    if (maximum <= 1 || track.clientWidth <= 0) return;
    const current = Math.min(maximum, Math.max(0, track.scrollLeft));
    const left =
      direction < 0
        ? current <= 1
          ? maximum
          : Math.max(0, current - track.clientWidth)
        : current >= maximum - 1
          ? 0
          : Math.min(maximum, current + track.clientWidth);
    const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    track.scrollTo({
      left,
      behavior: reducedMotion ? 'auto' : 'smooth',
    });
  }

  ngOnDestroy(): void {
    this.request?.unsubscribe();
    this.clearLogoRequests();
  }

  private clearLogoRequests(): void {
    for (const request of this.logoRequests.values()) request.unsubscribe();
    this.logoRequests.clear();
    this.attemptedLogoRecovery.clear();
  }
}
