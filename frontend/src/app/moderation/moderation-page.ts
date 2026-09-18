import { DatePipe } from '@angular/common';
import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { DiscussionReportReason } from '../core/discussion-report.service';
import {
  CommunityRestrictionDuration,
  ModerationOutcome,
  ModerationQueueStatus,
  ModerationReport,
  ModerationService,
} from '../core/moderation.service';

@Component({
  imports: [DatePipe, FormsModule, RouterLink],
  selector: 'app-moderation-page',
  styleUrl: './moderation-page.scss',
  templateUrl: './moderation-page.html',
})
export class ModerationPage implements OnInit {
  private readonly moderation = inject(ModerationService);

  protected readonly reports = signal<ModerationReport[]>([]);
  protected readonly selected = signal<ModerationReport | null>(null);
  protected readonly queueStatus = signal<ModerationQueueStatus>('open');
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly loading = signal(true);
  protected readonly loadingMore = signal(false);
  protected readonly detailLoading = signal(false);
  protected readonly resolving = signal(false);
  protected readonly restrictionPending = signal(false);
  protected readonly error = signal('');
  protected readonly resolutionError = signal('');
  protected readonly notice = signal('');
  protected moderatorNote = '';
  protected restrictionDuration: CommunityRestrictionDuration = '24h';
  protected restrictionReason = '';

  ngOnInit(): void {
    this.load();
  }

  protected selectQueue(status: Exclude<ModerationQueueStatus, 'all'>): void {
    if (this.queueStatus() === status) return;
    this.queueStatus.set(status);
    this.selected.set(null);
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.error.set('');
    this.notice.set('');
    this.moderation
      .list(this.queueStatus(), 1)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (result) => {
          this.reports.set(result.reports);
          this.total.set(result.total);
          this.page.set(1);
        },
        error: (error) => this.error.set(this.moderation.errorMessage(error)),
      });
  }

  protected loadMore(): void {
    if (this.loadingMore() || this.reports().length >= this.total()) return;
    const nextPage = this.page() + 1;
    this.loadingMore.set(true);
    this.error.set('');
    this.moderation
      .list(this.queueStatus(), nextPage)
      .pipe(finalize(() => this.loadingMore.set(false)))
      .subscribe({
        next: (result) => {
          this.reports.update((rows) => [...rows, ...result.reports]);
          this.total.set(result.total);
          this.page.set(nextPage);
        },
        error: (error) => this.error.set(this.moderation.errorMessage(error)),
      });
  }

  protected openReport(reportId: string): void {
    this.detailLoading.set(true);
    this.resolutionError.set('');
    this.restrictionReason = '';
    this.notice.set('');
    this.moderation
      .detail(reportId)
      .pipe(finalize(() => this.detailLoading.set(false)))
      .subscribe({
        next: (report) => {
          this.selected.set(report);
          this.moderatorNote = report.resolution?.note ?? '';
        },
        error: (error) => this.resolutionError.set(this.moderation.errorMessage(error)),
      });
  }

  protected closeDetail(): void {
    this.selected.set(null);
    this.moderatorNote = '';
    this.resolutionError.set('');
  }

  protected resolve(outcome: ModerationOutcome): void {
    const report = this.selected();
    if (!report || report.resolution || this.resolving()) return;
    if (
      outcome === 'content_removed' &&
      !globalThis.confirm(
        $localize`:@@moderationRemoveConfirmation:The reported comment or reply will no longer be publicly visible. Existing replies to a removed root will remain behind a neutral placeholder. Continue?`,
      )
    ) {
      return;
    }
    this.resolving.set(true);
    this.resolutionError.set('');
    this.moderation
      .resolve(report.id, outcome, this.moderatorNote.trim() || null)
      .pipe(finalize(() => this.resolving.set(false)))
      .subscribe({
        next: (resolved) => {
          this.selected.set(resolved);
          this.notice.set($localize`:@@moderationResolutionSaved:The report decision was saved.`);
          this.loadAfterResolution(resolved);
        },
        error: (error) => this.resolutionError.set(this.moderation.errorMessage(error)),
      });
  }

  protected imposeRestriction(): void {
    const report = this.selected();
    const reason = this.restrictionReason.trim();
    if (!report?.can_restrict_author || !reason || this.restrictionPending()) return;
    this.restrictionPending.set(true);
    this.resolutionError.set('');
    this.moderation
      .imposePostingRestriction(report.id, this.restrictionDuration, reason)
      .pipe(finalize(() => this.restrictionPending.set(false)))
      .subscribe({
        next: (updated) => {
          this.selected.set(updated);
          this.restrictionReason = '';
          this.notice.set(
            $localize`:@@communityRestrictionImposed:Community posting restriction imposed.`,
          );
          this.replaceReport(updated);
        },
        error: (error) => this.resolutionError.set(this.moderation.errorMessage(error)),
      });
  }

  protected revokeRestriction(): void {
    const report = this.selected();
    const restriction = report?.author_restriction;
    if (!report || !restriction || this.restrictionPending()) return;
    this.restrictionPending.set(true);
    this.resolutionError.set('');
    this.moderation
      .revokePostingRestriction(restriction.id)
      .pipe(finalize(() => this.restrictionPending.set(false)))
      .subscribe({
        next: () => {
          const updated = { ...report, author_restriction: null, can_restrict_author: true };
          this.selected.set(updated);
          this.notice.set(
            $localize`:@@communityRestrictionRevoked:Community posting restriction revoked.`,
          );
          this.replaceReport(updated);
        },
        error: (error) => this.resolutionError.set(this.moderation.errorMessage(error)),
      });
  }

  private replaceReport(updated: ModerationReport): void {
    this.reports.update((rows) => rows.map((row) => (row.id === updated.id ? updated : row)));
  }

  private loadAfterResolution(resolved: ModerationReport): void {
    if (this.queueStatus() === 'open') {
      this.reports.update((rows) => rows.filter((row) => row.id !== resolved.id));
      this.total.update((total) => Math.max(0, total - 1));
      return;
    }
    this.reports.update((rows) => rows.map((row) => (row.id === resolved.id ? resolved : row)));
  }

  protected reasonLabel(reason: DiscussionReportReason): string {
    const labels: Record<DiscussionReportReason, string> = {
      spam: $localize`:@@reportReasonSpam:Spam`,
      harassment_or_abuse: $localize`:@@reportReasonHarassment:Harassment or abuse`,
      hate_or_discrimination: $localize`:@@reportReasonHate:Hate or discrimination`,
      privacy_or_personal_information: $localize`:@@reportReasonPrivacy:Personal or private information`,
      other: $localize`:@@reportReasonOther:Other`,
    };
    return labels[reason];
  }

  protected outcomeLabel(outcome: ModerationOutcome): string {
    return outcome === 'no_action'
      ? $localize`:@@moderationOutcomeNoAction:No action`
      : $localize`:@@moderationOutcomeContentRemoved:Content removed`;
  }
}
