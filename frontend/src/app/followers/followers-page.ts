import { PeopleNav } from '../ui/people-nav';
import { InfoDisclosure } from '../ui/info-disclosure';
import { DatePipe, Location } from '@angular/common';
import { Component, DestroyRef, effect, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { catchError, finalize, map, of, Subscription, switchMap, tap } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { localizedCountNoun } from '../core/localized-count';
import {
  FollowService,
  IncomingFollowerEntry,
  IncomingFollowersPageResponse,
} from '../core/follow.service';
import {
  FollowersReturnContext,
  FollowersReturnContextService,
} from '../core/followers-return-context.service';

@Component({
  imports: [PeopleNav, InfoDisclosure, DatePipe, RouterLink],
  selector: 'app-followers-page',
  styleUrl: './followers-page.scss',
  templateUrl: './followers-page.html',
})
export class FollowersPage implements OnInit, OnDestroy {
  private readonly follows = inject(FollowService);
  private readonly auth = inject(AuthService);
  private readonly contexts = inject(FollowersReturnContextService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly location = inject(Location);
  private readonly destroyRef = inject(DestroyRef);
  private refreshRequest?: Subscription;
  private visit = 0;
  private readonly confirmedRemoved = new Set<string>();
  private readonly returnKeys = new Map<string, string>();
  private accountId = '';
  private accountInitialized = false;
  private currentReturnContext: FollowersReturnContext | null = null;

  protected readonly result = signal<IncomingFollowersPageResponse | null>(null);
  protected readonly loading = signal(true);
  protected readonly removing = signal<string | null>(null);
  protected readonly invalidState = signal(false);
  protected readonly error = signal('');
  protected readonly status = signal('');

  constructor() {
    this.accountId = this.auth.user()?.id ?? '';
    this.accountInitialized = true;
    effect(() => {
      const accountId = this.auth.user()?.id ?? '';
      if (!this.accountInitialized) {
        this.accountInitialized = true;
        this.accountId = accountId;
        return;
      }
      if (accountId === this.accountId) return;
      this.visit += 1;
      this.refreshRequest?.unsubscribe();
      this.accountId = accountId;
      this.returnKeys.clear();
      this.currentReturnContext = null;
      this.confirmedRemoved.clear();
      this.result.set(null);
      this.loading.set(false);
      this.removing.set(null);
      this.error.set('');
      this.status.set('');
      if (accountId) this.reload();
    });
  }

  ngOnInit(): void {
    this.route.queryParamMap
      .pipe(
        map((query) =>
          this.parseCursor(query.get('cursor'), query.get('followersReturn'), [...query.keys]),
        ),
        tap(({ cursor, returnKey, valid }) => {
          this.visit += 1;
          this.refreshRequest?.unsubscribe();
          this.removing.set(null);
          this.result.set(null);
          this.status.set('');
          this.returnKeys.clear();
          this.currentReturnContext =
            valid && returnKey && this.accountId
              ? this.contexts.read(returnKey, this.accountId)
              : null;
          if (this.currentReturnContext?.cursor !== cursor) this.currentReturnContext = null;
          this.invalidState.set(!valid);
          this.loading.set(valid);
          this.error.set(
            valid
              ? ''
              : $localize`:@@followersCursorInvalid:This followers page link is no longer valid. Return to the first page.`,
          );
          if (!valid) this.result.set(null);
        }),
        switchMap(({ cursor, valid }) => {
          const visit = this.visit;
          const accountId = this.accountId;
          return valid
            ? this.follows.listIncoming(cursor ?? undefined).pipe(
                map((result) => ({ result, error: null as unknown, visit, accountId })),
                catchError((error: unknown) => of({ result: null, error, visit, accountId })),
              )
            : of({ result: null, error: null, visit, accountId });
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(({ result, error, visit, accountId }) => {
        if (!this.current(visit, accountId)) return;
        this.loading.set(false);
        if (result) {
          this.result.set(this.withoutConfirmedRemovals(result));
          this.queueReturnFocus(visit, accountId);
        } else if (error) {
          if (this.follows.isIncomingCursorInvalid(error)) this.invalidState.set(true);
          this.error.set(this.follows.errorMessage(error));
        }
      });
  }

  ngOnDestroy(): void {
    this.visit += 1;
    this.refreshRequest?.unsubscribe();
  }

  protected remove(entry: IncomingFollowerEntry): void {
    if (this.removing()) return;
    const visit = this.visit;
    const accountId = this.accountId;
    this.removing.set(entry.relationship_id);
    this.error.set('');
    this.status.set('');
    this.follows
      .removeIncomingRelationship(entry.relationship_id)
      .pipe(
        finalize(() => {
          if (this.current(visit, accountId)) this.removing.set(null);
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: () => {
          if (!this.current(visit, accountId)) return;
          this.confirmedRemoved.add(entry.relationship_id);
          this.result.update((current) => {
            if (!current) return current;
            const relationshipWasPresent = current.items.some(
              (candidate) => candidate.relationship_id === entry.relationship_id,
            );
            return {
              ...current,
              items: current.items.filter(
                (candidate) => candidate.relationship_id !== entry.relationship_id,
              ),
              total: relationshipWasPresent ? Math.max(0, current.total - 1) : current.total,
            };
          });
          this.status.set(
            $localize`:@@followersRemoved:The follower was removed. They may follow again later unless either account blocks the other.`,
          );
          this.refreshAfterRemoval(visit, accountId);
          requestAnimationFrame(() => {
            if (this.current(visit, accountId)) {
              document.querySelector<HTMLElement>('#followers-heading')?.focus();
            }
          });
        },
        error: (error: unknown) => {
          if (this.current(visit, accountId)) {
            if (this.follows.isIncomingCursorInvalid(error)) this.invalidState.set(true);
            this.error.set(this.follows.errorMessage(error));
          }
        },
      });
  }

  protected rememberReturn(entry: IncomingFollowerEntry): void {
    if (!this.accountId) return;
    const key = this.returnKey(entry.relationship_id);
    this.contexts.save(key, {
      version: 1,
      userId: this.accountId,
      savedAt: Date.now(),
      cursor: this.route.snapshot.queryParamMap.get('cursor'),
      scrollY: window.scrollY,
      focusRelationshipId: entry.relationship_id,
    });
    const sourceUrl = this.router.serializeUrl(
      this.router.createUrlTree(['/followers'], {
        queryParams: {
          ...(this.route.snapshot.queryParamMap.get('cursor')
            ? { cursor: this.route.snapshot.queryParamMap.get('cursor') }
            : {}),
          followersReturn: key,
        },
      }),
    );
    this.location.replaceState(sourceUrl, '', this.location.getState());
  }

  protected profileQuery(entry: IncomingFollowerEntry): Record<string, string> {
    return { followersReturn: this.returnKey(entry.relationship_id) };
  }

  protected retry(): void {
    if (this.invalidState()) {
      void this.router.navigate(['/followers']);
      return;
    }
    this.reload();
  }

  protected followerCountNoun(count: number): string {
    return localizedCountNoun(count, 'follower');
  }

  private reload(): void {
    const cursor = this.parseCursor(
      this.route.snapshot.queryParamMap.get('cursor'),
      this.route.snapshot.queryParamMap.get('followersReturn'),
      [...this.route.snapshot.queryParamMap.keys],
    );
    if (!cursor.valid) return;
    const visit = this.visit;
    const accountId = this.accountId;
    this.loading.set(true);
    this.error.set('');
    this.refreshRequest?.unsubscribe();
    this.refreshRequest = this.follows
      .listIncoming(cursor.cursor ?? undefined)
      .pipe(
        finalize(() => {
          if (this.current(visit, accountId)) this.loading.set(false);
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (result) => {
          if (this.current(visit, accountId))
            this.result.set(this.withoutConfirmedRemovals(result));
        },
        error: (error: unknown) => {
          if (this.current(visit, accountId)) this.error.set(this.follows.errorMessage(error));
        },
      });
  }

  private refreshAfterRemoval(visit: number, accountId: string): void {
    const cursor = this.route.snapshot.queryParamMap.get('cursor');
    this.refreshRequest?.unsubscribe();
    this.refreshRequest = this.follows
      .listIncoming(cursor ?? undefined)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (result) => {
          if (this.current(visit, accountId))
            this.result.set(this.withoutConfirmedRemovals(result));
        },
        error: () => {
          if (this.current(visit, accountId)) {
            this.error.set(
              $localize`:@@followersRemovedRefreshFailed:The follower was removed, but the list could not be refreshed. Retry to load the current list.`,
            );
          }
        },
      });
  }

  private withoutConfirmedRemovals(
    result: IncomingFollowersPageResponse,
  ): IncomingFollowersPageResponse {
    const hidden = result.items.filter((entry) => this.confirmedRemoved.has(entry.relationship_id));
    if (!hidden.length) return result;
    return {
      ...result,
      items: result.items.filter((entry) => !this.confirmedRemoved.has(entry.relationship_id)),
      total: Math.max(0, result.total - hidden.length),
    };
  }

  private parseCursor(
    cursor: string | null,
    returnKey: string | null,
    keys: string[],
  ): { cursor: string | null; returnKey: string | null; valid: boolean } {
    return {
      cursor,
      returnKey,
      valid:
        keys.every((key) => key === 'cursor' || key === 'followersReturn') &&
        (returnKey === null || this.contexts.validKey(returnKey)) &&
        (cursor === null || (cursor.length <= 512 && /^[A-Za-z0-9_-]+$/u.test(cursor))),
    };
  }

  private returnKey(relationshipId: string): string {
    let key = this.returnKeys.get(relationshipId);
    if (!key) {
      key = this.contexts.createKey();
      this.returnKeys.set(relationshipId, key);
    }
    return key;
  }

  private queueReturnFocus(visit: number, accountId: string): void {
    const context = this.currentReturnContext;
    if (!context) return;
    requestAnimationFrame(() => {
      if (!this.current(visit, accountId)) return;
      const row = [...document.querySelectorAll<HTMLElement>('[data-follower-id]')].find(
        (candidate) => candidate.dataset['followerId'] === context.focusRelationshipId,
      );
      const target =
        row?.querySelector<HTMLElement>('a') ??
        document.querySelector<HTMLElement>('#followers-heading');
      target?.focus({ preventScroll: true });
      window.scrollTo({ top: row ? context.scrollY : 0, behavior: 'auto' });
      this.currentReturnContext = null;
    });
  }

  private current(visit: number, accountId: string): boolean {
    return visit === this.visit && accountId === this.accountId;
  }
}
