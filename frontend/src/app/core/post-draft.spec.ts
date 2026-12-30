import { describe, expect, it, vi } from 'vitest';
import { PostDraft } from './post-draft';

describe('PostDraft', () => {
  it('only hands over the latest selection once', () => {
    const draft = new PostDraft();
    draft.start('alice', 'first');
    draft.start('alice', 'second');
    expect(draft.take('alice')).toBe('second');
    expect(draft.take('alice')).toBeUndefined();
  });

  it('forgets a selection across an account change', () => {
    const draft = new PostDraft();
    draft.start('alice', 'mine');
    expect(draft.take('bob')).toBeUndefined();
    expect(draft.take('alice')).toBeUndefined();
  });

  it('clears abandoned selections after five minutes', () => {
    const clock = vi.spyOn(Date, 'now').mockReturnValue(100);
    try {
      const draft = new PostDraft();
      draft.start('alice', 'mine');
      clock.mockReturnValue(100 + 5 * 60_000);
      expect(draft.take('alice')).toBeUndefined();
    } finally {
      clock.mockRestore();
    }
  });
});
