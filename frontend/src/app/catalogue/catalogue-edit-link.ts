import { Component, computed, inject, input, LOCALE_ID } from '@angular/core';
import { Router, RouterLink } from '@angular/router';

import { AuthService } from '../core/auth.service';
import { canAdministerSite } from '../core/catalogue-access';

@Component({
  selector: 'app-catalogue-edit-link',
  imports: [RouterLink],
  host: {
    '[class.inline]': 'inline()',
    '[class.tile]': '!inline() && kind() !== "items"',
  },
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
  styleUrl: './catalogue-edit-link.scss',
})
export class CatalogueEditLink {
  readonly kind = input<'items' | 'manufacturers' | 'series' | 'manufacturer_group' | 'grouping'>(
    'items',
  );
  readonly inline = input(false);
  readonly identity = input.required<string>();
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly locale = inject(LOCALE_ID);
  protected readonly allowed = computed(() => canAdministerSite(this.auth.user()));
  readonly logoGroup = input('');

  protected accessibleLabel(): string {
    if (this.kind() === 'manufacturers')
      return $localize`:@@catalogueContextEditManufacturer:Edit manufacturer`;
    if (this.kind() === 'grouping') return $localize`:@@catalogueContextEditGrouping:Edit grouping`;
    if (this.kind() === 'series') return $localize`:@@catalogueContextEditSeries:Edit series`;
    if (this.kind() === 'manufacturer_group')
      return $localize`:@@catalogueContextEditGroupLogo:Edit section logo`;
    return $localize`:@@catalogueEditCard:Edit Catalogue card`;
  }

  protected editorLink(): string[] {
    if (this.kind() === 'items') return ['/catalogue/manage/items', this.identity()];
    if (this.kind() === 'grouping') return ['/admin/catalogue-groupings'];
    if (this.kind() === 'manufacturer_group') return ['/catalogue/logos'];
    return ['/catalogue/manage'];
  }

  protected queryParams() {
    const navigation = this.router.lastSuccessfulNavigation?.();
    const returnUrl = navigation?.finalUrl
      ? this.router.serializeUrl(navigation.finalUrl)
      : this.router.url || '/catalogue';
    if (this.kind() === 'grouping') return { edit: this.identity(), return: returnUrl };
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
