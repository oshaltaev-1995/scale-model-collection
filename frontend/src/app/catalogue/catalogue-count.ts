import {
  Component,
  computed,
  effect,
  inject,
  Injectable,
  input,
  output,
  signal,
} from '@angular/core';
import { catchError, defer, of } from 'rxjs';
import { AuthService } from '../core/auth.service';
import {
  CatalogueCollectionCounts,
  CatalogueSeries,
  CatalogueService,
} from '../core/catalogue.service';
import { catalogueModelCount, localizedCountNoun } from '../core/localized-count';
import { ReleaseFeatures } from '../core/release-features';
import { GarageIcon } from '../ui/garage-icon';

export function hasCompleteRun(series: CatalogueSeries, total: number): boolean {
  return (
    total > 0 &&
    series.release_state === 'completed' &&
    series.catalogue_completeness === 'complete' &&
    series.expected_item_count === total
  );
}

/** One private request for the entire page, including its maker and series tiles. */
@Injectable()
export class CatalogueHoldings {
  private readonly auth = inject(AuthService);
  private readonly api = inject(CatalogueService);
  private readonly release = inject(ReleaseFeatures);
  private readonly viewer = computed(() =>
    this.release.legacyWorkspaceEnabled ? null : this.auth.user()?.id,
  );
  private readonly snapshot = signal<{ viewer: string; counts: CatalogueCollectionCounts } | null>(
    null,
  );
  private readonly revision = signal(0);
  readonly counts = computed(() => {
    const current = this.snapshot();
    return current && current.viewer === this.viewer() ? current.counts : null;
  });

  constructor() {
    effect((onCleanup) => {
      const viewer = this.viewer();
      this.revision();
      if (!viewer) {
        this.snapshot.set(null);
        return;
      }
      const sub = defer(() => this.api.collectionCounts())
        .pipe(catchError(() => of(null)))
        .subscribe((counts) => this.snapshot.set(counts ? { viewer, counts } : null));
      onCleanup(() => sub.unsubscribe());
    });
  }

  refresh() {
    this.revision.update((value) => value + 1);
  }
}

@Component({
  selector: 'app-catalogue-count',
  imports: [GarageIcon],
  styleUrl: './catalogue-count.scss',
  template: `
    @let count = owned();
    @if (count !== null && complete()) {
      <span class="run" [class.detailed]="interactive()">
        <span class="run-copy">
          <span class="owned">
            <app-garage-icon />
            <span i18n="@@catalogueRunCount"
              >In my collection: <strong>{{ count }} of {{ total() }}</strong></span
            >
          </span>
          @if (count === total()) {
            <span class="complete" i18n="@@catalogueRunComplete">Series complete</span>
          }
        </span>
        <progress
          [value]="count"
          [max]="total()"
          aria-label="Series progress"
          i18n-aria-label="@@catalogueRunProgress"
        ></progress>
        @if (interactive() && (missing() || count !== total())) {
          <button type="button" class="missing" (click)="toggleMissing.emit()">
            @if (missing()) {
              <span i18n="@@catalogueRunShowAll">Show all issues</span>
            } @else {
              <span i18n="@@catalogueRunMissing">What’s missing</span>
            }
            <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
              <path [attr.d]="missing() ? 'M17 7 7 17M7 7l10 10' : 'm6 9 6 6 6-6'" />
            </svg>
          </button>
        }
      </span>
    } @else {
      <span class="totals">
        <span class="listed">
          <svg width="22" height="22" viewBox="0 0 32 32" aria-hidden="true">
            <path d="M16 8Q10 4 3 6v20q7-2 13 2 6-4 13-2V6Q22 4 16 8Zm0 0v20" />
            <path
              d="M7 11q2.5-.3 5 .8M7 16q2.5-.3 5 .8M20 11.8q2.5-1.1 5-.8M20 16.8q2.5-1.1 5-.8"
            />
          </svg>
          <span>{{ modelCount(total()) }}</span>
        </span>
        @if (count !== null) {
          <span class="owned">
            <app-garage-icon />
            <span i18n="@@catalogueShelfCount"
              >In my collection: <strong>{{ count }}</strong> {{ countNoun(count, 'model') }}</span
            >
          </span>
        }
      </span>
    }
  `,
})
export class CatalogueCount {
  readonly total = input.required<number>();
  readonly scopeKey = input('');
  readonly series = input<CatalogueSeries>();
  readonly interactive = input(false);
  readonly missing = input(false);
  readonly toggleMissing = output<void>();
  private readonly holdings = inject(CatalogueHoldings);
  refresh(): void {
    this.holdings.refresh();
  }
  protected readonly modelCount = catalogueModelCount;
  protected readonly countNoun = localizedCountNoun;
  protected readonly complete = computed(() => {
    const row = this.series();
    return row && hasCompleteRun(row, this.total());
  });
  protected readonly owned = computed(() => {
    const counts = this.holdings.counts();
    if (!counts || !this.total()) return null;
    const series = this.series();
    const key = this.scopeKey();
    if (series) return counts.series[series.id] ?? 0;
    return (
      (key.startsWith('manufacturer:')
        ? counts.manufacturers[key.slice(13)]
        : counts.groups[key]) ?? 0
    );
  });
}
