import { Component, computed, inject, input, LOCALE_ID } from '@angular/core';
import { Router, RouterLink } from '@angular/router';

import { AuthService } from '../core/auth.service';
import { WorkspaceScope } from '../core/workspace-scope';

@Component({
  selector: 'app-catalogue-edit-link',
  imports: [RouterLink],
  host: { '[class.inline]': 'inline()' },
  template: `
    @if (allowed() && identity()) {
      <a
        [routerLink]="editorLink()"
        [queryParams]="queryParams()"
        [attr.aria-label]="accessibleLabel()"
        [attr.title]="accessibleLabel()"
      >
        <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
          <path
            d="m14 5 5 5M4 20l5-1L20 8a2 2 0 0 0-5-5L4 14z"
            fill="none"
            stroke="currentColor"
            stroke-width="1.7"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </svg>
      </a>
    }
  `,
  styles: `
    :host {
      position: absolute;
      inset: 12px 12px auto auto;
      z-index: 2;
    }
    :host(.inline) {
      position: static;
      inset: auto;
      z-index: auto;
      flex: 0 0 auto;
    }
    :host(.inline) a {
      width: 48px;
      height: 48px;
      box-shadow: none;
    }
    a {
      display: grid;
      width: 40px;
      height: 40px;
      place-items: center;
      border: 1px solid #d8d5d0;
      border-radius: 50%;
      background: #f5efe8;
      color: #243447;
      box-shadow: 0 2px 4px #0002;
    }
    a:hover {
      background: #243447;
      color: #f5efe8;
    }
    a:focus-visible {
      outline: 2px solid #a63d40;
      outline-offset: 3px;
    }
  `,
})
export class CatalogueEditLink {
  readonly kind = input<'items' | 'manufacturers' | 'series' | 'manufacturer_group'>('items');
  readonly inline = input(false);
  readonly identity = input.required<string>();
  private readonly auth = inject(AuthService);
  private readonly workspace = inject(WorkspaceScope);
  private readonly router = inject(Router);
  private readonly locale = inject(LOCALE_ID);
  protected readonly allowed = computed(
    () => !this.workspace.demo && !!this.auth.user()?.is_owner_admin,
  );
  readonly logoGroup = input('');

  protected accessibleLabel(): string {
    if (this.kind() === 'manufacturers')
      return $localize`:@@catalogueContextEditManufacturer:Edit manufacturer`;
    if (this.kind() === 'series') return $localize`:@@catalogueContextEditSeries:Edit series`;
    if (this.kind() === 'manufacturer_group')
      return $localize`:@@catalogueContextEditGroupLogo:Edit section logo`;
    return $localize`:@@catalogueEditCard:Edit Catalogue card`;
  }

  protected editorLink(): string[] {
    if (this.kind() === 'items') return ['/catalogue/manage/items', this.identity()];
    if (this.kind() === 'manufacturer_group') return ['/catalogue/logos'];
    return ['/catalogue/manage'];
  }

  protected queryParams() {
    const navigation = this.router.lastSuccessfulNavigation?.();
    const returnUrl = navigation?.finalUrl
      ? this.router.serializeUrl(navigation.finalUrl)
      : this.router.url || '/catalogue';
    if (this.kind() === 'manufacturer_group') {
      return {
        kind: this.kind(),
        target: this.identity(),
        locale_scope: this.locale.toLowerCase().startsWith('ru') ? 'ru' : 'en',
        returnTo: returnUrl,
      };
    }
    return {
      ...(this.kind() === 'items' ? { edit: '1' } : { kind: this.kind(), edit: this.identity() }),
      ...(this.logoGroup() ? { logoGroup: this.logoGroup() } : {}),
      return: returnUrl,
    };
  }
}
