import { Component, inject, signal } from '@angular/core';
import { getVersion } from '@tauri-apps/api/app';
import { RouterLink } from '@angular/router';
import { LocaleService } from '../core/locale.service';
import { ThemeService } from '../core/theme.service';
import { NativeRuntimeService } from '../core/native-runtime.service';
import { TELEGRAM_CHANNEL_HANDLE, TELEGRAM_CHANNEL_URL } from '../core/project-links';
import { DesktopWorkspace } from '../desktop/workspace';
import { RevealNotice } from './reveal-notice';

@Component({
  imports: [RouterLink, RevealNotice],
  templateUrl: './settings-page.html',
})
export class MobileSettings {
  protected readonly locale = inject(LocaleService);
  protected readonly theme = inject(ThemeService);
  private readonly runtime = inject(NativeRuntimeService);
  protected readonly workspace = inject(DesktopWorkspace);
  protected readonly telegramHandle = TELEGRAM_CHANNEL_HANDLE;
  protected readonly failed = signal(false);
  protected readonly mailFailed = signal(false);
  protected readonly version = signal('');
  protected readonly support = 'support@omaverstas.com';
  protected readonly used = signal<number | null>(null);
  protected readonly persistent = signal<boolean | null | undefined>(undefined);
  protected readonly modes = [
    { key: 'system', name: $localize`:@@themeSystem:System` },
    { key: 'light', name: $localize`:@@themeLight:Light` },
    { key: 'dark', name: $localize`:@@themeDark:Dark` },
  ] as const;
  constructor() {
    void getVersion()
      .then((value) => this.version.set(value))
      .catch(() => undefined);
    void this.workspace.storage
      .storageEstimate()
      .then((estimate) => {
        if (estimate?.usage !== undefined) this.used.set(Math.ceil(estimate.usage / 1048576));
      })
      .catch(() => undefined);
    void navigator.storage
      ?.persisted?.()
      .then((enabled) => this.persistent.set(enabled))
      .catch(() => undefined);
  }
  protected async persist() {
    try {
      this.persistent.set((await this.workspace.storage.requestPersistentStorage()) || null);
    } catch {
      this.persistent.set(null);
    }
  }
  protected async writeToSupport() {
    this.mailFailed.set(false);
    try {
      this.mailFailed.set(!(await this.runtime.openExternal('mailto:' + this.support)));
    } catch {
      this.mailFailed.set(true);
    }
  }
  protected async link(path: 'privacy-policy' | 'contacts' | 'terms' | 'telegram') {
    const url =
      path === 'telegram'
        ? TELEGRAM_CHANNEL_URL
        : 'https://omaverstas.com/' + this.locale.current + '/' + path;
    this.failed.set(false);
    try {
      this.failed.set(!(await this.runtime.openExternal(url)));
    } catch {
      this.failed.set(true);
    }
  }
}
