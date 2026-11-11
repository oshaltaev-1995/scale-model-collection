import { Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';

@Component({
  selector: 'app-catalogue-section-actions',
  imports: [RouterLink],
  template: `
    <div class="section-actions">
      <a
        routerLink="/catalogue/manage/items/new"
        [queryParams]="{
          manufacturer: manufacturerId() || null,
          series: seriesId() || null,
          group: groupKey() || null,
          return: returnUrl(),
        }"
        i18n="@@catalogueContextAddModel"
        >Add a model</a
      >
      @if (manufacturerId() && !seriesId() && !groupKey()) {
        @if (manufacturerPage()) {
          <a
            routerLink="/catalogue/manage"
            [queryParams]="{ kind: 'series', create: '1', manufacturer: manufacturerId() }"
            i18n="@@catalogueContextCreateSeries"
            >Create a series</a
          >
          <a
            routerLink="/catalogue/manage"
            [queryParams]="{ kind: 'manufacturers', edit: manufacturerId() }"
            i18n="@@catalogueContextEditManufacturer"
            >Edit manufacturer</a
          >
        }
      }
      @if (seriesId()) {
        <a
          routerLink="/catalogue/manage"
          [queryParams]="{ kind: 'series', edit: seriesId() }"
          i18n="@@catalogueContextEditSeries"
          >Edit series</a
        >
      }
    </div>
  `,
  styles: `
    :host {
      display: block;
      margin-block-start: var(--ov-space-3);
    }
    .section-actions {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      gap: var(--ov-space-2) var(--ov-space-4);
    }
  `,
})
export class CatalogueSectionActions {
  readonly manufacturerId = input('');
  readonly seriesId = input('');
  readonly groupKey = input('');
  readonly manufacturerPage = input(false);
  readonly returnUrl = input.required<string>();
}
