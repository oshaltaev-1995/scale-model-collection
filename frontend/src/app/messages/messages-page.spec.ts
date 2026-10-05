import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { MessagingService } from '../core/messaging.service';
import { MessagesPage } from './messages-page';

describe('MessagesPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('renders newest-first API history in natural order and marks an opened conversation read', async () => {
    const { fixture, service } = await render();
    const bubbles = [...fixture.nativeElement.querySelectorAll('.message-body')].map(
      (node: Element) => node.textContent?.trim(),
    );
    expect(bubbles).toEqual(['Older incoming', 'Latest reply']);
    expect(service['markRead']).toHaveBeenCalledWith(conversation.id, 2);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Collector Forty Three');
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('<script>');
  });

  it('reuses one client message id after a failed send and clears the draft after success', async () => {
    const firstError = { error: { detail: { code: 'TEMPORARY_FAILURE' } } };
    const sendMessage = vi
      .fn()
      .mockReturnValueOnce(throwError(() => firstError))
      .mockReturnValueOnce(
        of({ ...latestMessage, id: 'message-3', sequence: 3, body: 'Retry me' }),
      );
    const { fixture } = await render({ sendMessage });
    const textarea = fixture.nativeElement.querySelector('#message-draft') as HTMLTextAreaElement;
    textarea.value = 'Retry me';
    textarea.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    const form = fixture.nativeElement.querySelector('.composer') as HTMLFormElement;
    form.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    await fixture.whenStable();
    form.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    await fixture.whenStable();

    expect(sendMessage).toHaveBeenCalledTimes(2);
    expect(sendMessage.mock.calls[0][2]).toBe(sendMessage.mock.calls[1][2]);
    expect(
      (fixture.nativeElement.querySelector('#message-draft') as HTMLTextAreaElement).value,
    ).toBe('');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Retry me');
  });

  it('offers report only for incoming messages and records an idempotent duplicate truthfully', async () => {
    const reportMessage = vi.fn(() =>
      of({ message_id: olderMessage.id, reported: true as const, created: false }),
    );
    const { fixture } = await render({ reportMessage });
    const reportButtons = [...fixture.nativeElement.querySelectorAll('.report-action')];
    expect(reportButtons).toHaveLength(1);
    (reportButtons[0] as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="dialog"]')).not.toBeNull();
    const submit = [...fixture.nativeElement.querySelectorAll('.dialog-actions button')].at(
      -1,
    ) as HTMLButtonElement;
    submit.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(reportMessage).toHaveBeenCalledWith(olderMessage.id, 'spam', null);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'You already reported this message',
    );
  });
});

async function render(overrides: Record<string, unknown> = {}): Promise<{
  fixture: ComponentFixture<MessagesPage>;
  service: Record<string, ReturnType<typeof vi.fn>>;
}> {
  const service = {
    listInbox: vi.fn(() =>
      of({
        conversations: [{ ...conversation, latest_message: latestMessage }],
        next_cursor: null,
      }),
    ),
    getConversation: vi.fn(() => of(conversation)),
    getMessages: vi.fn(() =>
      of({ messages: [latestMessage, olderMessage], next_before_sequence: null }),
    ),
    reportState: vi.fn(() => of({ reported_message_ids: [] })),
    markRead: vi.fn(() => of({ last_read_sequence: 2, last_incoming_sequence: 2, unread: false })),
    sendMessage: vi.fn(() => of(latestMessage)),
    loadUnreadCount: vi.fn(),
    blockOther: vi.fn(() => of({ viewer_blocked_other: true, send_available: false })),
    unblockOther: vi.fn(() => of({ viewer_blocked_other: false, send_available: true })),
    reportMessage: vi.fn(() =>
      of({ message_id: olderMessage.id, reported: true as const, created: true }),
    ),
    participantLabel: vi.fn((participant: { display_name: string }) => participant.display_name),
    errorMessage: vi.fn(() => 'Messaging request failed'),
    ...overrides,
  } as Record<string, ReturnType<typeof vi.fn>>;
  await TestBed.configureTestingModule({
    imports: [MessagesPage],
    providers: [
      provideRouter([]),
      {
        provide: ActivatedRoute,
        useValue: { paramMap: of(convertToParamMap({ conversationId: conversation.id })) },
      },
      { provide: MessagingService, useValue: service },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(MessagesPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return { fixture, service };
}

const participant = {
  state: 'available' as const,
  handle: 'collector-43',
  display_name: 'Collector Forty Three',
  label_code: null,
};

const conversation = {
  id: 'conversation-1',
  other_participant: participant,
  last_message_at: '2026-10-05T10:01:00Z',
  last_sequence: 2,
  last_read_sequence: 0,
  last_incoming_sequence: 2,
  unread: true,
  send_available: true,
  viewer_blocked_other: false,
};

const olderMessage = {
  id: 'message-1',
  sequence: 1,
  sender: 'other' as const,
  state: 'available' as const,
  body: 'Older incoming',
  label_code: null,
  created_at: '2026-10-05T10:00:00Z',
};

const latestMessage = {
  id: 'message-2',
  sequence: 2,
  sender: 'self' as const,
  state: 'available' as const,
  body: 'Latest reply',
  label_code: null,
  created_at: '2026-10-05T10:01:00Z',
};
