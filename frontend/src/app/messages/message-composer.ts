import { Component, output } from '@angular/core';
import { DraftAlert } from '../ui/draft-alert';

@Component({
  selector: 'app-message-wording',
  imports: [DraftAlert],
  template: ` <div appDraftAlert>
    <div role="alert">
      <strong i18n="@@dmWording">This could sound hurtful. Your message hasn’t been sent.</strong>
      <span i18n="@@dmWordingPrivacy"
        >OMA checked the text automatically. Moderators only see a message if it’s reported.</span
      >
    </div>
    <div class="wording-actions">
      <button type="button" (click)="edit.emit()" i18n="@@dmWordingEdit">Edit message</button>
      <button type="button" (click)="proceed.emit()" i18n="@@dmWordingSend">Send anyway</button>
    </div>
  </div>`,
  styles: `
    :host {
      display: block;
      min-width: 0;
      color: var(--smc-ink);
      font-size: 0.875rem;
      overflow-wrap: anywhere;
    }
    strong {
      display: block;
    }
    span {
      color: var(--smc-muted);
    }
    .wording-actions {
      display: flex;
      flex-wrap: wrap;
      gap: 4px 12px;
    }
    .wording-actions button {
      background: none;
      color: var(--smc-muted);
      border: 0;
      box-shadow: none;
      padding: 0;
      min-height: 44px;
      font: inherit;
      font-weight: 600;
      white-space: normal;
    }
    .wording-actions button:first-child {
      color: var(--smc-accent);
    }
  `,
})
export class MessageWording {
  readonly edit = output<void>();
  readonly proceed = output<void>();
}
