import { TestBed } from '@angular/core/testing';
import { vi } from 'vitest';

import { THEME_STORAGE_KEY, ThemeService } from './theme.service';

describe('ThemeService', () => {
  let dark = false;
  let mediaListener: ((event: MediaQueryListEvent) => void) | undefined;

  beforeEach(() => {
    localStorage.clear();
    dark = false;
    mediaListener = undefined;
    vi.stubGlobal(
      'matchMedia',
      vi.fn(() => ({
        matches: dark,
        media: '(prefers-color-scheme: dark)',
        onchange: null,
        addEventListener: (_name: string, listener: (event: MediaQueryListEvent) => void) => {
          mediaListener = listener;
        },
        removeEventListener: vi.fn(),
        addListener: vi.fn(),
        removeListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    );
    document.head.innerHTML = '<meta name="theme-color" content="#f7f4ed">';
    delete document.documentElement.dataset['theme'];
    document.documentElement.removeAttribute('style');
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    TestBed.resetTestingModule();
  });

  function service(systemDark = false): ThemeService {
    dark = systemDark;
    TestBed.configureTestingModule({});
    return TestBed.inject(ThemeService);
  }

  it('defaults safely to the live system preference', () => {
    const lightTheme = service(false);
    expect(lightTheme.preference()).toBe('system');
    expect(lightTheme.effective()).toBe('light');
    expect(document.documentElement.dataset['theme']).toBe('light');
  });

  it('uses system dark when no preference is saved', () => {
    const theme = service(true);
    expect(theme.effective()).toBe('dark');
    expect(document.documentElement.style.colorScheme).toBe('dark');
    expect(document.querySelector('meta[name="theme-color"]')?.getAttribute('content')).toBe(
      '#0c211d',
    );
  });

  it('honours explicit light and dark independently of the operating system', () => {
    localStorage.setItem(THEME_STORAGE_KEY, 'light');
    const lightTheme = service(true);
    expect(lightTheme.effective()).toBe('light');

    TestBed.resetTestingModule();
    localStorage.setItem(THEME_STORAGE_KEY, 'dark');
    dark = false;
    const darkTheme = TestBed.inject(ThemeService);
    expect(darkTheme.effective()).toBe('dark');
  });

  it('responds to OS changes only while System is selected', () => {
    const theme = service(false);
    mediaListener?.({ matches: true } as MediaQueryListEvent);
    expect(theme.effective()).toBe('dark');

    theme.setPreference('light');
    mediaListener?.({ matches: false } as MediaQueryListEvent);
    mediaListener?.({ matches: true } as MediaQueryListEvent);
    expect(theme.effective()).toBe('light');
  });

  it('persists a valid preference and recovers invalid storage as System', () => {
    const theme = service();
    theme.setPreference('dark');
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark');

    TestBed.resetTestingModule();
    localStorage.setItem(THEME_STORAGE_KEY, 'sepia');
    const recovered = TestBed.inject(ThemeService);
    expect(recovered.preference()).toBe('system');
  });
});
