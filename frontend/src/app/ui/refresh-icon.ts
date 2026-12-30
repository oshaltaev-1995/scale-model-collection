import { Component } from '@angular/core';

@Component({
  selector: 'app-refresh-icon',
  template: `
    <svg
      viewBox="0 0 24 24"
      width="21"
      height="21"
      stroke="currentColor"
      fill="none"
      stroke-linecap="round"
      stroke-linejoin="round"
      stroke-width="1.8"
      aria-hidden="true"
    >
      <path d="M20 5v6h-6M20 11a8 8 0 1 0-1.6 6" />
    </svg>
    <span class="sr-only" i18n="@@refreshAction">Refresh</span>
  `,
  styles: `
    :host {
      display: inline-flex;
    }
  `,
})
export class RefreshIcon {}
