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

  afterEach(() => vi.restoreAllMocks());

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
