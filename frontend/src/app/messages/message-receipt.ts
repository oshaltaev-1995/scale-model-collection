import { Component, computed, input } from '@angular/core';
import type { DirectConversation } from '../core/messaging.service';

@Component({
  selector: 'app-message-receipt',
  template: `
    <span [title]="label()" [class.read]="read()">
      <svg
        viewBox="0 0 24 18"
        width="21"
        height="16"
        stroke="currentColor"
        stroke-width="2"
        fill="none"
        stroke-linecap="round"
        stroke-linejoin="round"
        aria-hidden="true"
      >
        <path d="m2 10 4 4L17 3" />
        @if (delivered()) {
          <path d="m10.5 12 2 2L23 3" />
        }
      </svg>
      <span class="sr-only">{{ label() }}</span>
    </span>
  `,
  styles: `
    :host,
    span {
      display: inline-flex;
      color: #637282;
    }
    .read {
      color: #1469ad;
    }
  `,
})
export class MessageReceipt {
  readonly sequence = input.required<number>();
  readonly receipts = input<DirectConversation['receipts']>();
  protected readonly read = computed(() => (this.receipts()?.read ?? 0) >= this.sequence());
  protected readonly delivered = computed(
    () => this.read() || (this.receipts()?.delivered ?? 0) >= this.sequence(),
  );
  protected readonly label = computed(() =>
    this.read()
      ? $localize`:@@chatRead:Read`
      : this.delivered()
        ? $localize`:@@chatDelivered:Delivered`
        : $localize`:@@chatSent:Sent`,
  );
}
