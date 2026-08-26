import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { App } from './app';
import { AuthService } from './core/auth.service';
import { LocaleService } from './core/locale.service';

describe('App', () => {
  beforeEach(async () => {
    const auth = {
      initialize: vi.fn(),
      logout: () => of({ code: 'AUTH_LOGGED_OUT' }),
      user: signal(null),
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
    expect(fixture.nativeElement.textContent).toContain('Log in');
  });
});
