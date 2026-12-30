import { Component, input } from '@angular/core';

@Component({
  selector: 'app-bookmark-icon',
  template: `
    <svg
      viewBox="0 0 24 24"
      width="20"
      height="20"
      stroke="currentColor"
      [attr.fill]="filled() ? 'currentColor' : 'none'"
      stroke-linejoin="round"
      stroke-width="1.75"
      aria-hidden="true"
    >
      <path d="M5 21V3h14v18l-7-5Z" />
    </svg>
  `,
  styles: `
    :host {
      display: inline-flex;
    }
  `,
})
export class BookmarkIcon {
  readonly filled = input(false);
}
