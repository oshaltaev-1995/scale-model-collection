import { Title } from '@angular/platform-browser';
import { Component, DestroyRef, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { finalize, map, Observable, of, switchMap } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { PublicCollectionService, PublicItem } from '../core/public-collection.service';
import { SavedContentService, SavedState } from '../core/saved-content.service';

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
  private readonly auth = inject(AuthService);
  private readonly saved = inject(SavedContentService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly item = signal<PublicItem | null>(null);
  protected readonly loading = signal(true);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');
  protected readonly savedState = signal<SavedState | null>(null);
  protected readonly savePending = signal(false);
  protected readonly saveMessage = signal('');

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
          this.loadSavedState(item);
        },
        error: (reason) => {
          if (this.api.isNotFound(reason)) this.notFound.set(true);
          else
            this.error.set($localize`:@@publicItemLoadError:This public item could not be loaded.`);
        },
      });
  }

  protected toggleSaved(): void {
    const current = this.item();
    const state = this.savedState();
    if (!current || !state?.can_save || this.savePending()) return;
    this.savePending.set(true);
    this.saveMessage.set('');
    const request: Observable<string | null> =
      state.viewer_saved && state.saved_id
        ? this.saved.remove(state.saved_id).pipe(map(() => null))
        : this.saved
            .saveItem(current.owner.handle, current.public_id)
            .pipe(map((result) => result.saved_id));
    request.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (savedId) => {
        this.savedState.set({
          can_save: true,
          viewer_saved: !state.viewer_saved,
          saved_id: savedId,
          reason: 'available',
        });
        this.savePending.set(false);
      },
      error: (reason: unknown) => {
        this.saveMessage.set(this.saved.errorMessage(reason));
        this.savePending.set(false);
      },
    });
  }

  private loadSavedState(item: PublicItem): void {
    this.auth
      .ensureInitialized()
      .pipe(
        switchMap((user) =>
          user ? this.saved.itemState(item.owner.handle, item.public_id) : of(null),
        ),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (state) => this.savedState.set(state),
        error: () => this.savedState.set(null),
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
