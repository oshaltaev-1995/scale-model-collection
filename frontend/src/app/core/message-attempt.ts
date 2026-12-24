/** Reuse the request ID only for a retry of the same text to the same destination. */
export class MessageAttempt {
  private pending?: { destination: string; body: string; id: string };

  idFor(destination: string, body: string): string {
    if (this.pending?.destination !== destination || this.pending.body !== body) {
      this.pending = { destination, body, id: crypto.randomUUID() };
    }
    return this.pending.id;
  }

  clear(): void {
    this.pending = undefined;
  }
}
