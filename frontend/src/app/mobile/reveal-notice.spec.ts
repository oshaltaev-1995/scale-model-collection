import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { vi } from 'vitest';
import { RevealNotice } from './reveal-notice';

@Component({
  imports: [RevealNotice],
  template: `<button>Open</button>
    @if (failed()) {
      <p role="alert" appRevealNotice>Try again</p>
    }`,
})
class NoticeHost {
  readonly failed = signal(false);
}

it('reveals each new notice once without moving focus from the button', () => {
  const descriptor = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'scrollIntoView');
  const scroll = vi.fn();
  Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', {
    configurable: true,
    value: scroll,
  });
  try {
    const fixture = TestBed.createComponent(NoticeHost);
    fixture.detectChanges();
    const button: HTMLButtonElement = fixture.nativeElement.querySelector('button');
    button.focus();
    expect(scroll).not.toHaveBeenCalled();
    fixture.componentInstance.failed.set(true);
    fixture.detectChanges();
    fixture.detectChanges();
    expect(scroll).toHaveBeenCalledExactlyOnceWith({
      block: 'nearest',
      inline: 'nearest',
      behavior: 'instant',
    });
    expect(document.activeElement).toBe(button);
    fixture.componentInstance.failed.set(false);
    fixture.detectChanges();
    fixture.componentInstance.failed.set(true);
    fixture.detectChanges();
    expect(scroll).toHaveBeenCalledTimes(2);
  } finally {
    if (descriptor) Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', descriptor);
    else Reflect.deleteProperty(HTMLElement.prototype, 'scrollIntoView');
  }
});
