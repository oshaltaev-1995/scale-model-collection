import { TestBed } from '@angular/core/testing';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { injectPhoneLayout, pageForSize, PHONE_QUERY } from './phone-layout';

describe('phone layout', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('updates on viewport changes and releases its listener', () => {
    const media = { matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() };
    const match = vi.fn(() => media);
    vi.stubGlobal('matchMedia', match);
    const phone = TestBed.runInInjectionContext(injectPhoneLayout);
    expect(match).toHaveBeenCalledWith(PHONE_QUERY);
    expect(phone()).toBe(true);
    const listener = media.addEventListener.mock.calls[0][1];
    listener({ matches: false });
    expect(phone()).toBe(false);
    TestBed.resetTestingModule();
    expect(media.removeEventListener).toHaveBeenCalledWith('change', listener);
  });

  it('works without a browser media query API', () => {
    vi.stubGlobal('matchMedia', undefined);
    expect(TestBed.runInInjectionContext(injectPhoneLayout)()).toBe(false);
  });

  it('retains the first result of the previous page when changing page sizes', () => {
    expect(pageForSize(3, 10, 15)).toBe(2);
    expect(pageForSize(4, 48, 10)).toBe(15);
    expect(pageForSize(1, 15, 10)).toBe(1);
  });
});
