import { afterNextRender, Directive, ElementRef, inject, input } from '@angular/core';

@Directive({
  selector: '[appCatalogueEditorFeedback]',
  // Leave room for the header above the message and the first row of actions below it.
  host: { style: 'scroll-margin-block: 7.5rem 5.5rem' },
})
export class CatalogueEditorFeedback {
  readonly appCatalogueEditorFeedback = input.required<boolean>();

  constructor() {
    const element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
    afterNextRender(() => {
      // Keep background refreshes and photo processing from moving the user.
      if (!this.appCatalogueEditorFeedback() || !element.isConnected) return;
      if (element.getAttribute('role') === 'alert') element.focus({ preventScroll: true });
      element.scrollIntoView?.({ block: 'nearest' });
    });
  }
}
