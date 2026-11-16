import { DatePipe } from '@angular/common';
import {
  Component,
  ElementRef,
  HostListener,
  inject,
  OnDestroy,
  OnInit,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize, Subscription } from 'rxjs';

import {
  CatalogueMediaService,
  R7RecommendationOutcome,
  R7ReviewerRecommendation,
  R7ReviewDetail,
  R7ReviewQueueItem,
  R7ReviewQueueState,
} from '../core/catalogue-media.service';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';

@Component({
  imports: [CatalogueMediaPlaceholder, DatePipe, FormsModule, RouterLink],
  selector: 'app-r7-review-panel',
  styleUrl: './r7-review-panel.scss',
  templateUrl: './r7-review-panel.html',
})
export class R7ReviewPanel implements OnInit, OnDestroy {
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly api = inject(CatalogueMediaService);
  private readonly route = inject(ActivatedRoute);
  protected readonly router = inject(Router);
  private routeSubscription?: Subscription;
  private listSubscription?: Subscription;
  private detailSubscription?: Subscription;
  private mutationSubscription?: Subscription;
  private listGeneration = 0;
  private detailGeneration = 0;
  private focusFrame: number | null = null;
  private focusRegistrationId = '';
  private lastState: R7ReviewQueueState | null = null;
  private lastRegistrationId = '';

  protected readonly rows = signal<R7ReviewQueueItem[]>([]);
  protected readonly detail = signal<R7ReviewDetail | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadingMore = signal(false);
  protected readonly detailLoading = signal(false);
  protected readonly pending = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly total = signal(0);
  protected readonly nextCursor = signal<string | null>(null);
  protected readonly failedImages = signal(new Set<string>());

  protected state: R7ReviewQueueState = 'pending';
  protected outcome: R7RecommendationOutcome = 'recommend_approve';
  protected reason = '';
  protected selectedRegistrationId = '';

  ngOnInit(): void {
    this.routeSubscription = this.route.queryParamMap.subscribe((params) => {
      const state = this.validState(params.get('r7_state'));
      const registrationId = params.get('r7_candidate') ?? '';
      const stateChanged = state !== this.lastState;
      const candidateChanged = registrationId !== this.lastRegistrationId;
      if (candidateChanged && !registrationId) this.focusRegistrationId = this.lastRegistrationId;
      this.state = state;
      this.selectedRegistrationId = registrationId;
      this.lastState = state;
      this.lastRegistrationId = registrationId;
      this.notice.set('');

      if (stateChanged) this.loadQueue(false);
      if (candidateChanged) {
        this.detailGeneration += 1;
        this.detailSubscription?.unsubscribe();
        this.mutationSubscription?.unsubscribe();
        this.detail.set(null);
        this.detailLoading.set(false);
        this.pending.set(false);
        this.reason = '';
        this.outcome = 'recommend_approve';
        if (registrationId) this.loadDetail(registrationId);
        else this.restoreQueueFocus();
      }
    });
  }

  ngOnDestroy(): void {
    this.listGeneration += 1;
    this.detailGeneration += 1;
    this.routeSubscription?.unsubscribe();
    this.listSubscription?.unsubscribe();
    this.detailSubscription?.unsubscribe();
    this.mutationSubscription?.unsubscribe();
    if (this.focusFrame !== null) window.cancelAnimationFrame(this.focusFrame);
  }

  @HostListener('document:keydown.escape', ['$event'])
  protected closeOnEscape(event: Event): void {
    const host = this.host.nativeElement;
    if (
      event.defaultPrevented ||
      host.closest('[inert]') ||
      host.ownerDocument.querySelector('[aria-modal="true"], app-info-disclosure .info-popover')
    )
      return;
    if (this.selectedRegistrationId && !this.pending()) this.closeDetail();
  }

  protected changeState(value: R7ReviewQueueState): void {
    if (value === this.state) return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        r7_state: value === 'pending' ? null : value,
        r7_candidate: null,
      },
      queryParamsHandling: 'merge',
    });
  }

  protected refresh(): void {
    this.loadQueue(false);
    if (this.selectedRegistrationId) this.loadDetail(this.selectedRegistrationId);
  }

  protected loadMore(): void {
    if (!this.nextCursor() || this.loadingMore()) return;
    this.loadQueue(true);
  }

  protected openDetail(row: R7ReviewQueueItem): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { r7_candidate: row.registration_id },
      queryParamsHandling: 'merge',
    });
  }

  protected closeDetail(): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { r7_candidate: null },
      queryParamsHandling: 'merge',
    });
  }

  protected submitRecommendation(): void {
    const detail = this.detail();
    const reason = this.reason.trim();
    if (
      !detail?.recommendation_allowed ||
      !detail.review_fingerprint ||
      !reason ||
      this.pending()
    ) {
      return;
    }
    this.runMutation(
      this.api.recommendR7Candidate(
        detail.registration_id,
        detail.review_fingerprint,
        this.outcome,
        reason,
      ),
      $localize`:@@r7ReviewRecommendationSaved:Recommendation saved. The Owner still makes the decision.`,
    );
  }

  protected ownerDecision(decision: 'approve' | 'reject'): void {
    const detail = this.detail();
    const reason = this.reason.trim();
    if (
      !detail?.owner_decision_allowed ||
      !detail.review_fingerprint ||
      !reason ||
      this.pending()
    ) {
      return;
    }
    const request =
      decision === 'approve'
        ? this.api.approveR7Candidate(detail.catalogue_media_id, detail.review_fingerprint, reason)
        : this.api.rejectR7Candidate(detail.catalogue_media_id, detail.review_fingerprint, reason);
    this.runMutation(
      request,
      decision === 'approve'
        ? $localize`:@@r7ReviewApproved:The candidate was approved. It was not selected or published.`
        : $localize`:@@r7ReviewRejected:The candidate was rejected. Its review history was preserved.`,
    );
  }

  protected markImageUnavailable(id: string): void {
    this.failedImages.update((current) => new Set(current).add(id));
  }

  protected recommendationLabel(value: R7RecommendationOutcome | null | undefined): string {
    const labels: Record<R7RecommendationOutcome, string> = {
      recommend_approve: $localize`:@@r7RecommendationApprove:Recommend approval`,
      recommend_reject: $localize`:@@r7RecommendationReject:Recommend rejection`,
      needs_owner_review: $localize`:@@r7RecommendationOwnerReview:Needs Owner review`,
    };
    return value ? labels[value] : $localize`:@@r7RecommendationNone:No recommendation yet`;
  }

  protected mediaStatusLabel(value: string): string {
    const labels: Record<string, string> = {
      pending_review: $localize`:@@r7MediaPending:Ready for human review`,
      approved: $localize`:@@r7MediaApproved:Approved`,
      rejected: $localize`:@@r7MediaRejected:Rejected`,
    };
    return labels[value] ?? $localize`:@@r7MediaUnavailable:Needs a fresh review`;
  }

  protected contentKindLabel(value: string): string {
    return value === 'photograph'
      ? $localize`:@@r7ContentPhotograph:Photograph`
      : $localize`:@@r7ContentIllustration:Illustration`;
  }

  protected ownerDecisionLabel(value: 'approved' | 'rejected'): string {
    return value === 'approved'
      ? $localize`:@@r7OwnerDecisionApproved:Approved by Owner`
      : $localize`:@@r7OwnerDecisionRejected:Rejected by Owner`;
  }

  protected historyIdentity(index: number, value: R7ReviewerRecommendation): string {
    return `${value.id}:${index}`;
  }

  private runMutation<T>(request: import('rxjs').Observable<T>, message: string): void {
    this.mutationSubscription?.unsubscribe();
    const generation = ++this.detailGeneration;
    this.pending.set(true);
    this.error.set('');
    this.notice.set('');
    this.mutationSubscription = request
      .pipe(
        finalize(() => {
          if (generation === this.detailGeneration) this.pending.set(false);
        }),
      )
      .subscribe({
        next: () => {
          if (generation !== this.detailGeneration) return;
          this.pending.set(false);
          this.notice.set(message);
          this.reason = '';
          this.loadQueue(false);
          if (this.selectedRegistrationId) this.loadDetail(this.selectedRegistrationId);
        },
        error: (error) => {
          if (generation === this.detailGeneration) this.error.set(this.api.errorMessage(error));
        },
      });
  }

  private loadQueue(append: boolean): void {
    const cursor = append ? (this.nextCursor() ?? undefined) : undefined;
    if (append && !cursor) return;
    const generation = ++this.listGeneration;
    this.listSubscription?.unsubscribe();
    if (append) this.loadingMore.set(true);
    else {
      this.loading.set(true);
      this.error.set('');
    }
    this.listSubscription = this.api
      .listR7ReviewCandidates(this.state, cursor)
      .pipe(
        finalize(() => {
          if (generation !== this.listGeneration) return;
          this.loading.set(false);
          this.loadingMore.set(false);
        }),
      )
      .subscribe({
        next: (page) => {
          if (generation !== this.listGeneration) return;
          this.rows.update((current) => (append ? [...current, ...page.items] : page.items));
          this.total.set(page.total);
          this.nextCursor.set(page.next_cursor);
        },
        error: (error) => {
          if (generation === this.listGeneration) this.error.set(this.api.errorMessage(error));
        },
      });
  }

  private loadDetail(registrationId: string): void {
    const generation = ++this.detailGeneration;
    this.detailSubscription?.unsubscribe();
    this.detailLoading.set(true);
    this.error.set('');
    this.detailSubscription = this.api
      .getR7ReviewCandidate(registrationId)
      .pipe(
        finalize(() => {
          if (generation === this.detailGeneration) this.detailLoading.set(false);
        }),
      )
      .subscribe({
        next: (detail) => {
          if (generation !== this.detailGeneration) return;
          this.detail.set(detail);
          this.scheduleFocus('#r7-review-detail-heading');
        },
        error: (error) => {
          if (generation === this.detailGeneration) this.error.set(this.api.errorMessage(error));
        },
      });
  }

  private restoreQueueFocus(): void {
    const registrationId = this.focusRegistrationId;
    if (!registrationId) return;
    this.scheduleFocus(`#r7-review-row-${registrationId}`);
  }

  private scheduleFocus(selector: string): void {
    if (this.focusFrame !== null) window.cancelAnimationFrame(this.focusFrame);
    this.focusFrame = window.requestAnimationFrame(() => {
      this.focusFrame = window.requestAnimationFrame(() => {
        this.focusFrame = null;
        document.querySelector<HTMLElement>(selector)?.focus({ preventScroll: true });
      });
    });
  }

  private validState(value: string | null): R7ReviewQueueState {
    return value === 'decided' || value === 'all' ? value : 'pending';
  }
}
