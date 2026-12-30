import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectorRef,
  Component,
  computed,
  inject,
  input,
  OnChanges,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { API_BASE_URL } from '../core/api-base-url';
import { ReportAction } from './report-action';

export type SubjectKind = 'profile' | 'post_photo' | 'offer' | 'offer_photo' | 'showcase_photo';
export interface ReportTarget {
  kind: SubjectKind;
  identity: string;
}
interface ReportChoice {
  endpoint: string;
  label: string;
}

@Component({
  selector: 'app-subject-report',
  imports: [ReportAction, FormsModule],
  template: `
    @if (choices.length) {
      @if (targets()) {
        <button
          type="button"
          class="report-action item-report-action"
          aria-haspopup="dialog"
          [attr.aria-expanded]="expanded()"
          (click)="open(panel)"
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.75"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <path d="M5 21V4m0 1c5-5 9 3 15-1v10c-6 4-10-4-15 1" />
          </svg>
          <span>{{ label() }}</span>
        </button>
      } @else {
        <app-report-action [label]="label()" (requested)="open(panel)" />
      }
      <dialog
        #panel
        [class.item-report]="!!targets()"
        [attr.aria-label]="label()"
        (cancel)="onCancel($event)"
        (close)="expanded.set(panel.open)"
      >
        <h2>{{ label() }}</h2>
        @if (sent()) {
          <p role="status" i18n="@@communityReportReceived">Report received. Thank you.</p>
          <button
            type="button"
            class="secondary-action"
            (click)="panel.close()"
            i18n="@@reviewClose"
          >
            Close
          </button>
        } @else if (expanded()) {
          @if (choices.length > 1) {
            <label>
              <span i18n="@@subjectReportTarget">What would you like to report?</span>
              <select [(ngModel)]="selected" [disabled]="pending()">
                @for (choice of choices; track choice.endpoint) {
                  <option [ngValue]="choice">{{ choice.label }}</option>
                }
              </select>
            </label>
          }
          <label>
            <span i18n="@@communityReportReason">Reason</span>
            <select [(ngModel)]="reason" [disabled]="pending()">
              <option value="spam" i18n="@@communityReportSpam">Spam or advertising</option>
              <option value="harassment_or_abuse" i18n="@@communityReportAbuse">
                Threats, harassment or abuse
              </option>
              <option value="hate_or_discrimination" i18n="@@communityReportHate">
                Hate or discrimination
              </option>
              <option value="privacy_or_personal_information" i18n="@@communityReportPrivacy">
                Privacy or personal information
              </option>
              <option value="other" i18n="@@communityReportOther">Other</option>
            </select>
          </label>
          <label>
            <span i18n="@@communityReportDetails">Details</span>
            <textarea
              [(ngModel)]="details"
              [disabled]="pending()"
              maxlength="1000"
              rows="3"
            ></textarea>
          </label>
          @if (failed()) {
            <p role="alert" i18n="@@subjectReportFailure">
              Could not send this report. Refresh the page and try again.
            </p>
          }
          <footer>
            <button
              type="button"
              class="primary-action"
              (click)="submit()"
              [disabled]="pending() || (reason === 'other' && !details.trim())"
              i18n="@@communitySubmitReport"
            >
              Submit report
            </button>
            <button
              type="button"
              class="secondary-action"
              [disabled]="pending()"
              (click)="panel.close()"
              i18n="@@cancelAction"
            >
              Cancel
            </button>
          </footer>
        }
      </dialog>
    }
  `,
  styles: `
    :host {
      display: inline-flex;
      vertical-align: middle;
    }
    dialog {
      color: var(--smc-ink, #243447);
      background: var(--smc-surface, #fff);
      border: 1px solid var(--smc-border);
      border-radius: 1rem;
      width: min(27rem, calc(100vw - 2rem));
      max-height: 85dvh;
      margin: auto;
      padding: 1.25rem;
      box-sizing: border-box;
      text-align: start;
    }
    dialog::backdrop {
      background: rgb(24 33 41 / 52%);
    }
    dialog.item-report {
      padding: 1.5rem;
      background: var(--white, #fbf8f4);
    }
    .item-report h2 {
      font-size: 1.375rem;
    }
    .item-report label {
      font-weight: 600;
    }
    dialog.item-report :is(select, textarea) {
      padding: 10px 12px;
      border: 1px solid #b9c3cf;
      border-radius: 10px;
      background: white;
      font-weight: 400;
    }
    h2 {
      font-size: 1.2rem;
      margin: 0 0 1rem;
    }
    label {
      display: grid;
      gap: 0.4rem;
      margin-bottom: 1rem;
      grid-template-columns: minmax(0, 1fr);
    }
    select,
    textarea {
      width: 100%;
      min-width: 0;
      font: inherit;
      box-sizing: border-box;
    }
    footer {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }
  `,
})
export class SubjectReport implements OnChanges {
  private readonly changeDetector = inject(ChangeDetectorRef);
  private readonly http = inject(HttpClient, { optional: true });
  private readonly base = inject(API_BASE_URL, { optional: true }) ?? '/api/v1';
  readonly kind = input<SubjectKind>();
  readonly identity = input<string>();
  readonly targets = input<readonly ReportTarget[]>();
  private panel?: HTMLDialogElement;
  protected choices: ReportChoice[] = [];
  protected selected?: ReportChoice;
  protected readonly expanded = signal(false);
  protected readonly pending = signal(false);
  protected readonly failed = signal(false);
  protected readonly sent = signal(false);
  protected details = '';
  protected reason = 'spam';
  protected readonly label = computed(() => {
    if (this.targets()) return $localize`:@@safetyReportAction:Report`;
    if (this.kind() === 'profile') return $localize`:@@reportProfileAction:Report profile`;
    if (this.kind() === 'offer') return $localize`:@@reportOfferAction:Report exchange offer`;
    return $localize`:@@reportPhotoAction:Report photo`;
  });

  ngOnChanges() {
    const kind = this.kind();
    const identity = this.identity();
    const targets = this.targets() ?? (kind && identity ? [{ kind, identity }] : []);
    const unique = new Map<string, SubjectKind>();
    for (const target of targets) {
      const endpoint = this.endpoint(target);
      if (endpoint) unique.set(endpoint, target.kind);
    }
    // Keep an open draft only if the targets and their displayed order are unchanged.
    const endpoints = [...unique.keys()];
    if (
      endpoints.length === this.choices.length &&
      endpoints.every((url, i) => url === this.choices[i].endpoint)
    )
      return;

    if (this.panel?.open) this.panel.close();
    this.expanded.set(false);
    this.pending.set(false);
    this.sent.set(false);
    this.failed.set(false);
    this.details = '';
    this.selected = undefined;
    const counts = new Map<SubjectKind, number>();
    for (const kind of unique.values()) counts.set(kind, (counts.get(kind) ?? 0) + 1);
    const positions = new Map<SubjectKind, number>();
    this.choices = Array.from(unique, ([endpoint, kind]) => {
      const position = (positions.get(kind) ?? 0) + 1;
      positions.set(kind, position);
      const suffix = (counts.get(kind) ?? 0) > 1 ? ' ' + position : '';
      return { endpoint, label: this.targetLabel(kind) + suffix };
    });
  }

  private targetLabel(kind: SubjectKind) {
    switch (kind) {
      case 'offer':
        return $localize`:@@reviewOffer:Exchange offer`;
      case 'showcase_photo':
        return $localize`:@@subjectReportModelPhoto:Model photo`;
      case 'offer_photo':
        return $localize`:@@reviewOfferPhoto:Exchange photo`;
      case 'post_photo':
        return $localize`:@@reviewPostPhoto:Post photo`;
      case 'profile':
        return $localize`:@@reviewProfile:Profile`;
    }
  }

  private endpoint({ kind, identity: id }: ReportTarget) {
    if (!id) return '';
    const path = this.base + '/community/reports/' + kind + '/';
    if (kind === 'showcase_photo') {
      const match = id.match(/\/photos\/([\da-f-]{36})\/(?:detail|thumbnail)$/i);
      return match ? path + match[1] : '';
    }
    if (kind === 'offer_photo') {
      const match = id.match(/\/exchange-offers\/([\da-f-]{36})\/photos\/(\d+)$/i);
      return match ? path + match[1] + '?position=' + match[2] : '';
    }
    return path + encodeURIComponent(id);
  }

  protected onCancel(event: Event): void {
    if (this.pending()) event.preventDefault();
  }

  protected open(panel: HTMLDialogElement) {
    if (this.pending() || panel.open) return;
    this.panel = panel;
    this.selected = this.choices[0];
    this.reason = 'spam';
    this.details = '';
    this.failed.set(false);
    this.sent.set(false);
    this.expanded.set(true);
    // Render fresh controls before the browser chooses the initial modal focus.
    this.changeDetector.detectChanges();
    panel.showModal();
  }

  protected submit() {
    const selected = this.selected;
    if (
      !this.http ||
      !this.panel?.open ||
      this.pending() ||
      this.sent() ||
      !selected ||
      !this.choices.includes(selected)
    )
      return;
    this.pending.set(true);
    this.failed.set(false);
    this.http
      .post(selected.endpoint, { reason: this.reason, details: this.details.trim() || null })
      .subscribe({
        next: () => {
          if (selected !== this.selected) return;
          this.pending.set(false);
          this.sent.set(true);
          this.details = '';
        },
        error: () => {
          if (selected !== this.selected) return;
          this.pending.set(false);
          this.failed.set(true);
        },
      });
  }
}
