import { CataloguePreview } from '../ui/catalogue-preview';
import { DatePipe } from '@angular/common';
import { Component, DestroyRef, effect, inject, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { finalize, Subscription } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { localizedCountNoun } from '../core/localized-count';
import {
  SavedContentService,
  UnifiedSavedEntry,
  UnifiedSavedFilter,
  UnifiedSavedPageResponse,
} from '../core/saved-content.service';
import {
  SavedPagePredecessor,
  SavedReturnContextService,
} from '../core/saved-return-context.service';

interface SavedRouteState {
  kind: UnifiedSavedFilter;
  cursor: string | null;
  returnKey: string | null;
  valid: boolean;
  canonical: boolean;
}

@Component({
  imports: [CataloguePreview, DatePipe, RouterLink],
  selector: 'app-saved-page',
  styleUrl: './saved-page.scss',
  templateUrl: './saved-page.html',
})
export class SavedPage implements OnInit {
  private readonly saved = inject(SavedContentService);
  private readonly auth = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly returnContexts = inject(SavedReturnContextService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly returnKeys = new Map<string, string>();
  private readonly confirmedRemoved = new Set<string>();
  private request?: Subscription;
  private generation = 0;
  private visitId = 0;
  private appliedSignature = '';
  private resultSignature = '';
  private accountId = '';
  private routeReady = false;
  private hasReturnContext = false;

  protected readonly result = signal<UnifiedSavedPageResponse | null>(null);
  protected readonly filter = signal<UnifiedSavedFilter>('all');
  protected readonly cursor = signal<string | null>(null);
  protected readonly loading = signal(true);
  protected readonly removing = signal<ReadonlySet<string>>(new Set());
  protected readonly failedImages = signal<ReadonlySet<string>>(new Set());
  protected readonly error = signal('');
  protected readonly invalidState = signal(false);
  protected readonly refreshError = signal('');
  protected readonly status = signal('');
  protected readonly previousPage = signal<SavedPagePredecessor | null>(null);

  constructor() {
    effect(() => {
      const accountId = this.auth.user()?.id ?? '';
      if (!this.routeReady) {
        this.accountId = accountId;
        return;
      }
      if (accountId === this.accountId) return;
      this.generation += 1;
      this.visitId += 1;
      this.request?.unsubscribe();
      this.accountId = accountId;
      this.returnKeys.clear();
      this.confirmedRemoved.clear();
      this.removing.set(new Set());
      this.failedImages.set(new Set());
      this.result.set(null);
      this.resultSignature = '';
      this.status.set('');
      this.error.set('');
      this.updatePreviousPage();
      if (accountId && !this.invalidState()) this.reload();
      else this.loading.set(false);
    });
  }

  ngOnInit(): void {
    this.accountId = this.auth.user()?.id ?? '';
    this.routeReady = true;
    this.destroyRef.onDestroy(() => {
      this.generation += 1;
      this.visitId += 1;
      this.request?.unsubscribe();
    });
    this.route.queryParamMap.pipe(takeUntilDestroyed(this.destroyRef)).subscribe((query) => {
      const state = this.parseState(query);
      this.generation += 1;
      this.visitId += 1;
      this.request?.unsubscribe();
      this.hasReturnContext = state.returnKey !== null;
      this.filter.set(state.kind);
      this.cursor.set(state.cursor);
      this.status.set('');
      this.refreshError.set('');
      if (!state.valid) {
        this.appliedSignature = '';
        this.loading.set(false);
        this.result.set(null);
        this.resultSignature = '';
        this.previousPage.set(null);
        this.invalidState.set(true);
        this.error.set(
          $localize`:@@savedStateInvalid:This Saved view is no longer valid. Return to the first page.`,
        );
        return;
      }
      if (!state.canonical) {
        void this.router.navigate([], {
          relativeTo: this.route,
          replaceUrl: true,
          queryParams: { kind: state.kind },
        });
        return;
      }
      this.invalidState.set(false);
      this.error.set('');
      const signature = this.signature(state.kind, state.cursor);
      if (this.resultSignature !== signature) {
        this.result.set(null);
        this.resultSignature = '';
      }
      this.appliedSignature = signature;
      this.updatePreviousPage();
      this.load(state, state.returnKey);
    });
  }

  protected remove(entry: UnifiedSavedEntry): void {
    const relationshipKey = this.entryKey(entry);
    if (this.removing().has(relationshipKey)) return;
    const originVisit = this.visitId;
    const accountId = this.accountId;
    this.removing.update((current) => new Set(current).add(relationshipKey));
    this.error.set('');
    this.status.set('');
    this.saved
      .removeUnified(entry.source, entry.saved_id)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.finishRemove(relationshipKey, accountId)),
      )
      .subscribe({
        next: () => {
          if (accountId !== this.currentAccountId()) return;
          this.confirmedRemoved.add(relationshipKey);
          this.reconcileConfirmedRemoval(relationshipKey);
          if (originVisit !== this.visitId) return;
          this.status.set($localize`:@@savedRemoved:The content was removed from Saved.`);
          this.reload(true);
        },
        error: (error: unknown) => {
          if (originVisit === this.visitId && accountId === this.currentAccountId()) {
            this.error.set(this.saved.errorMessage(error));
          }
        },
      });
  }

  protected reload(afterRemoval = false): void {
    if (this.invalidState()) return;
    const state: SavedRouteState = {
      kind: this.filter(),
      cursor: this.cursor(),
      returnKey: null,
      valid: true,
      canonical: true,
    };
    if (!afterRemoval) this.error.set('');
    this.load(state, null, afterRemoval);
  }

  protected refresh(): void {
    if (this.cursor() === null && !this.hasReturnContext) {
      this.reload();
      return;
    }
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { kind: this.filter(), cursor: null, savedReturn: null },
    });
  }

  protected recover(): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { kind: this.filter(), cursor: null, savedReturn: null },
    });
  }

  protected previous(): void {
    if (!this.cursor()) return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        kind: this.filter(),
        cursor: this.previousPage()?.cursor ?? null,
        savedReturn: null,
      },
    });
  }

  protected rememberNext(nextCursor: string): void {
    if (!this.accountId) return;
    this.returnContexts.rememberPredecessor(
      this.accountId,
      this.filter(),
      nextCursor,
      this.cursor(),
    );
  }

  protected targetRoute(entry: UnifiedSavedEntry): string[] | null {
    if (!entry.available) return null;
    if (entry.collection && entry.owner) {
      return ['/u', entry.owner.handle, 'collections', entry.collection.slug];
    }
    if (entry.item && entry.owner) {
      return ['/u', entry.owner.handle, 'items', entry.item.public_id];
    }
    if (entry.post) return ['/community/posts', entry.post.id];
    return null;
  }

  protected returnQuery(entry: UnifiedSavedEntry): Record<string, string> | null {
    if (!this.targetRoute(entry) || !this.accountId) return null;
    let key = this.returnKeys.get(this.entryKey(entry));
    if (!key) {
      key = this.returnContexts.createKey();
      this.returnKeys.set(this.entryKey(entry), key);
    }
    return {
      savedReturn: key,
      savedKind: this.filter(),
      ...(this.cursor() ? { savedCursor: this.cursor() as string } : {}),
    };
  }

  protected rememberReturn(entry: UnifiedSavedEntry): void {
    const key = this.returnKeys.get(this.entryKey(entry));
    if (!key || !this.accountId) return;
    this.returnContexts.save(key, {
      version: 1,
      userId: this.accountId,
      savedAt: Date.now(),
      kind: this.filter(),
      cursor: this.cursor(),
      scrollY: window.scrollY,
      focusEntryKey: this.entryKey(entry),
    });
  }

  protected entryKey(entry: UnifiedSavedEntry): string {
    return `${entry.source}:${entry.saved_id}`;
  }

  protected image(entry: UnifiedSavedEntry): string | null {
    if (entry.item?.catalogue?.primary_image?.url) return entry.item.catalogue.primary_image.url;
    return entry.post?.media.find((media) => media.image)?.image?.url ?? null;
  }

  protected imageAlt(entry: UnifiedSavedEntry): string {
    return (
      entry.item?.catalogue?.primary_image?.alt_text ??
      entry.item?.name ??
      entry.post?.media.find((media) => media.image)?.image?.alt_text ??
      ''
    );
  }

  protected imageAvailable(entry: UnifiedSavedEntry): boolean {
    return Boolean(this.image(entry)) && !this.failedImages().has(this.entryKey(entry));
  }

  protected imageFailed(entry: UnifiedSavedEntry): void {
    this.failedImages.update((current) => new Set(current).add(this.entryKey(entry)));
  }

  protected countNoun(count: number): string {
    return localizedCountNoun(count, 'saved_entry');
  }

  protected itemCountNoun(count: number): string {
    return localizedCountNoun(count, 'item');
  }

  protected allUnavailable(page: UnifiedSavedPageResponse): boolean {
    return page.items.length > 0 && page.items.every((entry) => !entry.available);
  }

  private load(state: SavedRouteState, returnKey: string | null, afterRemoval = false): void {
    const generation = ++this.generation;
    const visit = this.visitId;
    const accountId = this.accountId;
    const signature = this.signature(state.kind, state.cursor);
    this.request?.unsubscribe();
    if (!afterRemoval) this.loading.set(true);
    this.request = this.saved
      .listUnified(state.kind, state.cursor)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (generation === this.generation && signature === this.appliedSignature) {
            this.loading.set(false);
          }
        }),
      )
      .subscribe({
        next: (page) => {
          if (generation !== this.generation || signature !== this.appliedSignature) return;
          const filtered = page.items.filter(
            (row) => !this.confirmedRemoved.has(this.entryKey(row)),
          );
          this.result.set({
            ...page,
            items: filtered,
            total: Math.max(0, page.total - (page.items.length - filtered.length)),
          });
          this.resultSignature = signature;
          this.error.set('');
          this.refreshError.set('');
          this.restoreReturn(returnKey, generation, visit, accountId);
        },
        error: (error: unknown) => {
          if (generation !== this.generation || signature !== this.appliedSignature) return;
          const message = this.saved.errorMessage(error);
          if (afterRemoval && this.result()) this.refreshError.set(message);
          else {
            this.error.set(message);
            this.invalidState.set(this.saved.stateInvalid(error));
          }
        },
      });
  }

  private restoreReturn(
    key: string | null,
    generation: number,
    visit: number,
    accountId: string,
  ): void {
    if (!key || !this.accountId) return;
    const context = this.returnContexts.read(key, this.accountId);
    if (!context || context.kind !== this.filter() || context.cursor !== this.cursor()) return;
    requestAnimationFrame(() => {
      if (!this.returnRestoreApplies(generation, visit, accountId)) return;
      requestAnimationFrame(() => {
        if (!this.returnRestoreApplies(generation, visit, accountId)) return;
        window.scrollTo({ top: context.scrollY, behavior: 'auto' });
        const target = document.querySelector<HTMLElement>(
          `[data-saved-entry="${CSS.escape(context.focusEntryKey)}"] a`,
        );
        (target ?? document.querySelector<HTMLElement>('h1'))?.focus({ preventScroll: true });
      });
    });
  }

  private returnRestoreApplies(generation: number, visit: number, accountId: string): boolean {
    return (
      generation === this.generation &&
      visit === this.visitId &&
      accountId === this.currentAccountId()
    );
  }

  private parseState(query: ParamMap): SavedRouteState {
    const rawKind = query.get('kind');
    const kindValues = query.getAll('kind');
    const cursorValues = query.getAll('cursor');
    const kinds: UnifiedSavedFilter[] = ['all', 'items', 'collections', 'posts'];
    const kind = kinds.includes(rawKind as UnifiedSavedFilter)
      ? (rawKind as UnifiedSavedFilter)
      : 'all';
    const cursor = query.get('cursor');
    const cursorValid =
      cursor === null || (cursor.length <= 768 && /^[A-Za-z0-9_-]+$/u.test(cursor));
    const returnKey = query.get('savedReturn');
    return {
      kind,
      cursor,
      returnKey: this.returnContexts.validKey(returnKey) ? returnKey : null,
      valid:
        kindValues.length <= 1 &&
        cursorValues.length <= 1 &&
        (rawKind === null || kinds.includes(rawKind as UnifiedSavedFilter)) &&
        cursorValid,
      canonical: rawKind !== null,
    };
  }

  private signature(kind: UnifiedSavedFilter, cursor: string | null): string {
    return `${kind}|${cursor ?? ''}`;
  }

  private currentAccountId(): string {
    return this.auth.user()?.id ?? '';
  }

  private finishRemove(relationshipKey: string, accountId: string): void {
    if (accountId !== this.currentAccountId()) return;
    this.removing.update((current) => {
      const next = new Set(current);
      next.delete(relationshipKey);
      return next;
    });
  }

  private reconcileConfirmedRemoval(relationshipKey: string): void {
    this.result.update((page) => {
      if (!page) return page;
      const items = page.items.filter((row) => this.entryKey(row) !== relationshipKey);
      const removedCount = page.items.length - items.length;
      return removedCount
        ? { ...page, items, total: Math.max(0, page.total - removedCount) }
        : page;
    });
  }

  private updatePreviousPage(): void {
    const cursor = this.cursor();
    this.previousPage.set(
      cursor && this.accountId
        ? this.returnContexts.predecessor(this.accountId, this.filter(), cursor)
        : null,
    );
  }
}
