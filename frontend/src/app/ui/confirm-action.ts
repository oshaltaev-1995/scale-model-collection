import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  input,
  output,
  viewChild,
} from '@angular/core';

@Component({
  selector: 'app-confirm-action',
  template: `
    <dialog
      #dialog
      aria-labelledby="confirm-action-heading"
      aria-describedby="confirm-action-description"
      [attr.aria-busy]="busy()"
      (cancel)="cancel($event)"
    >
      <h2 id="confirm-action-heading">{{ heading() }}</h2>
      <div id="confirm-action-description">
        @if (subject()) {
          <strong>{{ subject() }}</strong>
        }
        <ng-content />
      </div>
      @if (error()) {
        <p role="alert">{{ error() }}</p>
      }
      <ng-content select="[extraAction]" />
      <div class="buttons">
        <button
          type="button"
          class="cancel"
          #dismiss
          autofocus
          [disabled]="busy()"
          (click)="cancelled.emit()"
        >
          {{ cancelLabel() }}
        </button>
        <button type="button" class="confirm" [disabled]="busy()" (click)="confirmed.emit()">
          {{ confirmLabel() }}
        </button>
      </div>
    </dialog>
  `,
  styleUrl: './confirm-action.scss',
})
export class ConfirmAction implements AfterViewInit, OnDestroy {
  readonly heading = input.required<string>();
  readonly confirmLabel = input.required<string>();
  readonly cancelLabel = input($localize`:@@shelfCancel:Cancel`);
  readonly subject = input<string | null | undefined>();
  readonly error = input<string | null | undefined>();
  readonly busy = input(false);
  readonly cancelled = output<void>();
  readonly confirmed = output<void>();
  private readonly dialog = viewChild.required<ElementRef<HTMLDialogElement>>('dialog');
  private readonly dismiss = viewChild.required<ElementRef<HTMLButtonElement>>('dismiss');
  private readonly opener = document.activeElement;
  private panel?: HTMLDialogElement;

  ngAfterViewInit() {
    this.panel = this.dialog().nativeElement;
    if (this.panel.showModal) this.panel.showModal();
    else this.panel.setAttribute('open', '');
    this.dismiss().nativeElement.focus({ preventScroll: true });
  }
  protected cancel(event: Event) {
    event.preventDefault();
    event.stopPropagation();
    if (!this.busy()) this.cancelled.emit();
  }
  ngOnDestroy() {
    this.panel?.close?.();
    if (this.opener instanceof HTMLElement && this.opener.isConnected) {
      this.opener.focus({ preventScroll: true });
    }
  }
}
