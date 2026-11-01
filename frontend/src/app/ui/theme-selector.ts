import { Component, computed, inject, input } from '@angular/core';

import { ThemePreference, ThemeService } from '../core/theme.service';

@Component({
  selector: 'app-theme-selector',
  styleUrl: './theme-selector.scss',
  templateUrl: './theme-selector.html',
})
export class ThemeSelector {
  protected readonly theme = inject(ThemeService);
  readonly compact = input(false);
  readonly iconOnly = input(false);
  protected readonly accessibleLabel = computed(() => {
    switch (this.theme.preference()) {
      case 'light':
        return $localize`:@@themeAppearanceLight:Appearance: Light`;
      case 'dark':
        return $localize`:@@themeAppearanceDark:Appearance: Dark`;
      default:
        return $localize`:@@themeAppearanceSystem:Appearance: System`;
    }
  });

  protected selectTheme(event: Event): void {
    this.theme.setPreference((event.target as HTMLSelectElement).value as ThemePreference);
  }
}
