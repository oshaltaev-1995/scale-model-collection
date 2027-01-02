import { Component, computed, input, output } from '@angular/core';
import { injectPhoneLayout } from '../ui/phone-layout';

@Component({
  selector: 'app-catalogue-pagination',
  template: `
    @if (pageCount() > 1) {
      <nav [attr.aria-label]="label()">
        <button
          type="button"
          class="step"
          [disabled]="page() <= 1"
          (click)="pageChange.emit(page() - 1)"
          aria-label="Previous"
          i18n-aria-label="@@previousPage"
        >
          <span aria-hidden="true">‹</span>
        </button>
        @for (number of pages(); track $index) {
          @if (number !== null) {
            <button
              type="button"
              [class.current]="number === page()"
              [attr.aria-current]="number === page() ? 'page' : null"
              (click)="pageChange.emit(number)"
            >
              {{ number }}
            </button>
          } @else {
            <span class="ellipsis" aria-hidden="true">…</span>
          }
        }
        <button
          type="button"
          class="step"
          [disabled]="page() >= pageCount()"
          (click)="pageChange.emit(page() + 1)"
          aria-label="Next"
          i18n-aria-label="@@nextPage"
        >
          <span aria-hidden="true">›</span>
        </button>
        <span class="sr-only" aria-live="polite" i18n="@@cataloguePageStatus"
          >Page {{ page() }} of {{ pageCount() }}</span
        >
      </nav>
    }
  `,
  styles: `
    :host {
      display: block;
    }
    nav {
      display: flex;
      justify-content: center;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      margin-block: 36px 0;
    }
    button {
      display: grid;
      min-width: 40px;
      min-height: 44px;
      place-items: center;
      padding: 4px 10px;
      border: 0;
      border-radius: 6px;
      background: transparent;
      color: #192431;
      font:
        18px 'IBM Plex Sans Variable',
        'IBM Plex Sans',
        sans-serif;
      cursor: pointer;
    }
    button.current {
      background: #243447;
      color: #f5efe8;
    }
    button:hover:not(:disabled) {
      background: #243447;
      color: #f5efe8;
    }
    button:focus-visible {
      outline: 3px solid #a8393c;
      outline-offset: 3px;
    }
    button:disabled {
      opacity: 0.35;
      cursor: default;
    }
    button.step {
      font-size: 32px;
    }
    .ellipsis {
      padding-inline: 3px;
    }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      margin: -1px;
      padding: 0;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }
    @media (width <= 540px) {
      nav {
        gap: 2px;
      }
      button {
        min-width: 38px;
        padding-inline: 3px;
        font-size: 16px;
      }
    }
  `,
})
export class CataloguePagination {
  readonly page = input.required<number>();
  readonly pageCount = input.required<number>();
  readonly label = input($localize`:@@cataloguePagesLabel:Catalogue pages`);
  readonly pageChange = output<number>();
  private readonly phone = injectPhoneLayout();
  protected readonly pages = computed(() => {
    const current = this.page();
    const total = this.pageCount();
    if (this.phone() && total > 5) {
      // Keep both arrows and both endpoints on one line even with three-digit page numbers.
      const middle = Math.min(total - 1, Math.max(2, current));
      return [
        1,
        ...(middle > 2 ? [null] : []),
        middle,
        ...(middle < total - 1 ? [null] : []),
        total,
      ];
    }
    if (total <= 7) return Array.from({ length: total }, (_, index) => index + 1);
    const numbers = [
      ...new Set([
        1,
        total,
        current - 1,
        current,
        current + 1,
        ...(current <= 3 ? [2, 3, 4, 5] : []),
        ...(current >= total - 2 ? [total - 4, total - 3, total - 2, total - 1] : []),
      ]),
    ]
      .filter((number) => number > 0 && number <= total)
      .sort((a, b) => a - b);
    const result: (number | null)[] = [];
    for (const number of numbers) {
      const previous = result.at(-1);
      if (previous !== undefined && previous !== null && number - previous > 1) result.push(null);
      result.push(number);
    }
    return result;
  });
}
