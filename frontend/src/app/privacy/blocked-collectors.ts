import { DatePipe } from '@angular/common';
import {
  afterNextRender,
  Component,
  DestroyRef,
  ElementRef,
  inject,
  Injector,
  signal,
  viewChild,
  viewChildren,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { finalize } from 'rxjs';

import { BlockedCollector, MessagingService } from '../core/messaging.service';

@Component({
  selector: 'app-blocked-collectors',
  imports: [DatePipe],
  templateUrl: './blocked-collectors.html',
  styleUrl: './blocked-collectors.scss',
})
export class BlockedCollectors {
  protected readonly messaging = inject(MessagingService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly injector = inject(Injector);
  private readonly heading = viewChild.required<ElementRef<HTMLElement>>('heading');
  private readonly buttons = viewChildren<ElementRef<HTMLButtonElement>>('unblockButton');

  protected readonly rows = signal<BlockedCollector[]>([]);
  protected readonly cursor = signal<string | null>(null);
  protected readonly loading = signal(false);
  protected readonly pending = signal(false);
  protected readonly listError = signal(false);
  protected readonly actionError = signal(false);
  protected readonly notice = signal('');

  protected toggle(open: boolean): void {
    if (!open || this.loading() || this.pending()) return;
    this.rows.set([]);
    this.cursor.set(null);
    this.load();
  }

  protected load(): void {
    if (this.loading() || this.pending()) return;
    this.loading.set(true);
    this.clearFeedback();
    this.messaging
      .listBlocked(this.cursor() ?? undefined)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.loading.set(false)),
      )
      .subscribe({
        next: (page) => {
          this.rows.update((rows) => [...rows, ...page.items]);
          this.cursor.set(page.next_cursor);
        },
        error: () => this.listError.set(true),
      });
  }

  protected unblock(row: BlockedCollector, index: number): void {
    if (this.pending() || this.loading()) return;
    this.pending.set(true);
    this.clearFeedback();
    this.messaging
      .unblockOther(row.conversation_id)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.pending.set(false)),
      )
      .subscribe({
        next: (state) => {
          if (state.viewer_blocked_other) {
            this.actionError.set(true);
            return;
          }
          this.rows.update((rows) => rows.filter((item) => item !== row));
          this.notice.set(
            state.send_available
              ? $localize`:@@blockedContactRestored:Unblocked. You can message each other again.`
              : $localize`:@@blockedContactUnavailable:Unblocked. Messaging is still unavailable.`,
          );
          afterNextRender(
            () => {
              const heading = this.heading().nativeElement;
              if (!heading.closest('details')?.open || document.activeElement !== document.body)
                return;
              const buttons = this.buttons();
              const next = buttons[index] ?? buttons.at(-1);
              (next?.nativeElement ?? heading).focus();
            },
            { injector: this.injector },
          );
        },
        error: () => this.actionError.set(true),
      });
  }

  private clearFeedback(): void {
    this.listError.set(false);
    this.actionError.set(false);
    this.notice.set('');
  }
}
