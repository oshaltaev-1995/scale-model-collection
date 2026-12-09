import { Component, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';

import { AuthService } from '../core/auth.service';
import { AppLocale, LocaleService } from '../core/locale.service';
import { DialogFocusDirective } from './dialog-focus.directive';

@Component({
  selector: 'app-public-shell',
  imports: [RouterLink, RouterLinkActive, DialogFocusDirective],
  templateUrl: './public-shell.html',
  styleUrl: './public-shell.scss',
})
export class PublicShell {
  protected readonly auth = inject(AuthService);
  protected readonly locale = inject(LocaleService);
  protected readonly menuOpen = signal(false);

  protected changeLocale(event: Event, locale: AppLocale): void {
    this.locale.switch(event, locale, Boolean(this.auth.user()));
  }
}
