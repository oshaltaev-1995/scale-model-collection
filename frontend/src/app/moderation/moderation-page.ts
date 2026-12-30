import { DatePipe } from '@angular/common';
import { Component, inject, OnInit, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize, Subject, takeUntil } from 'rxjs';

import { RefreshIcon } from '../ui/refresh-icon';
import { InfoDisclosure } from '../ui/info-disclosure';
import { DiscussionReportReason } from '../core/discussion-report.service';
import {
  DirectMessageModerationDetail,
  DirectMessageModerationOutcome,
  DirectMessageModerationSummary,
  MessagingService,
} from '../core/messaging.service';
import {
  CommunityRestrictionDuration,
  CommunityContentReport,
  ModerationOutcome,
  ModerationQueueStatus,
  ModerationReport,
  ModerationService,
} from '../core/moderation.service';

import { ModerationDecisions, subjectLabel } from '../ui/moderation-decisions';

@Component({
  imports: [RefreshIcon, ModerationDecisions, DatePipe, FormsModule, RouterLink, InfoDisclosure],
  selector: 'app-moderation-page',
  styleUrl: './moderation-page.scss',
  templateUrl: './moderation-page.html',
})
export class ModerationPage implements OnInit {
  protected readonly subjectLabel = subjectLabel;
  protected readonly reviews = signal(false);
  protected readonly decisions = viewChild(ModerationDecisions);
  private readonly moderation = inject(ModerationService);
  private readonly messaging = inject(MessagingService);

  private readonly queueChanged = new Subject<void>();
  private readonly detailChanged = new Subject<void>();
  protected readonly reports = signal<ModerationReport[]>([]);
  protected readonly selected = signal<ModerationReport | null>(null);
  protected readonly queueStatus = signal<Exclude<ModerationQueueStatus, 'all'>>('open');
  protected readonly moderationTarget = signal<'discussion' | 'community' | 'direct_message'>(
    'discussion',
  );
  protected readonly communityReports = signal<CommunityContentReport[]>([]);
  protected readonly selectedCommunity = signal<CommunityContentReport | null>(null);
  protected readonly communityCursor = signal<string | null>(null);
  protected readonly directMessageReports = signal<DirectMessageModerationSummary[]>([]);
  protected readonly selectedDirectMessage = signal<DirectMessageModerationDetail | null>(null);
  protected readonly total = signal(0);
  private nextPage = 1;
  private pageSize = 25;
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

  protected selectTarget(target: 'discussion' | 'community' | 'direct_message'): void {
    if (this.moderationTarget() === target || this.resolving() || this.restrictionPending()) return;
    this.moderationTarget.set(target);
    this.switchQueue();
  }

  ngOnInit(): void {
    this.load();
  }

  protected selectQueue(status: Exclude<ModerationQueueStatus, 'all'>): void {
    if (this.queueStatus() === status || this.resolving() || this.restrictionPending()) return;
    this.queueStatus.set(status);
    this.switchQueue();
  }

  private clearDetail(): void {
    this.detailChanged.next();
    this.selected.set(null);
    this.selectedDirectMessage.set(null);
    this.selectedCommunity.set(null);
    this.moderatorNote = '';
    this.restrictionReason = '';
    this.resolutionError.set('');
  }

  private switchQueue(): void {
    // Drop in-flight reads and evidence when changing either filter.
    this.queueChanged.next();
    this.clearDetail();
    this.reports.set([]);
    this.directMessageReports.set([]);
    this.communityReports.set([]);
    this.communityCursor.set(null);
    this.total.set(0);
    this.nextPage = 1;
    this.error.set('');
    this.notice.set('');
    this.loadCurrentTarget();
  }

  protected load(): void {
    this.loading.set(true);
    this.error.set('');
    this.notice.set('');
    this.moderation
      .list(this.queueStatus(), 1)
      .pipe(
        takeUntil(this.queueChanged),
        finalize(() => this.loading.set(false)),
      )
      .subscribe({
        next: (result) => {
          this.reports.set(result.reports);
          this.total.set(result.total);
          this.pageSize = result.page_size;
          this.nextPage = 2;
        },
        error: (error) => this.error.set(this.moderation.errorMessage(error)),
      });
  }

  protected loadMore(): void {
    if (this.moderationTarget() === 'community') {
      this.loadMoreCommunity();
      return;
    }
    if (this.moderationTarget() === 'direct_message') {
      this.loadMoreDirectMessages();
      return;
    }
    if (this.loadingMore() || this.reports().length >= this.total()) return;
    const nextPage = this.nextPage;
    this.loadingMore.set(true);
    this.error.set('');
    this.moderation
      .list(this.queueStatus(), nextPage)
      .pipe(
        takeUntil(this.queueChanged),
        finalize(() => this.loadingMore.set(false)),
      )
      .subscribe({
        next: (result) => {
          this.reports.update((rows) => this.mergePage(rows, result.reports));
          this.total.set(result.total);
          this.nextPage = nextPage + 1;
        },
        error: (error) => this.error.set(this.moderation.errorMessage(error)),
      });
  }

  protected openCommunityReport(reportId: string): void {
    if (this.resolving() || this.restrictionPending()) return;
    this.clearDetail();
    this.detailLoading.set(true);
    this.notice.set('');
    this.moderation
      .communityDetail(reportId)
      .pipe(
        takeUntil(this.detailChanged),
        finalize(() => this.detailLoading.set(false)),
      )
      .subscribe({
        next: (report) => {
          this.selectedCommunity.set(report);
          this.moderatorNote = report.moderator_note ?? '';
        },
        error: (error) => this.resolutionError.set(this.moderation.errorMessage(error)),
      });
  }

  protected closeCommunityDetail(): void {
    this.selectedCommunity.set(null);
    this.moderatorNote = '';
    this.resolutionError.set('');
  }

  protected resolveCommunity(outcome: ModerationOutcome): void {
    const report = this.selectedCommunity();
    if (!report || report.outcome || this.resolving()) return;
    if (
      outcome === 'content_removed' &&
      !globalThis.confirm(
        report.target_kind !== 'post' && report.target_kind !== 'comment'
          ? $localize`:@@reviewRemoval:This will hide the reported content. Continue?`
          : $localize`:@@moderationRemoveCommunityConfirmation:The reported community content will become a neutral tombstone. Continue?`,
      )
    )
      return;
    this.resolving.set(true);
    this.resolutionError.set('');
    this.moderation
      .resolveCommunity(report.id, outcome, this.moderatorNote.trim() || null)
      .pipe(finalize(() => this.resolving.set(false)))
      .subscribe({
        next: (resolved) => {
          this.selectedCommunity.set(resolved);
          this.notice.set($localize`:@@moderationResolutionSaved:The report decision was saved.`);
          if (this.queueStatus() !== 'resolved') {
            this.communityReports.update((rows) => rows.filter((row) => row.id !== resolved.id));
            this.refillPending(this.communityReports().length);
          } else {
            this.communityReports.update((rows) =>
              rows.map((row) => (row.id === resolved.id ? resolved : row)),
            );
          }
        },
        error: (error) => this.resolutionError.set(this.moderation.errorMessage(error)),
      });
  }

  protected openReport(reportId: string): void {
    if (this.resolving() || this.restrictionPending()) return;
    this.clearDetail();
    this.detailLoading.set(true);
    this.restrictionReason = '';
    this.notice.set('');
    this.moderation
      .detail(reportId)
      .pipe(
        takeUntil(this.detailChanged),
        finalize(() => this.detailLoading.set(false)),
      )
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

  protected openDirectMessageReport(reportId: string): void {
    if (this.resolving() || this.restrictionPending()) return;
    this.clearDetail();
    this.detailLoading.set(true);
    this.notice.set('');
    this.messaging
      .getModerationReport(reportId)
      .pipe(
        takeUntil(this.detailChanged),
        finalize(() => this.detailLoading.set(false)),
      )
      .subscribe({
        next: (report) => {
          this.selectedDirectMessage.set(report);
          this.moderatorNote = report.resolution?.note ?? '';
        },
        error: (error) => this.resolutionError.set(this.messaging.errorMessage(error)),
      });
  }

  protected closeDirectMessageDetail(): void {
    this.selectedDirectMessage.set(null);
    this.moderatorNote = '';
    this.resolutionError.set('');
  }

  protected resolveDirectMessage(outcome: DirectMessageModerationOutcome): void {
    const report = this.selectedDirectMessage();
    if (!report || report.resolution || this.resolving()) return;
    if (
      outcome === 'message_removed' &&
      !globalThis.confirm(
        $localize`:@@moderationRemoveMessageConfirmation:The reported message will become a neutral tombstone for both participants. Continue?`,
      )
    ) {
      return;
    }
    this.resolving.set(true);
    this.resolutionError.set('');
    this.messaging
      .resolveModerationReport(report.id, outcome, this.moderatorNote.trim() || null)
      .pipe(finalize(() => this.resolving.set(false)))
      .subscribe({
        next: (resolved) => {
          this.selectedDirectMessage.set(resolved);
          this.notice.set($localize`:@@moderationResolutionSaved:The report decision was saved.`);
          if (this.queueStatus() !== 'resolved') {
            this.directMessageReports.update((rows) =>
              rows.filter((row) => row.id !== resolved.id),
            );
            this.refillPending(this.directMessageReports().length);
          } else {
            this.directMessageReports.update((rows) =>
              rows.map((row) => (row.id === resolved.id ? resolved : row)),
            );
          }
        },
        error: (error) => this.resolutionError.set(this.messaging.errorMessage(error)),
      });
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
    if (this.queueStatus() !== 'resolved') {
      this.reports.update((rows) => rows.filter((row) => row.id !== resolved.id));
      this.refillPending(this.reports().length);
      return;
    }
    this.reports.update((rows) => rows.map((row) => (row.id === resolved.id ? resolved : row)));
  }

  protected reasonLabel(reason: DiscussionReportReason): string {
    const labels: Record<DiscussionReportReason, string> = {
      spam: $localize`:@@reportReasonSpam:Spam or advertising`,
      harassment_or_abuse: $localize`:@@reportReasonHarassment:Threats, harassment or abuse`,
      hate_or_discrimination: $localize`:@@reportReasonHate:Hate or discrimination`,
      privacy_or_personal_information: $localize`:@@reportReasonPrivacy:Personal or private information`,
      other: $localize`:@@reportReasonOther:Other`,
    };
    return labels[reason];
  }

  protected communityReportSourceLabel(source: CommunityContentReport['source']): string {
    return source === 'automated'
      ? $localize`:@@moderationAutomatedReview:Automated review`
      : $localize`:@@moderationCollectorReport:Collector report`;
  }

  protected automatedRuleLabel(rule: string | null): string {
    const labels: Record<string, string> = {
      delete_recreate_loop: $localize`:@@moderationRuleDeleteLoop:Repeated create and delete activity`,
      cross_post_repetition: $localize`:@@moderationRuleCrossPost:Similar comments on several public posts`,
      repeated_link_campaign: $localize`:@@moderationRuleCampaign:Repeated wording and links to the same site`,
      link_flood: $localize`:@@moderationRuleLinkFlood:Unusually many links`,
      low_information: $localize`:@@moderationRuleLowInformation:Repetitive low-information content`,
      provider_review: $localize`:@@moderationRuleProviderReview:Additional safety review`,
      similar_content_flood: $localize`:@@moderationRuleSimilarContent:Repeated highly similar content`,
    };
    return rule && labels[rule]
      ? labels[rule]
      : $localize`:@@moderationRuleSafetySignal:Automated safety signal`;
  }

  protected outcomeLabel(outcome: ModerationOutcome): string {
    return outcome === 'no_action'
      ? $localize`:@@moderationOutcomeNoAction:No action`
      : $localize`:@@moderationOutcomeContentRemoved:Content removed`;
  }

  protected directMessageOutcomeLabel(outcome: DirectMessageModerationOutcome): string {
    return outcome === 'no_action'
      ? $localize`:@@moderationOutcomeNoAction:No action`
      : $localize`:@@moderationOutcomeMessageRemoved:Message removed`;
  }

  private refillPending(remaining: number): void {
    this.queueChanged.next();
    this.total.update((total) => Math.max(0, total - 1));
    if (this.moderationTarget() === 'community') {
      if (!remaining && this.communityCursor()) this.loadMoreCommunity();
      return;
    }
    // A decision shifts offset-based pages left. Re-read the partial page
    // so the first unseen report is not skipped on the next request.
    this.nextPage = Math.floor(remaining / this.pageSize) + 1;
    if (remaining < this.total()) this.loadMore();
  }

  private mergePage<T extends { id: string }>(current: T[], incoming: T[]): T[] {
    const rows = new Map(current.map((row) => [row.id, row]));
    for (const row of incoming) rows.set(row.id, row);
    return [...rows.values()];
  }

  protected loadCurrentTarget(): void {
    if (this.moderationTarget() === 'direct_message') this.loadDirectMessages();
    else if (this.moderationTarget() === 'community') this.loadCommunity();
    else this.load();
  }

  private loadCommunity(): void {
    this.loading.set(true);
    this.error.set('');
    this.moderation
      .listCommunity(this.queueStatus())
      .pipe(
        takeUntil(this.queueChanged),
        finalize(() => this.loading.set(false)),
      )
      .subscribe({
        next: (result) => {
          this.communityReports.set(result.reports);
          this.communityCursor.set(result.next_cursor);
          this.total.set(result.total);
        },
        error: (error) => this.error.set(this.moderation.errorMessage(error)),
      });
  }

  private loadMoreCommunity(): void {
    const cursor = this.communityCursor();
    if (!cursor || this.loadingMore()) return;
    this.error.set('');
    this.loadingMore.set(true);
    this.moderation
      .listCommunity(this.queueStatus(), cursor)
      .pipe(
        takeUntil(this.queueChanged),
        finalize(() => this.loadingMore.set(false)),
      )
      .subscribe({
        next: (result) => {
          this.communityReports.update((rows) => [...rows, ...result.reports]);
          this.communityCursor.set(result.next_cursor);
          this.total.set(result.total);
        },
        error: (error) => this.error.set(this.moderation.errorMessage(error)),
      });
  }

  private loadDirectMessages(): void {
    this.loading.set(true);
    this.error.set('');
    this.notice.set('');
    this.messaging
      .listModerationReports(this.queueStatus(), 1)
      .pipe(
        takeUntil(this.queueChanged),
        finalize(() => this.loading.set(false)),
      )
      .subscribe({
        next: (result) => {
          this.directMessageReports.set(result.reports);
          this.total.set(result.total);
          this.pageSize = result.page_size;
          this.nextPage = 2;
        },
        error: (error) => this.error.set(this.messaging.errorMessage(error)),
      });
  }

  private loadMoreDirectMessages(): void {
    if (this.loadingMore() || this.directMessageReports().length >= this.total()) return;
    const nextPage = this.nextPage;
    this.loadingMore.set(true);
    this.error.set('');
    this.messaging
      .listModerationReports(this.queueStatus(), nextPage)
      .pipe(
        takeUntil(this.queueChanged),
        finalize(() => this.loadingMore.set(false)),
      )
      .subscribe({
        next: (result) => {
          this.directMessageReports.update((rows) => this.mergePage(rows, result.reports));
          this.total.set(result.total);
          this.nextPage = nextPage + 1;
        },
        error: (error) => this.error.set(this.messaging.errorMessage(error)),
      });
  }
}
