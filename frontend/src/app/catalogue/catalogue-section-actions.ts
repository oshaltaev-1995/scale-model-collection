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
            [queryParams]="{
              kind: 'series',
              create: '1',
              manufacturer: manufacturerId(),
              return: returnUrl(),
            }"
            i18n="@@catalogueContextCreateSeries"
            >Create a series</a
          >
          <a
            routerLink="/catalogue/manage"
            [queryParams]="{ kind: 'manufacturers', edit: manufacturerId(), return: returnUrl() }"
            i18n="@@catalogueContextEditManufacturer"
            >Edit manufacturer</a
          >
        }
      }
      @if (seriesId()) {
        <a
          routerLink="/catalogue/manage"
          [queryParams]="{ kind: 'series', edit: seriesId(), return: returnUrl() }"
          i18n="@@catalogueContextEditSeries"
          >Edit series</a
        >
      }
    </div>
  `,
  styles: `
    :host {
      display: block;
      margin-block-start: 28px;
    }
    .section-actions {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 12px;
    }
    a {
      display: inline-flex;
      min-height: 48px;
      align-items: center;
      justify-content: center;
      border: 1px solid #f5efe8;
      border-radius: 999px;
      padding: 11px 22px;
      color: #f5efe8;
      background: transparent;
      font:
        500 16px/1.4 'IBM Plex Sans Variable',
        'IBM Plex Sans',
        sans-serif;
      text-align: center;
      text-decoration: none;
    }
    a:first-child {
      background: #f5efe8;
      color: #243447;
    }
    a:hover {
      border-color: #f17b7f;
      background: #f17b7f;
      color: #192431;
      text-decoration: none;
    }
    a:focus-visible {
      outline: 2px solid #f5efe8;
      outline-offset: 4px;
    }
    @media (width <= 540px) {
      a {
        width: 100%;
      }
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
