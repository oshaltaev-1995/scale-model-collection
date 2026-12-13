import { TestBed } from '@angular/core/testing';
import { Router, UrlTree } from '@angular/router';
import { firstValueFrom, Observable, of } from 'rxjs';
import { vi } from 'vitest';

import {
  authenticatedGuard,
  catalogueItemWorkspaceGuard,
  catalogueManagerGuard,
  communityNetworkGuard,
  communityModeratorGuard,
  guestOnlyGuard,
  messagingExchangeGuard,
  ownerAdminGuard,
  routes,
} from './app.routes';
import { AuthService, AuthUser } from './core/auth.service';
import { ModerationService } from './core/moderation.service';
import { RuntimeCapabilityService } from './core/runtime-capability.service';
import { catalogueEditorPendingChangesGuard } from './ui/editor-unsaved-changes';

describe('Catalogue editor navigation', () => {
  it('protects editor changes on routes and query-context transitions', () => {
    for (const path of [
      'catalogue/manage',
      'catalogue/manage/items/:catalogueItemId',
      'catalogue/logos',
    ]) {
      const route = routes.find((candidate) => candidate.path === path);
      expect(route?.canDeactivate).toContain(catalogueEditorPendingChangesGuard);
      expect(route?.runGuardsAndResolvers).toBe('paramsOrQueryParamsChange');
    }
    expect(routes.find((route) => route.path === 'admin/catalogue-archive')?.canActivate).toContain(
      ownerAdminGuard,
    );
  });
});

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

  it('protects the private account and favourites while leaving capability action pages accessible', () => {
    for (const path of ['account', 'wishlist']) {
      expect(routes.find((route) => route.path === path)?.canActivate).toContain(
        authenticatedGuard,
      );
    }
    for (const path of ['account/confirm-email', 'account/recover']) {
      const route = routes.find((candidate) => candidate.path === path);
      expect(route).toBeDefined();
      expect(route?.canActivate).toBeUndefined();
    }
  });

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
    expect(routes.find((route) => route.path === 'followers')?.canActivate).toContain(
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
    expect(routes.find((route) => route.path === 'account')?.canActivate).toContain(
      authenticatedGuard,
    );
    expect(
      routes.find((route) => route.path === 'notifications/preferences')?.canActivate,
    ).toContain(authenticatedGuard);
    expect(routes.find((route) => route.path === 'catalogue')?.canActivate).not.toContain(
      authenticatedGuard,
    );
    for (const section of ['saratov-lineage', 'nash-avtoprom']) {
      const sectionRoute = routes.find((route) => route.path === `catalogue/sections/${section}`);
      expect(sectionRoute?.loadComponent).toBeDefined();
      expect(sectionRoute?.canActivate).toBeUndefined();
    }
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
    expect(router.createUrlTree).toHaveBeenCalledWith(['/login'], {
      queryParams: { returnUrl: '/home', session: undefined },
    });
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

describe('public project-support route', () => {
  it('keeps project information public while payment availability stays component-configured', () => {
    const route = routes.find((candidate) => candidate.path === 'support-project');
    expect(route?.canActivate).toBeUndefined();
    expect(route?.loadComponent).toBeDefined();
  });
});

describe('public apps route', () => {
  it('keeps platform information public during Closed Alpha', () => {
    const route = routes.find((candidate) => candidate.path === 'apps');
    expect(route?.canActivate).toBeUndefined();
    expect(route?.loadComponent).toBeDefined();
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

describe('catalogueManagerGuard', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('allows an authenticated Catalogue reviewer', async () => {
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
          catalogueManagerGuard({} as never, {} as never),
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
          catalogueManagerGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(tree);
    expect(router.createUrlTree).toHaveBeenCalledWith(['/home']);
  });

  it('allows Owner/Admin through the shared Catalogue management capability', async () => {
    TestBed.configureTestingModule({
      providers: [
        {
          provide: AuthService,
          useValue: {
            ensureInitialized: () =>
              of({ id: 'owner-a', is_catalogue_reviewer: false, is_owner_admin: true }),
          },
        },
        { provide: Router, useValue: { createUrlTree: vi.fn() } },
      ],
    });
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          catalogueManagerGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(true);
  });

  it('protects owner Catalogue image submission with the Owner/Admin guard', () => {
    const upload = routes.find((route) => route.path === 'catalogue/media');
    expect(upload?.canActivate).toContain(ownerAdminGuard);
    expect(upload?.loadComponent).toBeTypeOf('function');
    const history = routes.find((route) => route.path === 'catalogue/contributions');
    expect(history?.canActivate).toContain(authenticatedGuard);
  });
});

describe('catalogueItemWorkspaceGuard', () => {
  afterEach(() => TestBed.resetTestingModule());

  function route(itemId: string) {
    return { paramMap: { get: () => itemId } } as never;
  }

  it('uses one route for create and resume so item context is retained', () => {
    const workspace = routes.find(
      (candidate) => candidate.path === 'catalogue/manage/items/:catalogueItemId',
    );
    expect(workspace?.canActivate).toContain(catalogueItemWorkspaceGuard);
    expect(
      routes.find((candidate) => candidate.path === 'catalogue/manage/items/new'),
    ).toBeUndefined();
  });

  it('allows an Owner to create and resume an item', async () => {
    TestBed.configureTestingModule({
      providers: [
        {
          provide: AuthService,
          useValue: {
            ensureInitialized: () =>
              of({ id: 'owner-a', is_catalogue_reviewer: false, is_owner_admin: true }),
          },
        },
        { provide: Router, useValue: { createUrlTree: vi.fn() } },
      ],
    });

    for (const itemId of ['new', 'item-a']) {
      expect(
        await firstValueFrom(
          TestBed.runInInjectionContext(() =>
            catalogueItemWorkspaceGuard(route(itemId), {} as never),
          ) as Observable<boolean | UrlTree>,
        ),
      ).toBe(true);
    }
  });

  it('keeps the modern model editor exclusive to Owner/Admin for existing and new items', async () => {
    const tree = {} as UrlTree;
    const router = { createUrlTree: vi.fn(() => tree) };
    TestBed.configureTestingModule({
      providers: [
        {
          provide: AuthService,
          useValue: {
            ensureInitialized: () =>
              of({ id: 'reviewer-a', is_catalogue_reviewer: true, is_owner_admin: false }),
          },
        },
        { provide: Router, useValue: router },
      ],
    });

    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          catalogueItemWorkspaceGuard(route('item-a'), {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(tree);
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          catalogueItemWorkspaceGuard(route('new'), {} as never),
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
