import {
  AfterViewInit,
  Directive,
  ElementRef,
  HostListener,
  inject,
  OnDestroy,
} from '@angular/core';

@Directive({
  selector: '[appDialogFocus]',
})
export class DialogFocusDirective implements AfterViewInit, OnDestroy {
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly returnFocus =
    document.activeElement instanceof HTMLElement ? document.activeElement : null;

  ngAfterViewInit(): void {
    const preferred = this.host.querySelector<HTMLElement>('[data-dialog-initial-focus]');
    (preferred ?? this.focusable()[0])?.focus();
  }

  ngOnDestroy(): void {
    this.returnFocus?.focus();
  }

  @HostListener('keydown', ['$event'])
  protected trapTab(event: KeyboardEvent): void {
    if (event.key !== 'Tab') return;
    const controls = this.focusable();
    if (!controls.length) return;
    const first = controls[0];
    const last = controls.at(-1)!;
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  private focusable(): HTMLElement[] {
    return [
      ...this.host.querySelectorAll<HTMLElement>(
        'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      ),
    ].filter((element) => !element.hasAttribute('hidden'));
  }
}
