import { DatePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import {
  afterNextRender,
  afterRenderEffect,
  Component,
  computed,
  DestroyRef,
  ElementRef,
  HostListener,
  inject,
  Injector,
  OnInit,
  signal,
  ViewChild,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { debounceTime, finalize, forkJoin, fromEvent } from 'rxjs';

import { DiscussionReportReason } from '../core/discussion-report.service';
import { conditionLabel } from '../core/condition-label';
import { MessageAttempt } from '../core/message-attempt';
import {
  DirectConversation,
  DirectMessage,
  InboxConversation,
  MessagingParticipant,
  MessageUpload,
  MessagingService,
} from '../core/messaging.service';
import { CataloguePreview } from '../ui/catalogue-preview';
import { InfoDisclosure } from '../ui/info-disclosure';
import { MessageTools, MessageSelection } from './message-tools';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { SocialReturnLink } from '../ui/social-return-link';

import { RefreshIcon } from '../ui/refresh-icon';
import { MessageFile } from './message-file';
import { MessageReceipt } from './message-receipt';
import { MessageComposer } from './message-composer';

@Component({
  imports: [
    CataloguePreview,
    RefreshIcon,
    MessageComposer,
    MessageReceipt,
    MessageFile,
    InfoDisclosure,
    MessageTools,
    MessageSelection,
    DatePipe,
    DialogFocusDirective,
    FormsModule,
    RouterLink,
    SocialReturnLink,
  ],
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
  private readonly injector = inject(Injector);
  private refreshAfterOlder = false;
  private requestVersion = 0;
  private inboxRequestVersion = 0;
  protected readonly messageAttempt = new MessageAttempt();
  private refreshVersion = 0;
  protected readonly refreshing = signal(false);
  protected readonly blocking = signal(false);
  protected readonly historyError = signal('');

  private readonly messageHistory = viewChild<ElementRef<HTMLElement>>('messageHistory');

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
  protected readonly failedOpen = signal<{ id: string; offline: boolean } | null>(null);
  protected readonly sending = signal(false);
  protected readonly sendError = signal('');
  protected readonly actionError = signal('');
  protected readonly actionNotice = signal('');
  protected readonly blockNotice = signal('');
  protected readonly reportedMessageIds = signal(new Set<string>());
  protected readonly reportMessage = signal<DirectMessage | null>(null);
  protected readonly reporting = signal(false);
  protected readonly reportError = signal('');
  protected readonly visibleHeight = signal<number | null>(null);
  protected readonly emptySelection = new Set<string>();
  protected readonly chosen = signal(this.emptySelection);
  protected readonly selection = computed(() =>
    this.messages().filter((m) => m.state === 'available' && this.chosen().has(m.id)),
  );
  @ViewChild(MessageComposer) private composer?: MessageComposer;
  protected toggleSelection(message: DirectMessage): void {
    const next = new Set(this.chosen());
    if (!next.delete(message.id)) next.add(message.id);
    this.chosen.set(next);
  }
  protected quote(message: DirectMessage): void {
    const chars = Array.from(
      (message.body || message.attachment?.name || '').replace(/\s+/gu, ' ').trim(),
    );
    const prefix = '> ' + chars.slice(0, 200).join('') + (chars.length > 200 ? '…' : '') + '\n';
    if (prefix.length + this.draft.length > 4000) {
      this.sendError.set($localize`:@@dmQuoteLimit:Shorten your draft to add a quote.`);
      return;
    }
    this.sendError.set('');
    this.messageAttempt.dismissWarning();
    this.draft = prefix + this.draft;
    this.composer?.focus();
  }
  protected async copy(messages: DirectMessage[]): Promise<void> {
    const version = this.requestVersion;
    const value = messages.map((m) => m.body || m.attachment?.name || '').join('\n\n');
    this.actionError.set('');
    try {
      if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(value);
      else {
        const input = document.createElement('textarea');
        input.style.cssText = 'position:fixed;inset:0;opacity:0';
        input.value = value;
        document.body.append(input);
        try {
          input.select();
          if (!document.execCommand('copy')) throw new Error();
        } finally {
          input.remove();
        }
      }
      if (version !== this.requestVersion) return;
      this.chosen.set(this.emptySelection);
      const note = $localize`:@@dmCopied:Copied`;
      this.actionNotice.set(note);
      window.setTimeout(() => {
        if (version === this.requestVersion && this.actionNotice() === note)
          this.actionNotice.set('');
      }, 1600);
    } catch {
      if (version === this.requestVersion)
        this.actionError.set(
          $localize`:@@dmCopyFailed:Could not copy. Select the text and copy it manually.`,
        );
    }
  }

  protected draft = '';
  protected upload: MessageUpload | null = null;
  private lastUpload: MessageUpload | null = null;
  private readonly delivery = new Map<string, number>();
  protected fileUrl(conversation: DirectConversation, message: DirectMessage): string {
    return this.messaging.attachmentUrl(conversation.id, message.id);
  }

  private acknowledgeDelivery(row: InboxConversation): void {
    const through = row.latest_message.sequence;
    if (
      !row.receipts ||
      row.contact_request ||
      !row.send_available ||
      !row.unread ||
      row.latest_message.sender !== 'other' ||
      document.hidden ||
      (this.delivery.get(row.id) ?? 0) >= through
    )
      return;
    this.delivery.set(row.id, through);
    this.messaging
      .markDelivered(row.id, through)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        error: () => {
          if (this.delivery.get(row.id) === through) this.delivery.delete(row.id);
        },
      });
  }
  protected readonly actionsOpen = signal(false);
  @ViewChild('chatActions') private actions?: ElementRef<HTMLElement>;
  @ViewChild('actionsTrigger') private trigger?: ElementRef<HTMLButtonElement>;

  protected isToday(value: string): boolean {
    return new Date(value).toDateString() === new Date().toDateString();
  }

  @HostListener('document:click', ['$event'])
  @HostListener('document:focusin', ['$event'])
  protected dismissActions(event: Event): void {
    if (this.actionsOpen() && !this.actions?.nativeElement.contains(event.target as Node))
      this.actionsOpen.set(false);
  }

  protected closeActions(): void {
    this.actionsOpen.set(false);
    this.trigger?.nativeElement.focus({ preventScroll: true });
  }

  protected reportReason: DiscussionReportReason = 'spam';
  protected reportDetails = '';

  constructor() {
    // Photos can finish loading after the initial scroll and before the next poll.
    afterRenderEffect((onCleanup) => {
      const pane = this.messageHistory()?.nativeElement;
      const list = pane?.querySelector('ol');
      if (!pane || !list || typeof ResizeObserver === 'undefined') return;
      let end = pane.scrollHeight - pane.clientHeight;
      const observer = new ResizeObserver(() => {
        const following = Math.abs(end - pane.scrollTop) < 48;
        end = pane.scrollHeight - pane.clientHeight;
        if (following) pane.scrollTop = end;
      });
      observer.observe(list);
      observer.observe(pane);
      onCleanup(() => observer.disconnect());
    });
  }

  ngOnInit(): void {
    const poll = window.setInterval(() => this.refreshVisible(), 20_000);
    this.destroyRef.onDestroy(() => {
      window.clearInterval(poll);
      this.requestVersion += 1;
      this.inboxRequestVersion += 1;
    });
    const viewport = window.visualViewport;
    if (viewport) {
      const resize = (): void => {
        const keyboardIsOpen = window.innerHeight - viewport.height > 100 && viewport.scale === 1;
        this.visibleHeight.set(keyboardIsOpen ? Math.round(viewport.height) : null);
        this.keepComposerVisible();
      };
      const resized = fromEvent(viewport, 'resize');
      resized.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(resize);
      // iOS can pan to the caret after the keyboard has resized the viewport.
      // Recheck once after rotation without fighting normal scrolling.
      resized.pipe(debounceTime(300), takeUntilDestroyed(this.destroyRef)).subscribe(() => {
        if (this.visibleHeight() !== null) this.keepComposerVisible();
      });
      resize();
    }
    this.loadInbox();
    this.route.paramMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((params) => {
      const conversationId = params.get('conversationId');
      if (conversationId) this.loadConversation(conversationId);
      else this.clearConversation();
    });
  }

  protected keepComposerVisible(): void {
    const field = document.activeElement;
    if (!(field instanceof HTMLTextAreaElement) || field.id !== 'message-draft') return;
    requestAnimationFrame(() => {
      if (!field.form || document.activeElement !== field) return;
      const viewport = window.visualViewport;
      if (viewport && viewport.scale !== 1) return;
      // The software keyboard may resize only the visual viewport. Keep the
      // send action in view, giving the draft priority on very short screens.
      const top = viewport?.offsetTop ?? 0;
      const bottom = top + (viewport?.height ?? window.innerHeight);
      const overflow = field.form.getBoundingClientRect().bottom - bottom;
      const room = field.getBoundingClientRect().top - top;
      const delta = Math.min(room, Math.max(0, overflow));
      if (Math.abs(delta) >= 1) window.scrollBy({ top: delta, behavior: 'instant' });
    });
  }

  protected loadInbox(cursor?: string, quiet = false): void {
    const append = Boolean(cursor);
    const version = append ? this.inboxRequestVersion : ++this.inboxRequestVersion;
    if (append) this.inboxMoreLoading.set(true);
    else {
      this.inboxMoreLoading.set(false);
      if (!quiet) this.inboxLoading.set(true);
    }
    if (!quiet) this.inboxError.set('');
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
          this.inboxError.set('');
          const current = this.conversation();
          const page = result.conversations.map((row) =>
            row.id === current?.id && current.last_read_sequence > row.last_read_sequence
              ? {
                  ...row,
                  last_read_sequence: current.last_read_sequence,
                  unread: row.last_incoming_sequence > current.last_read_sequence,
                }
              : row,
          );
          for (const row of page) this.acknowledgeDelivery(row);
          const seen = new Set(page.map((row) => row.id));
          this.inbox.update((rows) =>
            append ? [...rows.filter((row) => !seen.has(row.id)), ...page] : page,
          );
          this.nextCursor.set(result.next_cursor);
          if (!append) this.messaging.loadUnreadCount();
        },
        error: (error) => {
          if (!quiet && version === this.inboxRequestVersion) {
            this.inboxError.set(this.messaging.errorMessage(error));
          }
        },
      });
  }

  protected loadMoreInbox(): void {
    const cursor = this.nextCursor();
    if (cursor && !this.inboxMoreLoading()) this.loadInbox(cursor);
  }

  protected refresh(): void {
    this.loadInbox();
    const failed = this.failedOpen();
    if (failed) this.loadConversation(failed.id);
    else this.refreshHistory(true);
  }

  @HostListener('window:focus')
  @HostListener('window:online')
  @HostListener('document:visibilitychange')
  protected refreshVisible(): void {
    if (
      document.hidden ||
      this.conversationLoading() ||
      this.reportMessage() ||
      this.sending() ||
      this.blocking() ||
      this.refreshing() ||
      this.olderLoading()
    )
      return;
    // Keep an expanded inbox and the reader's place in older history intact.
    if (!this.inboxLoading() && !this.inboxMoreLoading() && this.inbox().length <= 20) {
      this.loadInbox(undefined, true);
    }
    // Only resume a failed read. A pending send always needs an explicit retry.
    const failed = this.failedOpen();
    if (failed?.offline && navigator.onLine) this.loadConversation(failed.id);
    else if (this.atLatest()) this.refreshHistory(false);
  }

  private atLatest(): boolean {
    const pane = this.messageHistory()?.nativeElement;
    return !!pane && pane.scrollHeight - pane.clientHeight - pane.scrollTop < 48;
  }

  private cancelRefresh(): void {
    this.refreshVersion += 1;
    this.refreshing.set(false);
  }

  private refreshHistory(explicit: boolean): void {
    const current = this.conversation();
    if (!current || this.blocking()) return;
    if (this.olderLoading()) {
      if (explicit) this.refreshAfterOlder = true;
      return;
    }
    const version = this.requestVersion;
    const refresh = ++this.refreshVersion;
    this.refreshing.set(true);
    forkJoin({
      conversation: this.messaging.getConversation(current.id),
      history: this.messaging.getMessages(current.id),
    })
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (refresh === this.refreshVersion) this.refreshing.set(false);
        }),
      )
      .subscribe({
        next: ({ conversation, history }) => {
          if (refresh !== this.refreshVersion || version !== this.requestVersion) return;
          const follow = this.atLatest();
          if (!explicit && (!follow || document.hidden || this.reportMessage())) return;
          const recent = [...history.messages].reverse();
          const first = recent[0]?.sequence;
          // A busy conversation can move by more than a page between two reads.
          // Never join disjoint pages and silently skip the messages in the gap.
          const previous = this.messages();
          const contiguous = first !== undefined && first <= (previous.at(-1)?.sequence ?? 0) + 1;
          const older = contiguous ? previous.filter((row) => row.sequence < first) : [];
          if (!older.length) this.nextBeforeSequence.set(history.next_before_sequence);
          this.historyError.set('');
          this.messages.set([...older, ...recent]);
          if (
            current.send_available !== conversation.send_available ||
            current.viewer_blocked_other !== conversation.viewer_blocked_other
          ) {
            this.blockNotice.set('');
            this.sendError.set('');
          }
          this.conversation.set(conversation);
          const known = new Set(previous.map((m) => m.id));
          const changed = recent.filter((m) => !known.has(m.id));
          this.loadReportState(changed, version);
          if (explicit || follow) {
            if (changed.length || !follow) this.scrollToLatest(conversation);
            else this.markConversationRead(conversation, version);
          }
        },
        error: (error) => {
          if (version !== this.requestVersion || refresh !== this.refreshVersion) return;
          if (error?.status === 403 || error?.status === 404) {
            this.clearConversation();
            this.conversationError.set(this.messaging.errorMessage(error));
            this.loadInbox();
          } else if (explicit) this.historyError.set(this.messaging.errorMessage(error));
        },
      });
  }

  protected openConversation(conversationId: string): void {
    if (conversationId === this.conversation()?.id) {
      this.refresh();
      return;
    }
    void this.router.navigate(['/messages', conversationId], { queryParamsHandling: 'preserve' });
  }

  protected backToInbox(): void {
    void this.router.navigate(['/messages'], { queryParamsHandling: 'preserve' });
  }

  protected loadOlder(): void {
    const conversation = this.conversation();
    const before = this.nextBeforeSequence();
    const viewport = this.messageHistory()?.nativeElement;
    if (!conversation || !before || !viewport || this.olderLoading()) return;
    const version = this.requestVersion;
    this.cancelRefresh();
    const previousHeight = viewport.scrollHeight;
    this.olderLoading.set(true);
    this.historyError.set('');
    this.messaging
      .getMessages(conversation.id, before)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (version === this.requestVersion && this.conversation()?.id === conversation.id) {
            this.olderLoading.set(false);
            if (this.refreshAfterOlder) {
              this.refreshAfterOlder = false;
              this.refreshHistory(true);
            }
          }
        }),
      )
      .subscribe({
        next: (result) => {
          if (version !== this.requestVersion || this.conversation()?.id !== conversation.id)
            return;
          this.messages.update((rows) => [...[...result.messages].reverse(), ...rows]);
          this.nextBeforeSequence.set(result.next_before_sequence);
          this.loadReportState(result.messages, version);
          afterNextRender(
            () => {
              const current = this.messageHistory()?.nativeElement;
              if (version === this.requestVersion && current === viewport)
                current.scrollTop += current.scrollHeight - previousHeight;
            },
            { injector: this.injector },
          );
        },
        error: (error) => {
          if (version === this.requestVersion && this.conversation()?.id === conversation.id) {
            this.historyError.set(this.messaging.errorMessage(error));
          }
        },
      });
  }

  protected send(confirmed = false): void {
    const conversation = this.conversation();
    const body = this.draft.trim();
    if (
      !conversation ||
      !conversation.send_available ||
      this.blocking() ||
      (!body && !this.upload) ||
      (this.upload && !!conversation.contact_request) ||
      body.length > 4000 ||
      this.sending()
    ) {
      return;
    }
    if (this.lastUpload !== this.upload) this.messageAttempt.clear();
    this.lastUpload = this.upload;
    const clientMessageId = this.messageAttempt.begin(conversation.id, body, confirmed);
    if (!clientMessageId) return;
    this.cancelRefresh();
    this.sending.set(true);
    this.sendError.set('');
    const version = this.requestVersion;
    const request = this.upload
      ? this.messaging.sendFile(conversation.id, body, clientMessageId, this.upload, confirmed)
      : this.messaging.sendMessage(conversation.id, body, clientMessageId, undefined, confirmed);
    request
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
          this.messageAttempt.clear();
          this.loadInbox();
          this.upload = this.lastUpload = null;
          this.draft = '';
          const previous = this.messages().at(-1)?.sequence ?? 0;
          if (message.sequence > previous + 1) {
            this.refreshHistory(true);
            return;
          }
          if (message.sequence <= previous) return;
          if (!this.messages().some((row) => row.id === message.id)) {
            this.messages.update((rows) => [...rows, message]);
          }
          this.conversation.update((current) =>
            current
              ? {
                  ...current,
                  contact_request: null,
                  last_sequence: message.sequence,
                  last_message_at: message.created_at,
                }
              : current,
          );
          this.scrollToLatest();
        },
        error: (error) => {
          if (version === this.requestVersion && this.conversation()?.id === conversation.id) {
            if (this.messageAttempt.warn(error, clientMessageId)) return;
            if (
              error instanceof HttpErrorResponse &&
              error.status === 409 &&
              error.error?.detail?.code === 'MESSAGING_UNAVAILABLE'
            ) {
              // The other collector's settings can change while this tab is open.
              // Keep the draft, disable retries and refresh without inferring who blocked whom.
              this.blockNotice.set('');
              this.conversation.update((row) => row && { ...row, send_available: false });
              this.refreshHistory(true);
              return;
            }
            this.sendError.set(this.messaging.errorMessage(error));
          }
        },
      });
  }

  protected toggleBlock(): void {
    const conversation = this.conversation();
    if (!conversation || this.blocking() || this.sending()) return;
    if (
      !conversation.viewer_blocked_other &&
      !globalThis.confirm(
        $localize`:@@messagingBlockConfirmation:Block this collector from starting or continuing direct messages with you? Your existing history stays visible.`,
      )
    ) {
      return;
    }
    const version = this.requestVersion;
    this.cancelRefresh();
    this.blocking.set(true);
    this.actionError.set('');
    this.actionNotice.set('');
    this.blockNotice.set('');
    const request = conversation.viewer_blocked_other
      ? this.messaging.unblockOther(conversation.id)
      : this.messaging.blockOther(conversation.id);
    request
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (version === this.requestVersion) this.blocking.set(false);
        }),
      )
      .subscribe({
        next: (state) => {
          if (version !== this.requestVersion || this.conversation()?.id !== conversation.id)
            return;
          this.conversation.update((current) => (current ? { ...current, ...state } : current));
          this.inbox.update((rows) =>
            rows.map((row) => (row.id === conversation.id ? { ...row, ...state } : row)),
          );
          this.sendError.set('');
          this.blockNotice.set(
            state.viewer_blocked_other
              ? $localize`:@@messagingBlockedNotice:You blocked this collector for direct messaging.`
              : state.send_available
                ? $localize`:@@messagingUnblockedNotice:You unblocked this collector. You can send messages again.`
                : $localize`:@@messagingUnblockedUnavailableNotice:You unblocked this collector, but messaging is still unavailable.`,
          );
        },
        error: (error) => {
          if (version === this.requestVersion && this.conversation()?.id === conversation.id) {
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
    if (this.actionsOpen()) this.closeActions();
    else if (this.reportMessage()) this.closeReport();
    else if (this.selection().length) this.chosen.set(this.emptySelection);
  }

  protected submitReport(): void {
    const version = this.requestVersion;
    const message = this.reportMessage();
    const conversationId = this.conversation()?.id;
    const details = this.reportDetails.trim();
    if (!message || this.reporting() || (this.reportReason === 'other' && !details)) return;
    this.reporting.set(true);
    this.reportError.set('');
    this.messaging
      .reportMessage(message.id, this.reportReason, details || null)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (version === this.requestVersion) this.reporting.set(false);
        }),
      )
      .subscribe({
        next: (result) => {
          if (version !== this.requestVersion || this.conversation()?.id !== conversationId) return;
          this.reportedMessageIds.update((ids) => new Set(ids).add(result.message_id));
          this.reportMessage.set(null);
          this.actionNotice.set(
            result.created
              ? $localize`:@@messagingReportSubmitted:Report submitted for administrator review.`
              : $localize`:@@messagingReportAlreadySubmitted:You already reported this message.`,
          );
        },
        error: (error) => {
          if (version === this.requestVersion && this.conversation()?.id === conversationId) {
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
      spam: $localize`:@@reportReasonSpam:Spam or advertising`,
      harassment_or_abuse: $localize`:@@reportReasonHarassment:Threats, harassment or abuse`,
      hate_or_discrimination: $localize`:@@reportReasonHate:Hate or discrimination`,
      privacy_or_personal_information: $localize`:@@reportReasonPrivacy:Personal or private information`,
      other: $localize`:@@reportReasonOther:Other`,
    };
    return labels[reason];
  }

  private loadConversation(conversationId: string): void {
    this.failedOpen.set(null);
    const version = ++this.requestVersion;
    this.actionsOpen.set(false);
    this.refreshAfterOlder = false;
    this.sending.set(false);
    this.messageAttempt.clear();
    this.cancelRefresh();
    this.blocking.set(false);
    this.reporting.set(false);
    this.olderLoading.set(false);
    this.historyError.set('');
    this.nextBeforeSequence.set(null);
    this.conversation.set(null);
    this.conversationLoading.set(true);
    this.conversationError.set('');
    this.actionError.set('');
    this.actionNotice.set('');
    this.blockNotice.set('');
    this.messages.set([]);
    this.chosen.set(this.emptySelection);
    this.reportMessage.set(null);
    this.upload = this.lastUpload = null;
    this.draft = '';
    this.sendError.set('');
    this.reportedMessageIds.set(new Set());
    forkJoin({
      conversation: this.messaging.getConversation(conversationId),
      history: this.messaging.getMessages(conversationId),
    })
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => version === this.requestVersion && this.conversationLoading.set(false)),
      )
      .subscribe({
        next: ({ conversation, history }) => {
          if (version !== this.requestVersion) return;
          this.conversation.set(conversation);
          const chronological = [...history.messages].reverse();
          this.messages.set(chronological);
          this.nextBeforeSequence.set(history.next_before_sequence);
          this.loadReportState(chronological, version);
          this.scrollToLatest(conversation);
        },
        error: (error) => {
          if (version === this.requestVersion) {
            this.conversation.set(null);
            if ([0, 408, 500, 502, 503, 504].includes(error?.status)) {
              this.failedOpen.set({ id: conversationId, offline: error.status === 0 });
            }
            this.conversationError.set(this.messaging.errorMessage(error));
          }
        },
      });
  }

  private loadReportState(messages: DirectMessage[], version: number): void {
    const ids = messages
      .filter((message) => message.sender === 'other' && message.state === 'available')
      .map((message) => message.id);
    if (!ids.length) return;
    this.messaging
      .reportState(ids)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (state) => {
          if (version === this.requestVersion) {
            this.reportedMessageIds.update(
              (current) => new Set([...current, ...state.reported_message_ids]),
            );
          }
        },
        error: () => {
          /* An explicit report remains idempotent when its prior state is unavailable. */
        },
      });
  }

  private markConversationRead(conversation: DirectConversation, version: number): void {
    const displayed = this.messages().at(-1)?.sequence;
    if (!conversation.unread || !displayed || document.hidden) return;
    // History and thread metadata are separate responses. Only acknowledge loaded messages.
    const through = Math.min(displayed, conversation.last_sequence);
    if (through <= conversation.last_read_sequence) return;
    this.messaging
      .markRead(conversation.id, through)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (state) => {
          if (version !== this.requestVersion) return;
          const apply = <T extends DirectConversation>(row: T): T => {
            if (row.id !== conversation.id) return row;
            const last_read_sequence = Math.max(row.last_read_sequence, state.last_read_sequence);
            const last_incoming_sequence = Math.max(
              row.last_incoming_sequence,
              state.last_incoming_sequence,
            );
            return {
              ...row,
              last_read_sequence,
              last_incoming_sequence,
              unread: last_incoming_sequence > last_read_sequence,
            };
          };
          this.conversation.update((current) => current && apply(current));
          this.inbox.update((rows) => rows.map(apply));
        },
        error: () => {
          /* Keep unread state until a visible refresh can acknowledge it. */
        },
      });
  }

  private clearConversation(): void {
    this.failedOpen.set(null);
    this.requestVersion += 1;
    this.actionsOpen.set(false);
    this.refreshAfterOlder = false;
    this.conversation.set(null);
    this.messages.set([]);
    this.chosen.set(this.emptySelection);
    this.conversationError.set('');
    this.conversationLoading.set(false);
    this.olderLoading.set(false);
    this.sending.set(false);
    this.reporting.set(false);
    this.reportMessage.set(null);
    this.upload = this.lastUpload = null;
    this.draft = '';
    this.messageAttempt.clear();
    this.cancelRefresh();
    this.historyError.set('');
    this.blocking.set(false);
  }

  private scrollToLatest(acknowledge?: DirectConversation): void {
    const version = this.requestVersion;
    // The history element only exists after Angular renders the selected thread.
    afterNextRender(
      () => {
        if (version !== this.requestVersion) return;
        const viewport = this.messageHistory()?.nativeElement;
        if (!viewport) return;
        viewport.scrollTop = viewport.scrollHeight;
        if (acknowledge) this.markConversationRead(acknowledge, version);
      },
      { injector: this.injector },
    );
  }
}
