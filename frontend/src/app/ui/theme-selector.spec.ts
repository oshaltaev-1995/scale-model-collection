import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { vi } from 'vitest';

import { ThemeService } from '../core/theme.service';
import { ThemeSelector } from './theme-selector';

describe('ThemeSelector', () => {
  it('exposes all three preferences and delegates an explicit choice', () => {
    const preference = signal<'system' | 'light' | 'dark'>('system');
    const setPreference = vi.fn((value: 'system' | 'light' | 'dark') => preference.set(value));
    const fixture = TestBed.configureTestingModule({
      imports: [ThemeSelector],
      providers: [
        {
          provide: ThemeService,
          useValue: { preference, setPreference },
        },
      ],
    }).createComponent(ThemeSelector);
    fixture.detectChanges();

    const buttons = [...fixture.nativeElement.querySelectorAll('button')] as HTMLButtonElement[];
    expect(buttons.map((button) => button.getAttribute('data-theme-choice'))).toEqual([
      'light',
      'dark',
      'system',
    ]);
    expect(buttons.map((button) => button.getAttribute('aria-label'))).toEqual([
      'Light',
      'Dark',
      'System',
    ]);
    expect(buttons[2].getAttribute('aria-pressed')).toBe('true');

    buttons[1].click();
    fixture.detectChanges();
    expect(setPreference).toHaveBeenCalledWith('dark');
    expect(fixture.nativeElement.querySelector('[data-theme-icon="dark"]')).not.toBeNull();
    expect(buttons[1].getAttribute('aria-pressed')).toBe('true');
    expect(buttons[2].getAttribute('aria-pressed')).toBe('false');
  });

  it('keeps all explicit choices labelled and keyboard reachable in icon-only mode', () => {
    const fixture = TestBed.configureTestingModule({
      imports: [ThemeSelector],
      providers: [
        {
          provide: ThemeService,
          useValue: { preference: () => 'system', setPreference: vi.fn() },
        },
      ],
    }).createComponent(ThemeSelector);
    fixture.componentRef.setInput('compact', true);
    fixture.componentRef.setInput('iconOnly', true);
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('.theme-selector.icon-only')).not.toBeNull();
    const buttons = [...fixture.nativeElement.querySelectorAll('button')] as HTMLButtonElement[];
    expect(buttons).toHaveLength(3);
    for (const button of buttons) {
      expect(button.tabIndex).toBe(0);
      expect(button.getAttribute('aria-label')).toBeTruthy();
      expect(button.querySelector('svg')?.getAttribute('aria-hidden')).toBe('true');
    }
  });
});
