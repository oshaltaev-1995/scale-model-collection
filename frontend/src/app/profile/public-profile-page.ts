import { DatePipe } from '@angular/common';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Title } from '@angular/platform-browser';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { catchError, combineLatest, forkJoin, map, of, switchMap, tap } from 'rxjs';

import {
  PublicProfile,
  PublicProfileContent,
  PublicProfileItemSummary,
  PublicProfileService,
} from '../core/public-profile.service';

@Component({
  imports: [DatePipe, RouterLink],
  selector: 'app-public-profile-page',
  styleUrl: './public-profile-page.scss',
  templateUrl: './public-profile-page.html',
})
export class PublicProfilePage implements OnInit {
  private readonly profiles = inject(PublicProfileService);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  private readonly title = inject(Title);

  protected readonly profile = signal<PublicProfile | null>(null);
  protected readonly content = signal<PublicProfileContent | null>(null);
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');

  ngOnInit(): void {
    combineLatest([this.route.paramMap, this.route.queryParamMap])
      .pipe(
        tap(() => {
          this.loading.set(true);
          this.notFound.set(false);
          this.error.set('');
        }),
        switchMap(([path, query]) => {
          const handle = path.get('handle') ?? '';
          const collectionsPage = this.page(query.get('collectionsPage'));
          const itemsPage = this.page(query.get('itemsPage'));
          return forkJoin({
            profile: this.profiles.getPublic(handle),
            content: this.profiles.getPublicContent(handle, collectionsPage, itemsPage),
          }).pipe(
            map((result) => ({ result, error: null as unknown })),
            catchError((error: unknown) => of({ result: null, error })),
          );
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: ({ result, error }) => {
          this.loading.set(false);
          if (result) {
            this.profile.set(result.profile);
            this.content.set(result.content);
            this.title.setTitle(`${result.profile.display_name} — Scale Model Collection`);
            return;
          }
          this.profile.set(null);
          this.content.set(null);
          if (this.profiles.isNotFound(error)) this.notFound.set(true);
          else this.error.set(this.profiles.errorMessage(error));
        },
      });
  }

  protected initial(): string {
    return this.profile()?.display_name.trim().charAt(0).toLocaleUpperCase() || '•';
  }

  protected subtitle(item: PublicProfileItemSummary): string {
    return [item.model_manufacturer, item.series, item.scale].filter(Boolean).join(' · ');
  }

  protected isPrototype(item: PublicProfileItemSummary): boolean {
    return item.catalogue?.primary_image?.content_kind === 'prototype_illustration';
  }

  protected granularity(item: PublicProfileItemSummary): string {
    const value = item.catalogue?.primary_image?.prototype_granularity;
    if (value === 'exact_modification') return $localize`:@@exactPrototype:Exact prototype`;
    if (value === 'base_vehicle') return $localize`:@@baseVehicle:Base vehicle`;
    if (value === 'vehicle_family') return $localize`:@@vehicleFamily:Vehicle family`;
    return '';
  }

  private page(value: string | null): number {
    const page = Number(value ?? '1');
    return Number.isInteger(page) && page > 0 ? page : 1;
  }
}
