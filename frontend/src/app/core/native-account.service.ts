import { Injectable, signal } from '@angular/core';
import type { AuthUser } from './auth.service';
import { nativeRuntimeAvailable } from './native-runtime.service';

export class NativeAccountError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly detail?: unknown,
  ) {
    super(code);
    this.name = 'NativeAccountError';
  }
}

function failure(raw: unknown) {
  if (raw instanceof NativeAccountError) return raw;
  if (
    raw &&
    typeof raw === 'object' &&
    'status' in raw &&
    'code' in raw &&
    typeof raw.status === 'number' &&
    typeof raw.code === 'string'
  ) {
    return new NativeAccountError(raw.status, raw.code, 'detail' in raw ? raw.detail : undefined);
  }
  // Errors from an unavailable bridge can contain raw IPC arguments.
  return new NativeAccountError(0, 'NATIVE_UNAVAILABLE');
}

@Injectable({ providedIn: 'root' })
export class NativeAccountService {
  private readonly profile = signal<AuthUser | null>(null);
  private readonly ready = signal(false);
  readonly user = this.profile.asReadonly();
  readonly initialized = this.ready.asReadonly();

  private generation = 0;
  private transitioning = false;

  restore(): Promise<AuthUser | null> {
    return this.change(async () => this.invoke<AuthUser | null>('account_restore'));
  }

  login(email: string, password: string): Promise<AuthUser> {
    return this.change(async () =>
      this.invoke<AuthUser>('account_login', {
        email: email.trim(),
        password,
      }),
    );
  }

  async logout(): Promise<void> {
    await this.change(async () => {
      await this.invoke<void>('account_logout');
      return null;
    });
  }

  private async change<T extends AuthUser | null>(transition: () => Promise<T>): Promise<T> {
    if (this.transitioning) throw new NativeAccountError(409, 'NATIVE_BUSY');
    this.transitioning = true;
    ++this.generation;
    try {
      const account = await transition();
      this.profile.set(account);
      return account;
    } catch (raw) {
      const error = failure(raw);
      // A network failure during sign-out occurs after local keychain deletion.
      if (error.code === 'NATIVE_LOGOUT_OFFLINE' || error.status === 401) this.profile.set(null);
      throw error;
    } finally {
      this.ready.set(true);
      this.transitioning = false;
    }
  }

  async request<T>(
    method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
    path: string,
    body?: unknown,
    expectedUserId: string | undefined = this.user()?.id,
  ): Promise<T> {
    if (this.transitioning || !expectedUserId || this.user()?.id !== expectedUserId) {
      throw new NativeAccountError(401, 'AUTH_SESSION_EXPIRED');
    }
    const generation = this.generation;
    try {
      const result = await this.invoke<T>('account_sync', { method, path, body, expectedUserId });
      // Never apply an in-flight reply to the next signed-in account.
      if (generation !== this.generation || this.user()?.id !== expectedUserId) {
        throw new NativeAccountError(401, 'AUTH_SESSION_EXPIRED');
      }
      return result;
    } catch (raw) {
      const error = failure(raw);
      if (error.status === 401 && generation === this.generation) {
        ++this.generation;
        this.profile.set(null);
      }
      throw error;
    }
  }

  protected async invoke<T>(command: string, args?: Record<string, unknown>): Promise<T> {
    if (!nativeRuntimeAvailable()) throw new NativeAccountError(0, 'NATIVE_UNAVAILABLE');
    const { invoke } = await import('@tauri-apps/api/core');
    return invoke<T>(command, args);
  }
}
