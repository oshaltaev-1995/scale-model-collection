import { TestBed } from '@angular/core/testing';
import { vi } from 'vitest';

import { EditorLeaveState } from '../ui/editor-unsaved-changes';
import { PendingLocaleNavigationService } from './pending-locale-navigation.service';

describe('PendingLocaleNavigationService', () => {
  it('consults the active mounted guard without a URL that could bypass draft checks', async () => {
    const service = TestBed.inject(PendingLocaleNavigationService);
    const state = new EditorLeaveState();
    const blocker = vi.fn(() => state.request(true));
    service.register(blocker);
    const pending = service.request();
    expect(blocker).toHaveBeenCalledExactlyOnceWith();
    expect(state.open()).toBe(true);
    expect(service.leaving()).toBe(false);
    state.stay();
    expect(await pending).toBe(false);
    expect(service.leaving()).toBe(false);
  });

  it('skips embedded guards and restores the previous owner after destroying a nested registration', () => {
    const service = TestBed.inject(PendingLocaleNavigationService);
    const parent = vi.fn(() => true);
    service.register(parent);
    const embedded = vi.fn(() => false);
    service.register(embedded, () => false);
    expect(service.request()).toBe(true);
    expect(parent).toHaveBeenCalledOnce();
    expect(embedded).not.toHaveBeenCalled();
    service.cancel();
    const nested = service.register(() => false);
    expect(service.request()).toBe(false);
    nested.destroy();
    expect(service.request()).toBe(true);
    expect(parent).toHaveBeenCalledTimes(2);
  });

  it('arms one approved unload only immediately before the hard transition', () => {
    const service = TestBed.inject(PendingLocaleNavigationService);
    const owner = service.register(() => true);
    expect(owner.consumeApprovedUnload()).toBe(false);
    expect(service.request()).toBe(true);
    expect(owner.consumeApprovedUnload()).toBe(false);
    expect(service.armUnload()).toBe(true);
    expect(owner.consumeApprovedUnload()).toBe(true);
    expect(owner.consumeApprovedUnload()).toBe(false);
    service.cancel();
    expect(service.leaving()).toBe(false);
    expect(service.armUnload()).toBe(false);
  });

  it('cancels a waiting decision when its page unmounts and ignores its later approval', async () => {
    const service = TestBed.inject(PendingLocaleNavigationService);
    const state = new EditorLeaveState();
    const owner = service.register(() => state.request(true));
    const cancelled = vi.fn();
    service.cancelled$.subscribe(cancelled);
    const pending = service.request();
    owner.destroy();
    state.leave();
    expect(await pending).toBe(false);
    expect(cancelled).toHaveBeenCalledOnce();
    expect(service.leaving()).toBe(false);
  });

  it('does not let a stale rejected decision cancel a new attempt on the same form', async () => {
    const service = TestBed.inject(PendingLocaleNavigationService);
    let reject!: () => void;
    const blocker = vi
      .fn<() => boolean | Promise<boolean>>()
      .mockReturnValueOnce(
        new Promise<boolean>((_resolve, fail) => {
          reject = fail;
        }),
      )
      .mockReturnValueOnce(true);
    service.register(blocker);
    const old = service.request();
    service.cancel();
    expect(service.request()).toBe(true);
    reject();
    expect(await old).toBe(false);
    expect(service.isCurrent()).toBe(true);
  });

  it('invalidates an approved transition if another protected page mounts before assign', () => {
    const service = TestBed.inject(PendingLocaleNavigationService);
    service.register(() => true);
    expect(service.request()).toBe(true);
    service.register(() => false);
    expect(service.isCurrent()).toBe(false);
    expect(service.leaving()).toBe(false);
    expect(service.armUnload()).toBe(false);
    expect(service.request()).toBe(false);
  });
  it('unlocks a waiting decision when its still-mounted owner becomes inactive', async () => {
    const service = TestBed.inject(PendingLocaleNavigationService);
    const state = new EditorLeaveState();
    let active = true;
    service.register(
      () => state.request(true),
      () => active,
    );
    const pending = service.request();
    active = false;
    state.leave();
    expect(await pending).toBe(false);
    expect(service.leaving()).toBe(false);
    expect(service.request()).toBe(true);
  });

  it('cancels the previous page without evaluating a newly registering component too early', () => {
    const service = TestBed.inject(PendingLocaleNavigationService);
    service.register(() => true);
    expect(service.request()).toBe(true);
    let initialized = false;
    const active = vi.fn(() => {
      if (!initialized) throw new Error('Component fields are not initialized');
      return true;
    });
    expect(() => service.register(() => true, active)).not.toThrow();
    expect(active).not.toHaveBeenCalled();
    initialized = true;
    expect(service.request()).toBe(true);
  });
  it('unfreezes a page that becomes inactive after approval while its preference is pending', () => {
    const service = TestBed.inject(PendingLocaleNavigationService);
    let active = true;
    service.register(
      () => true,
      () => active,
    );
    expect(service.request()).toBe(true);
    active = false;
    expect(service.armUnload()).toBe(false);
    expect(service.leaving()).toBe(false);
    expect(service.request()).toBe(true);
  });
});
