import { ComponentFixture, TestBed } from '@angular/core/testing';
import { signal, WritableSignal } from '@angular/core';
import { ActivatedRoute, convertToParamMap, provideRouter, Router, UrlTree } from '@angular/router';
import { BehaviorSubject, Observable, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { SocialJourneyContextService } from '../core/social-journey-context.service';
import {
  NotificationEntry,
  NotificationPageResponse,
  NotificationService,
} from '../core/notification.service';
import { NotificationsPage } from './notifications-page';

interface NotificationServiceMock {
  unreadCount: WritableSignal<number>;
  list: (page?: number) => Observable<NotificationPageResponse>;
  loadUnreadCount: () => void;
  markRead: (id: string) => Observable<{
    notification_id: string;
    is_read: true;
    read_at: string;
  }>;
  markAllRead: () => Observable<{ marked_read: number; unread_count: 0 }>;
  errorMessage: (error: unknown) => string;
  mutationErrorMessage: () => string;
}

function expectSocialReturn(
  router: Router,
  tree: UrlTree,
  path: string,
  fragment: string | null = null,
): void {
  const serialized = router.serializeUrl(tree);
  const parsed = router.parseUrl(serialized);
  expect(
    `/${parsed.root.children['primary']?.segments.map((segment) => segment.path).join('/')}`,
  ).toBe(path);
  expect(parsed.fragment).toBe(fragment);
  expect(parsed.queryParams['socialReturn']).toMatch(
    /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/iu,
  );
}

describe('NotificationsPage', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    TestBed.resetTestingModule();
  });

  it('renders safe event context, unread state, and a detail-free unavailable card', async () => {
    const { fixture } = await render({
      notifications: [
        {
          kind: 'notification',
          id: 'notification-1',
          notification_type: 'item_comment_created',
          actor: { handle: 'public-author', display_name: 'Public Author' },
          source: { item_name: 'Public model', post_id: null, route: '/u/owner/items/item-1' },
          created_at: '2026-09-26T10:00:00Z',
          read_at: null,
          is_read: false,
        },
        {
          kind: 'unavailable',
          id: 'notification-2',
          created_at: '2026-09-26T09:00:00Z',
          read_at: '2026-09-26T09:30:00Z',
          is_read: true,
        },
      ],
      page: 1,
      page_size: 20,
      total: 2,
    });
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    const sentence = (fixture.nativeElement as HTMLElement).querySelector('.notification-sentence');
    expect(sentence?.querySelector('.actor-link')?.textContent).toContain('Public Author');
    expect(sentence?.querySelector('span')?.textContent).toContain('commented on your item');
    expect(text).toContain('Public Author');
    expect(text).toContain('Public model');
    expect(text).toContain('Notification unavailable');
    expect(text).not.toContain('comment body');
    expect(fixture.nativeElement.querySelectorAll('.notification-card.unread')).toHaveLength(1);
    expect(
      (fixture.nativeElement.querySelector('a[href="/notifications/preferences"]') as HTMLElement)
        .textContent,
    ).toContain('Notification settings');
  });

  it('renders a mention notification without comment-body content', async () => {
    const { fixture } = await render({
      notifications: [
        {
          kind: 'notification',
          id: 'mention-1',
          notification_type: 'mention_created',
          actor: { handle: 'mention-author', display_name: 'Mention Author' },
          source: { item_name: 'Public model', post_id: null, route: '/u/owner/items/item-1' },
          created_at: '2026-09-28T10:00:00Z',
          read_at: null,
          is_read: false,
        },
      ],
      page: 1,
      page_size: 20,
      total: 1,
    });
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    const sentence = (fixture.nativeElement as HTMLElement).querySelector('.notification-sentence');
    expect(sentence?.querySelector('.actor-link')?.textContent).toContain('Mention Author');
    expect(sentence?.querySelector('span')?.textContent).toContain('mentioned you');
    expect(text).toContain('Mention Author');
    expect(text).not.toContain('@owner');
    expect(text).not.toContain('comment body');
  });

  it('applies authoritative mark-read and mark-all results without polling', async () => {
    const pending = new Subject<{
      notification_id: string;
      is_read: true;
      read_at: string;
    }>();
    const { fixture, service } = await render(
      {
        notifications: [
          {
            kind: 'notification',
            id: 'notification-1',
            notification_type: 'comment_reply_created',
            actor: { handle: 'replier', display_name: 'Replier' },
            source: { item_name: 'Model', post_id: null, route: '/u/owner/items/item-1' },
            created_at: '2026-09-26T10:00:00Z',
            read_at: null,
            is_read: false,
          },
        ],
        page: 1,
        page_size: 20,
        total: 1,
      },
      { markRead: vi.fn(() => pending.asObservable()) },
    );
    service.unreadCount.set(1);
    fixture.detectChanges();
    const mark = fixture.nativeElement.querySelector('.mark-read') as HTMLButtonElement;
    mark.click();
    fixture.detectChanges();
    expect(mark.disabled).toBe(true);
    pending.next({
      notification_id: 'notification-1',
      is_read: true,
      read_at: '2026-09-26T10:10:00Z',
    });
    pending.complete();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.mark-read')).toBeNull();

    service.unreadCount.set(1);
    fixture.detectChanges();
    const all = fixture.nativeElement.querySelector('.page-heading button') as HTMLButtonElement;
    all.click();
    fixture.detectChanges();
    expect(service.markAllRead).toHaveBeenCalledTimes(1);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'All available notifications are read',
    );
  });

  it('marks an unread source notification before navigating to its public Item', async () => {
    const { fixture, service } = await render({
      notifications: [
        {
          kind: 'notification',
          id: 'notification-1',
          notification_type: 'item_comment_created',
          actor: { handle: 'author', display_name: 'Author' },
          source: { item_name: 'Model', post_id: null, route: '/u/owner/items/item-1' },
          created_at: '2026-09-26T10:00:00Z',
          read_at: null,
          is_read: false,
        },
      ],
      page: 1,
      page_size: 20,
      total: 1,
    });
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);

    (fixture.nativeElement.querySelector('.source-link') as HTMLAnchorElement).click();
    fixture.detectChanges();

    expect(service.markRead).toHaveBeenCalledWith('notification-1');
    expect(navigate).toHaveBeenCalledOnce();
    expectSocialReturn(router, navigate.mock.calls[0][0] as UrlTree, '/u/owner/items/item-1');
  });

  it('keeps the Community discussion fragment out of the post id for read notifications', async () => {
    const { fixture, service } = await render({
      notifications: [
        {
          kind: 'notification',
          id: 'notification-community-read',
          notification_type: 'community_post_comment_created',
          actor: { handle: 'commenter', display_name: 'Commenter' },
          source: {
            item_name: null,
            post_id: 'post-a',
            route: '/community/posts/post-a#discussion',
          },
          created_at: '2026-10-27T10:00:00Z',
          read_at: '2026-10-27T10:01:00Z',
          is_read: true,
        },
      ],
      page: 1,
      page_size: 20,
      total: 1,
    });
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    const link = fixture.nativeElement.querySelector('.source-link') as HTMLAnchorElement;

    expect(link.getAttribute('href')).toBe('/community/posts/post-a#discussion');
    expect(link.getAttribute('href')).not.toContain('%23');
    link.click();

    expect(service.markRead).not.toHaveBeenCalled();
    expect(navigate).toHaveBeenCalledOnce();
    expectSocialReturn(
      router,
      navigate.mock.calls[0][0] as UrlTree,
      '/community/posts/post-a',
      'discussion',
    );
  });

  it('navigates once after a failed unread update and never sends the fragment as path data', async () => {
    const { fixture, service } = await render(
      {
        notifications: [
          {
            kind: 'notification',
            id: 'notification-community-unread',
            notification_type: 'community_post_comment_created',
            actor: { handle: 'commenter', display_name: 'Commenter' },
            source: {
              item_name: null,
              post_id: 'post-a',
              route: '/community/posts/post-a#discussion',
            },
            created_at: '2026-10-27T10:00:00Z',
            read_at: null,
            is_read: false,
          },
        ],
        page: 1,
        page_size: 20,
        total: 1,
      },
      { markRead: vi.fn(() => throwError(() => new Error('offline'))) },
    );
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    const link = fixture.nativeElement.querySelector('.source-link') as HTMLAnchorElement;

    expect(link.getAttribute('href')).toBe('/community/posts/post-a#discussion');
    link.click();
    fixture.detectChanges();

    expect(service.markRead).toHaveBeenCalledOnce();
    expect(navigate).toHaveBeenCalledOnce();
    expectSocialReturn(
      router,
      navigate.mock.calls[0][0] as UrlTree,
      '/community/posts/post-a',
      'discussion',
    );
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Unable to update notifications',
    );
  });

  it('queues a source destination behind an explicit mark-read request', async () => {
    const pending = new Subject<{
      notification_id: string;
      is_read: true;
      read_at: string;
    }>();
    const { fixture, service } = await render(
      {
        notifications: [
          {
            kind: 'notification',
            id: 'notification-pending',
            notification_type: 'community_post_comment_created',
            actor: { handle: 'commenter', display_name: 'Commenter' },
            source: {
              item_name: null,
              post_id: 'post-a',
              route: '/community/posts/post-a#discussion',
            },
            created_at: '2026-10-27T10:00:00Z',
            read_at: null,
            is_read: false,
          },
        ],
        page: 1,
        page_size: 20,
        total: 1,
      },
      { markRead: vi.fn(() => pending.asObservable()) },
    );
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);

    (fixture.nativeElement.querySelector('.mark-read') as HTMLButtonElement).click();
    (fixture.nativeElement.querySelector('.source-link') as HTMLAnchorElement).click();
    expect(service.markRead).toHaveBeenCalledOnce();
    expect(navigate).not.toHaveBeenCalled();

    pending.next({
      notification_id: 'notification-pending',
      is_read: true,
      read_at: '2026-10-27T10:01:00Z',
    });
    pending.complete();
    fixture.detectChanges();

    expect(navigate).toHaveBeenCalledOnce();
    expectSocialReturn(
      router,
      navigate.mock.calls[0][0] as UrlTree,
      '/community/posts/post-a',
      'discussion',
    );
  });

  it('uses the queued source destination when an explicit mark-read request fails', async () => {
    const pending = new Subject<{
      notification_id: string;
      is_read: true;
      read_at: string;
    }>();
    const { fixture, service } = await render(
      {
        notifications: [
          {
            kind: 'notification',
            id: 'notification-pending-error',
            notification_type: 'community_post_comment_created',
            actor: { handle: 'commenter', display_name: 'Commenter' },
            source: {
              item_name: null,
              post_id: 'post-a',
              route: '/community/posts/post-a#discussion',
            },
            created_at: '2026-10-27T10:00:00Z',
            read_at: null,
            is_read: false,
          },
        ],
        page: 1,
        page_size: 20,
        total: 1,
      },
      { markRead: vi.fn(() => pending.asObservable()) },
    );
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);

    (fixture.nativeElement.querySelector('.mark-read') as HTMLButtonElement).click();
    (fixture.nativeElement.querySelector('.source-link') as HTMLAnchorElement).click();
    expect(service.markRead).toHaveBeenCalledOnce();
    pending.error(new Error('offline'));
    fixture.detectChanges();

    expect(navigate).toHaveBeenCalledOnce();
    expectSocialReturn(
      router,
      navigate.mock.calls[0][0] as UrlTree,
      '/community/posts/post-a',
      'discussion',
    );
  });

  it('leaves modified clicks native while starting one background unread update', async () => {
    const entry: NotificationEntry = {
      kind: 'notification',
      id: 'notification-community-unread',
      notification_type: 'community_post_comment_created',
      actor: { handle: 'commenter', display_name: 'Commenter' },
      source: {
        item_name: null,
        post_id: 'post-a',
        route: '/community/posts/post-a#discussion',
      },
      created_at: '2026-10-27T10:00:00Z',
      read_at: null,
      is_read: false,
    };
    const { fixture, service } = await render({
      notifications: [entry],
      page: 1,
      page_size: 20,
      total: 1,
    });
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    const modifiedClick = new MouseEvent('click', {
      bubbles: true,
      cancelable: true,
      ctrlKey: true,
    });

    (
      fixture.componentInstance as unknown as {
        open(event: MouseEvent, notification: NotificationEntry): void;
      }
    ).open(modifiedClick, entry);
    expect(modifiedClick.defaultPrevented).toBe(false);
    expect(service.markRead).toHaveBeenCalledOnce();
    expect(navigate).not.toHaveBeenCalled();
  });

  it('distinguishes empty and failure states', async () => {
    const empty = await render({ notifications: [], page: 1, page_size: 20, total: 0 });
    expect((empty.fixture.nativeElement as HTMLElement).textContent).toContain(
      'No notifications yet',
    );
    const root = empty.fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.mark-all')).toBeNull();
    expect(root.querySelector('a[href="/notifications/preferences"]')).not.toBeNull();
    empty.fixture.destroy();
    TestBed.resetTestingModule();

    const failed = await render(
      { notifications: [], page: 1, page_size: 20, total: 0 },
      { list: vi.fn(() => throwError(() => new Error('offline'))) },
    );
    expect((failed.fixture.nativeElement as HTMLElement).textContent).toContain(
      'Unable to load notifications',
    );
    expect(failed.fixture.nativeElement.querySelector('.empty-state')).toBeNull();
  });

  it('replays bounded pages and fences queued focus after a newer route visit', async () => {
    vi.stubGlobal('CSS', { escape: (value: string) => value });
    const callbacks: FrameRequestCallback[] = [];
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback) => {
      callbacks.push(callback);
      return callbacks.length;
    });
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined);
    const key = '11111111-1111-4111-8111-111111111111';
    const query = new BehaviorSubject(convertToParamMap({ socialReturn: key }));
    const list = vi.fn((page = 1) =>
      of<NotificationPageResponse>({
        notifications: [],
        page,
        page_size: 20,
        total: page === 1 ? 40 : 40,
      }),
    );
    const { fixture } = await render(
      { notifications: [], page: 1, page_size: 20, total: 40 },
      { list },
      {
        query,
        contexts: {
          validKey: (value): value is string => Boolean(value),
          read: () => ({
            version: 1,
            userId: 'viewer-a',
            savedAt: Date.now(),
            source: 'notifications',
            pagesLoaded: 2,
            scrollY: 720,
            focusId: 'notification-old',
          }),
        },
      },
    );
    expect(list.mock.calls.map((call) => call[0])).toEqual([1, 2]);
    const oldCallbacks = [...callbacks];

    query.next(convertToParamMap({}));
    await fixture.whenStable();
    fixture.detectChanges();
    oldCallbacks.forEach((callback) => callback(0));
    expect(scrollTo).not.toHaveBeenCalled();
  });
});

async function render(
  result: NotificationPageResponse,
  overrides: Partial<NotificationServiceMock> = {},
  options: {
    query?: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
    contexts?: Partial<SocialJourneyContextService>;
  } = {},
): Promise<{
  fixture: ComponentFixture<NotificationsPage>;
  service: NotificationServiceMock;
}> {
  const service: NotificationServiceMock = {
    unreadCount: signal(1),
    list: vi.fn(() => of(result)),
    loadUnreadCount: vi.fn(),
    markRead: vi.fn(() =>
      of({
        notification_id: 'notification-1',
        is_read: true as const,
        read_at: '2026-09-26T10:10:00Z',
      }),
    ),
    markAllRead: vi.fn(() => of({ marked_read: 1, unread_count: 0 as const })),
    errorMessage: vi.fn(() => 'Unable to load notifications'),
    mutationErrorMessage: vi.fn(() => 'Unable to update notifications'),
    ...overrides,
  };
  await TestBed.configureTestingModule({
    imports: [NotificationsPage],
    providers: [
      provideRouter([]),
      ...(options.query
        ? [
            {
              provide: ActivatedRoute,
              useValue: {
                queryParamMap: options.query,
                snapshot: { queryParamMap: options.query.value },
              },
            },
          ]
        : []),
      { provide: AuthService, useValue: { user: () => ({ id: 'viewer-a' }) } },
      ...(options.contexts
        ? [{ provide: SocialJourneyContextService, useValue: options.contexts }]
        : []),
      { provide: NotificationService, useValue: service },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(NotificationsPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return { fixture, service };
}
