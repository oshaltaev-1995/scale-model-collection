import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Location } from '@angular/common';
import { provideLocationMocks } from '@angular/common/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { BehaviorSubject, of, Subject, throwError } from 'rxjs';
import { signal } from '@angular/core';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { FollowService, IncomingFollowersPageResponse } from '../core/follow.service';
import { FollowersReturnContextService } from '../core/followers-return-context.service';
import { FollowersPage } from './followers-page';

describe('FollowersPage', () => {
  afterEach(() => {
    sessionStorage.clear();
    TestBed.resetTestingModule();
  });

  it('renders safe active identity and a detail-free private follower with an exact total', async () => {
    const { fixture } = await createFixture(vi.fn(() => of(page)));
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Public Follower');
    expect(root.textContent).toContain('@public-follower');
    expect(root.textContent).toContain('Private follower');
    expect(root.querySelector('.followers-count strong')?.textContent).toBe('2');
    expect(root.textContent).not.toContain('private@example.com');
    expect(root.querySelector('a[href^="/u/public-follower"]')).not.toBeNull();
  });

  it('records bounded return state on the source URL before profile navigation', async () => {
    const { fixture } = await createFixture(vi.fn(() => of(page)));
    const location = TestBed.inject(Location);
    const replaceState = vi.spyOn(location, 'replaceState');
    (
      fixture.componentInstance as unknown as {
        rememberReturn(entry: typeof activeEntry): void;
      }
    ).rememberReturn(activeEntry);
    expect(replaceState).toHaveBeenCalledWith(
      expect.stringMatching(/^\/followers\?followersReturn=/u),
      '',
      null,
    );
  });

  it('keeps a confirmed removal absent when the authoritative refresh fails', async () => {
    const listIncoming = vi
      .fn()
      .mockReturnValueOnce(of(page))
      .mockReturnValueOnce(throwError(() => new Error('refresh failed')));
    const removeIncomingRelationship = vi.fn(() => of(undefined));
    const { fixture } = await createFixture(listIncoming, removeIncomingRelationship);
    const root = fixture.nativeElement as HTMLElement;
    const buttons = [...root.querySelectorAll<HTMLButtonElement>('button')].filter((button) =>
      button.textContent?.includes('Remove'),
    );
    buttons[0]?.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(removeIncomingRelationship).toHaveBeenCalledWith(activeEntry.relationship_id);
    expect(root.textContent).not.toContain('Public Follower');
    expect(root.textContent).toContain('was removed, but the list could not be refreshed');
    expect(root.querySelector('.followers-count strong')?.textContent).toBe('1');
  });

  it('rejects malformed route state without broadening to the first page', async () => {
    const query = new BehaviorSubject(convertToParamMap({ cursor: 'bad!', unknown: '1' }));
    const listIncoming = vi.fn(() => of(page));
    const { fixture } = await createFixture(listIncoming, undefined, query);
    const root = fixture.nativeElement as HTMLElement;
    expect(listIncoming).not.toHaveBeenCalled();
    expect(root.textContent).toContain('link is no longer valid');
  });

  it('offers an explicit first-page recovery for a server-rejected opaque cursor', async () => {
    const query = new BehaviorSubject(convertToParamMap({ cursor: 'opaque-but-stale' }));
    const listIncoming = vi.fn(() => throwError(() => new Error('invalid cursor')));
    const { fixture } = await createFixture(listIncoming, undefined, query, undefined, () => true);
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.workspace-message button')?.click();
    expect(navigate).toHaveBeenCalledWith(['/followers']);
  });

  it('fences a previous account response and reloads for the new account', async () => {
    const first = new Subject<IncomingFollowersPageResponse>();
    const secondPage = {
      items: [{ ...activeEntry, relationship_id: '20000000-0000-4000-8000-000000000099' }],
      total: 1,
      next_cursor: null,
    };
    const listIncoming = vi
      .fn()
      .mockReturnValueOnce(first.asObservable())
      .mockReturnValueOnce(of(secondPage));
    const account = signal<{ id: string } | null>({ id: 'owner-a' });
    const { fixture } = await createFixture(listIncoming, undefined, undefined, account);
    account.set({ id: 'owner-b' });
    fixture.detectChanges();
    await fixture.whenStable();
    first.next(page);
    first.complete();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(listIncoming).toHaveBeenCalledTimes(2);
    expect(root.querySelector('.followers-count strong')?.textContent).toBe('1');
    expect(root.textContent).not.toContain('Private follower');
  });

  it('lets the next page remove a follower after the previous DELETE completes late', async () => {
    const deleteA = new Subject<void>();
    const listIncoming = vi
      .fn()
      .mockReturnValueOnce(of({ ...page, items: [activeEntry], total: 2, next_cursor: 'page-two' }))
      .mockReturnValueOnce(of({ items: [secondEntry], total: 2, next_cursor: null }))
      .mockReturnValueOnce(of({ items: [], total: 1, next_cursor: null }));
    const removeIncomingRelationship = vi.fn((relationshipId: string) =>
      relationshipId === activeEntry.relationship_id ? deleteA.asObservable() : of(undefined),
    );
    const harness = await createRouterHarness(listIncoming, removeIncomingRelationship);
    const router = TestBed.inject(Router);

    harness.routeNativeElement
      ?.querySelector<HTMLButtonElement>('button.secondary-action')
      ?.click();
    harness.detectChanges();
    const next = [
      ...(harness.routeNativeElement?.querySelectorAll<HTMLAnchorElement>('a') ?? []),
    ].find((link) => link.textContent?.trim() === 'Next');
    next?.click();
    await vi.waitFor(() => expect(router.url).toContain('cursor=page-two'));
    harness.detectChanges();
    expect(harness.routeNativeElement?.textContent).toContain('Second Follower');

    deleteA.next();
    deleteA.complete();
    harness.detectChanges();
    const removeB = harness.routeNativeElement?.querySelector<HTMLButtonElement>(
      'li[data-follower-id="20000000-0000-4000-8000-000000000061"] button',
    );
    removeB?.click();
    await vi.waitFor(() => expect(removeIncomingRelationship).toHaveBeenCalledTimes(2));
    expect(removeIncomingRelationship).toHaveBeenLastCalledWith(secondEntry.relationship_id);
  });

  it('does not double-decrement a newer authoritative total during overlapping removals', async () => {
    const deleteA = new Subject<void>();
    const deleteB = new Subject<void>();
    const refreshedAfterA = new Subject<IncomingFollowersPageResponse>();
    const listIncoming = vi
      .fn()
      .mockReturnValueOnce(
        of({ items: [activeEntry, secondEntry, thirdEntry], total: 3, next_cursor: null }),
      )
      .mockReturnValueOnce(refreshedAfterA.asObservable())
      .mockReturnValueOnce(throwError(() => new Error('refresh after B failed')));
    const removeIncomingRelationship = vi.fn((relationshipId: string) => {
      if (relationshipId === activeEntry.relationship_id) return deleteA.asObservable();
      return deleteB.asObservable();
    });
    const { fixture } = await createFixture(listIncoming, removeIncomingRelationship);
    const root = fixture.nativeElement as HTMLElement;

    root
      .querySelector<HTMLButtonElement>(
        `li[data-follower-id="${activeEntry.relationship_id}"] button`,
      )
      ?.click();
    deleteA.next();
    deleteA.complete();
    fixture.detectChanges();
    root
      .querySelector<HTMLButtonElement>(
        `li[data-follower-id="${secondEntry.relationship_id}"] button`,
      )
      ?.click();
    refreshedAfterA.next({ items: [thirdEntry], total: 1, next_cursor: null });
    refreshedAfterA.complete();
    fixture.detectChanges();
    deleteB.next();
    deleteB.complete();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(root.textContent).toContain('Third Follower');
    expect(root.textContent).not.toContain('Second Follower');
    expect(root.querySelector('.followers-count strong')?.textContent).toBe('1');
    expect(root.textContent).toContain('was removed, but the list could not be refreshed');
  });

  it('does not render the previous page when a valid next cursor is rejected', async () => {
    const listIncoming = vi
      .fn()
      .mockReturnValueOnce(
        of({ ...page, items: [activeEntry], total: 2, next_cursor: 'rejected-cursor' }),
      )
      .mockReturnValueOnce(throwError(() => new Error('invalid cursor')));
    const harness = await createRouterHarness(listIncoming, undefined, () => true);
    const router = TestBed.inject(Router);
    const next = [
      ...(harness.routeNativeElement?.querySelectorAll<HTMLAnchorElement>('a') ?? []),
    ].find((link) => link.textContent?.trim() === 'Next');
    next?.click();
    await vi.waitFor(() => expect(router.url).toContain('cursor=rejected-cursor'));
    harness.detectChanges();

    expect(harness.routeNativeElement?.textContent).not.toContain('Public Follower');
    expect(harness.routeNativeElement?.textContent).toContain('Follow request unavailable');
    expect(harness.routeNativeElement?.querySelector('.followers-count')).toBeNull();
  });

  it('falls back to the heading when a returned follower row has vanished', async () => {
    const frame = vi
      .spyOn(window, 'requestAnimationFrame')
      .mockImplementation((callback) => (callback(0), 1));
    vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined);
    const context = {
      validKey: (value: string | null | undefined): value is string => Boolean(value),
      read: () => ({
        version: 1 as const,
        userId: 'owner-a',
        savedAt: Date.now(),
        cursor: null,
        scrollY: 640,
        focusRelationshipId: '90000000-0000-4000-8000-000000000099',
      }),
      createKey: () => '11111111-1111-4111-8111-111111111111',
      save: vi.fn(),
    };
    const harness = await createRouterHarness(
      vi.fn(() => of({ items: [activeEntry], total: 1, next_cursor: null })),
      undefined,
      undefined,
      '/followers?followersReturn=11111111-1111-4111-8111-111111111111',
      context,
    );
    harness.detectChanges();

    expect(harness.routeNativeElement?.querySelector('#followers-heading')).toBe(
      document.activeElement,
    );
    expect(window.scrollTo).toHaveBeenCalledWith({ top: 0, behavior: 'auto' });
    frame.mockRestore();
  });
});

async function createFixture(
  listIncoming: ReturnType<typeof vi.fn>,
  removeIncomingRelationship: ReturnType<typeof vi.fn> = vi.fn(() => of(undefined)),
  query = new BehaviorSubject(convertToParamMap({})),
  account = signal<{ id: string } | null>({ id: 'owner-a' }),
  isIncomingCursorInvalid = () => false,
): Promise<{ fixture: ComponentFixture<FollowersPage> }> {
  const route = {
    queryParamMap: query.asObservable(),
    snapshot: {
      get queryParamMap() {
        return query.value;
      },
    },
  };
  await TestBed.configureTestingModule({
    imports: [FollowersPage],
    providers: [
      provideRouter([]),
      { provide: ActivatedRoute, useValue: route },
      { provide: AuthService, useValue: { user: account } },
      {
        provide: FollowService,
        useValue: {
          listIncoming,
          removeIncomingRelationship,
          isIncomingCursorInvalid,
          errorMessage: () => 'Follow request unavailable',
        },
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(FollowersPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return { fixture };
}

async function createRouterHarness(
  listIncoming: ReturnType<typeof vi.fn>,
  removeIncomingRelationship: ReturnType<typeof vi.fn> = vi.fn(() => of(undefined)),
  isIncomingCursorInvalid = () => false,
  initialUrl = '/followers',
  context?: Partial<FollowersReturnContextService>,
): Promise<RouterTestingHarness> {
  await TestBed.configureTestingModule({
    providers: [
      provideRouter([{ path: 'followers', component: FollowersPage }]),
      provideLocationMocks(),
      { provide: AuthService, useValue: { user: signal({ id: 'owner-a' }) } },
      ...(context ? [{ provide: FollowersReturnContextService, useValue: context }] : []),
      {
        provide: FollowService,
        useValue: {
          listIncoming,
          removeIncomingRelationship,
          isIncomingCursorInvalid,
          errorMessage: () => 'Follow request unavailable',
        },
      },
    ],
  }).compileComponents();
  TestBed.inject(Router).setUpLocationChangeListener();
  const harness = await RouterTestingHarness.create(initialUrl);
  harness.detectChanges();
  return harness;
}

const activeEntry = {
  relationship_id: '10000000-0000-4000-8000-000000000051',
  followed_at: '2026-10-31T08:00:00Z',
  available: true,
  profile: {
    handle: 'public-follower',
    display_name: 'Public Follower',
    profile_path: '/u/public-follower',
  },
};

const secondEntry = {
  ...activeEntry,
  relationship_id: '20000000-0000-4000-8000-000000000061',
  profile: {
    handle: 'second-follower',
    display_name: 'Second Follower',
    profile_path: '/u/second-follower',
  },
};

const thirdEntry = {
  ...activeEntry,
  relationship_id: '30000000-0000-4000-8000-000000000071',
  profile: {
    handle: 'third-follower',
    display_name: 'Third Follower',
    profile_path: '/u/third-follower',
  },
};

const page: IncomingFollowersPageResponse = {
  items: [
    activeEntry,
    {
      relationship_id: '10000000-0000-4000-8000-000000000052',
      followed_at: '2026-10-30T08:00:00Z',
      available: false,
      profile: null,
    },
  ],
  total: 2,
  next_cursor: null,
};
