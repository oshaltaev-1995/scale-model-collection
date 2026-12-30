import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ActionHintsDirective } from './action-hints.directive';

@Component({
  hostDirectives: [ActionHintsDirective],
  template: '<button aria-label="Save" title="Save"><svg></svg></button>',
})
class Actions {}

describe('Action hints', () => {
  afterEach(() => vi.useRealTimers());
  it('uses the live action name and restores the native fallback on dismissal', () => {
    vi.useFakeTimers();
    const fixture = TestBed.createComponent(Actions);
    fixture.detectChanges();
    const button: HTMLButtonElement = fixture.nativeElement.querySelector('button');
    const show = () => {
      button.firstChild!.dispatchEvent(new MouseEvent('pointerover', { bubbles: true }));
      vi.advanceTimersByTime(400);
    };
    show();
    expect(document.querySelector('.action-hint')?.textContent).toBe('Save');
    expect(button.hasAttribute('title')).toBe(false);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(document.querySelector('.action-hint')).toBeNull();
    expect(button.title).toBe('Save');
    button.setAttribute('aria-label', 'Remove');
    show();
    expect(document.querySelector('.action-hint')?.textContent).toBe('Remove');
    button.dispatchEvent(new Event('scroll'));
    expect(document.querySelector('.action-hint')).toBeNull();
    show();
    fixture.destroy();
    expect(document.querySelector('.action-hint')).toBeNull();
  });
  it('does not open on touch', () => {
    vi.useFakeTimers();
    const fixture = TestBed.createComponent(Actions);
    fixture.detectChanges();
    const event = new MouseEvent('pointerover', { bubbles: true });
    Object.defineProperty(event, 'pointerType', { value: 'touch' });
    fixture.nativeElement.querySelector('button').dispatchEvent(event);
    vi.advanceTimersByTime(400);
    expect(document.querySelector('.action-hint')).toBeNull();
  });
});
