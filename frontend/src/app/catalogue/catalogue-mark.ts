import { Component, input, signal } from '@angular/core';

/** Keep the brand readable while a logo is unavailable. The card already names it. */
@Component({
  selector: 'app-catalogue-mark',
  template: `
    @if (url() && failed() !== url()) {
      <img
        [src]="url()"
        [alt]="alt()"
        loading="lazy"
        decoding="async"
        (error)="failed.set(url())"
      />
    } @else {
      <span aria-hidden="true">{{ label() }}</span>
    }
  `,
  styles: `
    :host {
      display: grid;
      place-items: center;
      width: 100%;
      height: 100%;
      min-width: 0;
      min-height: 0;
      grid-template: minmax(0, 1fr) / minmax(0, 1fr);
      container-type: inline-size;
    }
    img {
      width: 100%;
      height: 100%;
      min-height: 0;
      min-width: 0;
      object-fit: contain;
    }
    span {
      text-align: center;
      font: 400 var(--maker-label-size, clamp(12px, 14cqi, 24px))/1.2 var(--ov-font-editorial);
      color: var(--ov-ivory-100);
      max-width: 100%;
      overflow-wrap: anywhere;
      text-wrap: balance;
    }
    span::first-letter {
      font-size: var(--maker-initial-size, inherit);
    }
  `,
})
export class CatalogueMark {
  readonly url = input<string | null | undefined>();
  readonly label = input.required<string>();
  readonly alt = input('');
  protected readonly failed = signal<string | null | undefined>(null);
}
