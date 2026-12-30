import { DatePipe, NgTemplateOutlet } from '@angular/common';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import {
  afterNextRender,
  Component,
  DestroyRef,
  ElementRef,
  inject,
  input,
  signal,
  OnInit,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RefreshIcon } from './refresh-icon';
import { InfoDisclosure } from './info-disclosure';
import { API_BASE_URL } from '../core/api-base-url';

interface Case {
  report_id: string;
  channel: 'community' | 'discussion' | 'direct_message' | 'restriction';
  expires_at?: string | null;
  evidence_report_id?: string | null;
  reviewer_available?: boolean | null;
  kind: string;
  outcome: string;
  resolved_at: string;
  basis: string | null;
  decision: string | null;
  explanation: string | null;
  may_review: boolean;
}
interface Snapshot {
  evidence_body?: string;
  evidence_message_body?: string;
  reported_body_snapshot?: string;
  evidence_media?: { url: string }[];
}
export function subjectLabel(kind: string) {
  switch (kind) {
    case 'restriction':
      return $localize`:@@restrictionSubject:Posting restriction`;
    case 'profile':
      return $localize`:@@reviewProfile:Profile`;
    case 'offer':
      return $localize`:@@reviewOffer:Exchange offer`;
    case 'showcase_photo':
      return $localize`:@@reviewShowcase:Showcase photo`;
    case 'post_photo':
      return $localize`:@@reviewPostPhoto:Post photo`;
    case 'offer_photo':
      return $localize`:@@reviewOfferPhoto:Exchange photo`;
    case 'direct_message':
      return $localize`:@@reviewMessage:Direct message`;
    case 'discussion':
      return $localize`:@@reviewDiscussion:Item discussion`;
    case 'post':
      return $localize`:@@moderationCommunityPostTarget:Community post`;
    default:
      return $localize`:@@moderationCommunityCommentTarget:Community comment`;
  }
}
@Component({
  selector: 'app-moderation-decisions',
  imports: [DatePipe, InfoDisclosure, RefreshIcon, NgTemplateOutlet],
  template: `
    @if (adminView()) {
      <ng-container [ngTemplateOutlet]="cases" />
    } @else {
      <details
        class="ui-surface"
        #panel
        (toggle)="toggle(panel.open)"
        [attr.id]="restrictionView() ? 'restrictions' : null"
      >
        <summary>{{ restrictionView() ? restrictionsTitle : myTitle }}</summary>
        @if (panel.open) {
          <ng-container [ngTemplateOutlet]="cases" />
        }
      </details>
    }
    <ng-template #cases>
      <div class="review-bar" [class.personal]="!adminView()">
        @if (adminView()) {
          <button
            type="button"
            class="quiet-action"
            (click)="showHistory(false)"
            [attr.aria-pressed]="!closed"
            [disabled]="busy()"
            i18n="@@reviewPending"
          >
            Pending
          </button>
          <button
            type="button"
            class="quiet-action"
            (click)="showHistory(true)"
            [attr.aria-pressed]="closed"
            [disabled]="busy()"
            i18n="@@reviewDone"
          >
            Completed
          </button>
        }
        <app-info-disclosure
          class="catalogue-info"
          [label]="adminView() ? queueTitle : restrictionView() ? restrictionsTitle : myTitle"
        >
          @if (restrictionView()) {
            <span i18n="@@restrictionHelp"
              >You can request one independent review of an active restriction. If it is overturned,
              you can post again immediately.</span
            >
          } @else if (adminView()) {
            <span i18n="@@reviewTeamHelp"
              >Only someone who did not make the original decision can review it.</span
            >
          } @else {
            <span i18n="@@reviewHelp"
              >You can request one review by a different administrator. Removed content stays hidden
              even if the decision changes.</span
            >
          }
        </app-info-disclosure>
        <button
          type="button"
          class="quiet-action refresh"
          (click)="load(offset)"
          [disabled]="busy()"
        >
          <app-refresh-icon />
        </button>
      </div>
      @if (error()) {
        <p role="alert">{{ error() }}</p>
      }
      @if (notice()) {
        <p role="status">{{ notice() }}</p>
      }
      @if (busy() && !rows().length) {
        <p role="status" i18n="@@moderationLoadingMore">Loading…</p>
      } @else if (!error() && !rows().length) {
        <div class="empty" role="status">
          @if (restrictionView()) {
            <span i18n="@@restrictionNone">You have no active posting restrictions.</span>
          } @else if (!adminView()) {
            <span i18n="@@reviewPersonalEmpty">No decisions on your reports or content yet.</span>
          } @else if (closed) {
            <span i18n="@@reviewHistoryEmpty">No reviews have been completed yet.</span>
          } @else {
            <span i18n="@@reviewPendingEmpty">No requests for review.</span>
          }
        </div>
      }
      @if (restrictionView() && !offset && rows().length && rows()[0].outcome !== 'restricted') {
        <p role="status" i18n="@@restrictionNone">You have no active posting restrictions.</p>
      }
      @for (row of rows(); track row.channel + row.report_id) {
        <article [class.personal-restriction]="restrictionView()">
          @if (!restrictionView() || row.outcome !== 'restricted') {
            <strong>{{ label(row.kind) }}</strong> ·
            <time [attr.datetime]="row.resolved_at">{{ row.resolved_at | date: 'medium' }}</time>
          }
          @if (row.channel === 'restriction') {
            @if (row.outcome === 'restricted') {
              <p class="restriction-end">
                <span i18n="@@communityRestrictionActiveUntil">Posting is restricted until</span
                >&ngsp;
                <time [attr.datetime]="row.expires_at">{{ row.expires_at | date: 'medium' }}</time
                >.
              </p>
              @if (!adminView()) {
                <p i18n="@@restrictionEffect">
                  You cannot publish or edit posts and comments. You can still read, report content,
                  delete your comments and manage your collection.
                </p>
                <p i18n="@@restrictionExpiry">
                  Posting resumes automatically when the restriction ends.
                </p>
              }
            } @else if (row.outcome === 'revoked') {
              <p i18n="@@restrictionLifted">Restriction lifted.</p>
            } @else {
              <p i18n="@@restrictionExpired">Restriction expired.</p>
            }
            @if (row.reviewer_available === false && row.outcome === 'restricted') {
              <p class="review-unavailable" i18n="@@restrictionReviewerWait">
                No independent administrator is currently available. Requests stay in the queue and
                do not extend the restriction.
              </p>
            }
          } @else {
            <p>{{ row.outcome === 'no_action' ? refused : removed }}</p>
          }
          @if (row.basis) {
            <p>{{ texts[row.basis] }}</p>
          }
          @if (row.decision) {
            <strong>{{ texts[row.decision] }}</strong>
            @if (row.explanation) {
              <p>{{ explanations[row.explanation] }}</p>
            }
          } @else if (row.basis && !adminView()) {
            <p role="status" i18n="@@reviewWaiting">Review requested</p>
          } @else if (adminView() && !row.may_review) {
            <p i18n="@@reviewIndependent">Another administrator must review this case.</p>
          } @else if (active() !== row.report_id) {
            <button type="button" class="secondary-action" (click)="open(row)" [disabled]="busy()">
              {{ adminView() ? inspect : request }}
            </button>
          } @else {
            @if (snapshot(); as evidence) {
              <blockquote>
                {{
                  evidence.evidence_body ||
                    evidence.reported_body_snapshot ||
                    evidence.evidence_message_body ||
                    expired
                }}
              </blockquote>
              @for (image of evidence.evidence_media; track image.url) {
                <img [src]="image.url" [alt]="label(row.kind)" />
              }
            }
            <fieldset class="review-options" [disabled]="busy()">
              <legend class="sr-only">{{ adminView() ? resolve : request }}</legend>
              @for (
                key of adminView()
                  ? decisions()
                  : row.channel === 'restriction'
                    ? restrictionGrounds
                    : grounds;
                track key
              ) {
                <label>
                  <input
                    type="radio"
                    name="review-{{ row.report_id }}"
                    [value]="key"
                    [checked]="choice() === key"
                    (change)="choice.set(key)"
                  />
                  {{ texts[key] }}
                </label>
              }
            </fieldset>
            @if (
              adminView() &&
              row.channel === 'restriction' &&
              row.outcome === 'restricted' &&
              verdicts[choice()] === 'overturned'
            ) {
              <p role="status" i18n="@@restrictionOverturnHelp">
                Confirming this decision lifts this restriction immediately.
              </p>
            }
            <div class="controls">
              <button
                type="button"
                class="primary-action"
                [disabled]="busy() || !choice() || (adminView() && !snapshot())"
                (click)="submit(row, choice())"
              >
                {{ adminView() ? resolve : request }}
              </button>
              <button
                type="button"
                class="secondary-action"
                (click)="clear()"
                [disabled]="busy()"
                i18n="@@cancelAction"
              >
                Cancel
              </button>
            </div>
          }
        </article>
      }
      <div class="controls">
        @if (offset) {
          <button
            type="button"
            [disabled]="busy()"
            (click)="load(offset - 20)"
            class="secondary-action"
            i18n="@@reviewPrevious"
          >
            Previous
          </button>
        }
        @if (rows().length === 20) {
          <button
            type="button"
            [disabled]="busy()"
            (click)="load(offset + 20)"
            class="secondary-action"
            i18n="@@reviewNext"
          >
            Next
          </button>
        }
      </div>
    </ng-template>
  `,
  styles: `
    :host {
      display: block;
      min-width: 0;
    }
    details {
      padding: 0.9rem 1rem;
      overflow-wrap: anywhere;
    }
    summary {
      font-weight: 600;
      cursor: pointer;
      margin-block: -10px;
      padding-block: 10px;
      min-height: 44px;
    }
    #restrictions {
      scroll-margin-block-start: 1.5rem;
    }
    .personal-restriction {
      border: none;
      border-top: 1px solid var(--smc-border);
      border-radius: 0;
      background: transparent;
      padding: 1rem 0 0;
    }
    .restriction-end,
    .restriction-end time {
      color: var(--smc-accent);
      font: inherit;
      font-weight: 600;
    }
    .review-unavailable {
      color: var(--smc-muted);
    }
    article {
      padding: 18px;
      border-radius: 14px;
      border: 1px solid var(--smc-border);
      margin: 12px 0;
      background: #fbf8f4;
      overflow-wrap: anywhere;
    }
    .review-bar {
      display: flex;
      align-items: center;
      gap: clamp(0px, 1vw, 14px);
    }
    .review-bar.personal {
      justify-content: flex-end;
    }
    .review-bar app-info-disclosure {
      margin-left: auto;
    }
    .review-bar button {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 44px;
      padding: 0 8px;
      font:
        500 16px/1.3 'IBM Plex Sans Variable',
        sans-serif;
      border: 0;
      box-shadow: none;
      background: transparent;
      color: #526170;
    }
    .review-bar button[aria-pressed='true'] {
      font-weight: 700;
      color: #192431;
    }
    .review-bar button:hover:enabled {
      color: #a8393c;
    }
    .review-bar .refresh {
      min-width: 44px;
      padding: 0;
    }
    .empty {
      color: #526170;
      margin-top: 16px;
      padding: clamp(28px, 6vw, 72px) 12px;
      border-radius: 16px;
      background: #fbf8f4;
      text-align: center;
      border: 1px solid var(--smc-border);
    }
    details .empty {
      padding: 0;
      border: 0;
    }
    @media (max-width: 430px) {
      .review-bar {
        gap: 0;
      }
      .review-bar button {
        font-size: 14px;
        padding: 0 4px;
      }
    }

    p,
    blockquote {
      margin: 0.45rem 0;
      white-space: pre-wrap;
    }
    time {
      font-size: 0.875rem;
      color: var(--smc-muted);
    }
    .controls {
      display: flex;
      align-items: center;
      gap: 0.45rem;
      flex-wrap: wrap;
      margin: 0.6rem 0;
    }
    img {
      max-width: 100%;
      max-height: 17rem;
      object-fit: contain;
    }
    .review-options {
      display: grid;
      min-width: 0;
      gap: 0 20px;
      grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr));
      border: 0;
      border-top: 1px solid var(--smc-border);
      padding: 10px 0 0;
      margin: 12px 0;
    }
    .review-options label {
      display: flex;
      gap: 10px;
      align-items: center;
      min-height: 44px;
      cursor: pointer;
      font: 500 16px/1.35 var(--ov-font-ui);
    }
    .review-options input[type='radio'] {
      flex: none;
      width: 18px;
      height: 18px;
      margin: 0;
      accent-color: var(--smc-ink);
    }
  `,
})
export class ModerationDecisions implements OnInit {
  readonly working = signal(false);
  readonly restrictionView = input(false);
  private readonly panel = viewChild<ElementRef<HTMLDetailsElement>>('panel');
  private readonly destroyRef = inject(DestroyRef);
  private expiryTimer?: ReturnType<typeof setTimeout>;
  constructor() {
    this.destroyRef.onDestroy(() => clearTimeout(this.expiryTimer));
    afterNextRender(() => {
      const panel = this.panel()?.nativeElement;
      if (panel && this.restrictionView() && globalThis.location?.hash === '#restrictions') {
        panel.open = true;
        panel.querySelector('summary')?.focus({ preventScroll: true });
        panel.scrollIntoView({ block: 'start' });
      }
    });
  }
  ngOnInit() {
    if (this.adminView()) this.load(0);
  }
  protected showHistory(closed: boolean) {
    if (this.busy() || this.closed === closed) return;
    this.closed = closed;
    this.load(0);
  }
  readonly adminView = input(false);
  private readonly base = inject(API_BASE_URL, { optional: true }) ?? '/api/v1';
  private readonly http = inject(HttpClient, { optional: true });
  protected readonly label = subjectLabel;
  protected readonly rows = signal<Case[]>([]);
  protected readonly snapshot = signal<Snapshot | null>(null);
  protected readonly active = signal('');
  protected readonly choice = signal('');
  protected readonly busy = signal(false);
  protected readonly notice = signal('');
  protected readonly error = signal('');
  protected closed = false;
  protected offset = 0;
  protected readonly restrictionGrounds = ['wrong_context', 'wrong_target'];
  protected readonly grounds = [...this.restrictionGrounds, 'missed_violation'];
  protected readonly verdicts: Record<string, string> = {
    context_confirmed: 'upheld',
    context_changed: 'overturned',
    wrong_subject: 'overturned',
    missing_evidence: 'insufficient_evidence',
  };
  protected readonly explanations: Record<string, string> = {
    context_confirmed: $localize`:@@explainConfirmed:The evidence supports the original decision.`,
    context_changed: $localize`:@@explainChanged:Important context was missed.`,
    wrong_subject: $localize`:@@explainWrong:The wrong material was assessed.`,
    missing_evidence: $localize`:@@explainMissing:The evidence is incomplete or unavailable.`,
  };
  protected decisions() {
    const s = this.snapshot();
    return s &&
      (s.evidence_body ||
        s.evidence_message_body ||
        s.reported_body_snapshot ||
        s.evidence_media?.length)
      ? Object.keys(this.verdicts)
      : ['missing_evidence'];
  }
  protected readonly restrictionsTitle = $localize`:@@restrictionTitle:Restrictions`;
  protected readonly myTitle = $localize`:@@reviewMy:My moderation decisions`;
  protected readonly queueTitle = $localize`:@@reviewQueue:Decision reviews`;
  protected readonly request = $localize`:@@reviewRequest:Request a review`;
  protected readonly inspect = $localize`:@@reviewInspect:Review evidence`;
  protected readonly resolve = $localize`:@@reviewResolve:Confirm decision`;
  protected readonly expired = $localize`:@@reviewExpired:Evidence unavailable`;
  protected readonly refused = $localize`:@@reviewRefused:No action taken`;
  protected readonly removed = $localize`:@@reviewRemoved:Content removed`;
  protected readonly texts: Record<string, string> = {
    context_confirmed: $localize`:@@choiceConfirmed:Uphold · supported by evidence`,
    context_changed: $localize`:@@choiceChanged:Overturn · missed context`,
    wrong_subject: $localize`:@@choiceWrong:Overturn · wrong material`,
    missing_evidence: $localize`:@@choiceMissing:Insufficient evidence`,
    wrong_context: $localize`:@@reviewContext:Context was missed`,
    wrong_target: $localize`:@@reviewTarget:Wrong content was reviewed`,
    missed_violation: $localize`:@@reviewMissed:Violation was missed`,
    upheld: $localize`:@@reviewUpheld:Original decision upheld`,
    overturned: $localize`:@@reviewOverturned:Original decision overturned`,
    insufficient_evidence: $localize`:@@reviewInsufficient:Insufficient evidence`,
  };
  private path() {
    return this.base + (this.adminView() ? '/moderation/appeals' : '/me/moderation-decisions');
  }
  protected clear() {
    this.choice.set('');
    this.notice.set('');
    this.active.set('');
    this.snapshot.set(null);
    this.error.set('');
  }
  protected toggle(open: boolean) {
    if (open) this.load(0);
    else {
      clearTimeout(this.expiryTimer);
      this.clear();
    }
  }
  private updateExpiry() {
    clearTimeout(this.expiryTimer);
    const date = this.rows().find((row) => row.outcome === 'restricted')?.expires_at;
    if (!this.restrictionView() || !date || !this.panel()?.nativeElement.open) return;
    const remaining = Date.parse(date) - Date.now();
    // Refresh from the server at expiry. A clock mismatch must not start a polling loop.
    if (!Number.isFinite(remaining) || remaining < 0) return;
    this.expiryTimer = setTimeout(() => this.load(0), Math.min(remaining + 500, 2_147_483_647));
  }
  private fail(err: HttpErrorResponse) {
    this.working.set(false);
    this.busy.set(false);
    this.error.set(
      err.status === 409
        ? $localize`:@@reviewConflict:This case or content has changed. Refresh to check its status.`
        : $localize`:@@reviewError:Unable to complete the request. Please try again.`,
    );
  }
  protected load(offset: number) {
    if (!this.http || this.busy()) return;
    this.clear();
    this.busy.set(true);
    this.rows.set([]);
    this.offset = offset;
    this.http
      .get<Case[]>(
        (this.restrictionView() ? this.base + '/me/posting-restrictions' : this.path()) +
          '?offset=' +
          offset +
          (this.adminView() ? '&closed=' + this.closed : ''),
      )
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (rows) => {
          this.rows.set(rows);
          this.busy.set(false);
          this.updateExpiry();
        },
        error: (err) => this.fail(err),
      });
  }
  protected open(row: Case) {
    this.clear();
    if (!this.adminView()) {
      this.active.set(row.report_id);
      return;
    }
    if (!this.http || !row.may_review) return;
    const route = {
      community: 'community-reports',
      discussion: 'reports',
      restriction: 'reports',
      direct_message: 'direct-message-reports',
    }[row.channel];
    const evidenceId = row.channel === 'restriction' ? row.evidence_report_id : row.report_id;
    if (!evidenceId) {
      this.active.set(row.report_id);
      this.snapshot.set({});
      return;
    }
    this.busy.set(true);
    this.http
      .get<Snapshot>(this.base + '/moderation/' + route + '/' + evidenceId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (s) => {
          this.busy.set(false);
          this.active.set(row.report_id);
          this.snapshot.set(s);
        },
        error: (err) => this.fail(err),
      });
  }
  protected submit(row: Case, value: string) {
    if (!this.http || this.busy() || !value || (this.adminView() && !this.snapshot())) return;
    if (
      this.adminView() &&
      this.verdicts[value] === 'overturned' &&
      row.outcome === 'no_action' &&
      !globalThis.confirm(
        $localize`:@@reviewRemoval:This will hide the reported content. Continue?`,
      )
    )
      return;
    this.error.set('');
    this.busy.set(true);
    this.working.set(true);
    this.http
      .post<Case>(
        this.path() +
          '/' +
          row.channel +
          '/' +
          row.report_id +
          (this.adminView() ? '/decide' : '/appeal'),
        this.adminView()
          ? { decision: this.verdicts[value], explanation: value }
          : { basis: value },
      )
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (updated) => {
          this.working.set(false);
          this.busy.set(false);
          this.clear();
          if (this.adminView()) {
            this.load(this.rows().length === 1 ? Math.max(0, this.offset - 20) : this.offset);
            this.notice.set(
              $localize`:@@reviewMoved:Review completed. The decision is in Completed.`,
            );
            return;
          }
          this.rows.update((rows) =>
            rows.map((r) => (r.report_id === row.report_id ? updated : r)),
          );
          this.updateExpiry();
        },
        error: (err) => this.fail(err),
      });
  }
}
