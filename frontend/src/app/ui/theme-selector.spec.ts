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

    const select = fixture.nativeElement.querySelector('select') as HTMLSelectElement;
    expect(fixture.nativeElement.querySelector('[data-theme-icon="system"]')).not.toBeNull();
    expect(select.getAttribute('aria-label')).toBe('Appearance: System');
    expect([...select.options].map((option) => option.value)).toEqual(['system', 'light', 'dark']);

    select.value = 'dark';
    select.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    expect(setPreference).toHaveBeenCalledWith('dark');
    expect(fixture.nativeElement.querySelector('[data-theme-icon="dark"]')).not.toBeNull();
    expect(select.getAttribute('aria-label')).toBe('Appearance: Dark');
  });

  it('uses the select itself as an accessible circular touch target in icon-only mode', () => {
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
    expect(fixture.nativeElement.querySelector('select')?.getAttribute('aria-label')).toBe(
      'Appearance: System',
    );
  });
});
