import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, RouterLink } from '@angular/router';
import type { Observable } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { FollowersReturnContextService } from '../core/followers-return-context.service';

@Component({
  imports: [RouterLink],
  selector: 'app-followers-return-link',
  template: `
    @if (query(); as params) {
      <a
        class="followers-return"
        routerLink="/followers"
        [queryParams]="params"
        i18n="@@followersReturn"
      >
        ← Back to followers
      </a>
    }
  `,
  styles: `
    :host {
      display: contents;
    }
    .followers-return {
      display: inline-flex;
      min-height: 2.75rem;
      align-items: center;
      margin-bottom: 0.75rem;
    }
  `,
})
export class FollowersReturnLink {
  private readonly route = inject(ActivatedRoute);
  private readonly contexts = inject(FollowersReturnContextService);
  private readonly auth = inject(AuthService);
  private readonly key = signal<string | null>(null);
  protected readonly query = computed<Record<string, string> | null>(() => {
    const key = this.key();
    const userId = this.auth.user()?.id;
    if (!key || !userId) return null;
    const context = this.contexts.read(key, userId);
    if (!context) return null;
    return {
      followersReturn: key,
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
    const key = params.get('followersReturn');
    this.key.set(this.contexts.validKey(key) ? key : null);
  }
}
