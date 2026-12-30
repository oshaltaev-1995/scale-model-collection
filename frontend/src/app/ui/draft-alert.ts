import { afterNextRender, Directive, ElementRef, inject } from '@angular/core';

/** A newly inserted warning may be below a mobile keyboard or a scrollable dialog. */
@Directive({ selector: '[appDraftAlert]' })
export class DraftAlert {
  constructor() {
    const element = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
    afterNextRender(() => element.scrollIntoView?.({ block: 'nearest', inline: 'nearest' }));
  }
}
