import { HttpErrorResponse } from '@angular/common/http';
import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, provideRouter, Router } from '@angular/router';
import { convertToParamMap } from '@angular/router';
import { of, throwError } from 'rxjs';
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

  it('renders only public allowlisted identity fields and safe links', async () => {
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
    expect(root.querySelector('a[href="https://example.com"]')?.getAttribute('rel')).toContain(
      'noopener',
    );
    expect(root.textContent).not.toContain('email');
    expect(getPublic).toHaveBeenCalledWith('collector-43');
    expect(getPublicContent).toHaveBeenCalledWith('collector-43', 1, 1);
    expect(root.textContent).toContain('Public collections');
    expect(root.textContent).toContain('Numbered Saratov');
    expect(root.textContent).toContain('Public items');
    expect(root.textContent).toContain('Москвич-408');
    expect(root.textContent).not.toContain('Prototype illustration');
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

  it('does not show a follow control for the profile owner', async () => {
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
    );
    expect((fixture.nativeElement as HTMLElement).querySelector('.follow-actions')).toBeNull();
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('Message');
  });

  it('starts a direct conversation with a stable client id and navigates to it', async () => {
    const startConversation = vi.fn(() =>
      of({ conversation: { id: 'conversation-43' }, message_created: true }),
    );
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
    expect(startConversation).toHaveBeenCalledWith(
      'collector-43',
      'Hello collector',
      expect.any(String),
      undefined,
      false,
    );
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
    const cancel = [
      ...fixture.nativeElement.querySelectorAll('.message-dialog-actions button'),
    ].find((button: Element) => button.textContent?.trim() === 'Cancel') as HTMLButtonElement;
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

  it('offers contextual compose to an authenticated non-owner without sending on open', async () => {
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
      vi.fn(() => of({ items: [exchangeOffer], total: 1, next_cursor: null })),
    );
    const propose = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: Element) => button.textContent?.trim() === 'Propose exchange',
    ) as HTMLButtonElement;
    expect(propose).toBeDefined();
    propose.click();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('About this item');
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
): Promise<ComponentFixture<PublicProfilePage>> {
  await TestBed.configureTestingModule({
    imports: [PublicProfilePage],
    providers: [
      provideRouter([{ path: 'messages/:conversationId', component: ConversationTestPage }]),
      {
        provide: ActivatedRoute,
        useValue: {
          paramMap: of(convertToParamMap({ handle: 'collector-43' })),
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
