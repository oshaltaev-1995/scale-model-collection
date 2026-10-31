import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, RouterLink } from '@angular/router';
import type { Observable } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { CollectorDirectoryContextService } from '../core/collector-directory-context.service';

interface RequestedReturn {
  key: string;
  query: string;
  cursor: string | null;
}

@Component({
  imports: [RouterLink],
  selector: 'app-collector-directory-return-link',
  template: `
    @if (query(); as params) {
      <a
        class="directory-return"
        routerLink="/collectors"
        [queryParams]="params"
        i18n="@@collectorDirectoryReturn"
      >
        ← Back to collector search
      </a>
    }
  `,
  styles: `
    :host {
      display: contents;
    }
    .directory-return {
      display: inline-flex;
      min-height: 2.75rem;
      align-items: center;
      margin-bottom: 0.75rem;
    }
  `,
})
export class CollectorDirectoryReturnLink {
  private readonly route = inject(ActivatedRoute);
  private readonly contexts = inject(CollectorDirectoryContextService);
  private readonly auth = inject(AuthService);
  private readonly requested = signal<RequestedReturn | null>(null);
  protected readonly query = computed<Record<string, string> | null>(() => {
    const requested = this.requested();
    const userId = this.auth.user()?.id;
    if (!requested || !userId) return null;
    const context = this.contexts.read(requested.key, userId);
    if (!context || context.query !== requested.query || context.cursor !== requested.cursor)
      return null;
    return {
      q: context.query,
      directoryReturn: requested.key,
      ...(context.cursor ? { cursor: context.cursor } : {}),
    };
  });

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
    const key = params.get('directoryReturn');
    const query = params.get('directoryQ');
    const cursor = params.get('directoryCursor');
    if (
      !this.contexts.validKey(key) ||
      !query ||
      query.length < 2 ||
      query.length > 80 ||
      (cursor !== null && (cursor.length > 512 || !/^[A-Za-z0-9_-]+$/u.test(cursor)))
    ) {
      this.requested.set(null);
      return;
    }
    this.requested.set({ key, query, cursor });
  }
}
