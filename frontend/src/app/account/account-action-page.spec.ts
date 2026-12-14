import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, Subject } from 'rxjs';

import { AccountApiService } from './account-api.service';
import { AccountActionPage } from './account-action-page';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';

const token = 'synthetic-action-token-long-enough';
describe('AccountActionPage', () => {
  let fixture: ComponentFixture<AccountActionPage>;
  let root: HTMLElement;
  let query: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let data: BehaviorSubject<{ mode: string }>;
  let api: {
    confirmEmail: ReturnType<typeof vi.fn>;
    deletionStatus: ReturnType<typeof vi.fn>;
    cancelDeletion: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
  };
  beforeEach(async () => {
    query = new BehaviorSubject(convertToParamMap({ token }));
    data = new BehaviorSubject({ mode: 'confirm-email' });
    api = {
      confirmEmail: vi.fn(() => of({ code: 'ACCOUNT_EMAIL_CHANGED' })),
      deletionStatus: vi.fn(() =>
        of({
          request_id: 'request-a',
          status: 'pending',
          requested_at: '2026-12-11T00:00:00Z',
          purge_after: '2027-01-10T00:00:00Z',
        }),
      ),
      cancelDeletion: vi.fn(() => of({ code: 'ACCOUNT_DELETION_CANCELLED' })),
      errorMessage: vi.fn(() => 'Unavailable'),
    };
    await TestBed.configureTestingModule({
      imports: [AccountActionPage],
      providers: [
        provideRouter([]),
        { provide: ActivatedRoute, useValue: { data, queryParamMap: query } },
        { provide: AccountApiService, useValue: api },
      ],
    }).compileComponents();
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    fixture = TestBed.createComponent(AccountActionPage);
    fixture.detectChanges();
    root = fixture.nativeElement;
  });
  it('does not confirm an email merely by opening its GET link, and removes the token from history after explicit success', () => {
    expect(api.confirmEmail).not.toHaveBeenCalled();
    expect(api.deletionStatus).not.toHaveBeenCalled();
    expect(root.textContent).not.toContain(token);
    root.querySelector<HTMLButtonElement>('button.primary')!.click();
    fixture.detectChanges();
    expect(api.confirmEmail).toHaveBeenCalledExactlyOnceWith(token);
    expect(TestBed.inject(Router).navigate).toHaveBeenCalledWith(
      [],
      expect.objectContaining({ queryParams: { token: null }, replaceUrl: true }),
    );
    expect(root.textContent).toContain('Sign in again using your new email');
    query.next(convertToParamMap({}));
    fixture.detectChanges();
    expect(root.textContent).toContain('Request completed');
  });
  it('checks a recovery deadline without cancelling until the user explicitly requests it', () => {
    data.next({ mode: 'recover' });
    fixture.detectChanges();
    expect(api.deletionStatus).toHaveBeenCalledExactlyOnceWith(token);
    expect(api.cancelDeletion).not.toHaveBeenCalled();
    expect(root.textContent).toContain('2027');
    root.querySelector<HTMLButtonElement>('button.primary')!.click();
    fixture.detectChanges();
    expect(api.cancelDeletion).toHaveBeenCalledExactlyOnceWith(token);
    expect(root.textContent).toContain('Your account has been restored');
  });
  it.each(['confirm-email', 'recover'] as const)(
    'waits for a pending %s command and cancels its old token-bearing locale destination on success',
    async (mode) => {
      const response = new Subject<{ code: string }>();
      if (mode === 'recover') {
        data.next({ mode });
        api.cancelDeletion.mockReturnValueOnce(response);
      } else api.confirmEmail.mockReturnValueOnce(response);
      fixture.detectChanges();
      root.querySelector<HTMLButtonElement>('button.primary')!.click();
      fixture.detectChanges();
      const reload = new Event('beforeunload', { cancelable: true });
      window.dispatchEvent(reload);
      expect(reload.defaultPrevented).toBe(true);
      const navigation = TestBed.inject(PendingLocaleNavigationService);
      const decision = navigation.request();
      fixture.detectChanges();
      expect(root.querySelector('[role=alertdialog]')).not.toBeNull();
      expect(root.querySelector('.account-page')?.hasAttribute('inert')).toBe(true);
      expect(
        root.querySelector<HTMLButtonElement>('[role=alertdialog] .danger-outline')?.disabled,
      ).toBe(true);
      response.next({
        code: mode === 'recover' ? 'ACCOUNT_DELETION_CANCELLED' : 'ACCOUNT_EMAIL_CHANGED',
      });
      response.complete();
      fixture.detectChanges();
      expect(await decision).toBe(false);
      expect(navigation.leaving()).toBe(false);
      expect(root.querySelector('[role=alertdialog]')).toBeNull();
      expect(root.querySelector('.account-page')?.hasAttribute('inert')).toBe(false);
      expect(root.textContent).toContain('Request completed');
      expect(TestBed.inject(Router).navigate).toHaveBeenCalledWith(
        [],
        expect.objectContaining({ queryParams: { token: null }, replaceUrl: true }),
      );
      query.next(convertToParamMap({}));
      fixture.detectChanges();
      const cleanReload = new Event('beforeunload', { cancelable: true });
      window.dispatchEvent(cleanReload);
      expect(cleanReload.defaultPrevented).toBe(false);
      expect(navigation.request()).toBe(true);
      navigation.cancel();
    },
  );
  it('lets Stay preserve an in-flight confirmation and makes a failed action retryable', async () => {
    const response = new Subject<{ code: string }>();
    api.confirmEmail.mockReturnValueOnce(response);
    root.querySelector<HTMLButtonElement>('button.primary')!.click();
    fixture.detectChanges();
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const decision = navigation.request();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('[role=alertdialog] .primary')!.click();
    expect(await decision).toBe(false);
    expect(response.observed).toBe(true);
    response.error(new Error('Unavailable'));
    fixture.detectChanges();
    expect(root.querySelector('[role=alert]')?.textContent).toContain('Unavailable');
    expect(root.textContent).not.toContain('Request completed');
    expect(root.querySelector<HTMLButtonElement>('button.primary')?.disabled).toBe(false);
    root.querySelector<HTMLButtonElement>('button.primary')!.click();
    fixture.detectChanges();
    expect(api.confirmEmail).toHaveBeenNthCalledWith(2, token);
    expect(root.textContent).toContain('Request completed');
  });
  it('cancels an old pending locale choice if a different account action token replaces the route', async () => {
    const response = new Subject<{ code: string }>();
    api.confirmEmail.mockReturnValueOnce(response);
    root.querySelector<HTMLButtonElement>('button.primary')!.click();
    fixture.detectChanges();
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    const decision = navigation.request();
    fixture.detectChanges();
    query.next(convertToParamMap({ token: 'replacement-synthetic-token-long-enough' }));
    fixture.detectChanges();
    expect(await decision).toBe(false);
    expect(response.observed).toBe(false);
    expect(root.querySelector('[role=alertdialog]')).toBeNull();
    expect(navigation.request()).toBe(true);
    navigation.cancel();
  });
  it('allows locale navigation during a read-only recovery-status check and unregisters on destroy', () => {
    const response = new Subject<never>();
    api.deletionStatus.mockReturnValueOnce(response);
    data.next({ mode: 'recover' });
    fixture.detectChanges();
    expect(response.observed).toBe(true);
    const navigation = TestBed.inject(PendingLocaleNavigationService);
    expect(navigation.request()).toBe(true);
    navigation.cancel();
    const reload = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(reload);
    expect(reload.defaultPrevented).toBe(false);
    fixture.destroy();
    expect(response.observed).toBe(false);
    expect(navigation.request()).toBe(true);
    navigation.cancel();
  });
  it('cancels a stale action when a different token replaces the route without letting the old response complete the new action', () => {
    const pending = new Subject<{ code: string }>();
    api.confirmEmail.mockReturnValueOnce(pending);
    root.querySelector<HTMLButtonElement>('button.primary')!.click();
    fixture.detectChanges();
    query.next(convertToParamMap({ token: 'different-synthetic-token-long-enough' }));
    fixture.detectChanges();
    expect(pending.observed).toBe(false);
    pending.next({ code: 'ACCOUNT_EMAIL_CHANGED' });
    fixture.detectChanges();
    expect(root.textContent).not.toContain('Request completed');
    expect(TestBed.inject(Router).navigate).not.toHaveBeenCalled();
  });
  it('rejects missing or oversized links without a private API call or token-bearing login return URL', () => {
    query.next(convertToParamMap({}));
    fixture.detectChanges();
    expect(root.textContent).toContain('This link is invalid');
    expect(root.querySelector('button.primary')).toBeNull();
    data.next({ mode: 'recover' });
    query.next(convertToParamMap({ token: 'x'.repeat(513) }));
    fixture.detectChanges();
    expect(api.deletionStatus).not.toHaveBeenCalled();
    expect(api.confirmEmail).not.toHaveBeenCalled();
    expect(TestBed.inject(Router).navigate).not.toHaveBeenCalled();
  });
});
