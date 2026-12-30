import { Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-people-nav',
  imports: [RouterLink],
  template: ` <nav
    class="relationship-tabs"
    aria-label="Collectors"
    i18n-aria-label="@@peopleHeading"
  >
    <a
      routerLink="/collectors"
      [attr.aria-current]="active() === 'search' ? 'page' : null"
      i18n="@@peopleSearchTab"
      >Search</a
    >
    <a
      routerLink="/following"
      [attr.aria-current]="active() === 'following' ? 'page' : null"
      i18n="@@followingHeading"
      >Following</a
    >
    <a
      routerLink="/followers"
      [attr.aria-current]="active() === 'followers' ? 'page' : null"
      i18n="@@followersHeading"
      >Followers</a
    >
  </nav>`,
  styles: `
    :host {
      min-width: 0;
      display: block;
    }
    nav {
      display: flex;
      gap: clamp(12px, 3vw, 32px);
      border-bottom: 1px solid var(--smc-border);
    }
    :host nav a {
      display: flex;
      align-items: center;
      min-height: 44px;
      font-size: clamp(14px, 2vw, 18px);
      font-weight: 600;
      color: var(--smc-muted);
      text-decoration: none;
      padding-block: 8px;
      border-bottom: 3px solid transparent;
      margin-bottom: -1px;
    }
    :host nav a:is([aria-current='page'], :hover) {
      color: var(--smc-accent);
      border-color: currentColor;
    }
    @media (max-width: 430px) {
      nav {
        justify-content: space-between;
        gap: 6px;
      }
    }
  `,
})
export class PeopleNav {
  readonly active = input.required<'followers' | 'following' | 'search'>();
}
