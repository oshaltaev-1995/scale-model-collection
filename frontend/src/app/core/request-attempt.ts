/** Reuse the request ID only for a retry of the same payload to the same destination. */
export class RequestAttempt {
  private pending?: { destination: string; body: string; id: string };

  idFor(destination: string, body: string): string {
    if (this.pending?.destination !== destination || this.pending.body !== body) {
      this.pending = { destination, body, id: requestId() };
    }
    return this.pending.id;
  }

  clear(): void {
    this.pending = undefined;
  }
}

// Safari can provide getRandomValues without randomUUID on a local device preview.
// Keep the API's UUIDv4 format and the same retry semantics on either path.
function requestId(): string {
  if (typeof crypto.randomUUID === 'function') return crypto.randomUUID();
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
  return [
    hex.slice(0, 8),
    hex.slice(8, 12),
    hex.slice(12, 16),
    hex.slice(16, 20),
    hex.slice(20),
  ].join('-');
}
