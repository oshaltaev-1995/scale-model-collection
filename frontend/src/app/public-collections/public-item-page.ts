import { Title } from '@angular/platform-browser';
import { Component, inject, OnInit, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { PublicCollectionService, PublicItem } from '../core/public-collection.service';

@Component({
  imports: [RouterLink],
  selector: 'app-public-item-page',
  styleUrl: './public-item-page.scss',
  templateUrl: './public-item-page.html',
})
export class PublicItemPage implements OnInit {
  private readonly api = inject(PublicCollectionService);
  private readonly route = inject(ActivatedRoute);
  private readonly title = inject(Title);

  protected readonly item = signal<PublicItem | null>(null);
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');

  ngOnInit(): void {
    const handle = this.route.snapshot.paramMap.get('handle') ?? '';
    const publicId = this.route.snapshot.paramMap.get('publicItemId') ?? '';
    this.api
      .getItem(handle, publicId)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (item) => {
          this.item.set(item);
          this.title.setTitle(`${item.name} — ${item.owner.display_name}`);
        },
        error: (reason) => {
          if (this.api.isNotFound(reason)) this.notFound.set(true);
          else
            this.error.set($localize`:@@publicItemLoadError:This public item could not be loaded.`);
        },
      });
  }

  protected granularity(item: PublicItem): string {
    const value = item.catalogue?.primary_image?.prototype_granularity;
    if (value === 'exact_modification') return $localize`:@@exactPrototype:Exact prototype`;
    if (value === 'base_vehicle') return $localize`:@@baseVehicle:Base vehicle`;
    if (value === 'vehicle_family') return $localize`:@@vehicleFamily:Vehicle family`;
    return '';
  }
}
