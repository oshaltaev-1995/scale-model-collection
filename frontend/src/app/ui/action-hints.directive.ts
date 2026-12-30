import { Directive, ElementRef, inject, OnDestroy } from '@angular/core';

/** One delegated label for icon buttons, including controls rendered after navigation. */
@Directive({
  selector: '[appActionHints]',
  host: {
    '(pointerover)': 'point($event)',
    '(pointerout)': 'leave($event)',
    '(focusin)': 'focus($event)',
    '(focusout)': 'leave($event)',
    '(pointerdown)': 'close()',
    '(document:keydown.escape)': 'close()',
  },
})
export class ActionHintsDirective implements OnDestroy {
  private readonly root = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly doc = this.root.ownerDocument;
  private control?: HTMLElement;
  private hint?: HTMLElement;
  private timer?: ReturnType<typeof setTimeout>;
  private title: string | null = null;

  protected point(event: PointerEvent): void {
    if (event.pointerType !== 'touch') this.request(event.target, 360);
  }

  protected focus(event: FocusEvent): void {
    if (event.target instanceof HTMLElement && event.target.matches(':focus-visible'))
      this.request(event.target, 100);
  }

  protected leave(event: MouseEvent | FocusEvent): void {
    if (event.relatedTarget instanceof Node && this.control?.contains(event.relatedTarget)) return;
    this.close();
  }

  private request(target: EventTarget | null, delay: number): void {
    if (!(target instanceof Element)) return;
    const control = target.closest<HTMLElement>('button, a[href], [role="button"], summary');
    if (
      !control ||
      this.control === control ||
      control.matches(':disabled, [aria-expanded=true], .detail-image-zoom')
    )
      return;

    this.close();
    const title = control.getAttribute('title');
    const label =
      control.getAttribute('aria-label') || title || control.querySelector('.sr-only')?.textContent;
    if (!label?.trim()) return;
    this.control = control;
    this.title = title;
    if (title) control.removeAttribute('title');
    this.doc.addEventListener('scroll', this.close, true);
    this.doc.defaultView?.addEventListener('resize', this.close);
    this.timer = setTimeout(() => {
      if (
        !this.root.contains(control) ||
        control.matches(':disabled, [aria-expanded=true], .detail-image-zoom')
      ) {
        this.close();
        return;
      }
      const hint = this.doc.createElement('span');
      this.hint = hint;
      hint.className = 'action-hint';
      // The control already supplies the accessible name. Avoid a second announcement.
      hint.setAttribute('aria-hidden', 'true');
      hint.textContent = control.getAttribute('aria-label') || label;
      hint.popover = 'manual';
      (control.closest('dialog') || this.doc.body).append(hint);
      hint.showPopover?.();
      const bounds = control.getBoundingClientRect();
      const { width, height } = hint.getBoundingClientRect();
      const viewport = this.doc.documentElement;
      const left = Math.min(
        bounds.left + (bounds.width - width) / 2,
        viewport.clientWidth - width - 8,
      );
      const top =
        bounds.bottom + height + 10 <= viewport.clientHeight
          ? bounds.bottom + 8
          : bounds.top - height - 8;
      hint.style.left = Math.max(8, left) + 'px';
      hint.style.top = Math.max(8, top) + 'px';
    }, delay);
  }

  protected readonly close = (): void => {
    if (!this.control) return;
    clearTimeout(this.timer);
    this.doc.removeEventListener('scroll', this.close, true);
    this.doc.defaultView?.removeEventListener('resize', this.close);
    if (this.title && !this.control.hasAttribute('title'))
      this.control.setAttribute('title', this.title);
    this.control = undefined;
    this.hint?.remove();
    this.hint = undefined;
  };

  ngOnDestroy(): void {
    this.close();
  }
}
