import { Component } from '@angular/core';

@Component({
  selector: 'app-support-icon',
  template: `
    <svg
      viewBox="0 0 24 24"
      width="100%"
      height="100%"
      aria-hidden="true"
      fill="none"
      stroke="currentColor"
      stroke-width="1.65"
      stroke-linejoin="round"
      stroke-linecap="round"
    >
      <path d="M15 11.6 9.9 6.8a3.1 3.1 0 0 1 4.4-4.3l.7.7.7-.7a3.1 3.1 0 0 1 4.4 4.3Z" />
      <path d="M2 12h3v8H2zM5 13h3.4l2.5 1.7h3.7a1.7 1.7 0 0 1 0 3.4H11" />
      <path d="m16 17.4 3.5-2.2a1.8 1.8 0 0 1 2.1 2.9l-5.3 3.5a3.6 3.6 0 0 1-2.5.5L5 20" />
    </svg>
  `,
  styles:
    ':host { display: block; flex: none; width: 1.1em; height: 1.1em; } svg { display: block; }',
})
export class SupportIcon {}
