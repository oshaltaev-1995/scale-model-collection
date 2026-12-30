import { HttpErrorResponse } from '@angular/common/http';
import { computed, signal } from '@angular/core';

/** Reuse the request ID only for a retry of the same text to the same destination. */
export class MessageAttempt {
  private pending?: { destination: string; body: string; id: string };

  idFor(destination: string, body: string): string {
    if (this.pending?.destination !== destination || this.pending.body !== body) {
      this.pending = { destination, body, id: crypto.randomUUID() };
    }
    return this.pending.id;
  }

  private readonly warnedId = signal<string | null>(null);
  readonly warning = computed(() => this.warnedId() !== null);

  begin(destination: string, body: string, confirmed: boolean): string | null {
    const id = this.idFor(destination, body);
    if (confirmed && this.warnedId() !== id) return null;
    if (!confirmed && this.warnedId() === id) return null;
    this.dismissWarning();
    return id;
  }

  warn(error: unknown, id: string): boolean {
    if (
      !(error instanceof HttpErrorResponse) ||
      error.status !== 409 ||
      error.error?.detail?.code !== 'MESSAGE_WORDING_WARNING'
    )
      return false;
    this.warnedId.set(id);
    return true;
  }

  dismissWarning(): void {
    this.warnedId.set(null);
  }

  clear(): void {
    this.dismissWarning();
    this.pending = undefined;
  }
}
