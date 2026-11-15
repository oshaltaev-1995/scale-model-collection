import { DOCUMENT, Location } from '@angular/common';
import { Component, effect, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

import { AuthService } from '../core/auth.service';
import { LocaleService } from '../core/locale.service';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { ThemeSelector } from '../ui/theme-selector';
import { DemoStateStore } from './demo-state';

@Component({
  imports: [DialogFocusDirective, RouterLink, RouterLinkActive, RouterOutlet, ThemeSelector],
  selector: 'app-demo-shell',
  templateUrl: './demo-shell.html',
  styleUrl: './demo-shell.scss',
})
export class DemoShell {
  protected readonly store = inject(DemoStateStore);
  protected readonly locale = inject(LocaleService);
  protected readonly auth = inject(AuthService);
  protected readonly confirming = signal(false);
  protected readonly resetting = signal(false);
  protected readonly resetFailed = signal(false);
  private readonly document = inject(DOCUMENT);
  private readonly location = inject(Location);
  private revision = this.store.externalRevision();

  constructor() {
    effect(() => {
      const next = this.store.externalRevision();
      if (next === this.revision) return;
      this.revision = next;
      this.document.defaultView?.location.reload();
    });
  }

  protected async resetDemo(): Promise<void> {
    if (this.resetting()) return;
    this.resetting.set(true);
    this.resetFailed.set(false);
    try {
      await this.store.reset();
      this.document.defaultView?.location.replace(
        this.location.prepareExternalUrl('/demo/collections'),
      );
    } catch {
      this.resetting.set(false);
      this.resetFailed.set(true);
    }
  }

  protected refreshDemo(): void {
    this.document.defaultView?.location.reload();
  }

  protected closePreferences(preferences: HTMLDetailsElement, event: Event): void {
    if (!preferences.open) return;
    event.stopPropagation();
    preferences.open = false;
    preferences.querySelector('summary')?.focus();
  }

  protected closeReset(): void {
    if (!this.resetting()) this.confirming.set(false);
  }
}
