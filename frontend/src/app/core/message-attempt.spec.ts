import { HttpErrorResponse } from '@angular/common/http';
import { vi } from 'vitest';
import { MessageAttempt } from './message-attempt';

describe('MessageAttempt', () => {
  it('requires an exact warning and an explicit, one-use confirmation', () => {
    const attempt = new MessageAttempt();
    const id = attempt.begin('alice', 'Hello', false)!;
    const warning = (status: number, code: string) =>
      new HttpErrorResponse({ status, error: { detail: { code } } });
    expect(attempt.warn(warning(409, 'MESSAGING_UNAVAILABLE'), id)).toBe(false);
    expect(attempt.warn(warning(422, 'MESSAGE_WORDING_WARNING'), id)).toBe(false);
    expect(attempt.begin('alice', 'Hello', true)).toBeNull();
    expect(attempt.warn(warning(409, 'MESSAGE_WORDING_WARNING'), id)).toBe(true);
    expect(attempt.begin('alice', 'Hello', false)).toBeNull();
    expect(attempt.begin('alice', 'Hello', true)).toBe(id);
    expect(attempt.begin('alice', 'Hello', true)).toBeNull();
  });

  it('does not transfer confirmation across edits, participants or cleared attempts', () => {
    const warning = new HttpErrorResponse({
      status: 409,
      error: { detail: { code: 'MESSAGE_WORDING_WARNING' } },
    });
    for (const [destination, body] of [
      ['bob', 'Hello'],
      ['alice', 'Edited'],
    ]) {
      const attempt = new MessageAttempt();
      attempt.warn(warning, attempt.begin('alice', 'Hello', false)!);
      expect(attempt.begin(destination, body, true)).toBeNull();
      attempt.clear();
      expect(attempt.warning()).toBe(false);
      expect(attempt.begin('alice', 'Hello', true)).toBeNull();
    }
  });

  it('creates a UUID and reuses it on retry when iOS Safari only exposes getRandomValues', () => {
    const getRandomValues = crypto.getRandomValues.bind(crypto);
    vi.stubGlobal('crypto', { getRandomValues });
    try {
      const attempt = new MessageAttempt();
      const id = attempt.idFor('chat', 'Привет');
      expect(id).toMatch(/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/);
      expect(attempt.idFor('chat', 'Привет')).toBe(id);
      expect(attempt.idFor('chat', 'Привет!')).not.toBe(id);
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it('isolates identical text across recipients, exchange offers and completed sends', () => {
    const attempt = new MessageAttempt();
    const first = attempt.idFor('offer-a', 'Hello');
    expect(attempt.idFor('offer-a', 'Hello')).toBe(first);
    const next = attempt.idFor('offer-b', 'Hello');
    expect(next).not.toBe(first);
    attempt.clear();
    expect(attempt.idFor('offer-b', 'Hello')).not.toBe(next);
  });
});
