import { MessageAttempt } from './message-attempt';

describe('MessageAttempt', () => {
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
