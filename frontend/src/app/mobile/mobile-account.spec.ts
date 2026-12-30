import { ApplicationRef, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { openUrl } from '@tauri-apps/plugin-opener';
import { vi } from 'vitest';
import { CollectionSync, type SyncStatus } from '../core/collection-sync.service';
import { LocaleService } from '../core/locale.service';
import { NativeAccountService } from '../core/native-account.service';
import { NativeConnection } from '../core/native-connection';
import { DesktopWorkspace } from '../desktop/workspace';
import { MOBILE_WORKSPACE } from './mobile-mode';
import { MobileAccount } from './mobile-account';

vi.mock('@tauri-apps/plugin-opener', () => ({ openUrl: vi.fn() }));

describe('Optional native account', () => {
  function render(current = 'ru', mobile = true) {
    const sample = { email: 'collector@example.test', default_collection_name: 'My models' };
    const user = signal<typeof sample | null>(null);
    const auth = {
      user,
      login: vi.fn(async () => user.set(sample)),
      logout: vi.fn(async () => user.set(null)),
      restore: vi.fn(async () => user.set(sample)),
    };
    const sync = {
      enabled: signal(false),
      imported: signal(false),
      expired: signal(false),
      status: signal<SyncStatus>('idle'),
      conflicts: signal<
        { id: string; name: string; localTime: string | null; remoteTime: string | null }[]
      >([]),
      lastSync: signal<string | null>(null),
      errorCode: signal<string | null>(null),
      start: vi.fn(),
      enable: vi.fn(async () => sync.enabled.set(true)),
      disable: vi.fn(async () => sync.enabled.set(false)),
      sync: vi.fn(),
      resolve: vi.fn(),
      beforeLogout: vi.fn(),
    };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: LocaleService, useValue: { current } },
        { provide: MOBILE_WORKSPACE, useValue: mobile },
        {
          provide: DesktopWorkspace,
          useValue: {
            active: () => 'device',
            libraries: () => [{ id: 'device', name: 'Private' }],
          },
        },
        { provide: NativeAccountService, useValue: auth },
        { provide: CollectionSync, useValue: sync },
        NativeConnection,
      ],
    });
    const fixture = TestBed.createComponent(MobileAccount);
    fixture.detectChanges();
    const page: HTMLElement = fixture.nativeElement;
    const click = async (target: string) => {
      page.querySelector<HTMLElement>(target)!.click();
      await fixture.whenStable();
    };
    const fill = (selector: string, value: string) => {
      const field = page.querySelector<HTMLInputElement>(selector)!;
      field.value = value;
      field.dispatchEvent(new Event('input'));
    };
    const submit = async () => {
      fill('#native-email', 'collector@example.test');
      fill('#native-password', 'test-only');
      await click('form .primary');
    };
    return {
      fixture,
      page,
      click,
      submit,
      auth,
      sync,
      connection: TestBed.inject(NativeConnection),
    };
  }

  afterEach(() => {
    vi.restoreAllMocks();
    vi.mocked(openUrl).mockReset();
  });

  it.each(['ru', 'en'])(
    'hands only locale and the chosen route to the browser sheet (%s)',
    async (locale) => {
      const { click, page } = render(locale);
      const base = 'https://omaverstas.com/' + locale + '/';
      expect(page.querySelector('iframe')).toBeNull();
      expect(openUrl).not.toHaveBeenCalled();
      await click('.account-open');
      await click('.auth-links button:first-child');
      await click('.auth-links button:last-child');
      await click('summary');
      expect(openUrl).toHaveBeenCalledTimes(3);
      await click('details button');
      expect(vi.mocked(openUrl).mock.calls).toEqual([
        [base + 'account', 'inAppBrowser'],
        [base + 'forgot-password', 'inAppBrowser'],
        [base + 'register', 'inAppBrowser'],
        [base + 'account#account-settings-title', 'inAppBrowser'],
      ]);
    },
  );

  it.each(['ru', 'en'] as const)(
    'opens support only on request after a disabled %s login',
    async (locale) => {
      const { auth, page, click, submit } = render(locale);
      auth.login.mockRejectedValueOnce({
        code: 'AUTH_ACCOUNT_DISABLED',
        detail: 'internal reason',
      });
      await submit();
      expect(page.textContent).not.toContain('internal reason');
      expect(page.querySelector<HTMLInputElement>('#native-password')?.value).toBe('');
      expect(openUrl).not.toHaveBeenCalled();
      await click('.review-contact');
      expect(openUrl).toHaveBeenCalledExactlyOnceWith(
        `https://omaverstas.com/${locale}/contacts`,
        'inAppBrowser',
      );
    },
  );

  it('uses the system browser and collection back link on desktop', async () => {
    const { click, page } = render('en', false);
    await click('.account-open');
    expect(openUrl).toHaveBeenCalledWith('https://omaverstas.com/en/account');
    expect(page.querySelector('.back')?.getAttribute('href')).toBe('/collections');
  });

  it('keeps local tools available offline, reports failure and permits a retry', async () => {
    const online = vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
    const { click, page } = render();
    await click('.account-open');
    expect(openUrl).not.toHaveBeenCalled();
    expect(page.querySelector('[role=alert]')?.textContent).toContain('internet');
    expect(page.querySelector('a[href="/library"]')).toBeTruthy();
    online.mockReturnValue(true);
    vi.mocked(openUrl).mockRejectedValueOnce(new Error('Unavailable'));
    await click('.account-open');
    expect(page.querySelector('[role=alert]')?.textContent).toContain('try again');
    await click('.account-open');
    expect(page.querySelector('[role=alert]')).toBeNull();
  });

  it('requires explicit sync after login and stops before sign-out', async () => {
    const { auth, sync, click, page, submit } = render();
    await submit();
    expect(auth.login).toHaveBeenCalledTimes(1);
    expect(page.textContent).toContain('collector@example.test');
    expect(page.querySelector('input')).toBeNull();
    expect(sync.start).toHaveBeenCalledOnce();
    expect(sync.enable).not.toHaveBeenCalled();
    expect(openUrl).not.toHaveBeenCalled();
    expect(page.textContent).toContain('Only you can see new models');
    expect(page.textContent).not.toContain('imported from a ZIP');
    sync.imported.set(true);
    await TestBed.inject(ApplicationRef).whenStable();
    expect(page.textContent).toContain('imported from a ZIP');
    await click('.enable');
    await click('.actions .primary');
    expect(sync.sync).toHaveBeenCalledOnce();
    await click('.pause');
    expect(sync.disable).toHaveBeenCalledOnce();
    await click('.logout');
    expect(sync.beforeLogout).toHaveBeenCalledBefore(auth.logout);
    expect(page.querySelector('input[type=password]')).toBeTruthy();
  });

  it('clears password, keeps email and never renders raw failure details', async () => {
    const { auth, sync, click, page, submit } = render();
    await click('form .primary');
    expect(auth.login).not.toHaveBeenCalled();
    auth.login.mockRejectedValueOnce({ code: 'AUTH_INVALID_CREDENTIALS', detail: 'private error' });
    await submit();
    expect(page.textContent).not.toContain('private error');
    expect(page.querySelector<HTMLInputElement>('input[type=password]')!.value).toBe('');
    expect(page.querySelector<HTMLInputElement>('#native-email')!.value).toBe(
      'collector@example.test',
    );
    expect(sync.start).not.toHaveBeenCalled();
    await submit();
    expect(page.querySelector('[role=alert]')).toBeNull();
  });

  it('provides local logout on a failed cold start and keeps the sign-in form hidden until resolved', async () => {
    const { auth, page, connection, click, fixture } = render();
    auth.restore.mockRejectedValueOnce({ code: 'NATIVE_OFFLINE' });
    await connection.restore();
    await fixture.whenStable();
    expect(page.querySelector('form')).toBeNull();
    await click('.logout');
    expect(auth.logout).toHaveBeenCalledOnce();
    expect(page.querySelector('form')).toBeTruthy();
  });

  it('distinguishes unavailable local credentials from being offline', async () => {
    const { auth, connection, page, fixture, click } = render();
    auth.restore.mockRejectedValueOnce({ code: 'NATIVE_STORAGE' });
    await connection.restore();
    await fixture.whenStable();
    expect(page.textContent).toContain('secure storage');
    expect(page.textContent).not.toContain('Try again when you are online');
    await click('.actions .primary');
    expect(page.textContent).not.toContain('secure storage');
  });

  it('does not silently enable sync when the connection is restored', async () => {
    const { auth, sync, connection, fixture } = render();
    auth.restore.mockRejectedValueOnce({ code: 'NATIVE_OFFLINE' });
    await connection.restore();
    window.dispatchEvent(new Event('online'));
    await fixture.whenStable();
    expect(auth.restore).toHaveBeenCalledTimes(2);
    expect(sync.start).toHaveBeenCalledOnce();
    expect(sync.enable).not.toHaveBeenCalled();
  });

  it('lets the user select one side of a conflict for the named model only', async () => {
    const { page, submit, click, sync, fixture } = render();
    await submit();
    sync.enabled.set(true);
    sync.status.set('conflict');
    sync.conflicts.set([
      { name: 'RAF 2203', id: '42', localTime: '2026-12-30T00:01:00Z', remoteTime: null },
    ]);
    await fixture.whenStable();
    expect(page.querySelector('legend')?.textContent).toBe('RAF 2203');
    expect(page.querySelectorAll('.choice')).toHaveLength(2);
    expect(sync.resolve).not.toHaveBeenCalled();
    await click('.choice');
    expect(sync.resolve).toHaveBeenCalledWith('42', 'local');
  });

  it.each(['other-account', 'other-collection'] as const)(
    'blocks manual upload for %s',
    async (state) => {
      const { sync, page, submit, fixture } = render();
      await submit();
      sync.status.set(state);
      await fixture.whenStable();
      expect(page.querySelector('.enable')).toBeNull();
      expect(page.querySelector('[role=alert]')).toBeTruthy();
      expect(page.querySelector('a[href="/library"]')).toBeTruthy();
    },
  );

  it('attempts logout even if local metadata could not be updated', async () => {
    const { auth, sync, submit, click } = render();
    await submit();
    sync.beforeLogout.mockRejectedValueOnce(new Error('quota'));
    await click('.logout');
    expect(auth.logout).toHaveBeenCalledOnce();
  });
});
