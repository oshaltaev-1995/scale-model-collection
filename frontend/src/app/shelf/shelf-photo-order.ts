import { Component, input, output } from '@angular/core';

@Component({
  selector: 'app-shelf-photo-order',
  template: `
    <button
      type="button"
      class="earlier"
      [disabled]="disabled() || index() <= 0"
      (click)="moved.emit(index() - 1)"
      aria-label="Move photo left"
      title="Move photo left"
      i18n-aria-label="@@shelfMovePhotoLeft"
      i18n-title="@@shelfMovePhotoLeft"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12H5m6-6-6 6 6 6" /></svg>
    </button>
    <button
      type="button"
      class="later"
      [disabled]="disabled() || index() >= count() - 1"
      (click)="moved.emit(index() + 1)"
      aria-label="Move photo right"
      title="Move photo right"
      i18n-aria-label="@@shelfMovePhotoRight"
      i18n-title="@@shelfMovePhotoRight"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14m-6-6 6 6-6 6" /></svg>
    </button>
    <span class="sr-only" aria-live="polite">{{ index() + 1 }} / {{ count() }}</span>
  `,
  styles: `
    :host {
      display: flex;
      border-radius: 24px;
      box-shadow: inset 0 0 0 1px #bdc3ca;
      margin-right: 6px;
    }
    button {
      display: grid;
      place-items: center;
      height: 44px;
      width: 44px;
      padding: 0;
      border-radius: 50%;
      background: transparent;
      color: #243447;
      border: 0;
      box-shadow: none;
    }
    button:disabled {
      opacity: 0.35;
      cursor: default;
    }
    button:not(:disabled):hover {
      background: #243447;
      color: #f5efe8;
    }
    svg {
      width: 21px;
      height: 21px;
      stroke: currentColor;
      stroke-width: 1.9;
      stroke-linecap: round;
      stroke-linejoin: round;
      fill: none;
    }
  `,
})
export class ShelfPhotoOrder {
  readonly index = input.required<number>();
  readonly count = input.required<number>();
  readonly disabled = input.required<boolean>();
  readonly moved = output<number>();
}
