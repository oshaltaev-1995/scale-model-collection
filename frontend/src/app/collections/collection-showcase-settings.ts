import {
  Component,
  DestroyRef,
  OnChanges,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { HttpErrorResponse } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize } from 'rxjs';

import {
  CollectionService,
  CollectionShowcaseState,
  ShowcaseImageMode,
  Visibility,
} from '../core/collection.service';
import { localizedCountNoun } from '../core/localized-count';

export type ShowcaseItemAction = 'visibility' | 'photos';

@Component({
  selector: 'app-collection-showcase-settings',
  imports: [FormsModule, RouterLink],
  templateUrl: './collection-showcase-settings.html',
  styleUrl: './collection-showcase-settings.scss',
})
export class CollectionShowcaseSettings implements OnChanges {
  readonly collectionId = input.required<string>();
  readonly archived = input(false);
  readonly activeCollectionLink = input(false);
  readonly chooseItems = output<ShowcaseItemAction>();
  readonly savedVisibility = output<Visibility>();
  private readonly api = inject(CollectionService);
  private readonly destroyRef = inject(DestroyRef);
  private requestGeneration = 0;

  protected readonly state = signal<CollectionShowcaseState | null>(null);
  protected readonly visibility = signal<Visibility>('private');
  protected readonly imageMode = signal<ShowcaseImageMode>('catalogue_only');
  protected readonly loading = signal(false);
  protected readonly pending = signal(false);
  protected readonly conflict = signal(false);
  protected readonly error = signal('');
  protected readonly status = signal('');
  protected readonly dirty = computed(() => {
    const state = this.state();
    return (
      !!state && (state.visibility !== this.visibility() || state.image_mode !== this.imageMode())
    );
  });
  protected readonly canShow = computed(() => {
    const state = this.state();
    return (
      this.visibility() === 'public' &&
      !this.archived() &&
      !!state?.profile_handle &&
      (state.reason === 'resource_private' || state.effectively_public)
    );
  });
  protected readonly previewRoute = computed(() => {
    const state = this.state();
    return state?.effectively_public && state.profile_handle && !this.dirty()
      ? ['/u', state.profile_handle, 'collections', state.slug]
      : null;
  });

  ngOnChanges(): void {
    if (this.loadedCollection !== this.collectionId()) {
      this.loadedCollection = this.collectionId();
      this.state.set(null);
      this.pending.set(false);
      this.status.set('');
      this.load();
    }
  }

  private loadedCollection = '';

  protected load({ keepDraft = false, afterSave = false } = {}): void {
    const collectionId = this.collectionId();
    const generation = ++this.requestGeneration;
    this.loading.set(true);
    this.error.set('');
    this.api
      .getCollectionShowcase(collectionId)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (generation === this.requestGeneration) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (state) => {
          if (generation !== this.requestGeneration) return;
          this.state.set(state);
          this.conflict.set(false);
          if (!keepDraft) {
            this.visibility.set(state.visibility);
            this.imageMode.set(state.image_mode);
          }
          if (afterSave) {
            this.status.set($localize`:@@showcaseSaved:Showcase settings saved.`);
          }
        },
        error: () => {
          if (generation !== this.requestGeneration) return;
          if (afterSave) this.state.set(null);
          this.error.set(
            afterSave
              ? $localize`:@@showcaseRefreshError:Settings saved. Refresh to see the latest showcase.`
              : $localize`:@@showcaseLoadError:Could not load the showcase settings.`,
          );
        },
      });
  }

  protected save(): void {
    const current = this.state();
    if (!current || !this.dirty() || this.loading() || this.pending() || this.conflict()) return;
    const generation = this.requestGeneration;
    const visibility = this.visibility();
    this.pending.set(true);
    this.error.set('');
    this.status.set('');
    this.api
      .setCollectionShowcase(this.collectionId(), visibility, this.imageMode(), current.updated_at)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (generation === this.requestGeneration) this.pending.set(false);
        }),
      )
      .subscribe({
        next: (state) => {
          if (generation !== this.requestGeneration) return;
          this.pending.set(false);
          this.savedVisibility.emit(state.visibility);
          this.load({ afterSave: true });
        },
        error: (error: unknown) => {
          if (generation !== this.requestGeneration) return;
          const conflict = error instanceof HttpErrorResponse && error.status === 409;
          this.conflict.set(conflict);
          this.error.set(
            conflict
              ? $localize`:@@showcaseConflict:These settings changed elsewhere. Refresh them before saving your choice.`
              : $localize`:@@showcaseSaveError:Could not save the showcase. Your choice is still here.`,
          );
        },
      });
  }

  protected itemImpact(state: CollectionShowcaseState): string {
    const shown = this.canShow() ? state.public_item_count : 0;
    const hidden = state.private_item_count + (this.canShow() ? 0 : state.public_item_count);
    const shownNoun = localizedCountNoun(shown, 'model');
    const hiddenNoun = localizedCountNoun(hidden, 'model');
    return $localize`:@@showcaseItemImpact:This showcase will show ${shown}:SHOWN: ${shownNoun}:SHOWN_NOUN:. It will leave ${hidden}:HIDDEN: ${hiddenNoun}:HIDDEN_NOUN: off the collection page.`;
  }
}
