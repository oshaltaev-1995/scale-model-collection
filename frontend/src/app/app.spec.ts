import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { App } from './app';
import { AuthService, AuthUser } from './core/auth.service';
import { LocaleService } from './core/locale.service';

describe('App', () => {
  const user = signal<AuthUser | null>(null);

  beforeEach(async () => {
    user.set(null);
    const auth = {
      initialize: vi.fn(),
      logout: () => of({ code: 'AUTH_LOGGED_OUT' }),
      user,
    };
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: auth },
        {
          provide: LocaleService,
          useValue: { current: 'en', url: () => '/en/', switch: vi.fn() },
        },
      ],
    }).compileComponents();
  });

  it('creates the responsive identity shell', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();

    expect(fixture.componentInstance).toBeTruthy();
    expect(fixture.nativeElement.querySelector('.brand')?.textContent).toContain(
      'Scale Model Collection',
    );
    expect(fixture.nativeElement.querySelector('.site-brand-short')?.textContent).toContain(
      'Collection',
    );
    expect(fixture.nativeElement.textContent).toContain('Log in');
  });

  it('provides a deliberate short product label for the authenticated mobile header', () => {
    user.set({
      id: 'owner-a',
      email: 'collector@example.test',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-a',
      default_collection_name: 'My Collection',
    });
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('.mobile-brand-short')?.textContent).toContain(
      'Collection',
    );
  });
});
