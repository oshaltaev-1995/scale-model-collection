import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { map, of } from 'rxjs';

import { AuthService } from '../core/auth.service';
import {
  SocialJourneyContextService,
  SocialReturnContext,
} from '../core/social-journey-context.service';

@Component({
  imports: [RouterLink],
  selector: 'app-social-return-link',
  template: `
    @if (context(); as current) {
      <a class="social-return" [routerLink]="routeFor(current)" [queryParams]="queryFor(current)">
        @switch (current.source) {
          @case ('community') {
            <span i18n="@@socialReturnCommunity">← Back to Community</span>
          }
          @case ('profile') {
            <span i18n="@@socialReturnProfile">← Back to collector profile</span>
          }
          @case ('notifications') {
            <span i18n="@@socialReturnNotifications">← Back to Notifications</span>
          }
        }
      </a>
    }
  `,
  styles: `
    .social-return {
      display: inline-flex;
      margin-block-end: 0.9rem;
      align-items: center;
      color: var(--color-accent-strong);
      font-weight: 650;
      text-decoration: none;
    }

    .social-return:hover,
    .social-return:focus-visible {
      text-decoration: underline;
    }
  `,
})
export class SocialReturnLink {
  private readonly route = inject(ActivatedRoute);
  private readonly auth = inject(AuthService);
  private readonly contexts = inject(SocialJourneyContextService);
  private readonly key = toSignal(
    (this.route.queryParamMap ?? of(null)).pipe(
      map((params) => params?.get('socialReturn') ?? null),
    ),
    { initialValue: this.route.snapshot?.queryParamMap?.get('socialReturn') ?? null },
  );

  protected readonly context = computed(() => {
    const userId = this.auth.user?.()?.id ?? '';
    const key = this.key();
    return key && userId ? this.contexts.read(key, userId) : null;
  });

  protected routeFor(context: SocialReturnContext): string[] {
    if (context.source === 'community') return ['/community'];
    if (context.source === 'profile') return ['/u', context.handle];
    return ['/notifications'];
  }

  protected queryFor(context: SocialReturnContext): Record<string, string | number> {
    const key = this.key();
    if (!key) return {};
    if (context.source === 'community') {
      return { feed: context.feed, socialReturn: key };
    }
    if (context.source === 'profile') {
      return {
        collectionsPage: context.collectionsPage,
        itemsPage: context.itemsPage,
        socialReturn: key,
      };
    }
    return { socialReturn: key };
  }
}
