import { ComponentFixture, TestBed } from '@angular/core/testing';
import { signal, WritableSignal } from '@angular/core';
import { provideRouter, Router, UrlTree } from '@angular/router';
import { Observable, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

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

describe('NotificationsPage', () => {
  afterEach(() => TestBed.resetTestingModule());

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
    expect(text).toContain('New comment on your item from');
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
    expect(text).toContain('New mention from');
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
    expect(router.serializeUrl(navigate.mock.calls[0][0] as UrlTree)).toBe('/u/owner/items/item-1');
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
    expect(router.serializeUrl(navigate.mock.calls[0][0] as UrlTree)).toBe(
      '/community/posts/post-a#discussion',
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
    expect(router.serializeUrl(navigate.mock.calls[0][0] as UrlTree)).toBe(
      '/community/posts/post-a#discussion',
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
    expect(router.serializeUrl(navigate.mock.calls[0][0] as UrlTree)).toBe(
      '/community/posts/post-a#discussion',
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
    expect(router.serializeUrl(navigate.mock.calls[0][0] as UrlTree)).toBe(
      '/community/posts/post-a#discussion',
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
    empty.fixture.destroy();
    TestBed.resetTestingModule();

    const failed = await render(
      { notifications: [], page: 1, page_size: 20, total: 0 },
      { list: vi.fn(() => throwError(() => new Error('offline'))) },
    );
    expect((failed.fixture.nativeElement as HTMLElement).textContent).toContain(
      'Unable to load notifications',
    );
  });
});

async function render(
  result: NotificationPageResponse,
  overrides: Partial<NotificationServiceMock> = {},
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
    providers: [provideRouter([]), { provide: NotificationService, useValue: service }],
  }).compileComponents();
  const fixture = TestBed.createComponent(NotificationsPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return { fixture, service };
}
