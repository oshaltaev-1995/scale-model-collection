import { ComponentFixture, TestBed } from '@angular/core/testing';
import { signal } from '@angular/core';
import { ActivatedRoute, provideRouter, Router } from '@angular/router';
import { of, Subject } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { LocaleService } from '../core/locale.service';
import { ThemeService } from '../core/theme.service';
import { AccountPage } from './account-page';

describe('AccountPage', () => {
  let fixture: ComponentFixture<AccountPage>;
  const logoutAll = vi.fn(() => of({ code: 'AUTH_LOGGED_OUT' }));
  const acceptCurrentLegalDocuments = vi.fn(() =>
    of({
      terms_version: '2026-11-17',
      privacy_policy_version: '2026-11-17',
      terms_accepted: true,
      privacy_policy_acknowledged: true,
    }),
  );

  beforeEach(async () => {
    logoutAll.mockClear();
    acceptCurrentLegalDocuments.mockClear();
    await TestBed.configureTestingModule({
      imports: [AccountPage],
      providers: [
        provideRouter([]),
        {
          provide: AuthService,
          useValue: {
            initialized: signal(true),
            user: signal({
              id: 'owner-a',
              email: 'owner@example.test',
              preferred_locale: 'en',
              preferred_currency: 'EUR',
              status: 'active',
              default_collection_id: 'collection-a',
              default_collection_name: 'Collection',
              is_catalogue_reviewer: true,
            }),
            legalAcceptanceStatus: () =>
              of({
                terms_version: '2026-11-17',
                privacy_policy_version: '2026-11-17',
                terms_accepted: false,
                privacy_policy_acknowledged: false,
              }),
            acceptCurrentLegalDocuments,
            handleError: () => 'Unavailable',
            logoutAll,
          },
        },
        {
          provide: LocaleService,
          useValue: { current: 'en', url: () => '/en/account', switch: vi.fn() },
        },
        {
          provide: ThemeService,
          useValue: { preference: signal('system'), setPreference: vi.fn() },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(AccountPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
  });

  afterEach(() => TestBed.resetTestingModule());

  it('requires two separate unchecked actions and keeps publication consent separate', async () => {
    const root = fixture.nativeElement as HTMLElement;
    const terms = root.querySelector<HTMLInputElement>('[name="acceptTerms"]');
    const privacy = root.querySelector<HTMLInputElement>('[name="acknowledgePrivacy"]');
    const confirm = root.querySelector<HTMLButtonElement>('.legal-acceptance-card .primary-action');

    expect(terms?.checked).toBe(false);
    expect(privacy?.checked).toBe(false);
    expect(confirm?.disabled).toBe(true);
    expect(root.textContent).toContain('not consent to publish a profile');

    terms?.click();
    privacy?.click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(confirm?.disabled).toBe(false);

    confirm?.click();
    fixture.detectChanges();
    expect(acceptCurrentLegalDocuments).toHaveBeenCalledTimes(1);
    expect(root.textContent).toContain('accepted the current Terms');
  });

  it('returns to the exact item only after explicit legal confirmation', async () => {
    fixture.destroy();
    const query = TestBed.inject(ActivatedRoute).snapshot.queryParamMap;
    vi.spyOn(query, 'get').mockImplementation((key) =>
      key === 'exchangeItem' ? 'item-return' : key === 'returnContext' ? 'context-return' : null,
    );
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    fixture = TestBed.createComponent(AccountPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(navigate).not.toHaveBeenCalled();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLInputElement>('[name="acceptTerms"]')!.click();
    root.querySelector<HTMLInputElement>('[name="acknowledgePrivacy"]')!.click();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('.legal-acceptance-card .primary-action')!.click();
    fixture.detectChanges();
    expect(navigate).toHaveBeenCalledWith(['/items', 'item-return'], {
      queryParams: { returnContext: 'context-return' },
      fragment: 'item-exchange-heading',
    });
    vi.restoreAllMocks();
  });

  it('exposes the verified privacy contact for export, correction, and account deletion', () => {
    const root = fixture.nativeElement as HTMLElement;
    const dataCard = root.querySelector<HTMLElement>('[aria-labelledby="account-data-title"]');
    const contact = dataCard?.querySelector<HTMLAnchorElement>('a');

    expect(dataCard?.textContent).toContain('account deletion');
    expect(dataCard?.textContent).toContain('30-day recovery period');
    expect(contact?.getAttribute('href')).toBe('/contacts');
  });

  it('requires explicit confirmation and restores focus after cancel and Escape', async () => {
    const root = fixture.nativeElement as HTMLElement;
    const trigger = root.querySelector<HTMLButtonElement>('.security-card .danger-action')!;

    trigger.focus();
    trigger.click();
    fixture.detectChanges();
    await fixture.whenStable();

    const dialog = root.querySelector<HTMLElement>('[role="dialog"]')!;
    const cancel = dialog.querySelector<HTMLButtonElement>('[data-dialog-initial-focus]')!;
    const confirm = dialog.querySelector<HTMLButtonElement>('.danger')!;
    expect(logoutAll).not.toHaveBeenCalled();
    expect(dialog.getAttribute('aria-labelledby')).toBe('logout-all-dialog-title');
    expect(dialog.getAttribute('aria-describedby')).toBe('logout-all-dialog-description');
    expect(dialog.textContent).toContain('including the one on this device');
    expect(document.activeElement).toBe(cancel);

    cancel.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true }),
    );
    expect(document.activeElement).toBe(confirm);
    confirm.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }));
    expect(document.activeElement).toBe(cancel);

    cancel.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(document.activeElement).toBe(trigger);
    expect(logoutAll).not.toHaveBeenCalled();

    trigger.click();
    fixture.detectChanges();
    await fixture.whenStable();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    await fixture.whenStable();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(document.activeElement).toBe(trigger);
    expect(logoutAll).not.toHaveBeenCalled();
  });

  it('allows backdrop cancellation without calling the protected operation', async () => {
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.security-card .danger-action')!.click();
    fixture.detectChanges();
    await fixture.whenStable();

    root
      .querySelector<HTMLElement>('.logout-dialog-backdrop')!
      .dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
    fixture.detectChanges();

    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(logoutAll).not.toHaveBeenCalled();
  });

  it('blocks parallel requests and dismissal while pending, then reports an API error', async () => {
    const pending = new Subject<{ code: string }>();
    logoutAll.mockReturnValueOnce(pending);
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.security-card .danger-action')!.click();
    fixture.detectChanges();
    await fixture.whenStable();

    let dialog = root.querySelector<HTMLElement>('[role="dialog"]')!;
    const confirm = dialog.querySelector<HTMLButtonElement>('.danger')!;
    confirm.click();
    confirm.click();
    fixture.detectChanges();

    expect(logoutAll).toHaveBeenCalledTimes(1);
    expect(dialog.getAttribute('aria-busy')).toBe('true');
    expect(dialog.querySelector<HTMLButtonElement>('.secondary')?.disabled).toBe(true);
    expect(confirm.disabled).toBe(false);
    expect(confirm.getAttribute('aria-disabled')).toBe('true');
    expect(dialog.textContent).toContain('Logging out…');
    expect(document.activeElement).toBe(confirm);

    confirm.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }));
    expect(document.activeElement).toBe(confirm);
    confirm.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true }),
    );
    expect(document.activeElement).toBe(confirm);

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    root
      .querySelector<HTMLElement>('.logout-dialog-backdrop')!
      .dispatchEvent(new MouseEvent('mousedown', { bubbles: true }));
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).not.toBeNull();

    pending.error(new Error('synthetic failure'));
    fixture.detectChanges();
    dialog = root.querySelector<HTMLElement>('[role="dialog"]')!;
    expect(dialog.getAttribute('aria-busy')).toBe('false');
    expect(dialog.querySelector('[role="alert"]')?.textContent).toContain('Unavailable');
    expect(dialog.querySelector<HTMLButtonElement>('.secondary')?.disabled).toBe(false);
    expect(dialog.querySelector<HTMLButtonElement>('.danger')?.getAttribute('aria-disabled')).toBe(
      'false',
    );
  });
});
