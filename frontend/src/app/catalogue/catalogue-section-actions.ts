import { Component, computed, inject, input } from '@angular/core';
import { RouterLink } from '@angular/router';

import { AuthService } from '../core/auth.service';
import { WorkspaceScope } from '../core/workspace-scope';

@Component({
  selector: 'app-catalogue-section-actions',
  imports: [RouterLink],
  host: { '[style.display]': 'allowed() ? null : "none"' },
  styleUrl: './catalogue-section-actions.scss',
  template: `
    @if (allowed()) {
      <a
        [routerLink]="action() === 'model' ? '/catalogue/manage/items/new' : '/catalogue/manage'"
        [queryParams]="creationQuery()"
      >
        <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
          <path
            d="M12 5v14M5 12h14"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
          />
        </svg>
        @switch (action()) {
          @case ('manufacturer') {
            <span i18n="@@catalogueContextCreateManufacturer">Create a manufacturer</span>
          }
          @case ('series') {
            <span i18n="@@catalogueContextCreateSeries">Create a series</span>
          }
          @default {
            <span i18n="@@catalogueContextAddModel">Add a model</span>
          }
        }
      </a>
    }
  `,
})
export class CatalogueSectionActions {
  readonly action = input<'model' | 'series' | 'manufacturer'>('model');
  readonly manufacturerId = input('');
  readonly seriesId = input('');
  readonly groupKey = input('');
  readonly returnUrl = input.required<string>();
  private readonly auth = inject(AuthService);
  private readonly workspace = inject(WorkspaceScope);
  protected readonly allowed = computed(
    () => !this.workspace.demo && !!this.auth.user()?.is_owner_admin,
  );

  protected creationQuery() {
    const context = { return: this.returnUrl() };
    if (this.action() === 'manufacturer') return { ...context, kind: 'manufacturers', create: '1' };
    if (this.action() === 'series')
      return {
        ...context,
        kind: 'series',
        create: '1',
        manufacturer: this.manufacturerId() || null,
      };
    return {
      ...context,
      manufacturer: this.manufacturerId() || null,
      series: this.seriesId() || null,
      group: this.groupKey() || null,
    };
  }
}
