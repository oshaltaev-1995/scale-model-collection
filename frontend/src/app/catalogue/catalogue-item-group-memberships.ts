import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, input, LOCALE_ID, OnChanges, OnDestroy, signal } from '@angular/core';
import { finalize, Observable, Subscription } from 'rxjs';

import {
  CatalogueAuthoringService,
  CataloguePresentationGroup,
} from '../core/catalogue-authoring.service';
import { SARATOV_HISTORICAL_LINEAGE_GROUP } from '../core/catalogue.service';

@Component({
  selector: 'app-catalogue-item-group-memberships',
  templateUrl: './catalogue-item-group-memberships.html',
  styleUrl: './catalogue-item-group-memberships.scss',
})
export class CatalogueItemGroupMemberships implements OnChanges, OnDestroy {
  readonly itemId = input.required<string>();
  // A model lifecycle change can also advance the group's publication revision.
  readonly recordVersion = input.required<number>();
  private readonly api = inject(CatalogueAuthoringService);
  private readonly locale = inject(LOCALE_ID);
  private request?: Subscription;
  protected readonly groups = signal<CataloguePresentationGroup[]>([]);
  protected readonly loading = signal(false);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');

  ngOnChanges(): void {
    this.request?.unsubscribe();
    this.groups.set([]);
    this.notice.set('');
    this.reload();
  }

  ngOnDestroy(): void {
    this.request?.unsubscribe();
  }

  protected name(group: CataloguePresentationGroup): string {
    if (group.key === SARATOV_HISTORICAL_LINEAGE_GROUP || group.key === 'saratov-lineage') {
      return $localize`:@@cataloguePublicMakerSaratov:Saratov line`;
    }
    return this.locale.startsWith('ru') ? group.display_name_ru : group.display_name_en;
  }

  protected reload(): void {
    if (this.loading() || this.busy()) return;
    this.loading.set(true);
    this.error.set('');
    this.request = this.api
      .presentationGroups(this.itemId())
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (groups) => this.groups.set(groups),
        error: () =>
          this.error.set(
            $localize`:@@catalogueGroupsLoadFailed:Could not load Catalogue groupings.`,
          ),
      });
  }

  protected add(group: CataloguePresentationGroup): void {
    this.mutate(this.api.updatePresentationMembership(group, this.itemId()));
  }

  protected move(group: CataloguePresentationGroup, position: number): void {
    if (
      !Number.isInteger(position) ||
      position < 1 ||
      position > group.item_count ||
      position === group.member_position
    ) {
      return;
    }
    this.mutate(this.api.updatePresentationMembership(group, this.itemId(), position));
  }

  protected remove(group: CataloguePresentationGroup): void {
    this.mutate(this.api.removePresentationMembership(group, this.itemId()));
  }

  private mutate(operation: Observable<CataloguePresentationGroup>): void {
    if (this.busy() || this.loading()) return;
    this.busy.set(true);
    this.error.set('');
    this.notice.set('');
    this.request = operation.pipe(finalize(() => this.busy.set(false))).subscribe({
      next: (updated) => {
        this.groups.update((groups) =>
          groups.map((group) => (group.key === updated.key ? updated : group)),
        );
        this.notice.set($localize`:@@catalogueGroupingSaved:Grouping updated.`);
      },
      error: (reason: unknown) => {
        const stale =
          reason instanceof HttpErrorResponse &&
          reason.error?.detail?.code === 'CATALOGUE_GROUP_VERSION_STALE';
        this.error.set(
          stale
            ? $localize`:@@catalogueGroupingStale:This grouping changed in another session. Reload it before trying again.`
            : $localize`:@@catalogueGroupingUpdateFailed:Could not update this grouping.`,
        );
      },
    });
  }
}
