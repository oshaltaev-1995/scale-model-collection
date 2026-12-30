import { Component, input } from '@angular/core';
import type { DirectMessage } from '../core/messaging.service';

@Component({
  selector: 'app-message-file',
  template: `<a class="chat-file" [href]="url()" [attr.download]="file().name">
    @if (file().photo) {
      <img [src]="url() + '?preview=true'" [alt]="file().name" loading="lazy" />
    } @else {
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="1.8"
        aria-hidden="true"
      >
        <path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4" />
      </svg>
      <span>{{ file().name }}</span>
    }
  </a>`,
  styles: `
    :host {
      display: block;
      min-width: 0;
    }
    .chat-file {
      display: flex;
      gap: 6px;
      align-items: center;
      overflow-wrap: anywhere;
    }
    .chat-file svg {
      flex: none;
    }
    .chat-file img {
      display: block;
      max-width: min(100%, 290px);
      max-height: 240px;
      border-radius: 10px;
    }
  `,
})
export class MessageFile {
  readonly file = input.required<NonNullable<DirectMessage['attachment']>>();
  readonly url = input.required<string>();
}
