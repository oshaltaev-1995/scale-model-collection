import { Title } from '@angular/platform-browser';
import { Component, inject, OnInit, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import {
  PublicCollectionItem,
  PublicCollectionPage as PublicCollectionProjection,
  PublicCollectionService,
} from '../core/public-collection.service';

@Component({
  imports: [RouterLink],
  selector: 'app-public-collection-page',
  styleUrl: './public-collection-page.scss',
  templateUrl: './public-collection-page.html',
})
export class PublicCollectionPage implements OnInit {
  private readonly api = inject(PublicCollectionService);
  private readonly route = inject(ActivatedRoute);
  private readonly title = inject(Title);

  protected readonly collection = signal<PublicCollectionProjection | null>(null);
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');

  ngOnInit(): void {
    this.route.queryParamMap.subscribe((params) => this.load(Number(params.get('page') ?? '1')));
  }

  protected load(page: number): void {
    const handle = this.route.snapshot.paramMap.get('handle') ?? '';
    const slug = this.route.snapshot.paramMap.get('collectionSlug') ?? '';
    this.loading.set(true);
    this.notFound.set(false);
    this.error.set('');
    this.api
      .getCollection(handle, slug, Number.isFinite(page) && page > 0 ? page : 1)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (collection) => {
          this.collection.set(collection);
          this.title.setTitle(`${collection.name} — ${collection.owner.display_name}`);
        },
        error: (reason) => {
          if (this.api.isNotFound(reason)) this.notFound.set(true);
          else
            this.error.set(
              $localize`:@@publicCollectionLoadError:This public collection could not be loaded.`,
            );
        },
      });
  }

  protected image(item: PublicCollectionItem): string | null {
    return item.catalogue?.primary_image?.url ?? null;
  }

  protected imageAlt(item: PublicCollectionItem): string {
    return item.catalogue?.primary_image?.alt_text ?? item.name;
  }

  protected isPrototype(item: PublicCollectionItem): boolean {
    return item.catalogue?.primary_image?.content_kind === 'prototype_illustration';
  }

  protected granularity(item: PublicCollectionItem): string {
    const value = item.catalogue?.primary_image?.prototype_granularity;
    if (value === 'exact_modification') return $localize`:@@exactPrototype:Exact prototype`;
    if (value === 'base_vehicle') return $localize`:@@baseVehicle:Base vehicle`;
    if (value === 'vehicle_family') return $localize`:@@vehicleFamily:Vehicle family`;
    return '';
  }

  protected subtitle(item: PublicCollectionItem): string {
    return [item.model_manufacturer, item.series, item.scale].filter(Boolean).join(' · ');
  }
}
