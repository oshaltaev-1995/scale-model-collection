import { Component, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, RouterLink } from '@angular/router';
import type { Observable } from 'rxjs';

import type { UnifiedSavedFilter } from '../core/saved-content.service';
import { SavedReturnContextService } from '../core/saved-return-context.service';

@Component({
  imports: [RouterLink],
  selector: 'app-saved-return-link',
  template: `
    @if (query(); as params) {
      <a class="saved-return" routerLink="/saved" [queryParams]="params" i18n="@@savedReturn">
        ← Back to Bookmarks
      </a>
    }
  `,
  styles: `
    :host {
      display: contents;
    }
    .saved-return {
      display: inline-flex;
      min-height: 2.75rem;
      align-items: center;
      margin-bottom: 0.75rem;
    }
  `,
})
export class SavedReturnLink {
  private readonly route = inject(ActivatedRoute);
  private readonly contexts = inject(SavedReturnContextService);
  protected readonly query = signal<Record<string, string> | null>(null);

  constructor() {
    const queryParams = (this.route as unknown as { queryParamMap?: Observable<ParamMap> })
      .queryParamMap;
    if (queryParams) {
      queryParams.pipe(takeUntilDestroyed()).subscribe((params) => this.apply(params));
      return;
    }
    const snapshot = (this.route as unknown as { snapshot?: { queryParamMap?: ParamMap } }).snapshot
      ?.queryParamMap;
    if (snapshot) this.apply(snapshot);
  }

  private apply(params: ParamMap): void {
    const key = params.get('savedReturn');
    const rawKind = params.get('savedKind');
    const cursor = params.get('savedCursor');
    const kinds: UnifiedSavedFilter[] = ['all', 'items', 'collections', 'posts'];
    if (
      !this.contexts.validKey(key) ||
      !kinds.includes(rawKind as UnifiedSavedFilter) ||
      (cursor !== null && (cursor.length > 768 || !/^[A-Za-z0-9_-]+$/u.test(cursor)))
    ) {
      this.query.set(null);
      return;
    }
    this.query.set({
      kind: rawKind as string,
      savedReturn: key,
      ...(cursor ? { cursor } : {}),
    });
  }
}
