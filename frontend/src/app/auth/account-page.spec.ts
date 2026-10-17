import { ComponentFixture, TestBed } from '@angular/core/testing';
import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { LocaleService } from '../core/locale.service';
import { ThemeService } from '../core/theme.service';
import { AccountPage } from './account-page';

describe('AccountPage legal acceptance', () => {
  let fixture: ComponentFixture<AccountPage>;
  const acceptCurrentLegalDocuments = vi.fn(() =>
    of({
      terms_version: '2026-10-17',
      privacy_policy_version: '2026-10-17',
      terms_accepted: true,
      privacy_policy_acknowledged: true,
    }),
  );

  beforeEach(async () => {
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
                terms_version: '2026-10-17',
                privacy_policy_version: '2026-10-17',
                terms_accepted: false,
                privacy_policy_acknowledged: false,
              }),
            acceptCurrentLegalDocuments,
            handleError: () => 'Unavailable',
            logoutAll: () => of({ code: 'AUTH_LOGGED_OUT' }),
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
});
