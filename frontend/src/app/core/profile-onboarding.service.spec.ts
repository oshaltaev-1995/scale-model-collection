import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from './auth.service';
import { ProfileAccessService } from './profile-onboarding.service';
import { PublicProfileService } from './public-profile.service';
import { ReleaseFeatures } from './release-features';

describe('ProfileAccessService', () => {
  const user = signal<{ id: string } | null>(null);
  const getOwn = vi.fn();
  const socialEnabled = signal(false);
  let access: ProfileAccessService;

  beforeEach(() => {
    user.set({ id: 'alice' });
    socialEnabled.set(true);
    getOwn.mockReset();
    TestBed.configureTestingModule({
      providers: [
        { provide: AuthService, useValue: { user } },
        {
          provide: ReleaseFeatures,
          useValue: {
            get socialEnabled() {
              return socialEnabled();
            },
          },
        },
        {
          provide: PublicProfileService,
          useValue: { getOwn, isNotFound: (error: number) => error === 404 },
        },
      ],
    });
    access = TestBed.inject(ProfileAccessService);
  });

  afterEach(() => TestBed.resetTestingModule());

  it('does not request a public profile in a private release or for a guest', async () => {
    socialEnabled.set(false);
    expect(await firstValueFrom(access.ensureLoaded())).toBe(false);
    socialEnabled.set(true);
    user.set(null);
    expect(await firstValueFrom(access.ensureLoaded())).toBe(false);
    expect(getOwn).not.toHaveBeenCalled();
  });

  it('shares an initial read and ignores late replies after a change of account', async () => {
    const reply = new Subject<{ status: string }>();
    getOwn.mockReturnValueOnce(reply);
    const first = firstValueFrom(access.ensureLoaded());
    const second = firstValueFrom(access.ensureLoaded());
    expect(getOwn).toHaveBeenCalledTimes(1);
    user.set({ id: 'bob' });
    getOwn.mockReturnValueOnce(of({ status: 'inactive' }));
    expect(await firstValueFrom(access.ensureLoaded())).toBe(false);
    reply.next({ status: 'active' });
    reply.complete();
    expect(await first).toBe(false);
    expect(await second).toBe(false);
    expect(access.active()).toBe(false);
    expect(access.missing()).toBe(false);
    expect(getOwn).toHaveBeenCalledTimes(2);
  });

  it('distinguishes a missing profile from a failed lookup and scopes reminders to the viewer', async () => {
    getOwn.mockReturnValueOnce(throwError(() => 503)).mockReturnValueOnce(throwError(() => 404));
    expect(await firstValueFrom(access.ensureLoaded())).toBe(false);
    expect(access.missing()).toBe(false);
    expect(await firstValueFrom(access.ensureLoaded())).toBe(false);
    expect(access.missing()).toBe(true);
    access.postpone();
    expect(access.postponed()).toBe(true);
    user.set(null);
    expect(access.postponed()).toBe(false);
    expect(access.missing()).toBe(false);
    user.set({ id: 'alice' });
    getOwn.mockReturnValueOnce(of({ status: 'active' }));
    expect(await firstValueFrom(access.ensureLoaded())).toBe(true);
    user.set({ id: 'alice' });
    expect(access.active()).toBe(true);
    access.record('alice', 'inactive');
    expect(access.active()).toBe(false);
  });

  it('keeps new publication state if the initial read completes late', async () => {
    const reply = new Subject<{ status: string }>();
    getOwn.mockReturnValueOnce(reply);
    const first = firstValueFrom(access.ensureLoaded());
    access.record('alice', 'active');
    reply.error(404);
    expect(await first).toBe(true);
    expect(access.active()).toBe(true);
  });
});
