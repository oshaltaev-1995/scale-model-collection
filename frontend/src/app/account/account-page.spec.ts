import { ViewportScroller } from '@angular/common';
import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import {
  ActivatedRoute,
  convertToParamMap,
  ParamMap,
  provideRouter,
  Router,
} from '@angular/router';
import { of, Subject, throwError } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { ReleaseFeatures } from '../core/release-features';
import { AccountApiService, AccountDeletionReceipt, AccountProfile } from './account-api.service';
import { AccountPage } from './account-page';

const profile: AccountProfile = {
  account_name: 'Private name',
  email: 'owner@example.test',
  pending_email: null,
};
const legalCurrent = {
  terms_accepted: true,
  privacy_policy_acknowledged: true,
  terms_version: '2026-11-17',
  privacy_policy_version: '2026-11-17',
};

describe('AccountPage', () => {
  let fixture: ComponentFixture<AccountPage>;
  let root: HTMLElement;
  let release: { exchangeEnabled: boolean };
  let api: {
    profile: ReturnType<typeof vi.fn>;
    saveName: ReturnType<typeof vi.fn>;
    requestEmail: ReturnType<typeof vi.fn>;
    changePassword: ReturnType<typeof vi.fn>;
    requestDeletion: ReturnType<typeof vi.fn>;
    favouritesCount: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
  };
  let auth: {
    user: ReturnType<typeof signal<{ id: string; email: string } | null>>;
    legalAcceptanceStatus: ReturnType<typeof vi.fn>;
    acceptCurrentLegalDocuments: ReturnType<typeof vi.fn>;
    handleError: ReturnType<typeof vi.fn>;
    logout: ReturnType<typeof vi.fn>;
    logoutAll: ReturnType<typeof vi.fn>;
  };
  beforeEach(async () => {
    release = { exchangeEnabled: false };
    api = {
      profile: vi.fn(() => of(profile)),
      saveName: vi.fn((name: string | null) => of({ ...profile, account_name: name })),
      requestEmail: vi.fn(() => of({ code: 'ACCOUNT_EMAIL_CHANGE_REQUESTED' })),
      changePassword: vi.fn(() => of({ code: 'ACCOUNT_PASSWORD_CHANGED' })),
      requestDeletion: vi.fn(),
      favouritesCount: vi.fn(() => of(7)),
      errorMessage: vi.fn(() => 'Unavailable'),
    };
    auth = {
      user: signal<{ id: string; email: string } | null>({ id: 'viewer-a', email: profile.email }),
      legalAcceptanceStatus: vi.fn(() => of(legalCurrent)),
      acceptCurrentLegalDocuments: vi.fn(() => of(legalCurrent)),
      handleError: vi.fn(() => 'Unavailable'),
      logout: vi.fn(() => of({ code: 'AUTH_LOGGED_OUT' })),
      logoutAll: vi.fn(() => of({ code: 'AUTH_LOGGED_OUT' })),
    };
    await TestBed.configureTestingModule({
      imports: [AccountPage],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: auth },
        { provide: AccountApiService, useValue: api },
        { provide: ReleaseFeatures, useValue: release },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: convertToParamMap({}) } },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(AccountPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    root = fixture.nativeElement;
  });
  function input(id: string, value: string): void {
    const field = root.querySelector<HTMLInputElement>('#' + id)!;
    field.value = value;
    field.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();
  }
  function submit(selector: string): void {
    root
      .querySelector(selector)!
      .dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    fixture.detectChanges();
  }
  function deletionButton(): HTMLButtonElement {
    return root.querySelector<HTMLButtonElement>('.account-settings .danger-outline')!;
  }
  async function decideLeave(choice: 'Stay' | 'Leave without saving'): Promise<void> {
    fixture.detectChanges();
    const dialog = root.querySelector('[role="alertdialog"]')!;
    expect(dialog).not.toBeNull();
    [...dialog.querySelectorAll<HTMLButtonElement>('button')]
      .find((button) => button.textContent?.trim() === choice)!
      .click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  }
  function expectUnloadProtected(expected: boolean): void {
    const event = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(event);
    expect(event.defaultPrevented).toBe(expected);
  }
  it('keeps the settings anchor visible after the profile and terms load without opening deletion', async () => {
    fixture.destroy();
    const profileRequest = new Subject<AccountProfile>();
    const legalRequest = new Subject<typeof legalCurrent>();
    api.profile.mockReturnValue(profileRequest);
    auth.legalAcceptanceStatus.mockReturnValue(legalRequest);
    TestBed.inject(ActivatedRoute).snapshot.fragment = 'account-settings-title';
    const scroll = vi
      .spyOn(TestBed.inject(ViewportScroller), 'scrollToAnchor')
      .mockReturnValue(undefined);
    fixture = TestBed.createComponent(AccountPage);
    fixture.detectChanges();
    profileRequest.next(profile);
    profileRequest.complete();
    fixture.detectChanges();
    expect(scroll).not.toHaveBeenCalled();
    legalRequest.next(legalCurrent);
    legalRequest.complete();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(scroll).toHaveBeenCalledExactlyOnceWith('account-settings-title');
    expect(fixture.nativeElement.querySelector('.account-modal')).toBeNull();
    expect(api.requestDeletion).not.toHaveBeenCalled();
  });

  it('registers account drafts for explicit locale decisions and suppresses only one approved unload', async () => {
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    input('account-name', 'Keep private locale draft');
    const pending = navigation.request();
    await decideLeave('Stay');
    expect(await pending).toBe(false);
    expect(root.querySelector<HTMLInputElement>('#account-name')?.value).toBe(
      'Keep private locale draft',
    );
    expectUnloadProtected(true);
    const leave = navigation.request();
    await decideLeave('Leave without saving');
    expect(await leave).toBe(true);
    expect(root.querySelector('.account-page')?.hasAttribute('inert')).toBe(true);
    expect(navigation.armUnload()).toBe(true);
    expectUnloadProtected(false);
    expectUnloadProtected(true);
    expect(api.saveName).not.toHaveBeenCalled();
    navigation.cancel();
  });
  it('keeps unsent legal checkbox choices when staying on the current language', async () => {
    fixture.destroy();
    auth.legalAcceptanceStatus.mockReturnValue(
      of({ ...legalCurrent, terms_accepted: false, privacy_policy_acknowledged: false }),
    );
    fixture = TestBed.createComponent(AccountPage);
    fixture.detectChanges();
    root = fixture.nativeElement;
    const choices = root.querySelectorAll<HTMLInputElement>('.legal-panel input[type="checkbox"]');
    choices[0].click();
    fixture.detectChanges();
    const pending = TestBed.inject(PendingLocaleNavigationService).request();
    await decideLeave('Stay');
    expect(await pending).toBe(false);
    expect(choices[0].checked).toBe(true);
    expect(choices[1].checked).toBe(false);
    expect(auth.acceptCurrentLegalDocuments).not.toHaveBeenCalled();
  });
  it('renders actual private details and saved count without a permanent accepted-legal card', () => {
    expect(root.querySelector<HTMLInputElement>('#account-name')?.value).toBe('Private name');
    expect(root.querySelector<HTMLInputElement>('#account-email')?.value).toBe(profile.email);
    expect(root.querySelector('.favourites-stripe')?.textContent).toContain('7 saved models');
    expect(root.querySelector('.legal-panel')).toBeNull();
    expect(root.querySelectorAll('.settings-line')).toHaveLength(2);
    expect(root.querySelector('a[href="/wishlist"]')).not.toBeNull();
  });
  it('cancels draft details without mutation and saves only the private name when email is unchanged', () => {
    input('account-name', 'Draft name');
    root.querySelector<HTMLButtonElement>('.personal-panel button.secondary')!.click();
    fixture.detectChanges();
    expect(root.querySelector<HTMLInputElement>('#account-name')?.value).toBe('Private name');
    expect(api.saveName).not.toHaveBeenCalled();
    input('account-name', 'Updated name');
    submit('.personal-panel form');
    expect(api.saveName).toHaveBeenCalledWith('Updated name');
    expect(api.requestEmail).not.toHaveBeenCalled();
    expect(root.querySelector('[role="status"]')?.textContent).toContain('saved');
  });
  it.each([
    ['account-email', 'not-an-email', 'corrected@example.test'],
    ['account-name', 'x'.repeat(101), 'Corrected private name'],
  ])(
    'associates the visible validation message with invalid %s until corrected',
    (id, invalid, valid) => {
      const field = root.querySelector<HTMLInputElement>('#' + id)!;
      input(id, invalid);
      expect(root.querySelector('#account-details-error')).toBeNull();
      field.dispatchEvent(new Event('blur'));
      fixture.detectChanges();
      expect(root.querySelector('#account-details-error')?.textContent).toContain(
        'Enter a valid email address',
      );
      expect(field.getAttribute('aria-invalid')).toBe('true');
      expect(field.getAttribute('aria-describedby')).toBe('account-details-error');
      input(id, valid);
      expect(root.querySelector('#account-details-error')).toBeNull();
      expect(field.getAttribute('aria-invalid')).toBeNull();
      expect(field.getAttribute('aria-describedby')).toBeNull();
      expect(api.saveName).not.toHaveBeenCalled();
      expect(api.requestEmail).not.toHaveBeenCalled();
    },
  );
  it.each(['account-name', 'account-email'])(
    'preserves an unsaved %s draft and focus when the administrator stays',
    async (id) => {
      const draft = id === 'account-name' ? 'Unsaved private name' : 'unsaved@example.test';
      input(id, draft);
      const field = root.querySelector<HTMLInputElement>('#' + id)!;
      field.focus();
      const pending = fixture.componentInstance.canDeactivate();
      fixture.detectChanges();
      expect(fixture.componentInstance.hasUnsavedChanges()).toBe(true);
      expect(root.querySelector('.account-page')?.hasAttribute('inert')).toBe(true);
      expectUnloadProtected(true);
      await decideLeave('Stay');
      expect(await pending).toBe(false);
      expect(field.value).toBe(draft);
      expect(document.activeElement).toBe(field);
      expect(root.querySelector('.account-page')?.hasAttribute('inert')).toBe(false);
      expect(api.saveName).not.toHaveBeenCalled();
      expect(api.requestEmail).not.toHaveBeenCalled();
    },
  );
  it('allows clean, reverted, cancelled and successfully saved personal details to leave without alerts', () => {
    const component = fixture.componentInstance;
    expect(component.canDeactivate()).toBe(true);
    expectUnloadProtected(false);
    input('account-name', 'Private name  ');
    input('account-email', 'OWNER@example.test');
    expect(component.canDeactivate()).toBe(true);
    input('account-name', 'Draft name');
    root.querySelector<HTMLButtonElement>('.personal-panel button.secondary')!.click();
    fixture.detectChanges();
    expect(component.canDeactivate()).toBe(true);
    expectUnloadProtected(false);
    input('account-name', 'Saved private name');
    submit('.personal-panel form');
    expect(component.canDeactivate()).toBe(true);
    expectUnloadProtected(false);
    expect(root.querySelector('[role="alertdialog"]')).toBeNull();
  });
  it('keeps an invalid password draft in memory on Stay and becomes clean after a successful change', async () => {
    input('account-current-password', 'current-synthetic-password');
    const pending = fixture.componentInstance.canDeactivate();
    expectUnloadProtected(true);
    await decideLeave('Stay');
    expect(await pending).toBe(false);
    expect(root.querySelector<HTMLInputElement>('#account-current-password')?.value).toBe(
      'current-synthetic-password',
    );
    expect(api.changePassword).not.toHaveBeenCalled();
    input('account-new-password', 'new-synthetic-password');
    input('account-confirm-password', 'new-synthetic-password');
    submit('.password-panel form');
    expect(fixture.componentInstance.canDeactivate()).toBe(true);
    expectUnloadProtected(false);
    expect(auth.user()?.id).toBe('viewer-a');
  });
  it('prevents leaving a pending save and preserves a failed draft for another review', async () => {
    const save = new Subject<AccountProfile>();
    api.saveName.mockReturnValueOnce(save);
    input('account-name', 'Draft while saving');
    submit('.personal-panel form');
    const pending = fixture.componentInstance.canDeactivate();
    fixture.detectChanges();
    const dialog = root.querySelector('[role="alertdialog"]')!;
    expect(dialog.textContent).toContain('Wait for the current action');
    expect(
      [...dialog.querySelectorAll<HTMLButtonElement>('button')].find((button) =>
        button.textContent?.includes('Leave without saving'),
      )?.disabled,
    ).toBe(true);
    expectUnloadProtected(true);
    await decideLeave('Stay');
    expect(await pending).toBe(false);
    expect(save.observed).toBe(true);
    save.error(new Error('unavailable'));
    fixture.detectChanges();
    expect(root.querySelector<HTMLInputElement>('#account-name')?.value).toBe('Draft while saving');
    const retryLeave = fixture.componentInstance.canDeactivate();
    await decideLeave('Stay');
    expect(await retryLeave).toBe(false);
    expect(root.querySelector('.personal-panel [role="alert"]')?.textContent).toContain(
      'Unavailable',
    );
  });
  it.each([false, true])(
    'continues a waiting navigation after saving only when no other password draft remains: %s',
    async (passwordDraft) => {
      const save = new Subject<AccountProfile>();
      api.saveName.mockReturnValueOnce(save);
      input('account-name', 'Saved after waiting');
      if (passwordDraft) input('account-current-password', 'remaining-synthetic-password');
      submit('.personal-panel form');
      const pending = fixture.componentInstance.canDeactivate();
      fixture.detectChanges();
      expect(root.querySelector('[role="alertdialog"]')).not.toBeNull();
      save.next({ ...profile, account_name: 'Saved after waiting' });
      save.complete();
      fixture.detectChanges();
      if (passwordDraft) {
        expect(root.querySelector('[role="alertdialog"]')).not.toBeNull();
        await decideLeave('Stay');
        expect(await pending).toBe(false);
        expect(root.querySelector<HTMLInputElement>('#account-current-password')?.value).toBe(
          'remaining-synthetic-password',
        );
      } else {
        expect(await pending).toBe(true);
        expect(root.querySelector('[role="alertdialog"]')).toBeNull();
        expect(fixture.componentInstance.canDeactivate()).toBe(true);
        expectUnloadProtected(false);
      }
    },
  );
  it.each(['email', 'delete', 'logout-all'] as const)(
    'keeps the existing %s confirmation inert under a leave decision and restores its focus',
    async (kind) => {
      input('account-name', 'Unsaved private name');
      if (kind === 'email') {
        input('account-email', 'new@example.test');
        submit('.personal-panel form');
      } else {
        root
          .querySelector<HTMLButtonElement>(
            kind === 'delete' ? '.account-settings .danger-outline' : '.session-action',
          )!
          .click();
        fixture.detectChanges();
      }
      expect(root.querySelector('#account-modal-unsaved') !== null).toBe(kind !== 'email');
      if (kind !== 'logout-all') input('account-modal-password', 'synthetic-current-password');
      const focus = root.querySelector<HTMLElement>(
        kind === 'logout-all' ? '.account-modal button.secondary' : '#account-modal-password',
      )!;
      focus.focus();
      const pending = fixture.componentInstance.canDeactivate();
      fixture.detectChanges();
      const backdrop = root.querySelector('.account-modal-backdrop')!;
      expect(backdrop.hasAttribute('inert')).toBe(true);
      expect(backdrop.getAttribute('aria-hidden')).toBe('true');
      expect(root.querySelector('.account-modal')?.getAttribute('aria-modal')).toBe('false');
      expect(root.querySelector('[role="alertdialog"]')?.contains(document.activeElement)).toBe(
        true,
      );
      await decideLeave('Stay');
      expect(await pending).toBe(false);
      expect(document.activeElement).toBe(focus);
      expect(backdrop.hasAttribute('inert')).toBe(false);
      expect(root.querySelector('.account-modal')?.getAttribute('aria-modal')).toBe('true');
      if (kind !== 'logout-all')
        expect((focus as HTMLInputElement).value).toBe('synthetic-current-password');
      expect(root.querySelector<HTMLInputElement>('#account-name')?.value).toBe(
        'Unsaved private name',
      );
      expect(api.requestEmail).not.toHaveBeenCalled();
      expect(api.requestDeletion).not.toHaveBeenCalled();
      expect(auth.logoutAll).not.toHaveBeenCalled();
    },
  );
  it('reviews a dirty logout before sending it and lets the ended session leave', async () => {
    const logout = new Subject<{ code: string }>();
    auth.logout.mockReturnValueOnce(logout);
    input('account-name', 'Draft before logout');
    root.querySelector<HTMLButtonElement>('.account-settings button.secondary')!.click();
    fixture.detectChanges();
    expect(auth.logout).not.toHaveBeenCalled();
    await decideLeave('Stay');
    expect(root.querySelector<HTMLInputElement>('#account-name')?.value).toBe(
      'Draft before logout',
    );
    root.querySelector<HTMLButtonElement>('.account-settings button.secondary')!.click();
    await decideLeave('Leave without saving');
    expect(auth.logout).toHaveBeenCalledOnce();
    expectUnloadProtected(true);
    auth.user.set(null);
    logout.next({ code: 'AUTH_LOGGED_OUT' });
    logout.complete();
    fixture.detectChanges();
    expect(fixture.componentInstance.canDeactivate()).toBe(true);
    expectUnloadProtected(false);
    expect(root.querySelector('[role="alertdialog"]')).toBeNull();
  });
  it('dismisses the old leave decision when the authenticated account disappears', async () => {
    input('account-name', 'Private draft before expiry');
    input('account-current-password', 'synthetic-private-password');
    const pending = fixture.componentInstance.canDeactivate();
    fixture.detectChanges();
    auth.user.set(null);
    fixture.detectChanges();
    expect(await pending).toBe(false);
    expect(fixture.componentInstance.canDeactivate()).toBe(true);
    expectUnloadProtected(false);
    expect(root.querySelector('[role="alertdialog"]')).toBeNull();
    expect(root.querySelector<HTMLInputElement>('#account-current-password')?.value).toBe('');
  });
  it('requires explicit current-password confirmation for email changes and cancels without mutation', async () => {
    input('account-email', 'new@example.test');
    const save = root.querySelector<HTMLButtonElement>('.personal-panel button.primary')!;
    save.focus();
    submit('.personal-panel form');
    expect(root.querySelector('[role="dialog"]')?.textContent).toContain('current password');
    expect(api.requestEmail).not.toHaveBeenCalled();
    expect(api.saveName).not.toHaveBeenCalled();
    root.querySelector<HTMLButtonElement>('.account-modal button.secondary')!.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(document.activeElement).toBe(save);
    expect(api.requestEmail).not.toHaveBeenCalled();
  });
  it('reports a saved name honestly if the subsequent email request fails', () => {
    api.requestEmail.mockReturnValueOnce(throwError(() => new Error('unavailable')));
    input('account-name', 'Changed name');
    input('account-email', 'new@example.test');
    submit('.personal-panel form');
    input('account-modal-password', 'current-secret');
    submit('.account-modal form');
    expect(api.saveName).toHaveBeenCalledWith('Changed name');
    expect(api.requestEmail).toHaveBeenCalledWith('new@example.test', 'current-secret');
    expect(root.textContent).toContain(
      'Your name was saved. We could not confirm the email-change request.',
    );
    expect(root.querySelector('.account-modal [role="alert"]')?.textContent).toContain(
      'Unavailable',
    );
  });
  it('keeps the existing email visible while its replacement awaits inbox verification', () => {
    input('account-email', 'new@example.test');
    submit('.personal-panel form');
    input('account-modal-password', 'current-secret');
    submit('.account-modal form');
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(root.querySelector<HTMLInputElement>('#account-email')?.value).toBe(profile.email);
    expect(root.textContent).toContain('Awaiting confirmation: new@example.test');
    expect(fixture.componentInstance.canDeactivate()).toBe(true);
    expectUnloadProtected(false);
  });
  it('rejects mismatched passwords locally and clears successful password drafts without signing out this session', () => {
    input('account-current-password', 'current-secret');
    input('account-new-password', 'a sufficiently long new password');
    input('account-confirm-password', 'different password');
    submit('.password-panel form');
    expect(api.changePassword).not.toHaveBeenCalled();
    input('account-confirm-password', 'a sufficiently long new password');
    submit('.password-panel form');
    expect(api.changePassword).toHaveBeenCalledWith(
      'current-secret',
      'a sufficiently long new password',
    );
    expect(root.querySelector<HTMLInputElement>('#account-new-password')?.value).toBe('');
    expect(auth.user()?.id).toBe('viewer-a');
    expect(root.textContent).toContain('Other devices have been signed out');
  });
  it('requests deletion with a password, blocks duplicate submits and dismissal while pending, and displays the actual recovery deadline', async () => {
    const scroll = vi
      .spyOn(TestBed.inject(ViewportScroller), 'scrollToAnchor')
      .mockReturnValue(undefined);
    const pending = new Subject<AccountDeletionReceipt>();
    api.requestDeletion.mockReturnValue(pending);
    deletionButton().click();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')?.textContent).toContain('30 days');
    submit('.account-modal form');
    expect(api.requestDeletion).not.toHaveBeenCalled();
    input('account-modal-password', 'current-secret');
    submit('.account-modal form');
    submit('.account-modal form');
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    expect(api.requestDeletion).toHaveBeenCalledTimes(1);
    expect(scroll).not.toHaveBeenCalled();
    expect(root.querySelector('[role="dialog"]')).not.toBeNull();
    pending.next({
      code: 'ACCOUNT_DELETION_REQUESTED',
      request_id: 'request-a',
      status: 'pending',
      requested_at: '2026-12-11T12:00:00Z',
      purge_after: '2027-01-10T12:00:00Z',
    });
    pending.complete();
    expect(fixture.componentInstance.canDeactivate()).toBe(true);
    expectUnloadProtected(false);
    auth.user.set(null);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(scroll).toHaveBeenCalledExactlyOnceWith('deletion-requested-title');
    expect(root.querySelector('#deletion-requested-title')?.getAttribute('tabindex')).toBe('-1');
    expect(root.textContent).toContain('Account deletion requested');
    expect(root.textContent).toContain('2027');
    expect(root.querySelector('.personal-panel')).toBeNull();
  });
  it('retains the two explicit legal choices only when the current versions are missing', async () => {
    fixture.destroy();
    auth.legalAcceptanceStatus.mockReturnValue(
      of({ ...legalCurrent, terms_accepted: false, privacy_policy_acknowledged: false }),
    );
    fixture = TestBed.createComponent(AccountPage);
    fixture.detectChanges();
    root = fixture.nativeElement;
    const choices = root.querySelectorAll<HTMLInputElement>('.legal-panel input[type="checkbox"]');
    expect(choices).toHaveLength(2);
    expect([...choices].every((choice) => !choice.checked)).toBe(true);
    const confirm = root.querySelector<HTMLButtonElement>('.legal-panel button.primary')!;
    expect(confirm.disabled).toBe(true);
    choices[0].click();
    choices[1].click();
    fixture.detectChanges();
    submit('.legal-panel form');
    expect(auth.acceptCurrentLegalDocuments).toHaveBeenCalledOnce();
    expect(root.querySelector('.legal-panel')).toBeNull();
  });
  it.each([false, true])(
    'returns to a pending exchange item only with explicit release enablement: %s',
    async (enabled) => {
      fixture.destroy();
      release.exchangeEnabled = enabled;
      const route = TestBed.inject(ActivatedRoute) as unknown as {
        snapshot: { queryParamMap: ParamMap };
      };
      route.snapshot.queryParamMap = convertToParamMap({
        exchangeItem: 'physical-item-a',
        returnContext: 'context-a',
      });
      auth.legalAcceptanceStatus.mockReturnValue(
        of({ ...legalCurrent, terms_accepted: false, privacy_policy_acknowledged: false }),
      );
      const navigation = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
      fixture = TestBed.createComponent(AccountPage);
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
      root = fixture.nativeElement;
      const choices = root.querySelectorAll<HTMLInputElement>(
        '.legal-panel input[type="checkbox"]',
      );
      choices[0].click();
      choices[1].click();
      fixture.detectChanges();
      submit('.legal-panel form');

      expect(auth.acceptCurrentLegalDocuments).toHaveBeenCalledOnce();
      expect(root.querySelector('.legal-panel')).toBeNull();
      expect(root.querySelector('.personal-panel')).not.toBeNull();
      expect(api.saveName).not.toHaveBeenCalled();
      if (enabled) {
        expect(navigation).toHaveBeenCalledExactlyOnceWith(['/items', 'physical-item-a'], {
          queryParams: { returnContext: 'context-a' },
          fragment: 'item-exchange-heading',
        });
      } else {
        expect(navigation).not.toHaveBeenCalled();
      }
    },
  );
  it('does not replace a failed Favourites count with a fabricated zero', () => {
    fixture.destroy();
    api.favouritesCount.mockReturnValue(throwError(() => new Error('unavailable')));
    fixture = TestBed.createComponent(AccountPage);
    fixture.detectChanges();
    root = fixture.nativeElement;
    expect(root.querySelector('.favourites-stripe')?.textContent).toContain('Unavailable');
    expect(root.querySelector('.favourites-stripe')?.textContent).not.toContain('0 saved');
  });
  it('keeps logout-all behind an explicit confirmation and allows cancellation without a protected call', () => {
    input('account-name', 'Unsaved name before logout-all');
    input('account-current-password', 'current-synthetic-password');
    input('account-new-password', 'new-synthetic-password');
    input('account-confirm-password', 'new-synthetic-password');
    const actions = root.querySelector('.password-panel .form-actions')!;
    const logoutAll = actions.querySelector<HTMLButtonElement>('.session-action')!;
    expect(actions.querySelector<HTMLButtonElement>('button[type="submit"]')?.disabled).toBe(false);
    expect(logoutAll.type).toBe('button');
    logoutAll.click();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')?.textContent).toContain(
      'including the one on this device',
    );
    expect(root.querySelector('#account-modal-unsaved')?.textContent).toContain(
      'your unsaved changes will be lost',
    );
    expect(auth.logoutAll).not.toHaveBeenCalled();
    expect(api.changePassword).not.toHaveBeenCalled();
    root.querySelector<HTMLButtonElement>('.account-modal .secondary')!.click();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(root.querySelector<HTMLInputElement>('#account-name')?.value).toBe(
      'Unsaved name before logout-all',
    );
    expect(root.querySelector<HTMLInputElement>('#account-new-password')?.value).toBe(
      'new-synthetic-password',
    );
    root.querySelector<HTMLButtonElement>('.session-action')!.click();
    fixture.detectChanges();
    submit('.account-modal form');
    expect(auth.logoutAll).toHaveBeenCalledOnce();
    expect(root.querySelector('[role="alertdialog"]')).toBeNull();
  });
  it('retains the unsaved account fields after logout-all fails without adding another confirmation', () => {
    auth.logoutAll.mockReturnValueOnce(throwError(() => new Error('unavailable')));
    input('account-name', 'Retained name');
    input('account-current-password', 'retained-synthetic-password');
    root.querySelector<HTMLButtonElement>('.session-action')!.click();
    fixture.detectChanges();
    expect(root.querySelector('#account-modal-unsaved')?.textContent).toContain(
      'your unsaved changes will be lost',
    );
    submit('.account-modal form');
    expect(auth.logoutAll).toHaveBeenCalledOnce();
    expect(root.querySelector('.account-modal [role="alert"]')?.textContent).toContain(
      'Unavailable',
    );
    expect(root.querySelector('[role="alertdialog"]')).toBeNull();
    expect(root.querySelector<HTMLInputElement>('#account-name')?.value).toBe('Retained name');
    expect(root.querySelector<HTMLInputElement>('#account-current-password')?.value).toBe(
      'retained-synthetic-password',
    );
    expect(fixture.componentInstance.hasUnsavedChanges()).toBe(true);
    expect(auth.user()?.id).toBe('viewer-a');
  });
  it("cancels the previous viewer's pending save and never displays it over another account", () => {
    const pending = new Subject<AccountProfile>();
    api.saveName.mockReturnValueOnce(pending);
    input('account-name', 'Old viewer draft');
    submit('.personal-panel form');
    expect(pending.observed).toBe(true);
    api.profile.mockReturnValueOnce(
      of({ account_name: 'Other private name', email: 'other@example.test', pending_email: null }),
    );
    auth.user.set({ id: 'viewer-b', email: 'other@example.test' });
    fixture.detectChanges();
    expect(pending.observed).toBe(false);
    pending.next({ ...profile, account_name: 'Old viewer draft' });
    fixture.detectChanges();
    expect(root.querySelector<HTMLInputElement>('#account-name')?.value).toBe('Other private name');
    expect(root.querySelector<HTMLInputElement>('#account-email')?.value).toBe(
      'other@example.test',
    );
  });
});
