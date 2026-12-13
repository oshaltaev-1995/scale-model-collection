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
    expect(root.querySelector('[role="dialog"]')).not.toBeNull();
    pending.next({
      code: 'ACCOUNT_DELETION_REQUESTED',
      request_id: 'request-a',
      status: 'pending',
      requested_at: '2026-12-11T12:00:00Z',
      purge_after: '2027-01-10T12:00:00Z',
    });
    pending.complete();
    auth.user.set(null);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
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
    expect(auth.logoutAll).not.toHaveBeenCalled();
    expect(api.changePassword).not.toHaveBeenCalled();
    root.querySelector<HTMLButtonElement>('.account-modal .secondary')!.click();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    root.querySelector<HTMLButtonElement>('.session-action')!.click();
    fixture.detectChanges();
    submit('.account-modal form');
    expect(auth.logoutAll).toHaveBeenCalledOnce();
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
