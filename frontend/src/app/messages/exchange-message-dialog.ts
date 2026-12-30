import {
  Component,
  DestroyRef,
  EventEmitter,
  HostListener,
  inject,
  Input,
  OnInit,
  Output,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { finalize } from 'rxjs';

import { PublicExchangeOffer } from '../core/exchange.service';
import { MessageAttempt } from '../core/message-attempt';
import { conditionLabel } from '../core/condition-label';
import { MessagingService } from '../core/messaging.service';
import { CataloguePreview } from '../ui/catalogue-preview';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { InfoDisclosure } from '../ui/info-disclosure';

import { MessageComposer } from './message-composer';

@Component({
  imports: [CataloguePreview, MessageComposer, DialogFocusDirective, InfoDisclosure],
  selector: 'app-exchange-message-dialog',
  styleUrl: './exchange-message-dialog.scss',
  templateUrl: './exchange-message-dialog.html',
})
export class ExchangeMessageDialog implements OnInit {
  protected readonly conditionLabel = conditionLabel;
  private readonly messaging = inject(MessagingService);
  private readonly router = inject(Router);
  protected readonly messageAttempt = new MessageAttempt();
  private readonly destroyRef = inject(DestroyRef);

  @Input({ required: true }) offer!: PublicExchangeOffer;
  @Output() readonly closed = new EventEmitter<void>();

  protected readonly sending = signal(false);
  protected readonly error = signal('');
  protected draft = '';
  protected readonly checking = signal(true);
  protected readonly waitingConversation = signal<string | null>(null);

  ngOnInit(): void {
    // An ordinary conversation policy never overrides a live Exchange invitation.
    // Reuse only the pending first-contact state. Send still checks the locked pair.
    this.messaging
      .findConversationWith(this.offer.collector.handle)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.checking.set(false)),
      )
      .subscribe({
        next: ({ conversation }) => {
          if (conversation?.contact_request === 'outgoing')
            this.waitingConversation.set(conversation.id);
        },
        error: () => this.checking.set(false),
      });
  }
  protected openWaitingConversation(id: string): void {
    this.closed.emit();
    void this.router.navigate(['/messages', id]);
  }

  protected close(): void {
    if (!this.sending()) this.closed.emit();
  }

  protected send(confirmed = false): void {
    const body = this.draft.trim();
    if (
      !body ||
      body.length > 4000 ||
      this.sending() ||
      this.checking() ||
      this.waitingConversation()
    )
      return;
    const clientMessageId = this.messageAttempt.begin(this.offer.offer_id, body, confirmed);
    if (!clientMessageId) return;
    this.sending.set(true);
    this.error.set('');
    this.messaging
      .startConversation(
        this.offer.collector.handle,
        body,
        clientMessageId,
        {
          kind: 'exchange_offer',
          offer_id: this.offer.offer_id,
        },
        confirmed,
      )
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.sending.set(false)),
      )
      .subscribe({
        next: (result) => {
          this.messageAttempt.clear();
          this.messaging.loadUnreadCount();
          this.closed.emit();
          void this.router.navigate(['/messages', result.conversation.id]);
        },
        error: (error) => {
          if (this.messageAttempt.warn(error, clientMessageId)) return;
          this.error.set(this.messaging.errorMessage(error));
        },
      });
  }

  protected identity(): string {
    return [
      this.offer.item.catalogue.manufacturer,
      this.offer.item.catalogue.series,
      this.offer.item.catalogue.scale,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  @HostListener('document:keydown.escape')
  protected closeOnEscape(): void {
    this.close();
  }
}
