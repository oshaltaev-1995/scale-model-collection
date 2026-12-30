import { Component, Input, output } from '@angular/core';

@Component({
  selector: 'app-report-action',
  template: `
    <button type="button" class="report-action" [title]="label" (click)="requested.emit()">
      <span class="sr-only">{{ label }}</span>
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
    </button>
  `,
  styles: `
    :host {
      display: inline-flex;
      vertical-align: middle;
    }
    button.report-action {
      display: inline-grid;
      place-items: center;
      width: 2rem;
      min-height: 2rem;
      padding: 0;
      border: 0;
      box-shadow: none;
      border-radius: 50%;
      background: transparent;
      color: var(--smc-muted, #526170);
    }
    svg {
      width: 1.05rem;
      height: 1.05rem;
    }
    button.report-action:is(:hover, :focus-visible) {
      background: var(--smc-surface-subtle, #f5efe8);
      color: var(--smc-primary, #243447);
    }
    button:focus-visible {
      outline: 2px solid currentColor;
      outline-offset: 2px;
    }
    @media (any-pointer: coarse) {
      button.report-action {
        width: 2.75rem;
        min-height: 2.75rem;
      }
    }
  `,
})
export class ReportAction {
  readonly requested = output<void>();
  @Input() label = $localize`:@@safetyReportAction:Report`;
}
