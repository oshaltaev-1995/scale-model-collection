import { HttpErrorResponse } from '@angular/common/http';
import { computed, signal } from '@angular/core';
import { RequestAttempt } from './request-attempt';

/** A wording confirmation can only apply to the exact attempt that raised the warning. */
export class MessageAttempt extends RequestAttempt {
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

  override clear(): void {
    this.dismissWarning();
    super.clear();
  }
}
