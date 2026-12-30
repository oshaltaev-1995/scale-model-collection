import { RefreshIcon } from '../ui/refresh-icon';
import { PeopleNav } from '../ui/people-nav';
import { InfoDisclosure } from '../ui/info-disclosure';
import { Location } from '@angular/common';
import { Component, DestroyRef, effect, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { HttpErrorResponse } from '@angular/common/http';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { finalize, Subscription } from 'rxjs';

import { AuthService } from '../core/auth.service';
import {
  CollectorDirectoryContextService,
  CollectorDirectoryReturnContext,
} from '../core/collector-directory-context.service';
import {
  CollectorDirectoryPage,
  CollectorDirectoryService,
} from '../core/collector-directory.service';
import { normalizeCollectorQuery, validCollectorQuery } from './collector-directory-page.query';

interface DirectoryRouteState {
  query: string;
  cursor: string | null;
  returnKey: string | null;
  valid: boolean;
  canonical: boolean;
}

@Component({
  imports: [RefreshIcon, PeopleNav, InfoDisclosure, FormsModule, RouterLink],
  selector: 'app-collector-directory-page',
  styleUrl: './collector-directory-page.scss',
  templateUrl: './collector-directory-page.html',
})
export class CollectorDirectoryPageComponent implements OnInit {
  private readonly directory = inject(CollectorDirectoryService);
  private readonly auth = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly location = inject(Location);
  private readonly contexts = inject(CollectorDirectoryContextService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly returnKeys = new Map<string, string>();
  private request?: Subscription;
  private generation = 0;
  private accountId = '';
  private accountInitialized = false;
  private destroyed = false;
  private currentReturnContext: CollectorDirectoryReturnContext | null = null;

  protected readonly result = signal<CollectorDirectoryPage | null>(null);
  protected readonly appliedQuery = signal('');
  protected readonly cursor = signal<string | null>(null);
  protected readonly loading = signal(false);
  protected readonly error = signal('');
  protected readonly invalidState = signal(false);
  protected readonly draftInvalid = signal(false);
  protected draftQuery = '';

  constructor() {
    effect(() => {
      const accountId = this.auth.user()?.id ?? '';
      if (!this.accountInitialized) {
        this.accountInitialized = true;
        this.accountId = accountId;
        return;
      }
      if (accountId === this.accountId) return;
      this.generation += 1;
      this.request?.unsubscribe();
      this.accountId = accountId;
      this.returnKeys.clear();
      this.currentReturnContext = null;
      this.result.set(null);
      this.loading.set(false);
      this.error.set('');
      if (accountId && this.appliedQuery() && !this.invalidState()) this.load();
    });
  }

  ngOnInit(): void {
    this.accountId = this.auth.user()?.id ?? '';
    this.accountInitialized = true;
    this.destroyRef.onDestroy(() => {
      this.destroyed = true;
      this.generation += 1;
      this.request?.unsubscribe();
    });
    this.route.queryParamMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((params) => {
      const state = this.parseState(params);
      this.generation += 1;
      this.request?.unsubscribe();
      this.returnKeys.clear();
      this.currentReturnContext = null;
      this.appliedQuery.set(state.query);
      this.draftInvalid.set(false);
      this.draftQuery = state.query;
      this.cursor.set(state.cursor);
      this.error.set('');
      if (!state.valid) {
        this.loading.set(false);
        this.result.set(null);
        this.invalidState.set(true);
        this.error.set(
          $localize`:@@collectorDirectoryStateInvalid:This collector search link is not valid. Start a new search.`,
        );
        return;
      }
      if (!state.canonical) {
        void this.navigate(state.query, state.cursor, state.returnKey, true);
        return;
      }
      this.invalidState.set(false);
      if (!state.query) {
        this.loading.set(false);
        this.result.set(null);
        return;
      }
      this.currentReturnContext = state.returnKey
        ? this.contexts.read(state.returnKey, this.accountId)
        : null;
      this.load();
    });
  }

  protected applySearch(field: HTMLInputElement): void {
    const query = normalizeCollectorQuery(this.draftQuery);
    this.draftInvalid.set(!validCollectorQuery(query));
    if (this.draftInvalid()) {
      field.focus();
      return;
    }
    void this.navigate(query, null, null, false).then((navigated) => {
      if (!navigated && !this.destroyed && query === this.appliedQuery() && !this.cursor()) {
        this.load();
      }
    });
  }

  protected clearSearch(field: HTMLInputElement): void {
    this.draftQuery = '';
    this.draftInvalid.set(false);
    field.focus();
    void this.router.navigate(['/collectors']);
  }

  protected retry(): void {
    if (this.invalidState() || !this.appliedQuery()) return;
    this.load();
  }

  protected refresh(): void {
    if (!this.appliedQuery()) return;
    void this.navigate(this.appliedQuery(), null, null, false).then((navigated) => {
      if (!navigated) this.load();
    });
  }

  protected nextPage(): void {
    const next = this.result()?.next_cursor;
    if (!next || !this.accountId) return;
    this.contexts.rememberPredecessor(this.accountId, this.appliedQuery(), next, this.cursor());
    void this.navigate(this.appliedQuery(), next, null, false);
  }

  protected previousPage(): void {
    const current = this.cursor();
    if (!current) return;
    const previous = this.contexts.predecessor(this.accountId, this.appliedQuery(), current);
    void this.navigate(this.appliedQuery(), previous, null, false);
  }

  protected profileQuery(handle: string): Record<string, string> {
    const key = this.returnKey(handle);
    this.saveReturnContext(key, handle);
    return {
      directoryQ: this.appliedQuery(),
      directoryReturn: key,
      ...(this.cursor() ? { directoryCursor: this.cursor() as string } : {}),
    };
  }

  protected recordProfileDeparture(handle: string, event?: MouseEvent): void {
    if (event?.type === 'auxclick' && event.button !== 1) return;
    const key = this.returnKey(handle);
    this.saveReturnContext(key, handle);
    const directoryUrl = this.router.serializeUrl(
      this.router.createUrlTree(['/collectors'], {
        queryParams: {
          q: this.appliedQuery(),
          ...(this.cursor() ? { cursor: this.cursor() } : {}),
          directoryReturn: key,
        },
      }),
    );
    this.location.replaceState(directoryUrl, '', this.location.getState());
  }

  private returnKey(handle: string): string {
    const identity = `${this.appliedQuery()}|${this.cursor() ?? ''}|${handle}`;
    let key = this.returnKeys.get(identity);
    if (!key) {
      key = this.contexts.createKey();
      this.returnKeys.set(identity, key);
    }
    return key;
  }

  private saveReturnContext(key: string, handle: string): void {
    this.contexts.save(key, {
      version: 1,
      userId: this.accountId,
      savedAt: Date.now(),
      query: this.appliedQuery(),
      cursor: this.cursor(),
      scrollY: Math.max(0, Math.round(window.scrollY)),
      focusHandle: handle,
    });
  }

  private load(): void {
    const query = this.appliedQuery();
    if (!query || this.invalidState() || !this.accountId) return;
    const cursor = this.cursor();
    const generation = ++this.generation;
    const accountId = this.accountId;
    this.request?.unsubscribe();
    this.loading.set(true);
    this.error.set('');
    this.request = this.directory
      .search(query, cursor)
      .pipe(
        finalize(() => {
          if (this.current(generation, accountId)) this.loading.set(false);
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe({
        next: (result) => {
          if (!this.current(generation, accountId)) return;
          this.result.set(result);
          this.queueReturnFocus(generation, accountId);
        },
        error: (error: unknown) => {
          if (!this.current(generation, accountId)) return;
          this.result.set(null);
          if (
            error instanceof HttpErrorResponse &&
            ['COLLECTOR_DIRECTORY_QUERY_INVALID', 'COLLECTOR_DIRECTORY_CURSOR_INVALID'].includes(
              error.error?.detail?.code,
            )
          ) {
            this.invalidState.set(true);
          }
          this.error.set(this.directory.errorMessage(error));
        },
      });
  }

  private queueReturnFocus(generation: number, accountId: string): void {
    const context = this.currentReturnContext;
    if (!context || context.query !== this.appliedQuery() || context.cursor !== this.cursor())
      return;
    requestAnimationFrame(() => {
      if (!this.current(generation, accountId)) return;
      const result = document.querySelector<HTMLElement>(
        `[data-collector-handle="${CSS.escape(context.focusHandle)}"]`,
      );
      const target = result ?? document.querySelector<HTMLElement>('#collector-directory-heading');
      target?.focus({ preventScroll: true });
      window.scrollTo({ top: result ? context.scrollY : 0, behavior: 'auto' });
      this.currentReturnContext = null;
    });
  }

  private parseState(params: ParamMap): DirectoryRouteState {
    const rawQuery = params.get('q');
    const rawCursor = params.get('cursor');
    const rawReturn = params.get('directoryReturn');
    if (rawQuery === null || rawQuery.trim() === '') {
      return {
        query: '',
        cursor: null,
        returnKey: null,
        valid: rawCursor === null && rawReturn === null,
        canonical: rawQuery === null && rawCursor === null && rawReturn === null,
      };
    }
    const query = normalizeCollectorQuery(rawQuery);
    const cursorValid = rawCursor === null || this.validCursor(rawCursor);
    const returnValid = rawReturn === null || this.contexts.validKey(rawReturn);
    const knownKeys = new Set(['q', 'cursor', 'directoryReturn']);
    const canonical =
      rawQuery === query &&
      cursorValid &&
      returnValid &&
      params.keys.every((key) => knownKeys.has(key));
    return {
      query,
      cursor: cursorValid ? rawCursor : null,
      returnKey: returnValid ? rawReturn : null,
      valid: validCollectorQuery(query) && cursorValid && returnValid,
      canonical,
    };
  }

  private navigate(
    query: string,
    cursor: string | null,
    returnKey: string | null,
    replaceUrl: boolean,
  ): Promise<boolean> {
    if (!query) return this.router.navigate(['/collectors'], { replaceUrl });
    return this.router.navigate(['/collectors'], {
      replaceUrl,
      queryParams: {
        q: query,
        ...(cursor ? { cursor } : {}),
        ...(returnKey ? { directoryReturn: returnKey } : {}),
      },
    });
  }

  private validCursor(value: string): boolean {
    return value.length > 0 && value.length <= 512 && /^[A-Za-z0-9_-]+$/u.test(value);
  }

  private current(generation: number, accountId: string): boolean {
    return !this.destroyed && generation === this.generation && accountId === this.accountId;
  }
}
