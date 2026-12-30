import { Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';

import { ProfileAccessService } from '../core/profile-onboarding.service';

@Component({
  selector: 'app-account-nav',
  imports: [RouterLink, RouterLinkActive],
  template: `
    <nav aria-label="Account settings" i18n-aria-label="@@circleAccountSettings">
      <a
        routerLink="/account"
        routerLinkActive="active"
        ariaCurrentWhenActive="page"
        i18n="@@settingsAccountTab"
        >Account</a
      >
      <a routerLink="/profile" routerLinkActive="active" ariaCurrentWhenActive="page">
        @if (access.missing()) {
          <span i18n="@@createPublicProfile">Create public profile</span>
        } @else {
          <span i18n="@@circlePublic">Public profile</span>
        }
      </a>
      <a
        routerLink="/privacy"
        routerLinkActive="active"
        ariaCurrentWhenActive="page"
        i18n="@@circlePrivacy"
        >Privacy</a
      >
      @if (access.active()) {
        <a
          routerLink="/notifications/preferences"
          routerLinkActive="active"
          ariaCurrentWhenActive="page"
          i18n="@@circleNotifications"
          >Notifications</a
        >
      }
    </nav>
  `,
  styles: `
    :host {
      display: block;
      width: min(100%, 1140px);
      margin: 0 auto clamp(22px, 3vw, 36px);
    }
    :host.context-hero {
      width: min(calc(100% - 40px), 1140px);
    }
    nav {
      display: flex;
      justify-content: center;
      gap: 0 clamp(16px, 3vw, 36px);
      border-bottom: 1px solid var(--rule, #d8d6d3);
    }
    :host nav a {
      display: flex;
      justify-content: center;
      align-items: center;
      min-height: 54px;
      padding: 10px 4px;
      margin-bottom: -1px;
      color: var(--muted, #516174);
      font: 600 clamp(16px, 1.3vw, 20px)/1.3 var(--ov-font-ui);
      text-align: center;
      text-decoration: none;
      border-bottom: 3px solid transparent;
    }
    :host nav a:is(.active, :hover) {
      color: var(--red, #a8393c);
      border-color: currentColor;
    }
    @media (max-width: 670px) {
      nav {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        &:has(> a:nth-child(3):last-child) {
          grid-template-columns: fit-content(30%) minmax(0, 1fr) fit-content(38%);
          gap: 0 4px;
          overflow-wrap: anywhere;
        }
        gap: 0 8px;
      }
      :host nav a {
        min-height: 44px;
        padding: 8px 0;
        font-size: 15px;
      }
    }
  `,
})
export class AccountNav {
  protected readonly access = inject(ProfileAccessService);
}
