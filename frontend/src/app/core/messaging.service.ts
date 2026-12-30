import { communityActionMessages } from './community-wording';
import { HttpClient, HttpContext, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable, signal } from '@angular/core';
import { catchError, Observable, of, tap, switchMap } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
import { IGNORE_SESSION_EXPIRY } from './auth-session.interceptor';
import { DiscussionReportReason } from './discussion-report.service';
import type { PublicExchangeOffer } from './exchange.service';
import { EMPTY_JSON_REQUEST_OPTIONS } from './json-request-options';

export type MessagingParticipantState = 'available' | 'inactive' | 'deleted';
export type MessagingParticipantLabel = 'COLLECTOR_UNAVAILABLE' | 'DELETED_COLLECTOR';

export interface MessagingParticipant {
  state: MessagingParticipantState;
  handle: string | null;
  display_name: string | null;
  label_code: MessagingParticipantLabel | null;
}

export interface MessageUpload {
  file: File;
  photo: boolean;
}
export interface DirectMessage {
  attachment?: { name: string; size: number; photo: boolean };
  id: string;
  sequence: number;
  sender: 'self' | 'other';
  state: 'available' | 'removed';
  body: string | null;
  label_code: 'MESSAGE_REMOVED' | null;
  created_at: string;
  context: DirectMessageContext | null;
}

export interface ExchangeOfferContextRequest {
  kind: 'exchange_offer';
  offer_id: string;
}

export type DirectMessageContext =
  | { kind: 'exchange_offer'; state: 'available'; offer: PublicExchangeOffer }
  | { kind: 'exchange_offer'; state: 'unavailable' };

export interface DirectConversation {
  receipts?: { delivered: number; read: number };
  id: string;
  other_participant: MessagingParticipant;
  last_message_at: string;
  last_sequence: number;
  last_read_sequence: number;
  last_incoming_sequence: number;
  unread: boolean;
  contact_request?: 'incoming' | 'outgoing' | null;
  send_available: boolean;
  viewer_blocked_other: boolean;
  can_report_other?: boolean;
}

export interface InboxConversation extends DirectConversation {
  latest_message: DirectMessage;
}

export interface BlockedCollector {
  conversation_id: string;
  other_participant: MessagingParticipant;
  blocked_at: string;
}

export interface BlockedCollectorsPage {
  items: BlockedCollector[];
  next_cursor: string | null;
}

export interface InboxResponse {
  conversations: InboxConversation[];
  next_cursor: string | null;
}

export interface ConversationLookupResponse {
  conversation: DirectConversation | null;
  new_conversation_available: boolean;
  reason: 'existing' | 'available' | 'viewer_profile_required' | 'unavailable';
}

export interface MessageHistoryResponse {
  messages: DirectMessage[];
  next_before_sequence: number | null;
}

export interface SendResponse {
  conversation: DirectConversation;
  message: DirectMessage;
  conversation_created: boolean;
  message_created: boolean;
}

export interface ReadResponse {
  last_read_sequence: number;
  last_incoming_sequence: number;
  unread: boolean;
}

export interface BlockResponse {
  viewer_blocked_other: boolean;
  send_available: boolean;
}

export interface DirectMessageReportResponse {
  message_id: string;
  reported: true;
  created: boolean;
}

export interface DirectMessageReportState {
  reported_message_ids: string[];
}

export type DirectMessageModerationOutcome = 'no_action' | 'message_removed';

export interface DirectMessageModerationSummary {
  id: string;
  reason: DiscussionReportReason;
  reported_at: string;
  reporter_present: boolean;
  status: 'open' | 'resolved';
  outcome: DirectMessageModerationOutcome | null;
  evidence_state: 'available' | 'purged';
  retention_hold_active: boolean;
}

export interface DirectMessageModerationPage {
  reports: DirectMessageModerationSummary[];
  page: number;
  page_size: number;
  total: number;
}

export interface DirectMessageModerationDetail extends DirectMessageModerationSummary {
  details: string | null;
  evidence_message_body: string | null;
  evidence_message_created_at: string;
  evidence_conversation_created_at: string;
  sender_identity: { handle: string; display_name: string } | null;
  evidence_context: {
    kind: 'exchange_offer';
    state: 'available' | 'unavailable';
  } | null;
  resolution: {
    outcome: DirectMessageModerationOutcome;
    note: string | null;
    created_at: string;
  } | null;
  evidence_purge_after: string | null;
  evidence_purged_at: string | null;
}

@Injectable({ providedIn: 'root' })
export class MessagingService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);
  readonly unreadConversationCount = signal(0);

  listBlocked(cursor?: string): Observable<BlockedCollectorsPage> {
    let params = new HttpParams().set('limit', 20);
    if (cursor) params = params.set('cursor', cursor);
    return this.http.get<BlockedCollectorsPage>(`${this.apiBase}/direct-conversations/blocked`, {
      params,
    });
  }

  listInbox(cursor?: string): Observable<InboxResponse> {
    let params = new HttpParams().set('limit', 20);
    if (cursor) params = params.set('cursor', cursor);
    return this.http.get<InboxResponse>(`${this.apiBase}/direct-conversations`, { params });
  }

  private badgeRequest = 0;
  loadUnreadCount(): void {
    const current = ++this.badgeRequest;
    this.http
      .get<{ unread_conversation_count: number }>(
        `${this.apiBase}/direct-conversations/unread-count`,
        { context: new HttpContext().set(IGNORE_SESSION_EXPIRY, true) },
      )
      .pipe(catchError(() => of(null)))
      .subscribe((response) => {
        if (current === this.badgeRequest && response)
          this.unreadConversationCount.set(response.unread_conversation_count);
      });
  }

  reset(): void {
    ++this.badgeRequest;
    this.unreadConversationCount.set(0);
  }

  getConversation(conversationId: string): Observable<DirectConversation> {
    return this.http.get<DirectConversation>(
      `${this.apiBase}/direct-conversations/${encodeURIComponent(conversationId)}`,
    );
  }

  findConversationWith(handle: string): Observable<ConversationLookupResponse> {
    return this.http.get<ConversationLookupResponse>(
      `${this.apiBase}/direct-conversations/by-participant/${encodeURIComponent(handle)}`,
    );
  }

  getMessages(conversationId: string, beforeSequence?: number): Observable<MessageHistoryResponse> {
    let params = new HttpParams().set('limit', 50);
    if (beforeSequence) params = params.set('before_sequence', beforeSequence);
    return this.http.get<MessageHistoryResponse>(
      `${this.apiBase}/direct-conversations/${encodeURIComponent(conversationId)}/messages`,
      { params },
    );
  }

  startConversation(
    targetHandle: string,
    body: string,
    clientMessageId: string,
    context?: ExchangeOfferContextRequest,
    wordingConfirmed = false,
  ): Observable<SendResponse> {
    return this.http.post<SendResponse>(`${this.apiBase}/direct-conversations`, {
      target_handle: targetHandle,
      body,
      client_message_id: clientMessageId,
      ...(context ? { context } : {}),
      ...(wordingConfirmed ? { wording_confirmed: true } : {}),
    });
  }

  sendMessage(
    conversationId: string,
    body: string,
    clientMessageId: string,
    context?: ExchangeOfferContextRequest,
    wordingConfirmed = false,
  ): Observable<DirectMessage> {
    return this.http.post<DirectMessage>(
      `${this.apiBase}/direct-conversations/${encodeURIComponent(conversationId)}/messages`,
      {
        body,
        client_message_id: clientMessageId,
        ...(context ? { context } : {}),
        ...(wordingConfirmed ? { wording_confirmed: true } : {}),
      },
    );
  }

  attachmentUrl(conversationId: string, messageId: string): string {
    return (
      this.apiBase +
      '/direct-conversations/' +
      encodeURIComponent(conversationId) +
      '/attachments/' +
      encodeURIComponent(messageId)
    );
  }
  sendFile(
    conversationId: string,
    body: string,
    clientMessageId: string,
    upload: MessageUpload,
    wordingConfirmed = false,
  ) {
    return new Observable<string>((subscriber) => {
      const reader = new FileReader();
      reader.onload = () => {
        subscriber.next(String(reader.result).split(',')[1]);
        subscriber.complete();
      };
      reader.onerror = () => subscriber.error(reader.error);
      reader.readAsDataURL(upload.file);
      return () => {
        if (reader.readyState === FileReader.LOADING) reader.abort();
      };
    }).pipe(
      switchMap((data) =>
        this.http.post<DirectMessage>(
          this.apiBase +
            '/direct-conversations/' +
            encodeURIComponent(conversationId) +
            '/attachments',
          {
            body,
            client_message_id: clientMessageId,
            ...(wordingConfirmed ? { wording_confirmed: true } : {}),
            photo: upload.photo,
            name: upload.file.name,
            data,
          },
        ),
      ),
    );
  }
  markDelivered(conversationId: string, through: number) {
    return this.http.put<void>(
      this.apiBase + '/direct-conversations/' + encodeURIComponent(conversationId) + '/delivered',
      { through_sequence: through },
    );
  }

  markRead(conversationId: string, throughSequence: number): Observable<ReadResponse> {
    return this.http
      .put<ReadResponse>(
        `${this.apiBase}/direct-conversations/${encodeURIComponent(conversationId)}/read`,
        { through_sequence: throughSequence },
      )
      .pipe(tap(() => this.loadUnreadCount()));
  }

  blockOther(conversationId: string): Observable<BlockResponse> {
    return this.http.put<BlockResponse>(
      `${this.apiBase}/direct-conversations/${encodeURIComponent(conversationId)}/block-other`,
      {},
    );
  }

  unblockOther(conversationId: string): Observable<BlockResponse> {
    return this.http.delete<BlockResponse>(
      `${this.apiBase}/direct-conversations/${encodeURIComponent(conversationId)}/block-other`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  reportState(messageIds: string[]): Observable<DirectMessageReportState> {
    let params = new HttpParams();
    for (const messageId of messageIds) params = params.append('message_ids', messageId);
    return this.http.get<DirectMessageReportState>(`${this.apiBase}/direct-message-reports/state`, {
      params,
    });
  }

  reportMessage(
    messageId: string,
    reason: DiscussionReportReason,
    details: string | null,
  ): Observable<DirectMessageReportResponse> {
    return this.http.post<DirectMessageReportResponse>(
      `${this.apiBase}/direct-messages/${encodeURIComponent(messageId)}/reports`,
      { reason, details },
    );
  }

  listModerationReports(
    status: 'open' | 'priority' | 'resolved',
    page = 1,
  ): Observable<DirectMessageModerationPage> {
    return this.http.get<DirectMessageModerationPage>(
      `${this.apiBase}/moderation/direct-message-reports`,
      { params: new HttpParams().set('status', status).set('page', page).set('page_size', 25) },
    );
  }

  getModerationReport(reportId: string): Observable<DirectMessageModerationDetail> {
    return this.http.get<DirectMessageModerationDetail>(
      `${this.apiBase}/moderation/direct-message-reports/${encodeURIComponent(reportId)}`,
    );
  }

  resolveModerationReport(
    reportId: string,
    outcome: DirectMessageModerationOutcome,
    note: string | null,
  ): Observable<DirectMessageModerationDetail> {
    return this.http.post<DirectMessageModerationDetail>(
      `${this.apiBase}/moderation/direct-message-reports/${encodeURIComponent(reportId)}/resolve`,
      { outcome, note },
    );
  }

  participantLabel(participant: MessagingParticipant): string {
    if (participant.state === 'deleted') {
      return $localize`:@@messagingDeletedCollector:Deleted collector`;
    }
    if (participant.state === 'inactive') {
      return $localize`:@@messagingUnavailableCollector:Collector unavailable`;
    }
    return (
      participant.display_name ??
      participant.handle ??
      $localize`:@@messagingUnknownCollector:Collector`
    );
  }

  errorMessage(error: unknown): string {
    const code =
      error instanceof HttpErrorResponse && typeof error.error?.detail?.code === 'string'
        ? error.error.detail.code
        : '';
    const messages: Record<string, string> = {
      ...communityActionMessages,
      MESSAGING_AWAITING_REPLY: $localize`:@@messagesAwaitingReply:Wait for a reply before sending another message.`,
      MESSAGE_FILE_INVALID: $localize`:@@chatInvalidFile:Check the file type and size. The limit is 8 MB.`,
      MESSAGE_BODY_INVALID: $localize`:@@messagingBodyInvalid:Enter a message between 1 and 4,000 characters.`,
      MESSAGING_UNAVAILABLE: $localize`:@@messagingUnavailable:Messaging is unavailable for this collector.`,
      CONVERSATION_NOT_FOUND: $localize`:@@messagingConversationUnavailable:This conversation is unavailable.`,
      RATE_LIMITED: $localize`:@@messagingRateLimited:Too many recent messaging actions. Wait a little and try again.`,
      MESSAGE_REPORT_INVALID: $localize`:@@messagingReportInvalid:Check the report details and try again.`,
      MESSAGE_NOT_FOUND: $localize`:@@messagingReportUnavailable:This message is no longer available to report.`,
      EXCHANGE_CONTEXT_UNAVAILABLE: $localize`:@@exchangeContextUnavailableError:This exchange item is no longer available.`,
    };
    return (
      messages[code] ??
      $localize`:@@messagingRequestError:Unable to complete the messaging request. Try again.`
    );
  }
}
