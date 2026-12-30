import { vi } from 'vitest';
import { NativeAccountError, NativeAccountService } from './native-account.service';

class TestAccount extends NativeAccountService {
  readonly bridge = vi.fn<(command: string, args?: Record<string, unknown>) => Promise<unknown>>();

  protected override async invoke<T>(command: string, args?: Record<string, unknown>): Promise<T> {
    return this.bridge(command, args) as Promise<T>;
  }
}

describe('NativeAccountService', () => {
  const user = { id: 'a', email: 'a@example.org' };
  const other = { id: 'b', email: 'b@example.org' };

  it('does not send credentials to a browser fallback', async () => {
    const service = new NativeAccountService();
    await expect(service.login(user.email, 'dummy')).rejects.toMatchObject({
      code: 'NATIVE_UNAVAILABLE',
    });
    expect(service.user()).toBeNull();
  });

  it('restores from the native session and binds reads and writes to its owner', async () => {
    const service = new TestAccount();
    service.bridge
      .mockResolvedValueOnce(user)
      .mockResolvedValueOnce({ items: [] })
      .mockResolvedValueOnce({ ok: true });
    expect(service.initialized()).toBe(false);
    expect(await service.restore()).toEqual(user);
    expect(service.initialized()).toBe(true);
    expect(service.user()).toEqual(user);
    await expect(service.request('GET', '/api/v1/sync')).resolves.toEqual({ items: [] });
    await service.request('POST', '/api/v1/sync/items', { id: '1' }, user.id);
    expect(service.bridge).toHaveBeenLastCalledWith('account_sync', {
      method: 'POST',
      path: '/api/v1/sync/items',
      body: { id: '1' },
      expectedUserId: user.id,
    });
    await expect(
      service.request('POST', '/api/v1/sync/items', { id: '2' }, other.id),
    ).rejects.toMatchObject({ status: 401 });
    expect(service.bridge).toHaveBeenCalledTimes(3);
    expect(service.user()).toEqual(user);
  });

  it('preserves password whitespace and forgets the profile when signing out offline', async () => {
    const service = new TestAccount();
    service.bridge
      .mockResolvedValueOnce(user)
      .mockRejectedValueOnce({ status: 0, code: 'NATIVE_LOGOUT_OFFLINE' });
    await service.login('  a@example.org ', ' pass ');
    expect(service.bridge).toHaveBeenCalledWith('account_login', {
      email: user.email,
      password: ' pass ',
    });
    await expect(service.logout()).rejects.toMatchObject({ code: 'NATIVE_LOGOUT_OFFLINE' });
    expect(service.user()).toBeNull();
    await expect(service.request('GET', '/api/v1/sync')).rejects.toBeInstanceOf(NativeAccountError);
    expect(service.bridge).toHaveBeenCalledTimes(2);
  });

  it('retains the session on network failure, but clears it on a server 401', async () => {
    const service = new TestAccount();
    service.bridge
      .mockResolvedValueOnce(user)
      .mockRejectedValueOnce({ status: 0, code: 'NATIVE_OFFLINE' })
      .mockRejectedValueOnce({ status: 401, code: 'AUTH_SESSION_EXPIRED' });
    await service.restore();
    await expect(service.request('GET', '/api/v1/sync')).rejects.toMatchObject({
      code: 'NATIVE_OFFLINE',
    });
    expect(service.user()).toEqual(user);
    await expect(service.request('GET', '/api/v1/sync')).rejects.toMatchObject({ status: 401 });
    expect(service.user()).toBeNull();
  });

  it('retries offline startup and preserves structured conflicts without expiring the session', async () => {
    const service = new TestAccount();
    const conflict = { status: 409, code: 'SYNC_CONFLICT', detail: { revision: 'B' } };
    service.bridge
      .mockRejectedValueOnce({ status: 0, code: 'NATIVE_OFFLINE' })
      .mockResolvedValueOnce(user)
      .mockRejectedValueOnce(conflict);
    await expect(service.restore()).rejects.toMatchObject({ code: 'NATIVE_OFFLINE' });
    expect(service.user()).toBeNull();
    await service.restore();
    await expect(service.request('POST', '/api/v1/sync/items', {}, 'a')).rejects.toMatchObject(
      conflict,
    );
    expect(service.user()).toEqual(user);
  });

  it.each([true, false])(
    'discards late sync replies and failures after a new sign-in (%s)',
    async (rejected) => {
      const service = new TestAccount();
      let settle!: () => void;
      service.bridge
        .mockResolvedValueOnce(user)
        .mockImplementationOnce(
          () =>
            new Promise((resolve, reject) => {
              settle = () =>
                rejected
                  ? reject({ status: 401, code: 'AUTH_SESSION_EXPIRED' })
                  : resolve({ items: [1] });
            }),
        )
        .mockResolvedValueOnce(undefined)
        .mockResolvedValueOnce(other);
      await service.restore();
      const late = service.request('GET', '/api/v1/sync');
      await service.logout();
      await service.login(other.email, 'other');
      settle();
      await expect(late).rejects.toMatchObject({ status: 401 });
      expect(service.user()).toEqual(other);
    },
  );

  it('does not report raw IPC errors and prevents concurrent sign-ins', async () => {
    const service = new TestAccount();
    service.bridge.mockRejectedValueOnce(Error('untrusted IPC diagnostic'));
    const first = service.login(user.email, 'dummy');
    await expect(service.login(other.email, 'dummy')).rejects.toMatchObject({
      code: 'NATIVE_BUSY',
    });
    await expect(first).rejects.toMatchObject({ message: 'NATIVE_UNAVAILABLE' });
    expect(service.bridge).toHaveBeenCalledTimes(1);
  });
});
