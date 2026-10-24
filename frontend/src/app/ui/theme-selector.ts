import { Component, inject, input } from '@angular/core';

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

  protected selectTheme(event: Event): void {
    this.theme.setPreference((event.target as HTMLSelectElement).value as ThemePreference);
  }
}
