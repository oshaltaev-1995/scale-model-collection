import { DatePipe } from '@angular/common';
import {
  Component,
  DestroyRef,
  ElementRef,
  HostListener,
  inject,
  OnInit,
  signal,
  ViewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize, forkJoin, fromEvent } from 'rxjs';

import { DiscussionReportReason } from '../core/discussion-report.service';
import { conditionLabel } from '../core/condition-label';
import {
  DirectConversation,
  DirectMessage,
  InboxConversation,
  MessagingParticipant,
  MessagingService,
} from '../core/messaging.service';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { SocialReturnLink } from '../ui/social-return-link';

@Component({
  imports: [DatePipe, DialogFocusDirective, FormsModule, RouterLink, SocialReturnLink],
  selector: 'app-messages-page',
  styleUrl: './messages-page.scss',
  templateUrl: './messages-page.html',
})
export class MessagesPage implements OnInit {
  protected readonly conditionLabel = conditionLabel;
  private readonly messaging = inject(MessagingService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private requestVersion = 0;
  private inboxRequestVersion = 0;
  private pendingClientMessageId: string | null = null;

  @ViewChild('messageHistory') private messageHistory?: ElementRef<HTMLElement>;

  protected readonly inbox = signal<InboxConversation[]>([]);
  protected readonly nextCursor = signal<string | null>(null);
  protected readonly inboxLoading = signal(true);
  protected readonly inboxMoreLoading = signal(false);
  protected readonly inboxError = signal('');
  protected readonly conversation = signal<DirectConversation | null>(null);
  protected readonly messages = signal<DirectMessage[]>([]);
  protected readonly nextBeforeSequence = signal<number | null>(null);
  protected readonly conversationLoading = signal(false);
  protected readonly olderLoading = signal(false);
  protected readonly conversationError = signal('');
  protected readonly sending = signal(false);
  protected readonly sendError = signal('');
  protected readonly actionError = signal('');
  protected readonly actionNotice = signal('');
  protected readonly reportedMessageIds = signal(new Set<string>());
  protected readonly reportMessage = signal<DirectMessage | null>(null);
  protected readonly reporting = signal(false);
  protected readonly reportError = signal('');
  protected readonly visibleHeight = signal<number | null>(null);
  protected draft = '';
  protected reportReason: DiscussionReportReason = 'spam';
  protected reportDetails = '';

  ngOnInit(): void {
    this.destroyRef.onDestroy(() => {
      this.requestVersion += 1;
      this.inboxRequestVersion += 1;
    });
    const viewport = window.visualViewport;
    if (viewport) {
      const resize = (): void => {
        const keyboardIsOpen = window.innerHeight - viewport.height > 100 && viewport.scale === 1;
        this.visibleHeight.set(keyboardIsOpen ? Math.round(viewport.height) : null);
        const input = document.activeElement;
        if (keyboardIsOpen && input?.id === 'message-draft') {
          requestAnimationFrame(() => {
            if (document.activeElement === input) input.scrollIntoView({ block: 'nearest' });
          });
        }
      };
      fromEvent(viewport, 'resize').pipe(takeUntilDestroyed(this.destroyRef)).subscribe(resize);
      resize();
    }
    this.loadInbox();
    this.route.paramMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((params) => {
      const conversationId = params.get('conversationId');
      if (conversationId) this.loadConversation(conversationId);
      else this.clearConversation();
    });
  }

  protected loadInbox(cursor?: string): void {
    const append = Boolean(cursor);
    const version = append ? this.inboxRequestVersion : ++this.inboxRequestVersion;
    if (append) this.inboxMoreLoading.set(true);
    else this.inboxLoading.set(true);
    this.inboxError.set('');
    this.messaging
      .listInbox(cursor)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (version !== this.inboxRequestVersion) return;
          if (append) this.inboxMoreLoading.set(false);
          else this.inboxLoading.set(false);
        }),
      )
      .subscribe({
        next: (result) => {
          if (version !== this.inboxRequestVersion) return;
          this.inbox.update((rows) =>
            append ? [...rows, ...result.conversations] : result.conversations,
          );
          this.nextCursor.set(result.next_cursor);
          if (!append) this.messaging.loadUnreadCount();
        },
        error: (error) => {
          if (version === this.inboxRequestVersion) {
            this.inboxError.set(this.messaging.errorMessage(error));
          }
        },
      });
  }

  protected loadMoreInbox(): void {
    const cursor = this.nextCursor();
    if (cursor && !this.inboxMoreLoading()) this.loadInbox(cursor);
  }

  protected openConversation(conversationId: string): void {
    void this.router.navigate(['/messages', conversationId], { queryParamsHandling: 'preserve' });
  }

  protected backToInbox(): void {
    void this.router.navigate(['/messages'], { queryParamsHandling: 'preserve' });
  }

  protected loadOlder(): void {
    const conversation = this.conversation();
    const before = this.nextBeforeSequence();
    const viewport = this.messageHistory?.nativeElement;
    if (!conversation || !before || !viewport || this.olderLoading()) return;
    const version = this.requestVersion;
    const previousHeight = viewport.scrollHeight;
    this.olderLoading.set(true);
    this.conversationError.set('');
    this.messaging
      .getMessages(conversation.id, before)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (version === this.requestVersion && this.conversation()?.id === conversation.id) {
            this.olderLoading.set(false);
          }
        }),
      )
      .subscribe({
        next: (result) => {
          if (this.conversation()?.id !== conversation.id) return;
          this.messages.update((rows) => [...[...result.messages].reverse(), ...rows]);
          this.nextBeforeSequence.set(result.next_before_sequence);
          this.loadReportState(result.messages, version, true);
          queueMicrotask(() => {
            const current = this.messageHistory?.nativeElement;
            if (current) current.scrollTop += current.scrollHeight - previousHeight;
          });
        },
        error: (error) => {
          if (this.conversation()?.id === conversation.id) {
            this.conversationError.set(this.messaging.errorMessage(error));
          }
        },
      });
  }

  protected send(): void {
    const conversation = this.conversation();
    const body = this.draft.trim();
    if (
      !conversation ||
      !conversation.send_available ||
      !body ||
      body.length > 4000 ||
      this.sending()
    ) {
      return;
    }
    const clientMessageId = this.pendingClientMessageId ?? crypto.randomUUID();
    this.pendingClientMessageId = clientMessageId;
    this.sending.set(true);
    this.sendError.set('');
    const version = this.requestVersion;
    this.messaging
      .sendMessage(conversation.id, body, clientMessageId)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (version === this.requestVersion && this.conversation()?.id === conversation.id) {
            this.sending.set(false);
          }
        }),
      )
      .subscribe({
        next: (message) => {
          if (version !== this.requestVersion || this.conversation()?.id !== conversation.id)
            return;
          this.pendingClientMessageId = null;
          this.messaging.loadUnreadCount();
          this.loadInbox();
          this.draft = '';
          if (!this.messages().some((row) => row.id === message.id)) {
            this.messages.update((rows) => [...rows, message]);
          }
          this.conversation.update((current) =>
            current
              ? { ...current, last_sequence: message.sequence, last_message_at: message.created_at }
              : current,
          );
          queueMicrotask(() => this.scrollToLatest());
        },
        error: (error) => {
          if (this.conversation()?.id === conversation.id) {
            this.sendError.set(this.messaging.errorMessage(error));
          } else {
            this.pendingClientMessageId = null;
          }
        },
      });
  }

  protected toggleBlock(): void {
    const conversation = this.conversation();
    if (!conversation) return;
    if (
      !conversation.viewer_blocked_other &&
      !globalThis.confirm(
        $localize`:@@messagingBlockConfirmation:Block this collector from starting or continuing direct messages with you? Your existing history stays visible.`,
      )
    ) {
      return;
    }
    this.actionError.set('');
    this.actionNotice.set('');
    const request = conversation.viewer_blocked_other
      ? this.messaging.unblockOther(conversation.id)
      : this.messaging.blockOther(conversation.id);
    request.subscribe({
      next: (state) => {
        if (this.conversation()?.id !== conversation.id) return;
        this.conversation.update((current) => (current ? { ...current, ...state } : current));
        this.inbox.update((rows) =>
          rows.map((row) => (row.id === conversation.id ? { ...row, ...state } : row)),
        );
        this.actionNotice.set(
          state.viewer_blocked_other
            ? $localize`:@@messagingBlockedNotice:You blocked this collector for direct messaging.`
            : state.send_available
              ? $localize`:@@messagingUnblockedNotice:You unblocked this collector. You can send messages again.`
              : $localize`:@@messagingUnblockedUnavailableNotice:You unblocked this collector, but messaging is still unavailable.`,
        );
      },
      error: (error) => {
        if (this.conversation()?.id === conversation.id) {
          this.actionError.set(this.messaging.errorMessage(error));
        }
      },
    });
  }

  protected openReport(message: DirectMessage): void {
    if (message.sender !== 'other' || message.state !== 'available') return;
    this.reportMessage.set(message);
    this.reportReason = 'spam';
    this.reportDetails = '';
    this.reportError.set('');
  }

  protected closeReport(): void {
    if (this.reporting()) return;
    this.reportMessage.set(null);
    this.reportError.set('');
  }

  @HostListener('document:keydown.escape')
  protected closeReportOnEscape(): void {
    if (this.reportMessage()) this.closeReport();
  }

  protected submitReport(): void {
    const message = this.reportMessage();
    const conversationId = this.conversation()?.id;
    const details = this.reportDetails.trim();
    if (!message || this.reporting() || (this.reportReason === 'other' && !details)) return;
    this.reporting.set(true);
    this.reportError.set('');
    this.messaging
      .reportMessage(message.id, this.reportReason, details || null)
      .pipe(finalize(() => this.reporting.set(false)))
      .subscribe({
        next: (result) => {
          if (this.conversation()?.id !== conversationId) return;
          this.reportedMessageIds.update((ids) => new Set(ids).add(result.message_id));
          this.reportMessage.set(null);
          this.actionNotice.set(
            result.created
              ? $localize`:@@messagingReportSubmitted:Report submitted for moderator review.`
              : $localize`:@@messagingReportAlreadySubmitted:You already reported this message.`,
          );
        },
        error: (error) => {
          if (this.conversation()?.id === conversationId) {
            this.reportError.set(this.messaging.errorMessage(error));
          }
        },
      });
  }

  protected participantLabel(participant: MessagingParticipant): string {
    return this.messaging.participantLabel(participant);
  }

  protected latestPreview(message: DirectMessage): string {
    if (message.state === 'removed') return $localize`:@@messagingRemovedMessage:Message removed`;
    return message.body ?? '';
  }

  protected reasonLabel(reason: DiscussionReportReason): string {
    const labels: Record<DiscussionReportReason, string> = {
      spam: $localize`:@@reportReasonSpam:Spam`,
      harassment_or_abuse: $localize`:@@reportReasonHarassment:Harassment or abuse`,
      hate_or_discrimination: $localize`:@@reportReasonHate:Hate or discrimination`,
      privacy_or_personal_information: $localize`:@@reportReasonPrivacy:Personal or private information`,
      other: $localize`:@@reportReasonOther:Other`,
    };
    return labels[reason];
  }

  private loadConversation(conversationId: string): void {
    const version = ++this.requestVersion;
    this.sending.set(false);
    this.pendingClientMessageId = null;
    this.conversationLoading.set(true);
    this.conversationError.set('');
    this.actionError.set('');
    this.actionNotice.set('');
    this.messages.set([]);
    this.reportMessage.set(null);
    this.draft = '';
    this.sendError.set('');
    this.reportedMessageIds.set(new Set());
    forkJoin({
      conversation: this.messaging.getConversation(conversationId),
      history: this.messaging.getMessages(conversationId),
    })
      .pipe(finalize(() => version === this.requestVersion && this.conversationLoading.set(false)))
      .subscribe({
        next: ({ conversation, history }) => {
          if (version !== this.requestVersion) return;
          this.conversation.set(conversation);
          const chronological = [...history.messages].reverse();
          this.messages.set(chronological);
          this.nextBeforeSequence.set(history.next_before_sequence);
          this.loadReportState(chronological, version);
          this.markConversationRead(conversation, version);
          queueMicrotask(() => this.scrollToLatest());
        },
        error: (error) => {
          if (version === this.requestVersion) {
            this.conversation.set(null);
            this.conversationError.set(this.messaging.errorMessage(error));
          }
        },
      });
  }

  private loadReportState(messages: DirectMessage[], version: number, merge = false): void {
    const ids = messages
      .filter((message) => message.sender === 'other' && message.state === 'available')
      .map((message) => message.id);
    if (!ids.length) return;
    this.messaging.reportState(ids).subscribe({
      next: (state) => {
        if (version === this.requestVersion) {
          this.reportedMessageIds.update((current) =>
            merge
              ? new Set([...current, ...state.reported_message_ids])
              : new Set(state.reported_message_ids),
          );
        }
      },
    });
  }

  private markConversationRead(conversation: DirectConversation, version: number): void {
    if (!conversation.unread) return;
    this.messaging.markRead(conversation.id, conversation.last_sequence).subscribe({
      next: (state) => {
        if (version !== this.requestVersion) return;
        this.conversation.update((current) => (current ? { ...current, ...state } : current));
        this.inbox.update((rows) =>
          rows.map((row) =>
            row.id === conversation.id
              ? { ...row, ...state, last_read_sequence: state.last_read_sequence }
              : row,
          ),
        );
      },
    });
  }

  private clearConversation(): void {
    this.requestVersion += 1;
    this.conversation.set(null);
    this.messages.set([]);
    this.conversationError.set('');
    this.conversationLoading.set(false);
    this.olderLoading.set(false);
    this.sending.set(false);
    this.reporting.set(false);
    this.reportMessage.set(null);
    this.draft = '';
    this.pendingClientMessageId = null;
  }

  private scrollToLatest(): void {
    const viewport = this.messageHistory?.nativeElement;
    if (viewport) {
      requestAnimationFrame(() => {
        if (this.messageHistory?.nativeElement === viewport) {
          viewport.scrollTop = viewport.scrollHeight;
        }
      });
    }
  }
}
