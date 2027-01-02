import { Component, input } from '@angular/core';
import { Params, RouterLink } from '@angular/router';

@Component({
  selector: 'app-catalogue-back-link',
  imports: [RouterLink],
  template: `
    <nav class="catalogue-breadcrumb" aria-label="Breadcrumbs" i18n-aria-label="@@breadcrumbsLabel">
      <a routerLink="/catalogue" [queryParams]="queryParams()">
        <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M21 12H3m7-7-7 7 7 7" /></svg>
        <span i18n="@@catalogueBackFromManufacturer">Back to catalogue</span>
      </a>
    </nav>
  `,
  styles: `
    :host {
      display: block;
      min-width: 0;
      background: var(--ov-forest-900);
      color: var(--ov-ivory-100);
    }
    nav {
      padding: var(--ov-space-3) max(62px, calc((100% - 1316px) / 2));
    }
    a {
      display: flex;
      width: fit-content;
      align-items: center;
      gap: var(--ov-space-2);
      min-height: var(--ov-control-height);
      color: inherit;
      font-size: var(--ov-text-md);
      font-weight: var(--ov-weight-medium);
      text-decoration: none;
    }
    svg {
      width: 22px;
      height: 22px;
      flex-shrink: 0;
      fill: none;
      stroke: currentColor;
      stroke-width: 1.8;
      stroke-linecap: round;
      stroke-linejoin: round;
    }
    a:hover {
      color: var(--phone-red, #d64d50);
    }
    a:focus-visible {
      outline: 2px solid currentColor;
      outline-offset: 2px;
      border-radius: 4px;
    }
    @media (width <= 1000px) {
      nav {
        padding-inline: 56px;
      }
    }
    @media (width <= 540px) {
      nav {
        padding: var(--ov-space-2) 26px;
      }
    }
  `,
})
export class CatalogueBackLink {
  readonly queryParams = input.required<Params>();
}
