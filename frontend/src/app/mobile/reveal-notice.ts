import { afterNextRender, Directive, ElementRef, inject } from '@angular/core';

// The mobile shell sets scroll-padding for both fixed bars. Keep keyboard
// focus on the initiating control while bringing a new message into view.
@Directive({ selector: '[appRevealNotice]' })
export class RevealNotice {
  constructor() {
    const element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
    afterNextRender(() => {
      element.scrollIntoView?.({ block: 'nearest', inline: 'nearest', behavior: 'instant' });
    });
  }
}
