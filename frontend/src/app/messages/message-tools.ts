import { Component, ElementRef, input, output, viewChild } from '@angular/core';

@Component({
  selector: 'app-message-tools',
  template: `
    @if (selecting()) {
      <button
        class="toggle quiet-action"
        type="button"
        aria-label="Select message"
        i18n-aria-label="@@dmSelect"
        [attr.aria-pressed]="selected()"
        (click)="selectMessage.emit()"
      >
        <svg
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="10" />
          @if (selected()) {
            <path d="m7 12 3 3 7-7" />
          }
        </svg>
      </button>
    } @else {
      <button
        #trigger
        class="toggle quiet-action"
        type="button"
        aria-label="Message actions"
        i18n-aria-label="@@dmActions"
        [attr.popovertarget]="'message-tools-' + id()"
        (click)="position(trigger, menu)"
      >
        <svg width="18" height="16" viewBox="0 0 18 16" aria-hidden="true" fill="currentColor">
          <circle cx="3" cy="8" r="1.5" />
          <circle cx="9" cy="8" r="1.5" />
          <circle cx="15" cy="8" r="1.5" />
        </svg>
      </button>
      <div #menu [id]="'message-tools-' + id()" popover="auto" class="message-options">
        @if (canReply()) {
          <button type="button" class="quiet-action" (click)="close(menu); quote.emit()">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="m10 4-8 7 8 7v-4q8-1 12 6Q21 8 10 8Z" />
            </svg>
            <span i18n="@@dmQuote">Reply</span>
          </button>
        }
        <button type="button" class="quiet-action" (click)="close(menu); copyText.emit()">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <rect x="8" y="8" width="13" height="13" rx="2" />
            <path d="M5 16H3V3h13v2" />
          </svg>
          <span i18n="@@dmCopy">Copy text</span>
        </button>
        <button type="button" class="quiet-action" (click)="close(menu); selectMessage.emit()">
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="12" cy="12" r="10" />
            <path d="m7 12 3 3 7-7" />
          </svg>
          <span i18n="@@dmSelect">Select message</span>
        </button>
        @if (canReport()) {
          <button
            type="button"
            class="quiet-action report-action"
            (click)="close(menu); report.emit()"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M5 21V4m0 1c5-5 9 3 15-1v10c-6 4-10-4-15 1" />
            </svg>
            <span i18n="@@safetyReportAction">Report</span>
          </button>
        }
      </div>
    }
  `,
  styles: `
    :host {
      display: inline-flex;
    }
    :host button.quiet-action {
      display: inline-flex;
      align-items: center;
      background: none;
      padding: 0;
      border: 0;
      color: var(--smc-muted);
      box-shadow: none;
      border-radius: 8px;
      cursor: pointer;
    }
    :host button.toggle {
      justify-content: center;
      width: 32px;
      min-height: 30px;
      margin: -5px -5px -4px 0;
    }
    :host button[aria-pressed='true'],
    :host button:hover {
      color: var(--smc-accent);
    }
    .message-options {
      position: fixed;
      margin: 0;
      inset: auto;
      padding: 5px;
      width: min(214px, calc(100vw - 20px));
      border-radius: 14px;
      border: 1px solid var(--smc-border);
      background: var(--smc-surface);
      box-shadow: 0 6px 24px rgb(25 36 49 / 14%);
      overflow: auto;
      box-sizing: border-box;
    }
    :host .message-options button.quiet-action {
      width: 100%;
      min-height: 44px;
      gap: 12px;
      padding: 4px 10px;
      font: 500 16px/1.3 var(--ov-font-ui);
      color: var(--smc-ink);
      justify-content: flex-start;
    }
    :host .message-options button:is(:hover, :focus-visible) {
      background: var(--smc-surface-subtle);
    }
    .message-options svg {
      width: 20px;
      height: 20px;
      fill: none;
      stroke: currentColor;
      stroke-width: 1.75;
      stroke-linejoin: round;
    }
    @media (pointer: coarse) {
      :host button.toggle {
        width: 40px;
        min-height: 40px;
      }
    }
  `,
})
export class MessageTools {
  readonly id = input.required<string>();
  readonly selecting = input(false);
  readonly selected = input(false);
  readonly canReply = input(false);
  readonly canReport = input(false);
  readonly report = output<void>();
  readonly quote = output<void>();
  readonly copyText = output<void>();
  readonly selectMessage = output<void>();
  private trigger = viewChild<ElementRef<HTMLButtonElement>>('trigger');

  protected close(menu: HTMLElement) {
    menu.hidePopover?.();
    this.trigger()?.nativeElement.focus({ preventScroll: true });
  }
  protected position(trigger: HTMLElement, menu: HTMLElement) {
    const rect = trigger.getBoundingClientRect();
    const viewport = window.visualViewport;
    const start = (viewport?.offsetTop ?? 0) + 8;
    const end = start + (viewport?.height ?? window.innerHeight) - 16;
    const height = Math.min(
      12 + 44 * (2 + Number(this.canReport()) + Number(this.canReply())),
      end - start,
    );
    menu.style.maxHeight = height + 'px';
    menu.style.top =
      Math.max(
        start,
        rect.top - height >= start ? rect.top - height : Math.min(rect.bottom, end - height),
      ) + 'px';
    menu.style.left = Math.max(8, Math.min(window.innerWidth - 222, rect.right - 214)) + 'px';
  }
}

@Component({
  selector: 'app-message-selection',
  template: `
    <button
      class="quiet-action"
      type="button"
      (click)="cancelSelection.emit()"
      aria-label="Cancel selection"
      i18n-aria-label="@@dmCancel"
    >
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        stroke="currentColor"
        stroke-width="2"
        aria-hidden="true"
      >
        <path d="m5 5 14 14M5 19 19 5" />
      </svg>
    </button>
    <span role="status"><span i18n="@@dmSelected">Selected</span> · {{ count() }}</span>
    <button class="quiet-action" type="button" (click)="copyText.emit()" i18n="@@dmCopy">
      Copy text
    </button>
  `,
  styles: `
    :host {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      background: var(--smc-surface);
      padding: 10px;
      border-top: 1px solid var(--smc-border);
      font-size: 14px;
    }
    :host button.quiet-action {
      padding: 0 6px;
      min-width: 40px;
      min-height: 44px;
      color: var(--smc-ink);
      font-weight: 600;
      background: none;
      border: 0;
      box-shadow: none;
    }
    :host button:hover {
      color: var(--smc-accent);
    }
  `,
})
export class MessageSelection {
  readonly count = input.required<number>();
  readonly cancelSelection = output<void>();
  readonly copyText = output<void>();
}
