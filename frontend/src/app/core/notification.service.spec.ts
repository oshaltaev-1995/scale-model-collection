import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { API_BASE_URL } from './api-base-url';
import { NotificationService } from './notification.service';

describe('NotificationService', () => {
  let service: NotificationService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(NotificationService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    TestBed.resetTestingModule();
  });

  it('loads a bounded owner inbox and server unread count', () => {
    service.list(2).subscribe();
    const list = http.expectOne((request) => request.url === '/api/v1/notifications');
    expect(list.request.method).toBe('GET');
    expect(list.request.params.get('page')).toBe('2');
    expect(list.request.params.get('page_size')).toBe('20');
    list.flush({ notifications: [], page: 2, page_size: 20, total: 0 });

    service.loadUnreadCount();
    const count = http.expectOne('/api/v1/notifications/unread-count');
    count.flush({ unread_count: 3 });
    expect(service.unreadCount()).toBe(3);
  });

  it('marks one or all read using authenticated mutation endpoints', () => {
    service.unreadCount.set(2);
    service.markRead('notification/a').subscribe();
    const one = http.expectOne('/api/v1/notifications/notification%2Fa/read');
    expect(one.request.method).toBe('PUT');
    one.flush({
      notification_id: 'notification/a',
      is_read: true,
      read_at: '2026-09-26T10:00:00Z',
    });
    expect(service.unreadCount()).toBe(1);

    service.markAllRead().subscribe();
    const all = http.expectOne('/api/v1/notifications/read-all');
    expect(all.request.method).toBe('PUT');
    all.flush({ marked_read: 1, unread_count: 0 });
    expect(service.unreadCount()).toBe(0);
  });
});
