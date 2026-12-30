import { Location } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { provideLocationMocks } from '@angular/common/testing';
import { ChangeDetectorRef, Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import {
  ActivatedRoute,
  convertToParamMap,
  NavigationEnd,
  provideRouter,
  Router,
} from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { BehaviorSubject, filter, firstValueFrom, of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { CommunityService } from '../core/community.service';
import { ExchangeService } from '../core/exchange.service';
import { FollowService } from '../core/follow.service';
import { MessagingService } from '../core/messaging.service';
import { PublicProfileService } from '../core/public-profile.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { PublicProfilePage } from './public-profile-page';

@Component({ template: '<p>Conversation test page</p>' })
class ConversationTestPage {}

describe('PublicProfilePage', () => {
  afterEach(() => {
    sessionStorage.clear();
    TestBed.resetTestingModule();
  });

  it.each([
    ['Collection', 'collections/numbered-saratov', false],
    ['Exchange fund', 'items/exchange-item', true],
  ] as const)(
    'restores %s on Back without adding a tab visit to history',
    async (tab, target, signedIn) => {
      const { harness, location, navigate, tabs, active } = await profileHistory(signedIn);
      const initial = location.getState();
      const select = (name: string) => {
        tabs()
          .find((button) => button.textContent?.trim() === name)!
          .click();
        harness.detectChanges();
      };
      select('Collection');
      select('Posts');
      select(tab);
      expect(location.getState()).toMatchObject(initial as object);
      expect(location.path(true)).toBe('/u/collector-43?preview=0#profile');
      const card = harness.routeNativeElement!.querySelector<HTMLAnchorElement>(
        'a[href="/u/collector-43/' + target + '"]',
      )!;
      await navigate(() => card.click());
      await navigate(() => location.back());
      expect(active()).toBe(tab);
      await navigate(() => location.back());
      expect(location.path()).toBe('/collectors');
      await navigate(() => location.forward());
      expect(active()).toBe(tab);
    },
  );

  it('only restores available tabs for the same profile and keeps paginated models visible', async () => {
    const { harness, location, navigate, tabs, active, exchange, posts } =
      await profileHistory(true);
    tabs().at(-1)!.click();
    harness.detectChanges();
    const saved = location.getState() as Record<string, unknown>;
    await navigate(() =>
      harness
        .routeNativeElement!.querySelector<HTMLAnchorElement>(
          'a[href="/u/collector-43/items/exchange-item"]',
        )!
        .click(),
    );
    exchange.set(false);
    await navigate(() => location.back());
    expect(active()).toBe('Posts');
    posts.set(false);
    expect(active()).toBe('Collection');
    posts.set(true);
    exchange.set(true);
    await TestBed.inject(Router).navigateByUrl('/u/collector-b', { state: saved });
    expect(active()).toBe('Posts');
    await harness.navigateByUrl('/u/collector-b?itemsPage=2');
    expect(active()).toBe('Collection');
  });

  it('renders only public allowlisted identity fields and suppresses legacy links', async () => {
    const getPublic = vi.fn(() =>
      of({
        handle: 'collector-43',
        display_name: 'Коллекционер 43',
        bio: 'A public biography',
        location: 'Helsinki',
        interests: ['Soviet models'],
        links: [{ label: 'Reference', url: 'https://example.com' }],
        joined_at: '2026-09-17T00:00:00Z',
      }),
    );
    const getPublicContent = vi.fn(() => of(profileContent));
    const fixture = await createFixture(getPublic, getPublicContent);
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Коллекционер 43');
    expect(root.textContent).toContain('@collector-43');
    expect(root.textContent).toContain('Soviet models');
    expect(root.querySelector('a[href="https://example.com"]')).toBeNull();
    expect(root.textContent).not.toContain('Reference');
    expect(root.textContent).not.toContain('email');
    expect(getPublic).toHaveBeenCalledWith('collector-43');
    expect(getPublicContent).toHaveBeenCalledWith('collector-43', 1, 1);
    expect(root.textContent).toContain('Public collections');
    expect(root.textContent).toContain('Numbered Saratov');
    expect(root.textContent).toContain('Public items');
    expect(root.textContent).toContain('Москвич-408');
    expect(root.textContent).not.toContain('Prototype illustration');
    expect(root.querySelector('.profile-actions app-subject-report')).toBeNull();
    expect(root.textContent).not.toContain('Private shelf');
    expect(root.textContent).not.toContain('Purchase price');
    expect(root.querySelector('h1.display-name')?.textContent).toContain('Коллекционер 43');
    expect(root.querySelector('.handle.technical-identity')?.textContent).toContain(
      '@collector-43',
    );
  });

  it('shows identity-safe empty states without suggesting hidden holdings', async () => {
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() =>
        of({
          ...profileContent,
          collections: [],
          collections_total: 0,
          items: [],
          items_total: 0,
        }),
      ),
    );
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('No public collections yet');
    expect(text).toContain('No public items yet');
    expect(text).not.toContain('hidden');
  });

  it('uses the same privacy-preserving unavailable state for absent and hidden profiles', async () => {
    const fixture = await createFixture(
      vi.fn(() => throwError(() => ({ status: 404 }))),
      vi.fn(() => of(profileContent)),
      true,
    );
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'may not exist, or the collector may have chosen to hide it',
    );
  });

  it('shows authoritative follow state to an authenticated non-owner and toggles it safely', async () => {
    const follow = vi.fn(() =>
      of({ is_following: true, may_follow: true, reason: 'available' as const }),
    );
    const listAuthor = vi.fn(() => of({ items: [profilePost], next_cursor: null }));
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      {
        user: { id: 'viewer-a' },
        state: vi.fn(() =>
          of({ is_following: false, may_follow: true, reason: 'available' as const }),
        ),
        follow,
        unfollow: vi.fn(),
      },
      undefined,
      undefined,
      listAuthor,
    );
    const root = fixture.nativeElement as HTMLElement;
    const button = Array.from(root.querySelectorAll('button')).find((candidate) =>
      candidate.textContent?.includes('Follow'),
    );
    expect(button).toBeDefined();
    button?.click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(follow).toHaveBeenCalledWith('collector-43');
    expect(listAuthor).toHaveBeenCalledTimes(2);
    expect(root.textContent).toContain('You are following this collector');
  });

  it.each([true, false])(
    'respects profile, offer and photo reporting permission (%s) independently of following',
    async (canReport) => {
      const offer = {
        ...exchangeOffer,
        presentation: {
          description: 'A different edition',
          photos: ['/first.webp', '/second.webp'],
        },
      };
      const fixture = await createFixture(
        vi.fn(() => of({ ...publicProfile, can_report: canReport })),
        vi.fn(() => of(profileContent)),
        false,
        {
          user: { id: 'viewer-a' },
          state: vi.fn(() =>
            of({ is_following: false, may_follow: true, reason: 'available' as const }),
          ),
          follow: vi.fn(),
          unfollow: vi.fn(),
        },
        undefined,
        vi.fn(() => of({ items: [offer], total: 1, next_cursor: null })),
      );
      const root = fixture.nativeElement as HTMLElement;
      expect(root.querySelectorAll('.profile-actions app-subject-report')).toHaveLength(
        canReport ? 1 : 0,
      );
      expect(root.querySelectorAll('.profile-exchange-card app-subject-report')).toHaveLength(
        canReport ? 3 : 0,
      );
      expect(root.querySelector('.follow-actions')).not.toBeNull();
      expect(root.textContent).toContain('Propose exchange');
    },
  );

  it('keeps profile reporting available on a follow-state failure without enabling contact', async () => {
    const findConversationWith = vi.fn();
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      {
        user: { id: 'viewer-a' },
        state: vi.fn(() => throwError(() => ({ status: 503 }))),
        follow: vi.fn(),
        unfollow: vi.fn(),
      },
      { startConversation: vi.fn(), findConversationWith },
    );
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.profile-actions button.report-action')?.textContent).toContain(
      'Report profile',
    );
    expect(root.querySelector('.follow-actions')).toBeNull();
    expect(root.querySelector('[data-social-focus="message-action"]')).toBeNull();
    expect(findConversationWith).not.toHaveBeenCalled();
  });

  it('skips messaging lookup and hides contact controls for the profile owner', async () => {
    const state = vi.fn(() =>
      of({ is_following: false, may_follow: false, reason: 'self' as const }),
    );
    const findConversationWith = vi.fn(() => of(null));
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      {
        user: { id: 'owner-a' },
        state,
        follow: vi.fn(),
        unfollow: vi.fn(),
      },
      { startConversation: vi.fn(), findConversationWith },
    );
    expect(state).toHaveBeenCalledTimes(1);
    expect(findConversationWith).not.toHaveBeenCalled();
    expect((fixture.nativeElement as HTMLElement).querySelector('.profile-actions')).toBeNull();
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('Message');
  });

  async function sendFirstMessage(startConversation: ReturnType<typeof vi.fn>) {
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      {
        user: { id: 'viewer-a' },
        state: vi.fn(() =>
          of({ is_following: false, may_follow: true, reason: 'available' as const }),
        ),
        follow: vi.fn(),
        unfollow: vi.fn(),
      },
      {
        startConversation,
        findConversationWith: vi.fn(() =>
          of({
            conversation: null,
            new_conversation_available: true,
            reason: 'available' as const,
          }),
        ),
      },
    );
    const messageButton = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: Element) => button.textContent?.trim() === 'Message',
    ) as HTMLButtonElement;
    messageButton.click();
    fixture.detectChanges();
    const textarea = fixture.nativeElement.querySelector('#first-message') as HTMLTextAreaElement;
    textarea.value = 'Hello collector';
    textarea.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    const send = [...fixture.nativeElement.querySelectorAll('.message-dialog-actions button')].at(
      -1,
    ) as HTMLButtonElement;
    send.click();
    await fixture.whenStable();
    return { fixture, textarea };
  }

  it('starts a direct conversation with a stable client id and navigates to it', async () => {
    const startConversation = vi.fn(() =>
      of({ conversation: { id: 'conversation-43' }, message_created: true }),
    );
    await sendFirstMessage(startConversation);
    expect(startConversation).toHaveBeenCalledWith(
      'collector-43',
      'Hello collector',
      expect.any(String),
      undefined,
      false,
    );
  });

  it('keeps a first-contact message in the dialog until confirmation', async () => {
    const startConversation = vi.fn(() =>
      of({ conversation: { id: 'conversation-43' }, message_created: true }),
    );
    startConversation.mockReturnValueOnce(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 409,
            error: { detail: { code: 'MESSAGE_WORDING_WARNING' } },
          }),
      ),
    );
    const { fixture, textarea } = await sendFirstMessage(startConversation);
    fixture.detectChanges();
    expect(textarea.value).toBe('Hello collector');
    expect(startConversation).toHaveBeenCalledTimes(1);
    fixture.nativeElement.querySelector('.wording-actions button:last-child').click();
    await fixture.whenStable();
    expect(startConversation).toHaveBeenCalledTimes(2);
    expect(startConversation.mock.calls[1]).toEqual([
      'collector-43',
      'Hello collector',
      expect.any(String),
      undefined,
      true,
    ]);
    expect(fixture.nativeElement.querySelector('#first-message')).toBeNull();
  });

  it('opens an existing conversation without sending and keeps an explicit profile return', async () => {
    const startConversation = vi.fn();
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      {
        user: { id: 'viewer-a' },
        state: vi.fn(() =>
          of({ is_following: false, may_follow: true, reason: 'available' as const }),
        ),
        follow: vi.fn(),
        unfollow: vi.fn(),
      },
      {
        startConversation,
        findConversationWith: vi.fn(() =>
          of({
            conversation: { id: 'conversation-existing' },
            new_conversation_available: false,
            reason: 'existing' as const,
          }),
        ),
      },
    );
    const open = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: Element) => button.textContent?.trim() === 'Open conversation',
    ) as HTMLButtonElement;
    open.click();
    await fixture.whenStable();

    expect(startConversation).not.toHaveBeenCalled();
    expect(TestBed.inject(Router).url).toMatch(
      /^\/messages\/conversation-existing\?socialReturn=[0-9a-f-]+$/u,
    );
  });

  it('cancels a new ordinary compose without creating an empty conversation', async () => {
    const startConversation = vi.fn();
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      {
        user: { id: 'viewer-a' },
        state: vi.fn(() =>
          of({ is_following: false, may_follow: true, reason: 'available' as const }),
        ),
        follow: vi.fn(),
        unfollow: vi.fn(),
      },
      {
        startConversation,
        findConversationWith: vi.fn(() =>
          of({
            conversation: null,
            new_conversation_available: true,
            reason: 'available' as const,
          }),
        ),
      },
    );
    const message = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: Element) => button.textContent?.trim() === 'Message',
    ) as HTMLButtonElement;
    message.click();
    fixture.detectChanges();
    const cancel = fixture.nativeElement.querySelector(
      '.message-dialog header button',
    ) as HTMLButtonElement;
    cancel.click();
    fixture.detectChanges();

    expect(startConversation).not.toHaveBeenCalled();
    expect(fixture.nativeElement.querySelector('#first-message')).toBeNull();
  });

  it('shows a neutral unavailable ordinary action without hiding contextual Exchange contact', async () => {
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      {
        user: { id: 'viewer-a' },
        state: vi.fn(() =>
          of({ is_following: false, may_follow: true, reason: 'available' as const }),
        ),
        follow: vi.fn(),
        unfollow: vi.fn(),
      },
      {
        startConversation: vi.fn(),
        findConversationWith: vi.fn(() =>
          of({
            conversation: null,
            new_conversation_available: false,
            reason: 'unavailable' as const,
          }),
        ),
      },
      vi.fn(() => of({ items: [exchangeOffer], total: 1, next_cursor: null })),
    );
    const root = fixture.nativeElement as HTMLElement;
    const ordinary = [...root.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Message',
    ) as HTMLButtonElement;
    const contextual = [...root.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Propose exchange',
    ) as HTMLButtonElement;
    expect(ordinary.disabled).toBe(true);
    expect(root.textContent).toContain(
      'A new ordinary conversation is not available with this collector',
    );
    expect(contextual.disabled).toBe(false);
  });

  it('explains the viewer own profile prerequisite without revealing recipient policy', async () => {
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      {
        user: { id: 'viewer-a' },
        state: vi.fn(() =>
          of({ is_following: false, may_follow: true, reason: 'available' as const }),
        ),
        follow: vi.fn(),
        unfollow: vi.fn(),
      },
      {
        startConversation: vi.fn(),
        findConversationWith: vi.fn(() =>
          of({
            conversation: null,
            new_conversation_available: false,
            reason: 'viewer_profile_required' as const,
          }),
        ),
      },
    );
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Create and activate your public profile');
    expect(root.querySelector('a[href="/profile"]')).not.toBeNull();
    expect(root.textContent).not.toContain('People I follow');
    expect(root.textContent).not.toContain('Nobody');
  });

  it('shows eligible Exchange items with approved Catalogue media and omits a misleading zero section', async () => {
    const listProfileOffers = vi.fn(() =>
      of({ items: [exchangeOffer], total: 1, next_cursor: null }),
    );
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      undefined,
      undefined,
      listProfileOffers,
    );
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Available for exchange');
    expect(root.textContent).toContain('Exchange physical item');
    expect(root.textContent?.match(/Collector One/g)).toBeNull();
    expect(root.querySelector('img[src="https://media.invalid/catalogue.webp"]')).not.toBeNull();
    expect(root.querySelector('a[href="/u/collector-43/items/exchange-item"]')).not.toBeNull();
    expect(listProfileOffers).toHaveBeenCalledWith('collector-43');
    expect(root.textContent).not.toContain('Propose exchange');
  });

  it('opens exchange compose without sending and closes it when the profile changes', async () => {
    const startConversation = vi.fn();
    const params = new BehaviorSubject(convertToParamMap({ handle: 'collector-43' }));
    const fixture = await createFixture(
      vi.fn((handle: string) => of({ ...publicProfile, handle })),
      vi.fn(() => of(profileContent)),
      false,
      {
        user: { id: 'viewer-a' },
        state: vi.fn(() =>
          of({ is_following: false, may_follow: true, reason: 'available' as const }),
        ),
        follow: vi.fn(),
        unfollow: vi.fn(),
      },
      { startConversation },
      vi.fn((handle: string) =>
        handle === 'collector-43'
          ? of({ items: [exchangeOffer], total: 1, next_cursor: null })
          : of({ items: [], total: 0, next_cursor: null }),
      ),
      undefined,
      params,
    );
    const propose = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: Element) => button.textContent?.trim() === 'Propose exchange',
    ) as HTMLButtonElement;
    expect(propose).toBeDefined();
    propose.click();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('About this item');
    expect(startConversation).not.toHaveBeenCalled();

    params.next(convertToParamMap({ handle: 'collector-44' }));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('@collector-44');
    expect(root.querySelector('app-exchange-message-dialog')).toBeNull();
    expect(startConversation).not.toHaveBeenCalled();
  });

  it('does not offer contextual compose on the collector own profile', async () => {
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      {
        user: { id: 'owner-a' },
        state: vi.fn(() => of({ is_following: false, may_follow: false, reason: 'self' as const })),
        follow: vi.fn(),
        unfollow: vi.fn(),
      },
      undefined,
      vi.fn(() => of({ items: [exchangeOffer], total: 1, next_cursor: null })),
    );
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('Propose exchange');
  });

  it('explains unavailable Exchange messaging without opening compose for a blocked pair', async () => {
    const startConversation = vi.fn();
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      {
        user: { id: 'viewer-a' },
        state: vi.fn(() =>
          of({ is_following: false, may_follow: true, reason: 'available' as const }),
        ),
        follow: vi.fn(),
        unfollow: vi.fn(),
      },
      { startConversation },
      vi.fn(() =>
        of({
          items: [{ ...exchangeOffer, proposal_state: 'messaging_unavailable' as const }],
          total: 1,
          next_cursor: null,
        }),
      ),
    );
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).not.toContain('Propose exchange');
    expect(root.textContent).toContain(
      'Exchange messaging is unavailable between these collectors.',
    );
    expect(root.querySelector('app-exchange-message-dialog')).toBeNull();
    expect(startConversation).not.toHaveBeenCalled();
  });

  it('appends Exchange cursor pages without repeating profile-owner identity', async () => {
    const secondOffer = {
      ...exchangeOffer,
      offer_id: 'exchange-offer-2',
      item: {
        ...exchangeOffer.item,
        public_id: 'exchange-item-2',
        name: 'Second exchange item',
      },
    };
    const listProfileOffers = vi
      .fn()
      .mockReturnValueOnce(of({ items: [exchangeOffer], total: 2, next_cursor: 'opaque-next' }))
      .mockReturnValueOnce(of({ items: [secondOffer], total: 2, next_cursor: null }));
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      undefined,
      undefined,
      listProfileOffers,
    );
    const root = fixture.nativeElement as HTMLElement;
    const loadMore = Array.from(root.querySelectorAll('button')).find((button) =>
      button.textContent?.includes('Load more'),
    );
    expect(loadMore).toBeDefined();
    loadMore?.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(listProfileOffers).toHaveBeenNthCalledWith(2, 'collector-43', 'opaque-next');
    expect(root.textContent).toContain('Exchange physical item');
    expect(root.textContent).toContain('Second exchange item');
    expect(root.querySelector('.exchange-meta')?.textContent).toContain('Excellent');
    expect(root.textContent?.match(/Collector One/g)).toBeNull();
  });

  it.each([404, 503])('handles unavailable profile posts with status %i', async (status) => {
    const error = new HttpErrorResponse({
      status,
      error: { detail: { code: 'COMMUNITY_POST_NOT_FOUND' } },
    });
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      undefined,
      undefined,
      vi.fn(() => of({ items: [], total: 0, next_cursor: null })),
      vi.fn(() => throwError(() => error)),
    );
    const root = fixture.nativeElement as HTMLElement;
    if (status === 404) {
      expect(root.textContent).toContain('No posts to show');
      expect(root.textContent).not.toContain('Community unavailable');
    } else {
      expect(root.textContent).toContain('Community unavailable');
    }
  });

  it('integrates viewer-authorized Community posts without exposing a total count', async () => {
    const listAuthor = vi.fn(() =>
      of({ items: [profilePost], next_cursor: 'profile-post-cursor' }),
    );
    const fixture = await createFixture(
      vi.fn(() => of(publicProfile)),
      vi.fn(() => of(profileContent)),
      false,
      undefined,
      undefined,
      vi.fn(() => of({ items: [], total: 0, next_cursor: null })),
      listAuthor,
    );
    const root = fixture.nativeElement as HTMLElement;
    expect(listAuthor).toHaveBeenCalledWith('collector-43', null);
    expect(root.textContent).toContain('A profile community note');
    expect(root.textContent).toContain('Posts');
    expect(root.querySelector('.public-count')?.textContent).not.toContain('posts');
  });
});

async function profileHistory(signedIn: boolean) {
  const exchange = signal(true);
  const posts = signal(true);
  const user = signedIn ? { id: 'viewer' } : null;
  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        { path: 'collectors', component: ConversationTestPage },
        { path: 'u/:handle', component: PublicProfilePage },
        { path: 'u/:handle/collections/:slug', component: ConversationTestPage },
        { path: 'u/:handle/items/:item', component: ConversationTestPage },
      ]),
      provideLocationMocks(),
      { provide: AuthService, useValue: { user: () => user, ensureInitialized: () => of(user) } },
      { provide: FollowService, useValue: { state: () => of(null) } },
      { provide: MessagingService, useValue: { findConversationWith: () => of(null) } },
      {
        provide: CommunityService,
        useValue: { listAuthor: () => of({ items: [], next_cursor: null }) },
      },
      {
        provide: PublicProfileService,
        useValue: {
          getPublic: (handle: string) => of({ ...publicProfile, handle }),
          getPublicContent: () => of(profileContent),
        },
      },
      {
        provide: ExchangeService,
        useValue: {
          listProfileOffers: () => of({ items: [exchangeOffer], total: 1, next_cursor: null }),
        },
      },
      {
        provide: RuntimeCapabilityService,
        useValue: {
          messagingExchangeEnabled: exchange,
          communityNetworkEnabled: posts,
          loadCommunity: () => of(posts()),
        },
      },
    ],
  });
  const router = TestBed.inject(Router);
  router.setUpLocationChangeListener();
  const harness = await RouterTestingHarness.create('/collectors');
  await harness.navigateByUrl('/u/collector-43?preview=0#profile');
  const tabs = () => {
    Object.assign(harness.routeDebugElement!.componentInstance, { preview: true });
    harness.routeDebugElement!.injector.get(ChangeDetectorRef).detectChanges();
    return [
      ...harness.routeNativeElement!.querySelectorAll<HTMLButtonElement>('.circle-tabs button'),
    ];
  };
  const active = () =>
    tabs()
      .find((button) => button.getAttribute('aria-pressed') === 'true')
      ?.textContent?.trim();
  const navigate = async (action: () => void) => {
    const end = firstValueFrom(
      router.events.pipe(filter((event) => event instanceof NavigationEnd)),
    );
    action();
    await end;
    harness.detectChanges();
  };
  return { harness, location: TestBed.inject(Location), navigate, tabs, active, exchange, posts };
}

async function createFixture(
  getPublic: ReturnType<typeof vi.fn>,
  getPublicContent: ReturnType<typeof vi.fn>,
  notFound = false,
  followFixture?: {
    user: { id: string };
    state: ReturnType<typeof vi.fn>;
    follow: ReturnType<typeof vi.fn>;
    unfollow: ReturnType<typeof vi.fn>;
  },
  messagingFixture?: {
    startConversation: ReturnType<typeof vi.fn>;
    findConversationWith?: ReturnType<typeof vi.fn>;
  },
  listProfileOffers: ReturnType<typeof vi.fn> = vi.fn(() =>
    of({ items: [], total: 0, next_cursor: null }),
  ),
  listAuthor: ReturnType<typeof vi.fn> = vi.fn(() => of({ items: [], next_cursor: null })),
  paramMap = of(convertToParamMap({ handle: 'collector-43' })),
): Promise<ComponentFixture<PublicProfilePage>> {
  await TestBed.configureTestingModule({
    imports: [PublicProfilePage],
    providers: [
      provideRouter([{ path: 'messages/:conversationId', component: ConversationTestPage }]),
      {
        provide: ActivatedRoute,
        useValue: {
          paramMap,
          queryParamMap: of(convertToParamMap({})),
        },
      },
      {
        provide: PublicProfileService,
        useValue: {
          getPublic,
          getPublicContent,
          isNotFound: () => notFound,
          errorMessage: () => 'Profile unavailable',
        },
      },
      {
        provide: ExchangeService,
        useValue: {
          listProfileOffers,
          publicErrorMessage: () => 'Exchange unavailable',
        },
      },
      {
        provide: CommunityService,
        useValue: {
          listAuthor,
          react: vi.fn(),
          unreact: vi.fn(),
          save: vi.fn(),
          unsave: vi.fn(),
          errorMessage: () => 'Community unavailable',
        },
      },
      {
        provide: AuthService,
        useValue: {
          ensureInitialized: () => of(followFixture?.user ?? null),
          user: () => followFixture?.user ?? null,
        },
      },
      {
        provide: FollowService,
        useValue: followFixture
          ? {
              state: followFixture.state,
              follow: followFixture.follow,
              unfollow: followFixture.unfollow,
              errorMessage: () => 'Follow unavailable',
            }
          : {
              state: vi.fn(),
              follow: vi.fn(),
              unfollow: vi.fn(),
              errorMessage: () => 'Follow unavailable',
            },
      },
      {
        provide: MessagingService,
        useValue: {
          findConversationWith:
            messagingFixture?.findConversationWith ??
            vi.fn(() =>
              of({
                conversation: null,
                new_conversation_available: true,
                reason: 'available' as const,
              }),
            ),
          startConversation: messagingFixture?.startConversation ?? vi.fn(),
          loadUnreadCount: vi.fn(),
          errorMessage: () => 'Messaging unavailable',
        },
      },
      {
        provide: RuntimeCapabilityService,
        useValue: {
          messagingExchangeEnabled: signal(true),
          communityNetworkEnabled: signal(true),
          load: () => of(true),
          loadCommunity: () => of(true),
        },
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(PublicProfilePage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}

const publicProfile = {
  handle: 'collector-43',
  display_name: 'Коллекционер 43',
  bio: 'A public biography',
  location: 'Helsinki',
  interests: ['Soviet models'],
  links: [{ label: 'Reference', url: 'https://example.com' }],
  joined_at: '2026-09-17T00:00:00Z',
};

const safeItem = {
  public_id: '10000000-0000-4000-8000-000000000001',
  name: 'Москвич-408',
  description: null,
  vehicle_type: 'car',
  prototype_brand: 'Москвич',
  prototype_model: '408',
  model_manufacturer: 'Тантал',
  model_number: 'A1',
  article_number: 'С-СО-51Д',
  series: 'Numbered',
  scale: '1:43',
  colour: 'Red',
  colour_hex: '#AA0000',
  production_date: null,
  condition: 'excellent',
  catalogue: {
    name: 'Москвич-408',
    manufacturer: 'Тантал',
    brand: 'Москвич',
    series: 'Numbered',
    scale: '1:43',
    primary_image: {
      media_id: '20000000-0000-4000-8000-000000000001',
      url: 'https://media.invalid/prototype.webp',
      url_expires_at: '2026-09-17T01:00:00Z',
      media_type: 'image/webp',
      width: 640,
      height: 480,
      view_type: 'general',
      content_kind: 'prototype_illustration' as const,
      prototype_granularity: 'exact_modification' as const,
      alt_text: 'Тантал Москвич-408',
      attribution_required: false,
      public_attribution: null,
    },
  },
  collection: { slug: 'numbered-saratov', name: 'Numbered Saratov' },
};

const profileContent = {
  collections: [
    {
      slug: 'numbered-saratov',
      name: 'Numbered Saratov',
      description: 'Public models',
      public_item_count: 1,
      hero_image: safeItem.catalogue.primary_image,
    },
  ],
  collections_page: 1,
  collections_page_size: 6,
  collections_total: 1,
  items: [safeItem],
  items_page: 1,
  items_page_size: 12,
  items_total: 1,
};

const profilePost = {
  id: 'profile-post-a',
  author: { state: 'active' as const, handle: 'collector-43', display_name: 'Коллекционер 43' },
  body: 'A profile community note',
  audience: 'public' as const,
  created_at: '2026-10-10T10:00:00Z',
  updated_at: '2026-10-10T10:00:00Z',
  edited_at: null,
  linked_objects: [],
  media: [],
  is_owner: false,
  reaction_count: 2,
  comment_count: 1,
  viewer_reacted: false,
  viewer_saved: false,
};

const exchangeOffer = {
  offer_id: 'exchange-offer',
  offered_at: '2026-10-05T10:00:00Z',
  proposal_state: 'available' as const,
  collector: { handle: 'collector-43', display_name: 'Collector One' },
  item: {
    public_id: 'exchange-item',
    name: 'Exchange physical item',
    condition: 'excellent',
    catalogue: {
      id: 'catalogue-a',
      name: 'Catalogue model',
      manufacturer: 'Тантал',
      brand: null,
      series: 'Numbered',
      scale: '1:43',
      primary_image: {
        ...safeItem.catalogue.primary_image,
        url: 'https://media.invalid/catalogue.webp',
      },
    },
  },
};
