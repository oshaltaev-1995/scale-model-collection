import { CommonModule } from '@angular/common';
import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { finalize } from 'rxjs';

import { CatalogueMediaService, CatalogueMediaSubmission } from '../core/catalogue-media.service';

@Component({
  imports: [CommonModule, FormsModule],
  selector: 'app-catalogue-media-review-page',
  styleUrl: './media-review-page.scss',
  templateUrl: './media-review-page.html',
})
export class CatalogueMediaReviewPage implements OnInit {
  private readonly api = inject(CatalogueMediaService);
  private loadGeneration = 0;
  protected readonly rows = signal<CatalogueMediaSubmission[]>([]);
  protected readonly loading = signal(true);
  protected readonly pendingId = signal('');
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly total = signal(0);
  protected readonly canGoBack = computed(() => this.page() > 1);
  protected readonly canGoForward = computed(() => this.page() * this.pageSize < this.total());
  protected readonly page = signal(1);
  protected readonly pageSize = 50;
  protected view: 'review' | 'approved' | 'hidden' = 'review';
  protected granularity: '' | 'exact_modification' | 'base_vehicle' | 'vehicle_family' = '';
  protected hasQaWarning = false;
  protected retryUsed = false;
  protected reason = '';

  ngOnInit(): void {
    this.load();
  }

  protected changeView(): void {
    this.reason = '';
    this.page.set(1);
    this.resetFilters();
    this.load();
  }

  protected changeFilters(): void {
    this.reason = '';
    this.page.set(1);
    this.load();
  }

  protected previousPage(): void {
    if (!this.canGoBack()) return;
    this.page.update((value) => value - 1);
    this.load();
  }

  protected nextPage(): void {
    if (!this.canGoForward()) return;
    this.page.update((value) => value + 1);
    this.load();
  }

  protected approve(row: CatalogueMediaSubmission): void {
    if (!this.reason.trim()) return;
    this.mutate(
      row,
      this.api.approve(row, this.reason.trim()),
      $localize`:@@catalogueMediaApprovedNotice:Catalogue image approved.`,
    );
  }

  protected reject(row: CatalogueMediaSubmission): void {
    if (!this.reason.trim()) return;
    this.mutate(
      row,
      this.api.reject(row, this.reason.trim()),
      $localize`:@@catalogueMediaRejectedNotice:Catalogue image rejected.`,
    );
  }

  protected hide(row: CatalogueMediaSubmission): void {
    if (!this.reason.trim()) return;
    this.mutate(
      row,
      this.api.hide(row.id, this.reason.trim()),
      $localize`:@@catalogueMediaHiddenNotice:Catalogue image hidden from normal display.`,
    );
  }

  protected unhide(row: CatalogueMediaSubmission): void {
    this.mutate(
      row,
      this.api.unhide(row.id),
      $localize`:@@catalogueMediaUnhiddenNotice:Catalogue image restored as approved.`,
    );
  }

  protected primary(row: CatalogueMediaSubmission): void {
    this.mutate(
      row,
      this.api.setPrimary(row.id),
      $localize`:@@catalogueMediaPrimaryNotice:Primary Catalogue image updated.`,
    );
  }

  protected illustrationAction(
    row: CatalogueMediaSubmission,
    action: 'regenerate' | 'identity_review' | 'reference_review' | 'leave_missing',
  ): void {
    if (!this.reason.trim()) return;
    this.mutate(
      row,
      this.api.illustrationAction(row, action, this.reason.trim()),
      $localize`:@@catalogueIllustrationRoutedNotice:Prototype illustration routed for follow-up.`,
    );
  }

  protected granularityLabel(row: CatalogueMediaSubmission): string {
    const labels = {
      exact_modification: $localize`:@@catalogueIllustrationExact:Exact modification`,
      base_vehicle: $localize`:@@catalogueIllustrationBase:Base vehicle fallback`,
      vehicle_family: $localize`:@@catalogueIllustrationFamily:Vehicle family fallback`,
    };
    return row.prototype_granularity ? labels[row.prototype_granularity] : '—';
  }

  protected derivative(row: CatalogueMediaSubmission): string {
    return (
      row.derivatives.find((value) => value.kind === 'detail')?.url ??
      row.derivatives.find((value) => value.kind === 'gallery')?.url ??
      ''
    );
  }

  protected rightsLabel(row: CatalogueMediaSubmission): string {
    const labels = {
      own_work: $localize`:@@catalogueMediaRightsOwnWork:Own work`,
      licensed: $localize`:@@catalogueMediaRightsLicensed:Licensed`,
      rights_holder_permission: $localize`:@@catalogueMediaRightsPermission:Rights-holder permission`,
      public_domain: $localize`:@@catalogueMediaRightsPublicDomain:Public domain`,
      generated: $localize`:@@catalogueMediaRightsGenerated:Generated illustration`,
    };
    return row.rights_basis ? labels[row.rights_basis] : '—';
  }

  protected technical(row: CatalogueMediaSubmission): string {
    const dimensions = row.width && row.height ? `${row.width} × ${row.height}` : '—';
    const bytes = row.byte_size ? `${Math.round(row.byte_size / 1024)} KiB` : '—';
    return `${row.detected_media_type ?? '—'} · ${dimensions} · ${bytes}`;
  }

  protected candidateWarnings(row: CatalogueMediaSubmission): string[] {
    const evidence = row.illustration_evidence;
    return evidence ? [...new Set([...evidence.qa_warnings, ...evidence.warnings])] : [];
  }

  protected qaResultLabel(result: 'pass' | 'review' | 'fail'): string {
    return {
      pass: $localize`:@@catalogueIllustrationQaPass:Pass`,
      review: $localize`:@@catalogueIllustrationQaReview:Needs review`,
      fail: $localize`:@@catalogueIllustrationQaFail:Fail`,
    }[result];
  }

  protected correctionReasonLabel(row: CatalogueMediaSubmission): string {
    const evidence = row.illustration_evidence;
    const labels: Record<string, string> = {
      binding_mismatch: $localize`:@@catalogueIllustrationCorrectionBinding:Reference mismatch corrected`,
      identity_correction: $localize`:@@catalogueIllustrationCorrectionIdentity:Vehicle identity corrected`,
      front_fascia: $localize`:@@catalogueIllustrationCorrectionFascia:Front fascia corrected`,
      orientation: $localize`:@@catalogueIllustrationCorrectionOrientation:Orientation standardized`,
    };
    const mapped = evidence?.correction_kind ? labels[evidence.correction_kind] : undefined;
    return mapped ?? evidence?.correction_reason ?? '';
  }

  private load(): void {
    const generation = ++this.loadGeneration;
    this.loading.set(true);
    this.error.set('');
    this.api
      .listReviewQueue(this.view, this.page(), this.pageSize, {
        ...(this.granularity ? { granularity: this.granularity } : {}),
        ...(this.hasQaWarning ? { hasQaWarning: true } : {}),
        ...(this.retryUsed ? { retryUsed: true } : {}),
      })
      .pipe(
        finalize(() => {
          if (generation === this.loadGeneration) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (page) => {
          if (generation !== this.loadGeneration) return;
          this.total.set(page.total);
          if (!page.items.length && page.total > 0 && this.page() > 1) {
            this.page.update((value) => value - 1);
            this.load();
            return;
          }
          this.rows.set(page.items);
        },
        error: (reason) => {
          if (generation === this.loadGeneration) this.error.set(this.api.errorMessage(reason));
        },
      });
  }

  private resetFilters(): void {
    this.granularity = '';
    this.hasQaWarning = false;
    this.retryUsed = false;
  }

  private mutate(
    row: CatalogueMediaSubmission,
    request: ReturnType<CatalogueMediaService['approve']>,
    notice: string,
  ): void {
    if (this.pendingId()) return;
    this.pendingId.set(row.id);
    this.error.set('');
    request.pipe(finalize(() => this.pendingId.set(''))).subscribe({
      next: () => {
        this.notice.set(notice);
        this.reason = '';
        this.load();
      },
      error: (reason) => this.error.set(this.api.errorMessage(reason)),
    });
  }
}
