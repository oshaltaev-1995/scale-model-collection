import {
  afterRenderEffect,
  Component,
  computed,
  ElementRef,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { openUrl } from '@tauri-apps/plugin-opener';
import { AccountPasswordField } from '../account/password-field';
import { CollectionSync } from '../core/collection-sync.service';
import { LocaleService } from '../core/locale.service';
import { NativeAccountService } from '../core/native-account.service';
import { NativeConnection } from '../core/native-connection';
import { DesktopWorkspace } from '../desktop/workspace';
import { MOBILE_WORKSPACE } from './mobile-mode';
import { RevealNotice } from './reveal-notice';

type Destination = 'account' | 'register' | 'recover' | 'delete' | 'contacts';

@Component({
  imports: [RouterLink, RevealNotice, ReactiveFormsModule, AccountPasswordField],
  templateUrl: './mobile-account.html',
  styleUrl: './mobile-account.scss',
})
export class MobileAccount {
  private readonly firstConflict = viewChild<ElementRef<HTMLFieldSetElement>>('conflictRow');

  constructor() {
    // Only the first unresolved model should scroll into view, even when several changed.
    afterRenderEffect(() =>
      this.firstConflict()?.nativeElement.scrollIntoView?.({
        block: 'nearest',
        inline: 'nearest',
        behavior: 'instant',
      }),
    );
  }

  private readonly locale = inject(LocaleService);
  private readonly workspace = inject(DesktopWorkspace);
  protected readonly mobile = inject(MOBILE_WORKSPACE);
  protected readonly account = inject(NativeAccountService);
  protected readonly connection = inject(NativeConnection);
  protected readonly sync = inject(CollectionSync);
  protected readonly current = computed(
    () => this.workspace.libraries().find((row) => row.id === this.workspace.active())?.name,
  );
  protected readonly email = new FormControl('', {
    nonNullable: true,
    validators: [Validators.email, Validators.required],
  });
  protected readonly password = new FormControl('', {
    nonNullable: true,
    validators: Validators.required,
  });
  protected readonly pending = signal(false);
  protected readonly error = signal('');
  protected readonly busy = computed(
    () => this.pending() || this.connection.restoring() || this.connection.busy(),
  );
  protected readonly blocked = computed(() => this.busy() || this.sync.status() === 'syncing');

  protected formatTime(value: string | null) {
    if (!value || !Number.isFinite(Date.parse(value))) return '';
    return new Intl.DateTimeFormat(this.locale.current, {
      dateStyle: 'medium',
      timeStyle: 'short',
    }).format(new Date(value));
  }

  protected async login() {
    if (this.busy()) return;
    this.email.setValue(this.email.value.trim());
    if (this.email.invalid || this.password.invalid) {
      this.error.set('invalid');
      return;
    }
    await this.attempt(async () => {
      try {
        await this.connection.login(this.email.value, this.password.value);
        this.email.reset();
      } finally {
        this.password.reset();
      }
    });
  }

  protected async attempt(action: () => Promise<unknown>) {
    if (this.busy()) return;
    this.error.set('');
    this.pending.set(true);
    try {
      await action();
    } catch (error) {
      const code = error && typeof error === 'object' && 'code' in error ? error.code : null;
      this.error.set(typeof code === 'string' && code ? code : 'failed');
    } finally {
      this.pending.set(false);
    }
  }

  protected async logout() {
    await this.attempt(() => this.connection.logout());
  }

  protected async toggle() {
    if (this.blocked()) return;
    await this.attempt(() => (this.sync.enabled() ? this.sync.disable() : this.sync.enable()));
  }

  protected async refresh() {
    await this.attempt(() => this.connection.restore());
  }

  protected async open(destination: Destination) {
    if (this.busy()) return;
    if (!navigator.onLine) {
      this.error.set('NATIVE_OFFLINE');
      return;
    }
    const route =
      destination === 'recover'
        ? 'forgot-password'
        : destination === 'delete'
          ? 'account'
          : destination;
    const url = new URL('/' + this.locale.current + '/' + route, 'https://omaverstas.com');
    if (destination === 'delete') url.hash = 'account-settings-title';
    await this.attempt(() => (this.mobile ? openUrl(url.href, 'inAppBrowser') : openUrl(url.href)));
  }
}
