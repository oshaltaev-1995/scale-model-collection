import { Location } from '@angular/common';
import { provideLocationMocks } from '@angular/common/testing';
import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router, UrlTree } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { firstValueFrom, Observable, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import {
  authenticatedGuard,
  deferredWorkspaceGuard,
  legacyHomeGuard,
  catalogueItemWorkspaceGuard,
  catalogueManagerGuard,
  communityNetworkGuard,
  communityModerationGuard,
  guestOnlyGuard,
  messagingExchangeGuard,
  ownerAdminGuard,
  pendingChangesGuard,
  profileMemberGuard,
  routes,
} from './app.routes';
import { AccountApiService } from './account/account-api.service';
import { AccountPage } from './account/account-page';
import { AuthService, AuthUser, SignOutNavigation } from './core/auth.service';
import { ModerationService } from './core/moderation.service';
import { RuntimeCapabilityService } from './core/runtime-capability.service';
import { ReleaseFeatures } from './core/release-features';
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
    for (const section of ['users', 'invitations', 'audit']) {
      const route = routes.find((candidate) => candidate.path === 'admin/' + section);
      expect(route?.canActivate).toContain(ownerAdminGuard);
      expect(route?.canDeactivate).toContain(pendingChangesGuard);
      expect(route?.data?.['section']).toBe(section);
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

  it('only signs out after leaving the editor is confirmed and allows retry on failure', async () => {
    let canLeave = false;
    const endSession = vi
      .fn()
      .mockReturnValueOnce(throwError(() => new Error('Offline')))
      .mockReturnValueOnce(of({ code: 'AUTH_LOGGED_OUT' }));
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'edit', component: CurrentReleasePage, canDeactivate: [() => canLeave] },
          {
            path: 'login',
            component: LegacyReleasePage,
            canActivate: [guestOnlyGuard],
            data: { mode: 'login' },
          },
        ]),
        { provide: AuthService, useValue: { user: () => user, endSession } },
      ],
    });
    await RouterTestingHarness.create('/edit');
    const router = TestBed.inject(Router);
    const cancelled = new SignOutNavigation(user.id);
    expect(await router.navigate(['/login'], { info: cancelled })).toBe(false);
    expect(cancelled.failed).toBe(false);
    expect(endSession).not.toHaveBeenCalled();
    expect(router.url).toBe('/edit');

    canLeave = true;
    const failed = new SignOutNavigation(user.id);
    expect(await router.navigate(['/login'], { info: failed })).toBe(false);
    expect(failed.failed).toBe(true);
    expect(router.url).toBe('/edit');
    expect(endSession).toHaveBeenCalledTimes(1);

    expect(await router.navigate(['/login'], { info: new SignOutNavigation(user.id) })).toBe(true);
    expect(endSession).toHaveBeenCalledTimes(2);
    expect(router.url).toBe('/login');
  });

  it('completes sign-out if a second link is followed before the server replies', async () => {
    const viewer = signal<AuthUser | null>(user);
    const reply = new Subject<void>();
    const endSession = vi.fn(() => reply);
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: '', component: CurrentReleasePage },
          { path: 'catalogue', component: CurrentReleasePage },
          {
            path: 'login',
            component: LegacyReleasePage,
            canActivate: [guestOnlyGuard],
            data: { mode: 'login' },
          },
        ]),
        {
          provide: AuthService,
          useValue: { user: viewer, ensureInitialized: () => of(viewer()), endSession },
        },
      ],
    });
    await RouterTestingHarness.create('/');
    const router = TestBed.inject(Router);
    const signingOut = router.navigate(['/login'], { info: new SignOutNavigation(user.id) });
    await vi.waitFor(() => expect(endSession).toHaveBeenCalledOnce());
    await router.navigate(['/catalogue']);
    expect(await signingOut).toBe(false);
    expect(reply.observed).toBe(true);
    viewer.set(null);
    reply.next();
    reply.complete();
    await vi.waitFor(() => expect(router.url).toBe('/login'));
    expect(endSession).toHaveBeenCalledOnce();
  });

  it('ignores plain login navigation and sign-out requests for another account', async () => {
    const endSession = vi.fn();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: '', component: CurrentReleasePage },
          {
            path: 'login',
            component: LegacyReleasePage,
            canActivate: [guestOnlyGuard],
            data: { mode: 'login' },
          },
        ]),
        {
          provide: AuthService,
          useValue: { user: () => user, ensureInitialized: () => of(user), endSession },
        },
      ],
    });
    await RouterTestingHarness.create('/');
    const router = TestBed.inject(Router);
    for (const info of [undefined, { userId: user.id }, new SignOutNavigation('user-b')]) {
      await router.navigate(['/login'], { info });
      expect(router.url).toBe('/');
      expect(endSession).not.toHaveBeenCalled();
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
    expect(router.createUrlTree).toHaveBeenCalledWith(['/']);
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
    expect(routes.find((route) => route.path === 'collectors')?.canActivate).toContain(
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
    expect(router.createUrlTree).toHaveBeenCalledWith(['/']);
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
    for (const path of ['u/:handle', 'community', 'messages', 'saved', 'notifications']) {
      const guards = routes.find((route) => route.path === path)?.canActivate;
      expect(guards).toContain(authenticatedGuard);
      expect(guards).toContain(profileMemberGuard);
    }
    expect(routes.find((route) => route.path === 'profile')?.canActivate).not.toContain(
      profileMemberGuard,
    );
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          authenticatedGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(tree);
    expect(router.createUrlTree).toHaveBeenCalledWith(['/login'], {
      queryParams: { returnUrl: '/', session: undefined },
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
    expect(router.createUrlTree).toHaveBeenCalledWith(['/']);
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
  it('retains the platform route behind release availability', () => {
    const route = routes.find((candidate) => candidate.path === 'apps');
    expect(route?.canMatch).toContain(deferredWorkspaceGuard);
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
    expect(router.createUrlTree).toHaveBeenCalledWith(['/']);
  });
});

describe('catalogueManagerGuard', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('allows a site administrator', async () => {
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
                is_site_admin: true,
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

  it.each([true, false])('rejects a user regardless of legacy grant %s', async (legacy) => {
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
                is_catalogue_reviewer: legacy,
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
    expect(router.createUrlTree).toHaveBeenCalledWith(['/']);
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
    expect(router.createUrlTree).toHaveBeenCalledWith(['/']);
  });
});

describe('communityModerationGuard', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('protects the moderation route with the dedicated server capability', async () => {
    TestBed.configureTestingModule({
      providers: [
        {
          provide: AuthService,
          useValue: { ensureInitialized: () => of({ id: 'admin', is_site_admin: true }) },
        },
        {
          provide: ModerationService,
          useValue: { loadCapabilities: () => of({ can_moderate_community: true }) },
        },
        { provide: Router, useValue: { createUrlTree: vi.fn() } },
      ],
    });

    expect(routes.find((route) => route.path === 'moderation')?.canActivate).toContain(
      communityModerationGuard,
    );
    expect(
      await firstValueFrom(
        TestBed.runInInjectionContext(() =>
          communityModerationGuard({} as never, {} as never),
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
          communityModerationGuard({} as never, {} as never),
        ) as Observable<boolean | UrlTree>,
      ),
    ).toBe(tree);
    expect(router.createUrlTree).toHaveBeenCalledWith(['/']);
  });
});

@Component({ selector: 'app-current-release-test', template: '<p>Allowed current page</p>' })
class CurrentReleasePage {
  canDeactivate() {
    return true;
  }
}
@Component({ selector: 'app-legacy-release-test', template: '<p>Legacy page</p>' })
class LegacyReleasePage {}

const DEFERRED_DESTINATIONS = [
  '/demo/collections',
  '/getting-started',
  '/collections/local',
  '/collections/old-list',
  '/items/item-a',
  '/items/old/deep',
  '/transfers',
  '/analytics',
  '/profile',
  '/privacy',
  '/feed',
  '/following',
  '/followers',
  '/collectors',
  '/saved',
  '/community',
  '/community/posts/post-a',
  '/messages',
  '/messages/conversation-a',
  '/notifications',
  '/notifications/preferences',
  '/moderation',
  '/s/share-token',
  '/u/collector',
  '/u/collector/collections/garage',
  '/u/collector/items/item-a',
  '/catalogue/contributions',
  '/catalogue/media',
  '/catalogue/media-review',
  '/catalogue/duplicates',
  '/catalogue/media/legacy',
  '/catalogue/media-review/legacy',
  '/catalogue/logos/legacy',
  '/catalogue/contributions/legacy',
  '/catalogue/duplicates/legacy',
  '/%63ollections/local;view=all',
];

describe('Catalogue-only web release routing', () => {
  afterEach(() => TestBed.resetTestingModule());

  async function prepare(user: { id: string; is_owner_admin?: boolean } | null, native = false) {
    const auth = { ensureInitialized: vi.fn(() => of(user)) };
    const capabilities = { load: vi.fn(() => of(true)), loadCommunity: vi.fn(() => of(true)) };
    const moderation = { loadCapabilities: vi.fn(() => of({ can_moderate_community: true })) };
    const legacyLoad = vi.fn(() => Promise.resolve(LegacyReleasePage));
    const demoLoad = vi.fn(() => Promise.resolve([{ path: '**', component: LegacyReleasePage }]));
    const testRoutes = routes.map((route) => {
      if (route.path === 'unavailable' || route.path === '**') return route;
      if (route.path === 'demo' && route.loadChildren) return { ...route, loadChildren: demoLoad };
      if (route.canMatch?.includes(deferredWorkspaceGuard)) {
        return {
          ...route,
          component: route.component ? LegacyReleasePage : undefined,
          loadComponent: route.loadComponent ? legacyLoad : undefined,
        };
      }
      if (route.path === 'home') return { ...route, loadComponent: legacyLoad };
      return { ...route, component: CurrentReleasePage, loadComponent: undefined };
    });
    await TestBed.configureTestingModule({
      providers: [
        provideRouter(testRoutes),
        { provide: AuthService, useValue: auth },
        { provide: RuntimeCapabilityService, useValue: capabilities },
        { provide: ModerationService, useValue: moderation },
        {
          provide: ReleaseFeatures,
          useValue: {
            personalCollectionsEnabled: native,
            legacyWorkspaceEnabled: native,
            socialEnabled: false,
            exchangeEnabled: false,
          },
        },
      ],
    }).compileComponents();
    const harness = await RouterTestingHarness.create('/');
    return {
      harness,
      router: TestBed.inject(Router),
      auth,
      capabilities,
      moderation,
      legacyLoad,
      demoLoad,
    };
  }

  it.each(['/collections', '/collections/new', '/collections/models/abc'])(
    'requires sign-in on %s and preserves the return URL',
    async (path) => {
      const { harness, router } = await prepare(null);
      await harness.navigateByUrl(path);
      expect(router.url.split('?')[0]).toBe('/login');
      expect(router.parseUrl(router.url).queryParams['returnUrl']).toBe(path);
    },
  );

  it.each([null, { id: 'ordinary' }, { id: 'owner', is_owner_admin: true }])(
    'blocks legacy pages before component, auth or capability calls for %j',
    async (user) => {
      const { harness, router, auth, capabilities, moderation, legacyLoad, demoLoad } =
        await prepare(user);
      for (const destination of DEFERRED_DESTINATIONS) {
        await harness.navigateByUrl(destination);
        expect(router.url).toBe('/unavailable');
        expect(harness.routeNativeElement?.textContent).toContain('Not available yet');
        expect(harness.routeNativeElement?.querySelector('a[href="/catalogue"]')).not.toBeNull();
        expect(harness.routeNativeElement?.querySelector('a[href="/collections"]')).toBeNull();
      }
      expect(legacyLoad).not.toHaveBeenCalled();
      expect(demoLoad).not.toHaveBeenCalled();
      expect(auth.ensureInitialized).not.toHaveBeenCalled();
      expect(capabilities.load).not.toHaveBeenCalled();
      expect(capabilities.loadCommunity).not.toHaveBeenCalled();
      expect(moderation.loadCapabilities).not.toHaveBeenCalled();
      await harness.navigateByUrl('/home');
      expect(router.url).toBe('/');
      await harness.navigateByUrl('/demo');
      expect(router.url).toBe('/');
      expect(demoLoad).not.toHaveBeenCalled();
      expect(legacyLoad).not.toHaveBeenCalled();
    },
  );

  it('keeps current public routes, private account/favourites and Owner editors behind their own auth rules', async () => {
    const { harness, router, auth } = await prepare({ id: 'owner', is_owner_admin: true });
    for (const path of [
      '/catalogue',
      '/catalogue/search?q=bus&page=2',
      '/catalogue/items/model-a',
      '/account',
      '/wishlist',
      '/admin',
      '/admin/catalogue-archive',
      '/catalogue/manage?kind=manufacturers&create=1',
      '/catalogue/manage/items/new',
      '/catalogue/logos?kind=manufacturer_group&target=soviet-factory-models&locale_scope=ru',
    ]) {
      await harness.navigateByUrl(path);
      expect(router.url).toBe(path);
    }
    expect(auth.ensureInitialized).toHaveBeenCalled();
    await harness.navigateByUrl('/login');
    expect(router.url).toBe('/');
  });

  it.each([
    [null, '/login'],
    [{ id: 'ordinary' }, '/'],
    [{ id: 'reviewer', is_catalogue_reviewer: true }, '/'],
  ] as const)('protects the logo editor with the Owner guard for %j', async (user, destination) => {
    const { harness, router, auth } = await prepare(user);
    await harness.navigateByUrl(
      '/catalogue/logos?kind=manufacturer_group&target=soviet-factory-models',
    );
    expect(router.url).toBe(destination);
    expect(auth.ensureInitialized).toHaveBeenCalled();
  });

  it('drops stale collection intent from legacy section redirects while keeping Catalogue filters', async () => {
    const { harness, router } = await prepare(null);
    await harness.navigateByUrl(
      '/catalogue?maker=soviet-factory-models&addToCollection=collection-a&ownership=owned',
    );
    expect(router.url).toBe('/catalogue/sections/soviet-factory-models');
    await harness.navigateByUrl(
      '/catalogue?maker=soviet-factory-models&q=GAZ&page=2&addToCollection=collection-a&ownership=owned',
    );
    const url = router.parseUrl(router.url);
    expect(router.url.split('?')[0]).toBe('/catalogue/search');
    expect(url.queryParams).toEqual({ maker: 'soviet-factory-models', q: 'GAZ', page: '2' });
  });

  it('keeps private current pages behind login and renders an unknown address as a real 404', async () => {
    const { harness, router } = await prepare(null);
    await harness.navigateByUrl('/wishlist');
    expect(router.url).toBe('/login?returnUrl=%2Fwishlist');
    await harness.navigateByUrl('/unrecognized-page');
    expect(router.url).toBe('/unrecognized-page');
    expect(harness.routeNativeElement?.textContent).toContain('Page not found');
    expect(harness.routeNativeElement?.textContent).not.toContain('Your collection is unchanged');
  });

  it('retains the existing native local workspace and native Home route', async () => {
    expect(routes.find((route) => route.path === 'home')?.canMatch).toContain(legacyHomeGuard);
    const { harness, router, legacyLoad } = await prepare(null, true);
    await harness.navigateByUrl('/collections/local');
    expect(router.url).toBe('/collections/local');
    expect(harness.routeNativeElement?.textContent).toContain('Legacy page');
    await harness.navigateByUrl('/home');
    expect(router.url).toBe('/home');
    expect(legacyLoad).toHaveBeenCalledOnce();
  });
});

describe('Account draft navigation', () => {
  afterEach(() => TestBed.resetTestingModule());

  async function prepareAccount() {
    const user = signal({ id: 'account-viewer', email: 'account@example.test' });
    const accountRoute = routes.find((route) => route.path === 'account')!;
    expect(accountRoute.canDeactivate).toContain(catalogueEditorPendingChangesGuard);
    const api = {
      profile: vi.fn(() =>
        of({
          account_name: 'Saved private name',
          email: 'account@example.test',
          pending_email: null,
        }),
      ),
      favouritesCount: vi.fn(() => of(2)),
      saveName: vi.fn(),
      requestEmail: vi.fn(),
      errorMessage: vi.fn(() => 'Unavailable'),
    };
    await TestBed.configureTestingModule({
      providers: [
        provideRouter([accountRoute, { path: 'wishlist', component: CurrentReleasePage }]),
        provideLocationMocks(),
        {
          provide: AuthService,
          useValue: {
            user,
            ensureInitialized: vi.fn(() => of(user())),
            legalAcceptanceStatus: vi.fn(() =>
              of({ terms_accepted: true, privacy_policy_acknowledged: true }),
            ),
            handleError: vi.fn(() => 'Unavailable'),
          },
        },
        { provide: AccountApiService, useValue: api },
        { provide: ReleaseFeatures, useValue: { exchangeEnabled: false } },
      ],
    }).compileComponents();
    const harness = await RouterTestingHarness.create('/wishlist');
    // Harness navigation is imperative; install the normal popstate listener for Back.
    TestBed.inject(Router).initialNavigation();
    await harness.navigateByUrl('/account', AccountPage);
    const root = harness.routeNativeElement!;
    const name = root.querySelector<HTMLInputElement>('#account-name')!;
    name.value = 'Draft private name';
    name.dispatchEvent(new Event('input', { bubbles: true }));
    harness.detectChanges();
    return { harness, router: TestBed.inject(Router), root, name, api };
  }

  async function leaveDialog(harness: RouterTestingHarness): Promise<HTMLElement> {
    let dialog: HTMLElement | null = null;
    await vi.waitFor(() => {
      harness.detectChanges();
      dialog =
        harness.routeNativeElement?.querySelector<HTMLElement>('[role="alertdialog"]') ?? null;
      expect(dialog).not.toBeNull();
    });
    return dialog!;
  }

  function choose(dialog: HTMLElement, label: string): void {
    [...dialog.querySelectorAll<HTMLButtonElement>('button')]
      .find((button) => button.textContent?.trim() === label)!
      .click();
  }

  it('uses the real account route guard for a Favourites link, preserving Stay and disposing only on Leave', async () => {
    const { harness, router, root, name, api } = await prepareAccount();
    const favourites = root.querySelector<HTMLAnchorElement>('a[href="/wishlist"]')!;
    favourites.focus();
    favourites.click();
    choose(await leaveDialog(harness), 'Stay');
    await vi.waitFor(() => expect(router.url).toBe('/account'));
    harness.detectChanges();
    expect(name.value).toBe('Draft private name');
    expect(document.activeElement).toBe(favourites);
    expect(api.saveName).not.toHaveBeenCalled();

    const navigation = router.navigateByUrl('/wishlist');
    choose(await leaveDialog(harness), 'Leave without saving');
    expect(await navigation).toBe(true);
    expect(router.url).toBe('/wishlist');
    expect(harness.routeNativeElement?.textContent).toContain('Allowed current page');
    await harness.navigateByUrl('/account', AccountPage);
    expect(
      harness.routeNativeElement?.querySelector<HTMLInputElement>('#account-name')?.value,
    ).toBe('Saved private name');
    expect(api.saveName).not.toHaveBeenCalled();
    expect(api.requestEmail).not.toHaveBeenCalled();
  });

  it('protects the same account draft on browser Back and restores it when staying', async () => {
    const { harness, router, name, api } = await prepareAccount();
    name.focus();
    TestBed.inject(Location).back();
    choose(await leaveDialog(harness), 'Stay');
    await vi.waitFor(() => expect(router.url).toBe('/account'));
    harness.detectChanges();
    expect(name.value).toBe('Draft private name');
    expect(document.activeElement).toBe(name);
    expect(api.saveName).not.toHaveBeenCalled();
    expect(api.requestEmail).not.toHaveBeenCalled();
  });
});
