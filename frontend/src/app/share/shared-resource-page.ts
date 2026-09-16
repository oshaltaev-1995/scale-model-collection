import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { Meta, Title } from '@angular/platform-browser';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { SharedItem, SharedResource, ShareLinkService } from '../core/share-link.service';

@Component({
  imports: [RouterLink],
  selector: 'app-shared-resource-page',
  styleUrl: './shared-resource-page.scss',
  templateUrl: './shared-resource-page.html',
})
export class SharedResourcePage implements OnInit, OnDestroy {
  private readonly api = inject(ShareLinkService);
  private readonly route = inject(ActivatedRoute);
  private readonly meta = inject(Meta);
  private readonly title = inject(Title);

  protected readonly resource = signal<SharedResource | null>(null);
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');

  ngOnInit(): void {
    this.meta.updateTag({ name: 'robots', content: 'noindex, nofollow, noarchive' });
    this.route.queryParamMap.subscribe((params) => this.load(Number(params.get('page') ?? '1')));
  }

  ngOnDestroy(): void {
    this.meta.removeTag("name='robots'");
  }

  protected load(page: number): void {
    const token = this.route.snapshot.paramMap.get('token') ?? '';
    this.loading.set(true);
    this.notFound.set(false);
    this.error.set('');
    this.api
      .resolve(token, Number.isFinite(page) && page > 0 ? page : 1)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (resource) => {
          this.resource.set(resource);
          const name = resource.collection?.name ?? resource.item?.name;
          this.title.setTitle(
            name
              ? $localize`:@@sharedPageTitle:${name}:resource name: — Shared`
              : $localize`:@@sharedContentTitle:Shared content`,
          );
        },
        error: (reason) => {
          if (this.api.isNotFound(reason)) this.notFound.set(true);
          else
            this.error.set($localize`:@@sharedLoadError:This shared content could not be loaded.`);
        },
      });
  }

  protected image(item: SharedItem): string | null {
    return item.catalogue?.primary_image?.url ?? null;
  }

  protected imageAlt(item: SharedItem): string {
    return item.catalogue?.primary_image?.alt_text ?? item.name;
  }

  protected isPrototype(item: SharedItem): boolean {
    return item.catalogue?.primary_image?.content_kind === 'prototype_illustration';
  }

  protected granularity(item: SharedItem): string {
    const value = item.catalogue?.primary_image?.prototype_granularity;
    if (value === 'exact_modification') return $localize`:@@exactPrototype:Exact prototype`;
    if (value === 'base_vehicle') return $localize`:@@baseVehicle:Base vehicle`;
    if (value === 'vehicle_family') return $localize`:@@vehicleFamily:Vehicle family`;
    return '';
  }

  protected subtitle(item: SharedItem): string {
    return [item.model_manufacturer, item.series, item.scale].filter(Boolean).join(' · ');
  }
}
