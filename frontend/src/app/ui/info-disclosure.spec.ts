import { ComponentFixture, TestBed } from '@angular/core/testing';
import { afterEach, vi } from 'vitest';

import { InfoDisclosure } from './info-disclosure';

describe('InfoDisclosure', () => {
  let fixture: ComponentFixture<InfoDisclosure>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [InfoDisclosure] }).compileComponents();
    fixture = TestBed.createComponent(InfoDisclosure);
    fixture.componentRef.setInput('label', 'About this section');
    fixture.detectChanges();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  function pointer(type: 'pointerenter' | 'pointerleave', pointerType = 'mouse') {
    fixture.nativeElement.dispatchEvent(new PointerEvent(type, { pointerType }));
    fixture.detectChanges();
  }

  it.each(['info', 'required'])(
    'opens %s help with a mouse and lets the reader reach the note',
    (variant) => {
      vi.useFakeTimers();
      fixture.componentRef.setInput('variant', variant);
      const root = fixture.nativeElement as HTMLElement;
      pointer('pointerenter');
      vi.advanceTimersByTime(150);
      fixture.detectChanges();
      expect(root.querySelector('[role=note]')).not.toBeNull();
      pointer('pointerleave');
      vi.advanceTimersByTime(80);
      pointer('pointerenter');
      vi.advanceTimersByTime(300);
      fixture.detectChanges();
      expect(root.querySelector('[role=note]')).not.toBeNull();
      pointer('pointerleave');
      vi.advanceTimersByTime(300);
      fixture.detectChanges();
      expect(root.querySelector('[role=note]')).toBeNull();
    },
  );

  it('ignores touch entry and brief mouse passes, and toggles on tap', () => {
    vi.useFakeTimers();
    const root = fixture.nativeElement as HTMLElement;
    pointer('pointerenter');
    pointer('pointerleave');
    pointer('pointerenter', 'touch');
    vi.advanceTimersByTime(300);
    fixture.detectChanges();
    expect(root.querySelector('[role=note]')).toBeNull();
    root.querySelector('button')!.click();
    pointer('pointerleave', 'touch');
    vi.advanceTimersByTime(300);
    fixture.detectChanges();
    expect(root.querySelector('[role=note]')).not.toBeNull();
    root.querySelector('button')!.click();
    fixture.detectChanges();
    expect(root.querySelector('[role=note]')).toBeNull();
  });

  it('keeps focus in the current field when dismissing a hover note with Escape', async () => {
    vi.useFakeTimers();
    const root = fixture.nativeElement as HTMLElement;
    const field = document.createElement('input');
    root.after(field);
    try {
      field.focus();
      pointer('pointerenter');
      vi.advanceTimersByTime(150);
      fixture.detectChanges();
      expect(root.querySelector('[role=note]')).not.toBeNull();
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
      fixture.detectChanges();
      await Promise.resolve();
      expect(root.querySelector('[role=note]')).toBeNull();
      expect(document.activeElement).toBe(field);
    } finally {
      field.remove();
    }
  });

  it('pins a hover note on click and cancels pending hover on destruction', () => {
    vi.useFakeTimers();
    const root = fixture.nativeElement as HTMLElement;
    pointer('pointerenter');
    vi.advanceTimersByTime(150);
    root.querySelector('button')!.click();
    pointer('pointerleave');
    vi.advanceTimersByTime(300);
    fixture.detectChanges();
    expect(root.querySelector('[role=note]')).not.toBeNull();
    document.body.click();
    fixture.detectChanges();
    expect(root.querySelector('[role=note]')).toBeNull();
    pointer('pointerenter');
    fixture.destroy();
    expect(vi.getTimerCount()).toBe(0);
  });

  it('opens from a real button and exposes the popover relationship', () => {
    const button = fixture.nativeElement.querySelector('button') as HTMLButtonElement;
    button.click();
    fixture.detectChanges();

    expect(button.type).toBe('button');
    expect(button.getAttribute('aria-expanded')).toBe('true');
    expect(button.getAttribute('aria-label')).toBe('About this section');
    expect(fixture.nativeElement.querySelector('[role="note"]')?.id).toBe(
      button.getAttribute('aria-controls'),
    );
  });

  it('uses a single asterisk for required help and closes when tabbing into the field', () => {
    fixture.componentRef.setInput('variant', 'required');
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    const button = root.querySelector('button')!;
    expect(root.querySelectorAll('button')).toHaveLength(1);
    expect(button.querySelector('.required-mark')?.textContent).toBe('*');
    expect(button.querySelector('.info-icon')).toBeNull();
    expect(button.hasAttribute('title')).toBe(false);
    button.click();
    fixture.detectChanges();
    expect(root.querySelector('[role=note]')?.textContent).toContain('Required field');
    const field = document.createElement('input');
    button.dispatchEvent(new FocusEvent('focusout', { bubbles: true, relatedTarget: field }));
    fixture.detectChanges();
    expect(button.getAttribute('aria-expanded')).toBe('false');
  });

  it('closes on Escape and returns focus to the trigger', async () => {
    const button = fixture.nativeElement.querySelector('button') as HTMLButtonElement;
    button.click();
    fixture.detectChanges();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    await Promise.resolve();

    expect(button.getAttribute('aria-expanded')).toBe('false');
    expect(document.activeElement).toBe(button);
  });

  it('keeps form fields visible when there is room above a help trigger', () => {
    fixture.componentRef.setInput('preferAbove', true);
    const button = fixture.nativeElement.querySelector('button') as HTMLButtonElement;
    const frames: FrameRequestCallback[] = [];
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback) =>
      frames.push(callback),
    );
    const rect = vi.spyOn(button, 'getBoundingClientRect');
    rect.mockReturnValue(new DOMRect(50, 200, 44, 44));
    button.click();
    fixture.detectChanges();
    const panel = fixture.nativeElement.querySelector('[role="note"]') as HTMLDivElement;
    vi.spyOn(panel, 'getBoundingClientRect').mockReturnValue(new DOMRect(0, 0, 230, 80));
    frames.splice(0).forEach((frame) => frame(0));
    expect(panel.style.top).toBe('112px');
    rect.mockReturnValue(new DOMRect(50, 24, 44, 44));
    window.dispatchEvent(new Event('resize'));
    frames.splice(0).forEach((frame) => frame(0));
    expect(panel.style.top).toBe('76px');
  });

  it('positions the rendered panel beside the trigger and clamps it to viewport edges', () => {
    let scheduled: FrameRequestCallback | undefined;
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback) => {
      scheduled = callback;
      return 1;
    });
    Object.defineProperty(window, 'visualViewport', {
      configurable: true,
      value: { width: 1000, height: 700 },
    });
    const button = fixture.nativeElement.querySelector('button') as HTMLButtonElement;
    vi.spyOn(button, 'getBoundingClientRect').mockReturnValue({
      left: 960,
      right: 988,
      top: 600,
      bottom: 628,
      width: 28,
      height: 28,
      x: 960,
      y: 600,
      toJSON: () => ({}),
    });
    button.click();
    fixture.detectChanges();
    const panel = fixture.nativeElement.querySelector('[role="note"]') as HTMLDivElement;
    vi.spyOn(panel, 'getBoundingClientRect').mockReturnValue({
      left: 0,
      right: 352,
      top: 0,
      bottom: 180,
      width: 352,
      height: 180,
      x: 0,
      y: 0,
      toJSON: () => ({}),
    });

    scheduled?.(0);

    expect(panel.style.left).toBe('632px');
    expect(panel.style.top).toBe('412px');
  });
});
