import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { vi } from 'vitest';

import { API_BASE_URL } from './api-base-url';
import { MessagingService } from './messaging.service';

describe('MessagingService', () => {
  let service: MessagingService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: API_BASE_URL, useValue: '/api/v1' },
      ],
    });
    service = TestBed.inject(MessagingService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    TestBed.resetTestingModule();
  });

  it('sends explicit wording confirmation on new conversations, replies and file captions', async () => {
    const context = { kind: 'exchange_offer' as const, offer_id: 'offer-1' };
    service.startConversation('collector-43', 'Hello', 'client-1', context, true).subscribe();
    const start = http.expectOne('/api/v1/direct-conversations');
    expect(start.request.body).toEqual({
      target_handle: 'collector-43',
      body: 'Hello',
      client_message_id: 'client-1',
      context,
      wording_confirmed: true,
    });
    start.flush({});
    service.sendMessage('c', 'Again', 'client-2', undefined, true).subscribe();
    const reply = http.expectOne('/api/v1/direct-conversations/c/messages');
    expect(reply.request.body).toEqual({
      body: 'Again',
      client_message_id: 'client-2',
      wording_confirmed: true,
    });
    reply.flush({});

    for (const confirmed of [false, true]) {
      service
        .sendFile(
          'c',
          'Caption',
          'client-3',
          { file: new File(['test'], 'photo.jpg'), photo: true },
          confirmed,
        )
        .subscribe();
      await vi.waitFor(() => {
        const file = http.expectOne('/api/v1/direct-conversations/c/attachments');
        expect(file.request.body).toEqual({
          body: 'Caption',
          client_message_id: 'client-3',
          name: 'photo.jpg',
          data: 'dGVzdA==',
          photo: true,
          ...(confirmed ? { wording_confirmed: true } : {}),
        });
        file.flush({});
      });
    }
  });

  it('uses the bounded inbox, history, unread and explicit read contracts', () => {
    service.listInbox('next/cursor').subscribe();
    const inbox = http.expectOne((request) => request.url === '/api/v1/direct-conversations');
    expect(inbox.request.params.get('limit')).toBe('20');
    expect(inbox.request.params.get('cursor')).toBe('next/cursor');
    inbox.flush({ conversations: [], next_cursor: null });

    service.getMessages('conversation/a', 41).subscribe();
    const history = http.expectOne(
      (request) => request.url === '/api/v1/direct-conversations/conversation%2Fa/messages',
    );
    expect(history.request.params.get('before_sequence')).toBe('41');
    expect(history.request.params.get('limit')).toBe('50');
    history.flush({ messages: [], next_before_sequence: null });

    service.loadUnreadCount();
    http.expectOne('/api/v1/direct-conversations/unread-count').flush({
      unread_conversation_count: 3,
    });
    expect(service.unreadConversationCount()).toBe(3);

    service.markRead('conversation/a', 42).subscribe();
    const read = http.expectOne('/api/v1/direct-conversations/conversation%2Fa/read');
    expect(read.request.method).toBe('PUT');
    expect(read.request.body).toEqual({ through_sequence: 42 });
    read.flush({ last_read_sequence: 42, last_incoming_sequence: 42, unread: false });
    http.expectOne('/api/v1/direct-conversations/unread-count').flush({
      unread_conversation_count: 2,
    });
  });

  it('keeps the last known unread count when a request fails', () => {
    service.unreadConversationCount.set(7);
    service.loadUnreadCount();
    http
      .expectOne('/api/v1/direct-conversations/unread-count')
      .flush({ detail: { code: 'TEMPORARY_FAILURE' } }, { status: 503, statusText: 'Unavailable' });
    expect(service.unreadConversationCount()).toBe(7);
  });

  it('sends only M3 request fields and exposes block, report and moderation routes', () => {
    service.findConversationWith('collector/43').subscribe();
    const lookup = http.expectOne('/api/v1/direct-conversations/by-participant/collector%2F43');
    expect(lookup.request.method).toBe('GET');
    lookup.flush({ conversation: null });

    service.startConversation('collector-43', 'Hello', 'client-1').subscribe();
    const start = http.expectOne('/api/v1/direct-conversations');
    expect(start.request.method).toBe('POST');
    expect(start.request.body).toEqual({
      target_handle: 'collector-43',
      body: 'Hello',
      client_message_id: 'client-1',
    });
    start.flush({});

    service.sendMessage('conversation/a', 'Again', 'client-2').subscribe();
    const send = http.expectOne('/api/v1/direct-conversations/conversation%2Fa/messages');
    expect(send.request.body).toEqual({ body: 'Again', client_message_id: 'client-2' });
    send.flush({});

    service.blockOther('conversation/a').subscribe();
    const block = http.expectOne('/api/v1/direct-conversations/conversation%2Fa/block-other');
    expect(block.request.method).toBe('PUT');
    block.flush({ viewer_blocked_other: true, send_available: false });

    service.unblockOther('conversation/a').subscribe();
    const unblock = http.expectOne('/api/v1/direct-conversations/conversation%2Fa/block-other');
    expect(unblock.request.method).toBe('DELETE');
    expect(unblock.request.body).toEqual({});
    expect(unblock.request.headers.get('Content-Type')).toBe('application/json');
    unblock.flush({ viewer_blocked_other: false, send_available: true });

    service.reportMessage('message/a', 'other', 'Context').subscribe();
    const report = http.expectOne('/api/v1/direct-messages/message%2Fa/reports');
    expect(report.request.body).toEqual({ reason: 'other', details: 'Context' });
    report.flush({ message_id: 'message/a', reported: true, created: true });

    service.listModerationReports('resolved', 2).subscribe();
    const queue = http.expectOne(
      (request) => request.url === '/api/v1/moderation/direct-message-reports',
    );
    expect(queue.request.params.get('status')).toBe('resolved');
    expect(queue.request.params.get('page')).toBe('2');
    queue.flush({ reports: [], page: 2, page_size: 25, total: 0 });
  });

  it('adds only the typed Exchange context to start and existing-conversation sends', () => {
    const context = { kind: 'exchange_offer' as const, offer_id: 'offer-1' };
    service.startConversation('collector-43', 'About this one', 'client-3', context).subscribe();
    const start = http.expectOne('/api/v1/direct-conversations');
    expect(start.request.body).toEqual({
      target_handle: 'collector-43',
      body: 'About this one',
      client_message_id: 'client-3',
      context,
    });
    start.flush({});

    service.sendMessage('conversation/a', 'Another one', 'client-4', context).subscribe();
    const send = http.expectOne('/api/v1/direct-conversations/conversation%2Fa/messages');
    expect(send.request.body).toEqual({
      body: 'Another one',
      client_message_id: 'client-4',
      context,
    });
    send.flush({});
  });
});
