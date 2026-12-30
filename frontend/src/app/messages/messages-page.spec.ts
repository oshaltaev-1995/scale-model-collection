import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { MessagingService } from '../core/messaging.service';
import { MessagesPage } from './messages-page';

describe('MessagesPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  const wording = () =>
    throwError(
      () =>
        new HttpErrorResponse({
          status: 409,
          error: { detail: { code: 'MESSAGE_WORDING_WARNING' } },
        }),
    );

  it('keeps the message private until a deliberate send and ignores double clicks', async () => {
    const sent = new Subject();
    const sendMessage = vi.fn().mockReturnValueOnce(wording()).mockReturnValue(sent);
    const { fixture } = await render({ sendMessage });
    const root = fixture.nativeElement as HTMLElement;
    const field = root.querySelector('textarea')!;
    field.value = 'Test draft';
    field.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('.send')!.click();
    fixture.detectChanges();
    expect(root.querySelector('.wording')?.textContent).toContain('hasn’t been sent');
    expect(field.value).toBe('Test draft');
    expect(root.querySelector<HTMLButtonElement>('.send')!.disabled).toBe(true);
    root.querySelector('form.composer')!.dispatchEvent(new Event('submit'));
    expect(sendMessage).toHaveBeenCalledTimes(1);
    const confirm = root.querySelector<HTMLButtonElement>('.wording-actions button:last-child')!;
    confirm.click();
    confirm.click();
    expect(sendMessage).toHaveBeenCalledTimes(2);
    expect(sendMessage.mock.calls[1]).toEqual([
      conversation.id,
      'Test draft',
      sendMessage.mock.calls[0][2],
      undefined,
      true,
    ]);
    sent.next({ ...latestMessage, id: 'm3', sequence: 3, body: 'Test draft' });
    sent.complete();
    fixture.detectChanges();
    expect(root.querySelector('.wording')).toBeNull();
    expect(field.value).toBe('');
  });

  it('returns to editing without sending or retaining confirmation after a draft edit', async () => {
    const sendMessage = vi.fn().mockImplementation(wording);
    const { fixture } = await render({ sendMessage });
    const root = fixture.nativeElement as HTMLElement;
    const field = root.querySelector('textarea')!;
    const page = fixture.componentInstance;
    page['draft'] = 'First';
    page['send']();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('.wording-actions button')!.click();
    fixture.detectChanges();
    expect(document.activeElement).toBe(field);
    expect(field.value).toBe('First');
    expect(sendMessage).toHaveBeenCalledTimes(1);
    page['send']();
    fixture.detectChanges();
    field.value = 'Edited';
    field.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect(root.querySelector('.wording')).toBeNull();
    page['send'](true);
    expect(sendMessage).toHaveBeenCalledTimes(2);
    page['send']();
    fixture.detectChanges();
    expect(sendMessage.mock.calls[2][4]).toBe(false);
    expect(sendMessage.mock.calls[2][2]).not.toBe(sendMessage.mock.calls[0][2]);
    page['quote'](olderMessage);
    fixture.detectChanges();
    expect(root.querySelector('.wording')).toBeNull();
  });

  it('keeps the selected attachment and ID through confirmation, drops both on replacement', async () => {
    const sendFile = vi.fn().mockImplementation(wording);
    const { fixture } = await render({ sendFile });
    const page = fixture.componentInstance;
    const original = { file: new File(['x'], 'photo.jpg'), photo: true };
    page['upload'] = original;
    page['draft'] = 'Photo';
    page['send']();
    fixture.detectChanges();
    expect(page['upload']).toBe(original);
    page['send'](true);
    fixture.detectChanges();
    expect(sendFile.mock.calls[1]).toEqual([
      conversation.id,
      'Photo',
      sendFile.mock.calls[0][2],
      original,
      true,
    ]);
    fixture.nativeElement.querySelector('.picked button').click();
    fixture.detectChanges();
    expect(page['upload']).toBeNull();
    expect(fixture.nativeElement.querySelector('.wording')).toBeNull();
    page['upload'] = { file: new File(['y'], 'new.jpg'), photo: true };
    page['send'](true);
    expect(sendFile).toHaveBeenCalledTimes(2);
    page['send']();
    expect(sendFile.mock.calls[2][2]).not.toBe(sendFile.mock.calls[0][2]);
    expect(sendFile.mock.calls[2][4]).toBe(false);
  });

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

  it('follows late photo loads only while the reader is at the newest message', async () => {
    let resizeList!: () => void;
    const disconnect = vi.fn();
    vi.stubGlobal(
      'ResizeObserver',
      class {
        constructor(private callback: () => void) {}
        observe(target: Element) {
          if (target.matches('.message-history ol')) resizeList = this.callback;
        }
        disconnect = disconnect;
      },
    );
    const height = vi.spyOn(Element.prototype, 'scrollHeight', 'get').mockReturnValue(1200);
    try {
      const { fixture, service } = await render();
      const pane = fixture.nativeElement.querySelector('.message-history') as HTMLElement;
      height.mockReturnValue(1392);
      resizeList();
      expect(pane.scrollTop).toBe(1392);
      fixture.componentInstance['refreshVisible']();
      expect(service['getMessages']).toHaveBeenCalledTimes(2);

      pane.scrollTop = 350;
      height.mockReturnValue(1584);
      resizeList();
      expect(pane.scrollTop).toBe(350);
      fixture.destroy();
      expect(disconnect).toHaveBeenCalled();
    } finally {
      height.mockRestore();
      vi.unstubAllGlobals();
    }
  });

  it('scrolls the newly rendered history to the newest message before acknowledging it', async () => {
    const height = vi.spyOn(Element.prototype, 'scrollHeight', 'get').mockReturnValue(1200);
    try {
      const { fixture } = await render();
      expect(fixture.nativeElement.querySelector('.message-history').scrollTop).toBe(1200);
    } finally {
      height.mockRestore();
    }
  });

  it('leaves a hidden tab unread until it becomes visible', async () => {
    const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(true);
    try {
      const { fixture, service } = await render();
      expect(service['markRead']).not.toHaveBeenCalled();
      fixture.componentInstance['refreshVisible']();
      expect(service['getMessages']).toHaveBeenCalledTimes(1);
      hidden.mockReturnValue(false);
      fixture.componentInstance['refreshVisible']();
      expect(service['markRead']).toHaveBeenCalledWith(conversation.id, 2);
    } finally {
      hidden.mockRestore();
    }
  });

  it('reopens the selected chat when the network returns, once and only while visible', async () => {
    const pending = new Subject<typeof conversation>();
    const getConversation = vi
      .fn()
      .mockReturnValueOnce(throwError(() => ({ status: 0 })))
      .mockReturnValue(pending);
    const { fixture, service } = await render({ getConversation });
    const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(true);
    try {
      expect(service['markRead']).not.toHaveBeenCalled();
      window.dispatchEvent(new Event('online'));
      expect(getConversation).toHaveBeenCalledTimes(1);
      hidden.mockReturnValue(false);
      document.dispatchEvent(new Event('visibilitychange'));
      window.dispatchEvent(new Event('online'));
      expect(getConversation).toHaveBeenCalledTimes(2);
      expect(getConversation).toHaveBeenLastCalledWith(conversation.id);
      pending.next(conversation);
      pending.complete();
      fixture.detectChanges();
      await fixture.whenStable();
      expect(fixture.nativeElement.querySelector('#message-draft')).not.toBeNull();
      expect(service['markRead']).toHaveBeenCalledTimes(1);
      expect(service['sendMessage']).not.toHaveBeenCalled();
    } finally {
      hidden.mockRestore();
    }
  });

  it('retries a temporary history failure from the open conversation without leaving the page', async () => {
    const getMessages = vi
      .fn()
      .mockReturnValueOnce(throwError(() => ({ status: 503 })))
      .mockReturnValue(of({ messages: [latestMessage], next_before_sequence: null }));
    const { fixture } = await render({ getMessages });
    window.dispatchEvent(new Event('focus'));
    expect(getMessages).toHaveBeenCalledTimes(1);
    const button = fixture.nativeElement.querySelector(
      '.conversation-pane .pane-state .retry-conversation',
    ) as HTMLButtonElement;
    expect(button.textContent).toContain('Retry');
    button.click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(getMessages).toHaveBeenCalledTimes(2);
    expect(fixture.componentInstance['conversation']()?.id).toBe(conversation.id);
  });

  it.each([401, 403, 404, 429])('does not retry a refused conversation (%i)', async (status) => {
    const getConversation = vi.fn(() => throwError(() => ({ status })));
    const { fixture } = await render({ getConversation });
    window.dispatchEvent(new Event('online'));
    expect(getConversation).toHaveBeenCalledTimes(1);
    expect(fixture.nativeElement.querySelector('.retry-conversation')).toBeNull();
  });

  it('forgets a failed open when the user has already left the thread', async () => {
    const params = new BehaviorSubject(convertToParamMap({ conversationId: conversation.id }));
    const getConversation = vi.fn(() => throwError(() => ({ status: 0 })));
    const { fixture } = await render({ getConversation }, params);
    params.next(convertToParamMap({}));
    window.dispatchEvent(new Event('online'));
    expect(getConversation).toHaveBeenCalledTimes(1);
    expect(fixture.componentInstance['conversationError']()).toBe('');
  });

  it('keeps new arrivals reachable after a gap larger than a page', async () => {
    const { fixture, service } = await render();
    const current = { ...latestMessage, sequence: 100, id: 'm100' };
    service['getMessages'].mockReturnValue(of({ messages: [current], next_before_sequence: 100 }));
    fixture.componentInstance['refresh']();
    expect(fixture.componentInstance['messages']()).toEqual([current]);
    expect(fixture.componentInstance['nextBeforeSequence']()).toBe(100);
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

  it('keeps history actions in the scrollable history before the independent composer', async () => {
    const { fixture } = await render();
    const root = fixture.nativeElement as HTMLElement;
    const pane = root.querySelector('.conversation-pane') as HTMLElement;
    const header = pane.querySelector('.conversation-header') as HTMLElement;
    const history = pane.querySelector('.message-history') as HTMLElement;
    const report = history.querySelector('.report-action') as HTMLButtonElement;
    const composer = pane.querySelector('.composer') as HTMLFormElement;

    expect([...pane.children]).toEqual([header, history, composer]);
    expect(report.closest('.message-history')).toBe(history);
    expect(composer.contains(report)).toBe(false);
    expect(report.type).toBe('button');

    report.focus();
    expect(document.activeElement).toBe(report);
    report.click();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).not.toBeNull();
  });

  it('renders available and detail-free unavailable Exchange context per message', async () => {
    const available = {
      ...olderMessage,
      context: {
        kind: 'exchange_offer' as const,
        state: 'available' as const,
        offer: exchangeOffer,
      },
    };
    const unavailable = {
      ...latestMessage,
      context: { kind: 'exchange_offer' as const, state: 'unavailable' as const },
    };
    const { fixture } = await render({
      getMessages: vi.fn(() =>
        of({ messages: [unavailable, available], next_before_sequence: null }),
      ),
    });
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Context model');
    expect(root.querySelector('.message-context')?.textContent).toContain('Excellent');
    expect(root.querySelector('.message-context')?.textContent).not.toContain('excellent');
    expect(root.textContent).toContain(
      'The exchange offer attached to this message is no longer available',
    );
    expect(root.querySelector('a[href="/u/collector-43/items/item-1"]')).not.toBeNull();
    expect(root.querySelector('a[href="/catalogue/items/catalogue-1"]')).not.toBeNull();
  });

  it('suppresses Exchange context completely on a moderation tombstone', async () => {
    const removed = {
      ...olderMessage,
      state: 'removed' as const,
      body: null,
      label_code: 'MESSAGE_REMOVED' as const,
      context: { kind: 'exchange_offer' as const, state: 'unavailable' as const },
    };
    const { fixture } = await render({
      getMessages: vi.fn(() => of({ messages: [removed], next_before_sequence: null })),
    });
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Message removed');
    expect(root.textContent).not.toContain(
      'The exchange offer attached to this message is no longer available',
    );
    expect(root.querySelector('.message-context')).toBeNull();
  });

  it('adopts block and unblock responses immediately without reloading the conversation', async () => {
    const confirm = vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    const { fixture, service } = await render();
    (fixture.nativeElement.querySelector('.chat-actions > button') as HTMLButtonElement).click();
    fixture.detectChanges();
    const block = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: Element) => button.textContent?.trim() === 'Block',
    ) as HTMLButtonElement;
    block.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(service['blockOther']).toHaveBeenCalledWith(conversation.id);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'You blocked this collector for direct messaging.',
    );
    expect(fixture.nativeElement.querySelector('.send-unavailable')).toBeNull();
    expect(
      (fixture.nativeElement.querySelector('#message-draft') as HTMLTextAreaElement).disabled,
    ).toBe(true);

    (fixture.nativeElement.querySelector('.chat-actions > button') as HTMLButtonElement).click();
    fixture.detectChanges();
    const unblock = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: Element) => button.textContent?.trim() === 'Unblock',
    ) as HTMLButtonElement;
    unblock.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(service['unblockOther']).toHaveBeenCalledWith(conversation.id);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'You unblocked this collector. You can send messages again.',
    );
    expect(
      (fixture.nativeElement.querySelector('#message-draft') as HTMLTextAreaElement).disabled,
    ).toBe(false);
    confirm.mockRestore();
  });

  it('updates a stale composer after contact becomes unavailable, preserving the unsent draft', async () => {
    const { fixture, service } = await render();
    const page = fixture.componentInstance;
    const pending = new Subject();
    service['getConversation'].mockReturnValueOnce(pending);
    service['sendMessage'].mockReturnValue(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 409,
            error: { detail: { code: 'MESSAGING_UNAVAILABLE' } },
          }),
      ),
    );
    page['draft'] = 'Keep this draft';
    page['send']();
    fixture.detectChanges();
    await fixture.whenStable();
    const field = fixture.nativeElement.querySelector('#message-draft') as HTMLTextAreaElement;
    expect(field.disabled).toBe(true);
    page['send']();
    expect(service['sendMessage']).toHaveBeenCalledTimes(1);
    expect(service['getConversation']).toHaveBeenCalledTimes(2);
    pending.next({ ...conversation, send_available: false });
    pending.complete();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.send-unavailable')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.composer .error')).toBeNull();
    expect(page['draft']).toBe('Keep this draft');
    page['refresh']();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(field.disabled).toBe(false);
    expect(fixture.nativeElement.querySelector('.send-unavailable')).toBeNull();
    expect(page['draft']).toBe('Keep this draft');
    expect(service['sendMessage']).toHaveBeenCalledTimes(1);
  });

  it('gives edited retries a new id and ignores double submits', async () => {
    const pending = new Subject();
    const sendMessage = vi
      .fn()
      .mockReturnValueOnce(throwError(() => new Error()))
      .mockReturnValue(pending);
    const { fixture } = await render({ sendMessage });
    const page = fixture.componentInstance;
    page['draft'] = 'First';
    page['send']();
    expect(page['draft']).toBe('First');
    page['draft'] = 'Edited';
    page['send']();
    page['send']();
    expect(sendMessage).toHaveBeenCalledTimes(2);
    expect(sendMessage.mock.calls[0][2]).not.toBe(sendMessage.mock.calls[1][2]);
    pending.next({ ...latestMessage, sequence: 3, id: 'm3', body: 'Edited' });
    pending.complete();
    expect(page['draft']).toBe('');
    expect(page['messages']().at(-1)?.body).toBe('Edited');
  });

  it('refreshes the selected row without clearing a draft or acknowledging unseen messages', async () => {
    const { fixture, service } = await render();
    const page = fixture.componentInstance;
    page['draft'] = 'Still typing';
    const reply = { ...olderMessage, sequence: 3, id: 'm3', body: 'Incoming' };
    service['getConversation'].mockReturnValue(
      of({ ...conversation, last_sequence: 4, last_incoming_sequence: 4 }),
    );
    service['getMessages'].mockReturnValue(
      of({ messages: [reply, latestMessage], next_before_sequence: 2 }),
    );
    service['markRead'].mockReturnValue(
      of({ last_read_sequence: 3, last_incoming_sequence: 4, unread: true }),
    );
    (fixture.nativeElement.querySelector('.conversation-row') as HTMLButtonElement).click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(service['markRead']).toHaveBeenLastCalledWith(conversation.id, 3);
    expect(page['messages']().map((m) => m.sequence)).toEqual([1, 2, 3]);
    expect(page['draft']).toBe('Still typing');
    expect(page['conversation']()?.unread).toBe(true);
    expect(page['inbox']()[0].unread).toBe(true);
  });

  it('keeps the active row read when an older inbox request arrives late', async () => {
    const delayed = new Subject();
    const { fixture } = await render({ listInbox: vi.fn(() => delayed) });
    delayed.next({
      conversations: [{ ...conversation, latest_message: latestMessage }],
      next_cursor: null,
    });
    delayed.complete();
    expect(fixture.componentInstance['inbox']()[0].unread).toBe(false);
  });

  it('keeps a failed history page retryable without losing the open chat or draft', async () => {
    const getMessages = vi
      .fn()
      .mockReturnValueOnce(of({ messages: [latestMessage], next_before_sequence: 2 }))
      .mockReturnValueOnce(throwError(() => new Error()))
      .mockReturnValueOnce(of({ messages: [olderMessage], next_before_sequence: null }));
    const { fixture } = await render({ getMessages });
    const page = fixture.componentInstance;
    page['draft'] = 'Draft';
    page['loadOlder']();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.load-older')).toBeTruthy();
    expect(page['historyError']()).toBeTruthy();
    expect(page['messages']()).toEqual([latestMessage]);
    page['loadOlder']();
    expect(page['messages']()).toEqual([olderMessage, latestMessage]);
    expect(page['historyError']()).toBe('');
    expect(page['draft']).toBe('Draft');
  });

  it('ignores a failed older page after leaving and returning to the same conversation', async () => {
    const late = new Subject();
    const latest = of({ messages: [latestMessage], next_before_sequence: 2 });
    const getMessages = vi
      .fn()
      .mockReturnValueOnce(latest)
      .mockReturnValueOnce(late)
      .mockReturnValue(latest);
    const params = new BehaviorSubject(convertToParamMap({ conversationId: conversation.id }));
    const { fixture } = await render(
      { getMessages, getConversation: vi.fn((id: string) => of({ ...conversation, id })) },
      params,
    );
    const page = fixture.componentInstance;
    page['loadOlder']();
    expect(page['olderLoading']()).toBe(true);
    params.next(convertToParamMap({ conversationId: 'second' }));
    expect(page['olderLoading']()).toBe(false);
    params.next(convertToParamMap({ conversationId: conversation.id }));
    late.error(new Error());
    expect(page['historyError']()).toBe('');
    expect(page['conversationError']()).toBe('');
    expect(page['conversation']()?.id).toBe(conversation.id);
  });

  it('keeps a submitted report when a stale lookup completes', async () => {
    const delayed = new Subject();
    const { fixture } = await render({ reportState: vi.fn(() => delayed) });
    const page = fixture.componentInstance;
    page['openReport'](page['messages']()[0]);
    page['submitReport']();
    delayed.next({ reported_message_ids: [] });
    delayed.complete();
    expect(page['reportedMessageIds']().has(olderMessage.id)).toBe(true);
  });

  it('preserves an available source context while moving between inbox and conversation', async () => {
    const { fixture } = await render({
      listInbox: vi.fn(() =>
        of({
          conversations: [{ ...conversation, id: 'second', latest_message: latestMessage }],
          next_cursor: null,
        }),
      ),
    });
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);

    (fixture.nativeElement.querySelector('.conversation-row') as HTMLButtonElement).click();
    expect(navigate).toHaveBeenLastCalledWith(['/messages', 'second'], {
      queryParamsHandling: 'preserve',
    });

    (fixture.nativeElement.querySelector('.mobile-back button') as HTMLButtonElement).click();
    expect(navigate).toHaveBeenLastCalledWith(['/messages'], {
      queryParamsHandling: 'preserve',
    });
  });
});

async function render(
  overrides: Record<string, unknown> = {},
  paramMap = of(convertToParamMap({ conversationId: conversation.id })),
): Promise<{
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
      { provide: AuthService, useValue: { user: () => ({ id: 'viewer-a' }) } },
      {
        provide: ActivatedRoute,
        useValue: { paramMap },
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
  context: null,
};

const latestMessage = {
  id: 'message-2',
  sequence: 2,
  sender: 'self' as const,
  state: 'available' as const,
  body: 'Latest reply',
  label_code: null,
  created_at: '2026-10-05T10:01:00Z',
  context: null,
};

const exchangeOffer = {
  offer_id: 'offer-1',
  offered_at: '2026-10-06T10:00:00Z',
  proposal_state: 'available' as const,
  collector: { handle: 'collector-43', display_name: 'Collector Forty Three' },
  item: {
    public_id: 'item-1',
    name: 'Context model',
    condition: 'excellent',
    catalogue: {
      id: 'catalogue-1',
      name: 'Catalogue model',
      manufacturer: 'Maker',
      brand: null,
      series: null,
      scale: '1:43',
      primary_image: null,
    },
  },
};
