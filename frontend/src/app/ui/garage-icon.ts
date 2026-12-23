import { Component, input } from '@angular/core';

@Component({
  selector: 'app-garage-icon',
  template: `
    <svg
      viewBox="0 0 32 32"
      width="32"
      height="32"
      fill="none"
      stroke="currentColor"
      stroke-width="2"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <path d="M3 27V11l13-7 13 7v16M7 12.5h18" />
      <path d="M7.5 26v-5l2-2 2-4h9l2 4 2 2v5zM10 19h12M10 26v2m12-2v2M11 22.5h1m8 0h1" />
      @if (filled()) {
        <path d="M8 20h16v6H8z" fill="currentColor" stroke="none" />
        <path d="M10 22.5h2m8 0h2" stroke="var(--garage-ground, #243447)" />
      }
    </svg>
  `,
  styles:
    ':host,svg { display:block; width:var(--garage-size, 32px); height:var(--garage-size, 32px); }',
})
export class GarageIcon {
  readonly filled = input(false);
}
