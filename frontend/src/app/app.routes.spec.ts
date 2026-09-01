import { TestBed } from '@angular/core/testing';
import { Router, UrlTree } from '@angular/router';
import { firstValueFrom, Observable, of } from 'rxjs';
import { vi } from 'vitest';

import { guestOnlyGuard, routes } from './app.routes';
import { AuthService, AuthUser } from './core/auth.service';

describe('guestOnlyGuard', () => {
  const user: AuthUser = {
    id: 'user-a',
    email: 'collector@example.com',
    preferred_locale: 'en',
    preferred_currency: 'EUR',
    status: 'active',
    default_collection_id: 'collection-a',
    default_collection_name: 'My Collection',
    is_catalogue_reviewer: false,
  };

  afterEach(() => TestBed.resetTestingModule());

  it('protects every guest-only authentication route', () => {
    for (const path of ['login', 'register', 'verify-email', 'forgot-password', 'reset-password']) {
      expect(routes.find((route) => route.path === path)?.canActivate).toContain(guestOnlyGuard);
    }
  });

  it('redirects an authenticated user away from every auth-only route', async () => {
    const tree = {} as UrlTree;
    const router = { createUrlTree: vi.fn(() => tree) };
    TestBed.configureTestingModule({
      providers: [
        { provide: AuthService, useValue: { ensureInitialized: () => of(user) } },
        { provide: Router, useValue: router },
      ],
    });

    const result = await firstValueFrom(
      TestBed.runInInjectionContext(() => guestOnlyGuard({} as never, {} as never)) as Observable<
        boolean | UrlTree
      >,
    );

    expect(result).toBe(tree);
    expect(router.createUrlTree).toHaveBeenCalledWith(['/home']);
  });

  it('allows an unauthenticated user to open an auth route', async () => {
    TestBed.configureTestingModule({
      providers: [
        { provide: AuthService, useValue: { ensureInitialized: () => of(null) } },
        { provide: Router, useValue: { createUrlTree: vi.fn() } },
      ],
    });

    const result = await firstValueFrom(
      TestBed.runInInjectionContext(() => guestOnlyGuard({} as never, {} as never)) as Observable<
        boolean | UrlTree
      >,
    );

    expect(result).toBe(true);
  });
});
