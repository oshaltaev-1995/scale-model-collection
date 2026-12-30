import { DOCUMENT, isPlatformBrowser } from '@angular/common';
import {
  computed,
  DestroyRef,
  effect,
  inject,
  Injectable,
  PLATFORM_ID,
  signal,
} from '@angular/core';

export type ThemePreference = 'system' | 'light' | 'dark';
export type EffectiveTheme = 'light' | 'dark';

export const THEME_STORAGE_KEY = 'oma-verstas.theme';

@Injectable({ providedIn: 'root' })
export class ThemeService {
  private readonly document = inject(DOCUMENT);
  private readonly destroyRef = inject(DestroyRef);
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));
  private readonly mediaQuery =
    this.isBrowser && typeof globalThis.matchMedia === 'function'
      ? globalThis.matchMedia('(prefers-color-scheme: dark)')
      : null;
  private readonly systemDark = signal(this.mediaQuery?.matches ?? false);
  private readonly mediaListener = (event: MediaQueryListEvent): void => {
    this.systemDark.set(event.matches);
  };

  readonly preference = signal<ThemePreference>(this.readPreference());
  readonly effective = computed<EffectiveTheme>(() => {
    const preference = this.preference();
    return preference === 'system' ? (this.systemDark() ? 'dark' : 'light') : preference;
  });

  constructor() {
    this.mediaQuery?.addEventListener('change', this.mediaListener);
    this.destroyRef.onDestroy(() =>
      this.mediaQuery?.removeEventListener('change', this.mediaListener),
    );
    this.applyTheme(this.effective());
    effect(() => this.applyTheme(this.effective()));
  }

  setPreference(preference: ThemePreference): void {
    if (!this.isPreference(preference)) preference = 'system';
    this.preference.set(preference);
    if (!this.isBrowser) return;
    try {
      globalThis.localStorage.setItem(THEME_STORAGE_KEY, preference);
    } catch {
      // A blocked storage API must not prevent an accessible in-memory theme choice.
    }
  }

  private readPreference(): ThemePreference {
    if (!this.isBrowser) return 'system';
    try {
      const stored = globalThis.localStorage.getItem(THEME_STORAGE_KEY);
      return this.isPreference(stored) ? stored : 'system';
    } catch {
      return 'system';
    }
  }

  private isPreference(value: unknown): value is ThemePreference {
    return value === 'system' || value === 'light' || value === 'dark';
  }

  private applyTheme(theme: EffectiveTheme): void {
    const root = this.document.documentElement;
    root.dataset['theme'] = theme;
    root.style.colorScheme = theme;
    this.document
      .querySelector<HTMLMetaElement>('meta[name="theme-color"]')
      ?.setAttribute(
        'content',
        root.classList.contains('oma-handheld')
          ? '#192431'
          : theme === 'dark'
            ? '#0c211d'
            : '#f7f4ed',
      );
  }
}
