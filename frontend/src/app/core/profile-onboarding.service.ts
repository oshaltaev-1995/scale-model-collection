import { computed, inject, Injectable, Injector, linkedSignal, untracked } from '@angular/core';
import { catchError, finalize, map, Observable, of, shareReplay, tap } from 'rxjs';

import { AuthService } from './auth.service';
import { OwnerPublicProfile, PublicProfileService } from './public-profile.service';
import { ReleaseFeatures } from './release-features';

type Visibility = OwnerPublicProfile['status'] | 'missing' | 'unknown';

interface ProfileSession {
  userId: string | undefined;
  visibility: Visibility;
  postponed: boolean;
}

/** UI availability only. The API independently enforces community access. */
@Injectable({ providedIn: 'root' })
export class ProfileAccessService {
  private readonly injector = inject(Injector);
  private readonly release = inject(ReleaseFeatures);
  readonly userId = computed(() =>
    this.release.socialEnabled ? this.injector.get(AuthService).user()?.id : undefined,
  );
  private readonly session = linkedSignal<ProfileSession>(() => ({
    userId: this.userId(),
    visibility: 'unknown',
    postponed: false,
  }));
  private pending?: { session: ProfileSession; request: Observable<boolean> };

  readonly active = computed(() => this.session().visibility === 'active');
  readonly missing = computed(() => this.session().visibility === 'missing');
  readonly postponed = computed(() => this.session().postponed);

  /** Share the initial read among the header, route guards and the sign-in flow. */
  ensureLoaded(): Observable<boolean> {
    const session = untracked(this.session);
    if (!session.userId) return of(false);
    if (session.visibility !== 'unknown') return of(session.visibility === 'active');
    if (this.pending?.session === session) return this.pending.request;
    const profiles = this.injector.get(PublicProfileService);
    const request = profiles.getOwn().pipe(
      map((profile): Visibility => profile.status),
      catchError((error) => of<Visibility>(profiles.isNotFound(error) ? 'missing' : 'unknown')),
      tap((visibility) => {
        if (untracked(this.session) === session && visibility !== 'unknown')
          this.record(session.userId, visibility);
      }),
      map(() => this.session().userId === session.userId && this.active()),
      finalize(() => {
        if (this.pending?.session === session) this.pending = undefined;
      }),
      shareReplay({ bufferSize: 1, refCount: false }),
    );
    this.pending = { session, request };
    return request;
  }

  record(userId: string | undefined, visibility: Visibility): void {
    this.session.update((session) =>
      userId && session.userId === userId ? { ...session, visibility, postponed: false } : session,
    );
  }

  postpone(): void {
    this.session.update((session) => ({ ...session, postponed: true }));
  }

  dismissReminder(): void {
    this.session.update((session) => ({ ...session, postponed: false }));
  }
}
