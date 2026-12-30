import { DraftAlert } from '../ui/draft-alert';
import { quickEmoji } from '../ui/quick-emoji';
import {
  afterRenderEffect,
  Component,
  computed,
  DestroyRef,
  ElementRef,
  inject,
  HostListener,
  signal,
  input,
  model,
  output,
  viewChild,
} from '@angular/core';

import type { MessageAttempt } from '../core/message-attempt';
import type { MessageUpload } from '../core/messaging.service';
@Component({
  imports: [DraftAlert],
  selector: 'app-message-composer',
  template: `
    @if (upload(); as item) {
      <div class="picked">
        <span>{{ item.file.name }}</span>
        <button
          class="quiet-action"
          type="button"
          aria-label="Remove attachment"
          i18n-aria-label="@@chatDetach"
          [disabled]="sending()"
          (click)="attempt().dismissWarning(); upload.set(null)"
        >
          ×
        </button>
      </div>
    }
    @if (fileError()) {
      <div role="alert" class="file-error">
        <span i18n="@@chatInvalidFile"> Check the file type and size. The limit is 8 MB.</span
        ><button
          type="button"
          class="quiet-action"
          (click)="fileError.set(false)"
          aria-label="Dismiss"
          i18n-aria-label="@@dmDismiss"
        >
          ×
        </button>
      </div>
    }
    <div class="draft-line">
      @if (attachments()) {
        <div class="attach" (mouseenter)="hover()" (mouseleave)="leave()">
          <button
            #plus
            class="quiet-action"
            type="button"
            [disabled]="disabled() || sending()"
            aria-label="Attach"
            i18n-aria-label="@@chatAttach"
            [attr.aria-expanded]="panel() === 'files'"
            (click)="toggle('files', plus)"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <circle cx="12" cy="12" r="9" />
              <path d="M7.5 12h9M12 7.5v9" />
            </svg>
          </button>
          <input
            #photoInput
            type="file"
            hidden
            accept=".jpg,.jpeg,.png,.heic,.heif,image/jpeg,image/png,image/heif,image/heic"
            (change)="choose(photoInput, true)"
          />
          <input
            #docInput
            type="file"
            hidden
            accept=".pdf,.txt,.md,.doc,.docx,.xls,.xlsx,.jpg,.jpeg,.png,.heic,.heif"
            (change)="choose(docInput, false)"
          />
          @if (panel() === 'files') {
            <div class="tray files">
              <button type="button" class="quiet-action" (click)="pick(photoInput)">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <rect x="3" y="3" width="18" height="18" rx="4" />
                  <circle cx="9" cy="9" r="2" />
                  <path d="m3 17 4-4 4 3 5-6 5 5" />
                </svg>
                <span i18n="@@chatPhoto">Photo</span>
              </button>
              <button type="button" class="quiet-action" (click)="pick(docInput)">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M6 2h8l5 5v15H5V2h1m8 0v6h5M9 13h6m-6 4h6" />
                </svg>
                <span i18n="@@chatDocument">File</span>
              </button>
            </div>
          }
        </div>
      }
      <textarea
        #field
        [id]="fieldId()"
        [name]="fieldName()"
        [value]="draft()"
        (input)="attempt().dismissWarning(); draft.set(field.value)"
        (focus)="close(); focused.emit()"
        (click)="close()"
        [maxLength]="limit"
        rows="1"
        [disabled]="disabled() || sending()"
        placeholder="Message…"
        i18n-placeholder="@@chatDraftPlaceholder"
      ></textarea>
      @if (remaining() <= 50) {
        <span
          class="countdown"
          [class.warning]="remaining() <= 10"
          role="status"
          aria-atomic="true"
        >
          <svg viewBox="0 0 36 36" aria-hidden="true">
            <circle cx="18" cy="18" r="16" opacity="0.18" />
            <circle
              cx="18"
              cy="18"
              r="16"
              pathLength="50"
              stroke-dasharray="50"
              [attr.stroke-dashoffset]="50 - remaining()"
              transform="rotate(-90 18 18)"
            />
          </svg>
          <span class="sr-only" i18n="@@chatCharactersLeft">Characters left</span>
          {{ remaining() }}
        </span>
      }
      <button
        type="button"
        #smile
        class="quiet-action smile"
        [disabled]="disabled() || sending()"
        (click)="toggle('emoji', smile)"
        [attr.aria-expanded]="panel() === 'emoji'"
        aria-label="Emoji"
        i18n-aria-label="@@chatEmoji"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="12" cy="12" r="9" />
          <path d="M8.5 14q3.5 5 7 0M9 9.5h.2m5.6 0h.2" />
        </svg>
      </button>
      @if (panel() === 'emoji') {
        <div class="tray emoji" [class.embedded]="!attachments()">
          @for (symbol of emoji; track symbol) {
            <button
              type="button"
              class="quiet-action"
              (click)="insert(symbol)"
              [disabled]="remaining() + field.selectionEnd - field.selectionStart < symbol.length"
            >
              {{ symbol }}
            </button>
          }
        </div>
      }
      <button
        class="send quiet-action"
        type="submit"
        [disabled]="
          attempt().warning() ||
          fileError() ||
          (!draft().trim() && !upload()) ||
          disabled() ||
          sending() ||
          blocking() ||
          remaining() < 0
        "
      >
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <path
            d="M2.3 3.1a.8.8 0 0 1 1-.95L22 11.3a.8.8 0 0 1 0 1.4L3.3 21.85a.8.8 0 0 1-1-.95L4.6 13 16 12 4.6 11Z"
          />
        </svg>
        @if (sending()) {
          <span class="sr-only" i18n="@@messagesSending">Sending…</span>
        } @else if (reply()) {
          <span class="sr-only" i18n="@@messagesReplyRequest">Reply</span>
        } @else {
          <span class="sr-only" i18n="@@messagesSendAction">Send message</span>
        }
      </button>
    </div>
    @if (attempt().warning() && !disabled()) {
      <div class="wording" appDraftAlert>
        <div role="alert">
          <strong i18n="@@dmWording"
            >This could sound hurtful. Your message hasn’t been sent.</strong
          >
          <span i18n="@@dmWordingPrivacy"
            >OMA checked the text automatically. Moderators only see a message if it’s
            reported.</span
          >
        </div>
        <div class="wording-actions">
          <button
            type="button"
            class="quiet-action"
            [disabled]="sending() || blocking()"
            (click)="attempt().dismissWarning(); focus()"
            i18n="@@dmWordingEdit"
          >
            Edit message
          </button>
          <button
            type="button"
            class="quiet-action"
            [disabled]="sending() || blocking() || fileError() || remaining() < 0"
            (click)="confirmWording.emit()"
            i18n="@@dmWordingSend"
          >
            Send anyway
          </button>
        </div>
      </div>
    }
  `,
  styles: `
    :host {
      display: block;
      min-width: 0;
      --mila-button-shadow: none;
    }
    .draft-line {
      display: flex;
      align-items: flex-end;
      position: relative;
      gap: 0;
      border: 1px solid #c8cfd5;
      border-radius: 20px;
      padding: 2px;
      background: white;
    }
    .draft-line:focus-within {
      border-color: #516174;
    }
    :host .draft-line textarea[id],
    :host .draft-line textarea[id]:focus {
      flex: 1;
      min-width: 0;
      min-height: 44px;
      max-height: clamp(44px, calc(var(--messages-visible-height, 100dvh) - 74px), 116px);
      box-sizing: border-box;
      resize: none;
      overflow-y: auto;
      padding: 10px 4px;
      background: none;
      border: 0;
      outline: 0;
      box-shadow: none;
      color: #192431;
      font:
        400 16px/24px 'IBM Plex Sans Variable',
        sans-serif;
    }
    :host .draft-line textarea[id]:first-child {
      padding-left: 12px;
    }
    .picked {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 14px;
    }
    .picked span {
      text-overflow: ellipsis;
      white-space: nowrap;
      overflow: hidden;
    }
    .file-error {
      display: flex;
      align-items: center;
      justify-content: space-between;
      color: #a8393c;
      font-size: 14px;
    }
    :host button.quiet-action {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex: none;
      width: 44px;
      height: 44px;
      font: inherit;
      font-size: 21px;
      color: #536579;
      background: none;
      box-shadow: none;
      padding: 0;
      border: 0;
      cursor: pointer;
    }
    .wording {
      margin-top: 8px;
      color: var(--ov-graphite-500);
      font-size: var(--ov-text-sm);
      line-height: 1.4;
      overflow-wrap: anywhere;
    }
    .wording span {
      color: var(--ov-graphite-500);
    }
    .wording strong {
      display: block;
      color: var(--ov-forest-900);
    }
    .wording-actions {
      display: flex;
      gap: 0 16px;
      flex-wrap: wrap;
    }
    :host .wording-actions button.quiet-action {
      width: auto;
      max-width: 100%;
      height: auto;
      min-height: 44px;
      font-size: inherit;
      font-weight: 600;
      white-space: normal;
    }
    :host .wording-actions button.quiet-action:first-child {
      color: var(--ov-rust-700);
    }
    :host button.quiet-action svg {
      width: 24px;
      height: 24px;
      fill: none;
      stroke: currentColor;
      stroke-width: 1.75;
      stroke-linecap: round;
      stroke-linejoin: round;
    }
    .attach {
      display: flex;
    }
    :host button.send {
      color: #243447;
    }
    :host button.send svg {
      width: 26px;
      height: 26px;
      fill: currentColor;
      stroke: none;
    }
    :host button.quiet-action:is(:hover:enabled, [aria-expanded='true']) {
      color: #a8393c;
    }
    :host button.quiet-action:disabled {
      opacity: 0.45;
      cursor: default;
    }
    .tray {
      position: absolute;
      bottom: calc(100% + 4px);
      z-index: 10;
      background: #fbf8f4;
      border: 1px solid #e1ddd6;
      border-radius: 14px;
      padding: 5px;
      box-shadow: 0 6px 24px rgb(25 36 49 / 14%);
      max-height: min(188px, max(44px, calc(var(--messages-visible-height, 100dvh) - 80px)));
      box-sizing: border-box;
      overflow: auto;
    }
    .files {
      left: 0;
      min-width: 145px;
    }
    :host .files button.quiet-action {
      width: 100%;
      padding: 0 14px;
      gap: 12px;
      justify-content: flex-start;
      font-size: 16px;
    }
    .draft-line:has(.embedded) {
      flex-wrap: wrap;
    }
    .emoji.embedded {
      position: static;
      order: 4;
      flex: 0 0 100%;
      max-height: 142px;
      box-shadow: none;
      border: none;
    }
    .emoji {
      right: 0;
      width: min(100%, 276px);
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(42px, 1fr));
    }
    :host .tray button.quiet-action:hover {
      background: #f1e9df;
      border-radius: 10px;
    }
    @media (max-width: 380px) {
      :host .draft-line > button.quiet-action,
      :host .attach > button.quiet-action {
        width: 38px;
      }
    }
    .countdown {
      position: relative;
      display: grid;
      place-items: center;
      width: 34px;
      height: 34px;
      margin-bottom: 5px;
      flex: none;
      font-size: 13px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      color: #526170;
    }
    .countdown svg {
      position: absolute;
      inset: 0;
      fill: none;
      stroke: currentColor;
      stroke-width: 2;
    }
    .warning {
      color: #a8393c;
    }
  `,
})
export class MessageComposer {
  readonly attempt = input.required<MessageAttempt>();
  readonly confirmWording = output<void>();
  readonly attachments = input(false);
  readonly upload = model<MessageUpload | null>(null);
  protected readonly emoji = quickEmoji;
  protected readonly panel = signal<'emoji' | 'files' | null>(null);
  protected readonly fileError = signal(false);
  private readonly host = inject(ElementRef<HTMLElement>);
  private opener?: HTMLButtonElement;
  private hoverOnly = false;
  private timer?: number;
  protected hover() {
    if (
      !window.matchMedia('(hover: hover)').matches ||
      this.panel() ||
      this.disabled() ||
      this.sending()
    )
      return;
    this.hoverOnly = true;
    this.panel.set('files');
  }
  protected leave() {
    if (this.hoverOnly)
      this.timer = window.setTimeout(() => {
        if (this.hoverOnly && !this.host.nativeElement.querySelector('.attach:hover')) this.close();
      }, 210);
  }
  protected toggle(type: 'emoji' | 'files', trigger: HTMLButtonElement) {
    this.opener = trigger;
    this.panel.set(this.panel() === type && !this.hoverOnly ? null : type);
    this.hoverOnly = false;
  }
  protected pick(input: HTMLInputElement) {
    this.close();
    input.click();
  }
  protected choose(input: HTMLInputElement, photo: boolean) {
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    const valid = photo
      ? /\.(png|jpe?g|hei[cf])$/i
      : /\.(png|jpe?g|hei[cf]|docx?|xlsx?|pdf|txt|md)$/i;
    this.fileError.set(!file.size || file.size > 8 * 1024 * 1024 || !valid.test(file.name));
    this.attempt().dismissWarning();
    this.upload.set(this.fileError() ? null : { file, photo });
  }
  protected insert(symbol: string) {
    const field = this.field().nativeElement;
    if (
      this.disabled() ||
      this.sending() ||
      this.remaining() + field.selectionEnd - field.selectionStart < symbol.length
    )
      return;
    field.setRangeText(symbol, field.selectionStart, field.selectionEnd, 'end');
    this.attempt().dismissWarning();
    this.draft.set(field.value);
    this.close();
    field.focus();
  }
  @HostListener('keydown.escape', ['$event'])
  protected escape(event: Event) {
    if (this.panel()) {
      event.stopPropagation();
      this.close();
      this.opener?.focus();
    }
  }
  @HostListener('document:click', ['$event'])
  @HostListener('document:focusin', ['$event'])
  protected outside(event: Event) {
    if (this.panel() && !this.host.nativeElement.contains(event.target as Node)) this.close();
  }
  protected close() {
    this.panel.set(null);
    this.hoverOnly = false;
    window.clearTimeout(this.timer);
  }
  readonly fieldId = input.required<string>();
  readonly fieldName = input.required<string>();
  readonly draft = model.required<string>();
  readonly disabled = input(false);
  readonly sending = input(false);
  readonly blocking = input(false);
  readonly reply = input(false);
  readonly focused = output<void>();
  protected readonly limit = 4000;
  protected readonly remaining = computed(() => this.limit - this.draft().length);
  private readonly field = viewChild.required<ElementRef<HTMLTextAreaElement>>('field');

  focus(): void {
    this.field().nativeElement.focus();
  }
  constructor() {
    const destroy = inject(DestroyRef);
    destroy.onDestroy(() => window.clearTimeout(this.timer));
    let observer: ResizeObserver | undefined;
    afterRenderEffect(() => {
      this.draft();
      const el = this.field().nativeElement;
      const fit = () => {
        const before = el.clientHeight;
        el.style.height = 'auto';
        el.style.height = el.scrollHeight + 2 + 'px';
        if (before !== el.clientHeight && el === document.activeElement) this.focused.emit();
      };
      fit();
      if (!observer && typeof ResizeObserver !== 'undefined') {
        let width = el.clientWidth;
        observer = new ResizeObserver(() => {
          if (width === el.clientWidth) return;
          width = el.clientWidth;
          fit();
        });
        observer.observe(el);
        destroy.onDestroy(() => observer?.disconnect());
      }
    });
  }
}
