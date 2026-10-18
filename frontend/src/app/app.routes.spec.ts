import { TestBed } from '@angular/core/testing';
import { Router, UrlTree } from '@angular/router';
import { firstValueFrom, Observable, of } from 'rxjs';
import { vi } from 'vitest';

import {
  authenticatedGuard,
  catalogueReviewerGuard,
  communityNetworkGuard,
  communityModeratorGuard,
  guestOnlyGuard,
  messagingExchangeGuard,
  ownerAdminGuard,
  routes,
  supportProjectGuard,
} from './app.routes';
import { AuthService, AuthUser } from './core/auth.service';
import { ModerationService } from './core/moderation.service';
import { RuntimeCapabilityService } from './core/runtime-capability.service';
import { SUPPORT_PROJECT_CHANNEL } from './core/support-project-channel';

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

describe('communityNetworkGuard', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('protects Community routes and fails closed independently', async () => {
    const tree = {} as UrlTree;
    const router = { createUrlTree: vi.fn(() => tree) };
    TestBed.configureTestingModule({
      providers: [
        { provide: RuntimeCapabilityService, useValue: { loadCommunity: () => of(false) } },
        { provide: Router, useValue: router },
      ],
    });
    expect(routes.find((route) => route.path === 'community')?.canActivate).toContain(
      communityNetworkGuard,
    );
    expect(routes.find((route) => route.path === 'community/posts/:postId')?.canActivate).toContain(
      communityNetworkGuard,
    );
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          communityNetworkGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(tree);
    expect(router.createUrlTree).toHaveBeenCalledWith(['/home']);
  });
});

describe('route fallbacks', () => {
  it('renders a dedicated not-found surface instead of redirecting unknown URLs to Login', async () => {
    const fallback = routes.find((route) => route.path === '**');
    expect(fallback?.redirectTo).toBeUndefined();
    expect(await fallback?.loadComponent?.()).toBeDefined();
  });
});

describe('authenticatedGuard', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('protects private community routes while leaving guest Catalogue read-only routes public', async () => {
    const tree = {} as UrlTree;
    const router = { createUrlTree: vi.fn(() => tree) };
    TestBed.configureTestingModule({
      providers: [
        { provide: AuthService, useValue: { ensureInitialized: () => of(null) } },
        { provide: Router, useValue: router },
      ],
    });
    expect(routes.find((route) => route.path === 'profile')?.canActivate).toContain(
      authenticatedGuard,
    );
    expect(routes.find((route) => route.path === 'privacy')?.canActivate).toContain(
      authenticatedGuard,
    );
    expect(routes.find((route) => route.path === 'following')?.canActivate).toContain(
      authenticatedGuard,
    );
    expect(routes.find((route) => route.path === 'feed')?.canActivate).toContain(
      authenticatedGuard,
    );
    expect(routes.find((route) => route.path === 'saved')?.canActivate).toContain(
      authenticatedGuard,
    );
    expect(routes.find((route) => route.path === 'notifications')?.canActivate).toContain(
      authenticatedGuard,
    );
    expect(
      routes.find((route) => route.path === 'notifications/preferences')?.canActivate,
    ).toContain(authenticatedGuard);
    expect(routes.find((route) => route.path === 'catalogue')?.canActivate).toBeUndefined();
    expect(routes.find((route) => route.path === 'getting-started')?.canActivate).toContain(
      authenticatedGuard,
    );
    expect(
      routes.find((route) => route.path === 'catalogue/items/:catalogueItemId')?.canActivate,
    ).toBeUndefined();
    expect(routes.find((route) => route.path === 'u/:handle')?.canActivate).toBeUndefined();
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          authenticatedGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(tree);
    expect(router.createUrlTree).toHaveBeenCalledWith(['/login']);
  });
});

describe('ownerAdminGuard', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('protects the administration route and permits only Owner/Admin', async () => {
    const tree = {} as UrlTree;
    const router = { createUrlTree: vi.fn(() => tree) };
    const ordinary: AuthUser = {
      id: 'user-admin-guard',
      email: 'collector@example.com',
      preferred_locale: 'en',
      preferred_currency: 'EUR',
      status: 'active',
      default_collection_id: 'collection-admin-guard',
      default_collection_name: 'Collection',
      is_catalogue_reviewer: false,
      is_owner_admin: false,
    };
    const owner = { ...ordinary, is_owner_admin: true };
    TestBed.configureTestingModule({
      providers: [
        { provide: AuthService, useValue: { ensureInitialized: () => of(owner) } },
        { provide: Router, useValue: router },
      ],
    });
    expect(routes.find((route) => route.path === 'admin')?.canActivate).toContain(ownerAdminGuard);
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          ownerAdminGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(true);

    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        { provide: AuthService, useValue: { ensureInitialized: () => of(ordinary) } },
        { provide: Router, useValue: router },
      ],
    });
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          ownerAdminGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(tree);
    expect(router.createUrlTree).toHaveBeenCalledWith(['/home']);
  });
});

describe('public legal routes', () => {
  it('keeps every legal document available before authentication', () => {
    for (const path of ['terms', 'privacy-policy', 'community-guidelines', 'contacts']) {
      const route = routes.find((candidate) => candidate.path === path);
      expect(route?.canActivate).toBeUndefined();
      expect(route?.loadComponent).toBeDefined();
    }
  });
});

describe('supportProjectGuard', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('keeps the support appeal unreachable until a reviewed channel is configured', () => {
    const tree = {} as UrlTree;
    const router = { createUrlTree: vi.fn(() => tree) };
    TestBed.configureTestingModule({
      providers: [
        { provide: SUPPORT_PROJECT_CHANNEL, useValue: null },
        { provide: Router, useValue: router },
      ],
    });

    expect(routes.find((route) => route.path === 'support-project')?.canActivate).toContain(
      supportProjectGuard,
    );
    expect(TestBed.runInInjectionContext(() => supportProjectGuard({} as never, {} as never))).toBe(
      tree,
    );
    expect(router.createUrlTree).toHaveBeenCalledWith(['/contacts']);
  });

  it('permits the page only with an explicitly configured channel', () => {
    TestBed.configureTestingModule({
      providers: [
        {
          provide: SUPPORT_PROJECT_CHANNEL,
          useValue: {
            paymentUrl: 'https://payments.example.test/oma-verstas',
            providerLabel: 'Test provider',
            qrImageUrl: '/test-support-qr.png',
            recipientDisclosure: 'Test disclosure',
          },
        },
        { provide: Router, useValue: { createUrlTree: vi.fn() } },
      ],
    });

    expect(TestBed.runInInjectionContext(() => supportProjectGuard({} as never, {} as never))).toBe(
      true,
    );
  });
});

describe('messagingExchangeGuard', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('protects both direct messaging routes and permits explicit enablement', async () => {
    TestBed.configureTestingModule({
      providers: [
        { provide: RuntimeCapabilityService, useValue: { load: () => of(true) } },
        { provide: Router, useValue: { createUrlTree: vi.fn() } },
      ],
    });
    expect(routes.find((route) => route.path === 'messages')?.canActivate).toContain(
      messagingExchangeGuard,
    );
    expect(
      routes.find((route) => route.path === 'messages/:conversationId')?.canActivate,
    ).toContain(messagingExchangeGuard);
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          messagingExchangeGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(true);
  });

  it('redirects fail-closed capability state to home', async () => {
    const tree = {} as UrlTree;
    const router = { createUrlTree: vi.fn(() => tree) };
    TestBed.configureTestingModule({
      providers: [
        { provide: RuntimeCapabilityService, useValue: { load: () => of(false) } },
        { provide: Router, useValue: router },
      ],
    });
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          messagingExchangeGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(tree);
    expect(router.createUrlTree).toHaveBeenCalledWith(['/home']);
  });
});

describe('catalogueReviewerGuard', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('allows only an authenticated Catalogue reviewer', async () => {
    TestBed.configureTestingModule({
      providers: [
        {
          provide: AuthService,
          useValue: {
            ensureInitialized: () =>
              of({
                id: 'reviewer-a',
                email: 'reviewer@example.com',
                preferred_locale: 'en',
                preferred_currency: 'EUR',
                status: 'active',
                default_collection_id: 'collection-a',
                default_collection_name: 'Collection',
                is_catalogue_reviewer: true,
              }),
          },
        },
        { provide: Router, useValue: { createUrlTree: vi.fn() } },
      ],
    });
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          catalogueReviewerGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(true);
  });

  it('redirects a normal authenticated user away from merge review', async () => {
    const tree = {} as UrlTree;
    const router = { createUrlTree: vi.fn(() => tree) };
    TestBed.configureTestingModule({
      providers: [
        {
          provide: AuthService,
          useValue: {
            ensureInitialized: () =>
              of({
                id: 'user-a',
                email: 'collector@example.com',
                preferred_locale: 'en',
                preferred_currency: 'EUR',
                status: 'active',
                default_collection_id: 'collection-a',
                default_collection_name: 'Collection',
                is_catalogue_reviewer: false,
              }),
          },
        },
        { provide: Router, useValue: router },
      ],
    });
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          catalogueReviewerGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(tree);
    expect(router.createUrlTree).toHaveBeenCalledWith(['/home']);
  });
});

describe('communityModeratorGuard', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('protects the moderation route with the dedicated server capability', async () => {
    TestBed.configureTestingModule({
      providers: [
        { provide: AuthService, useValue: { ensureInitialized: () => of({ id: 'moderator' }) } },
        {
          provide: ModerationService,
          useValue: { loadCapabilities: () => of({ can_moderate_community: true }) },
        },
        { provide: Router, useValue: { createUrlTree: vi.fn() } },
      ],
    });

    expect(routes.find((route) => route.path === 'moderation')?.canActivate).toContain(
      communityModeratorGuard,
    );
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          communityModeratorGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(true);
  });

  it('redirects an ordinary authenticated user without trusting Catalogue reviewer state', async () => {
    const tree = {} as UrlTree;
    const router = { createUrlTree: vi.fn(() => tree) };
    TestBed.configureTestingModule({
      providers: [
        {
          provide: AuthService,
          useValue: {
            ensureInitialized: () => of({ id: 'reviewer', is_catalogue_reviewer: true }),
          },
        },
        {
          provide: ModerationService,
          useValue: { loadCapabilities: () => of({ can_moderate_community: false }) },
        },
        { provide: Router, useValue: router },
      ],
    });

    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          communityModeratorGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(tree);
    expect(router.createUrlTree).toHaveBeenCalledWith(['/home']);
  });
});
