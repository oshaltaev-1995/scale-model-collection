import {
  afterNextRender,
  Component,
  computed,
  ElementRef,
  inject,
  LOCALE_ID,
  effect,
  input,
  signal,
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { CataloguePreview } from '../ui/catalogue-preview';
import { CatalogueImageActions } from '../ui/catalogue-image-actions';
import { PhotoViewer } from '../ui/photo-viewer';
import { catalogueShelfQuery } from './catalogue-shelf-query';

@Component({
  selector: 'app-niva-set',
  imports: [RouterLink, CataloguePreview, CatalogueImageActions, PhotoViewer],
  template: `
    <section aria-labelledby="skif-title">
      <div class="set-image" [appCataloguePreview]="image()">
        <img [src]="image().url" width="900" height="600" [alt]="description()" />
        <app-catalogue-image-actions [expanded]="viewerOpen()" (zoomed)="viewerOpen.set(true)" />
      </div>
      @if (viewerOpen()) {
        <app-photo-viewer
          class="catalogue-image-viewer"
          [images]="viewerImages()"
          (closed)="viewerOpen.set(false)"
        />
      }
      <div class="picker">
        <h2 id="skif-title">
          {{ ru ? '«Нива» и «Скиф-М»' : 'Niva and Skif-M' }}
        </h2>
        <p>
          {{
            ru
              ? 'В коробке с артикулом 167Д лежали и автомобиль, и прицеп.'
              : 'The box marked 167D held both the car and the trailer.'
          }}
        </p>
        @for (group of groups; track group.label) {
          <fieldset>
            <legend>
              {{ group.label }}
              <span>{{ label(group.value(), group.value === trailer) }}</span>
            </legend>
            <div>
              @for (key of group.keys; track key) {
                <button
                  type="button"
                  [attr.aria-label]="label(key, group.value === trailer)"
                  [attr.aria-pressed]="group.value() === key"
                  (click)="choose(key, group.value === trailer)"
                >
                  <span [style.background-color]="colours[key]![2]"></span>
                </button>
              }
            </div>
          </fieldset>
        }
        <a
          class="other"
          fragment="skif"
          [queryParams]="comparisonQuery()"
          [routerLink]="['/catalogue/items', other()]"
          >{{
            ru
              ? isCar()
                ? 'К прицепу «Скиф-М»'
                : 'К «Ниве» А20'
              : isCar()
                ? 'View the Skif-M trailer'
                : 'View the A20 Niva'
          }}
          →</a
        >
      </div>
    </section>
  `,
  styles: [
    `
      :host {
        display: block;
        scroll-margin-top: 118px;
        width: min(calc(100% - 180px), 1260px);
        margin: 24px auto 0;
        background: #f5efe8;
        box-sizing: border-box;
        padding: 28px;
        border: 1px solid #d3d6da;
        border-radius: 16px;
        color: #243447;
      }
      section {
        display: grid;
        grid-template-columns: minmax(0, 1.35fr) minmax(386px, 1fr);
        align-items: center;
        gap: clamp(22px, 3vw, 48px);
      }
      .set-image,
      img {
        display: block;
        width: 100%;
        height: auto;
        border-radius: 16px;
      }
      .set-image {
        position: relative;
        background: #f3ead8;
      }
      .picker {
        min-width: 0;
      }
      h2,
      p,
      legend {
        color: #243447;
      }
      h2 {
        margin: 0 0 12px;
        font-size: clamp(25px, 2.1vw, 32px);
        line-height: 1.16;
      }
      p,
      legend,
      .other {
        line-height: 1.5;
        font-size: 16px;
      }
      p {
        margin: 0 0 14px;
      }
      fieldset {
        margin: 0 0 8px;
        padding: 0;
        border: none;
        min-width: 0;
      }
      legend,
      .other {
        font-weight: 700;
        padding: 0;
      }
      legend span {
        color: #516077;
        font-weight: 400;
        margin-left: 10px;
      }
      fieldset div {
        display: flex;
        flex-wrap: wrap;
        margin: 4px -5px 0;
      }
      button {
        box-sizing: border-box;
        padding: 5px;
        width: 44px;
        height: 44px;
        background: transparent;
        border: none;
        cursor: pointer;
        display: grid;
        place-items: center;
        border-radius: 50%;
      }
      button span {
        display: block;
        width: 30px;
        height: 30px;
        border-radius: 50%;
        border: 1px solid #24344744;
        box-sizing: border-box;
      }
      button[aria-pressed='true'] span {
        outline: 2px solid #243447;
        outline-offset: 3px;
      }
      button:hover span {
        border-color: #243447;
      }
      button:focus-visible {
        outline: 2px solid #ab373b;
        outline-offset: 1px;
      }
      .hint {
        color: #526378;
        font-size: 14px;
        min-height: 3em;
        margin: 8px 0 0;
      }
      .other {
        display: inline-flex;
        align-items: center;
        min-height: 44px;
        text-decoration: none;
        color: #ab373b;
      }
      .other:hover {
        text-decoration: underline;
      }
      @media (max-width: 1024px) {
        :host {
          width: calc(100% - 64px);
        }
      }
      @media (max-width: 900px) {
        section {
          grid-template-columns: 1fr;
          gap: 18px;
        }
        :host {
          margin-top: 20px;
          scroll-margin-top: 90px;
        }
      }
      @media (max-width: 650px) {
        :host {
          width: calc(100% - 40px);
          padding: 18px;
        }
      }
      @media (max-width: 468px) {
        fieldset div {
          display: grid;
          grid-template-columns: repeat(5, minmax(0, 48px));
          gap: 0 6px;
        }
        fieldset button {
          max-width: 100%;
        }
        legend span {
          margin-left: 4px;
        }
        .hint {
          min-height: 4.5em;
        }
      }
    `,
  ],
})
export class NivaSet {
  protected readonly ru = inject(LOCALE_ID).startsWith('ru');
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly query = toSignal(this.route.queryParamMap, {
    initialValue: this.route.snapshot.queryParamMap,
  });
  private readonly shelf = catalogueShelfQuery(this.route);
  readonly paintId = input.required<string>();
  private readonly paired: Record<string, string> = {
    'b8cae1d1-81e5-5ce0-aa7b-7321b92d50a9': 'yr',
    'e4aa4c3e-61b0-515e-ac6a-827bd7a5dab7': 'rr',
    '2e1dd790-ed07-5fd3-a949-eef173875d92': 'gg',
    'b5581cb9-daef-5996-9623-4571b188d941': 'lb',
    'cbece2b5-02c4-5def-b7d4-c024271d9ae4': 's',
    'c2cca04e-8a3b-5f5a-8375-b4875f88d230': 'e',
    'e7abd5c3-b07c-5339-a7ac-3122ecad3e0a': 'sr',
    'a28480b0-4a1d-5bd4-b2e0-c90326d42a83': 'er',
    '5d29f666-209e-564c-8265-413343897f5c': 'l',
    'ffa17909-8245-55bc-8cb0-67594f293fb2': 'w',
    'd3df9e7c-f806-58c4-bd21-32940aa27437': 'r',
    'fb280d54-3817-549a-80fe-805a6ea310fb': 'b',
    '074ff531-02b2-5028-9395-63c21baba944': 'y',
    'c16c6397-b2e8-53ea-aeba-a9d70c5b4530': 'i',
    'f55a439c-a412-51d7-8f59-8fe1d858e534': 'g',
  };
  readonly isCar = input.required<boolean>();
  protected readonly other = computed(() =>
    this.isCar() ? '3a597ae5-7e35-457c-b7c8-d28bab814b80' : 'bda9fc22-47f8-46c2-b592-976b3276321a',
  );
  protected readonly colours: Record<string, [string, string, string]> = {
    y: ['Жёлтый', 'Yellow', '#e5c554'],
    r: ['Красный', 'Red', '#ab3b38'],
    b: ['Синий', 'Blue', '#305195'],
    g: ['Травяной', 'Grass green', '#527f58'],
    s: ['Зелёный', 'Green', '#009A72'],
    e: ['Ярко-жёлтый', 'Golden yellow', '#ffb500'],
    l: ['Голубой', 'Light blue', '#88afc4'],
    w: ['Белый', 'White', '#fff'],
    i: ['Слоновая кость', 'Ivory', '#f1e6ca'],
  };
  protected readonly label = (key: string, t = false) =>
    t && key === 'g' ? (this.ru ? 'Зелёный' : 'Green') : this.colours[key]![this.ru ? 0 : 1];
  private readonly car = signal('e');
  protected readonly trailer = signal('r');
  protected readonly groups = [
    {
      label: this.ru ? 'Кузов' : 'Body',
      keys: [...'yerbsgliw'],
      value: this.car,
    },
    {
      label: this.ru ? 'Прицеп' : 'Trailer',
      keys: [...'yerbg'],
      value: this.trailer,
    },
  ];
  private readonly pair = computed(() => this.car() + this.trailer());
  protected readonly comparisonQuery = computed(() => ({ ...this.shelf(), pair: this.pair() }));
  protected choose(key: string, trailer: boolean): void {
    const current = this.pair();
    const pair = trailer ? current[0] + key : key + current[1];
    if (pair === current) return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { pair },
      queryParamsHandling: 'merge',
      preserveFragment: true,
      replaceUrl: true,
    });
  }
  protected readonly viewerOpen = signal(false);
  protected readonly image = computed(() => ({
    content_kind: 'prototype_illustration' as const,
    url: 'assets/saratov/sets/card/' + this.pair() + '.webp',
    zoom_url: 'assets/saratov/sets/zoom/' + this.pair() + '.webp',
  }));
  protected readonly viewerImages = computed(() => [
    {
      id: this.pair(),
      src: this.image().zoom_url,
      alt: this.description(),
    },
  ]);
  protected readonly description = computed(() =>
    this.groups
      .map((g) => g.label + ' · ' + this.label(g.value(), g.value === this.trailer))
      .join(', '),
  );
  protected readonly illustrated = computed(() =>
    ['er', 'sr', 'yy', 'rr', 'bb', 'gg', 'lb'].includes(this.pair()),
  );
  constructor() {
    effect(() => {
      const requested = this.query().get('pair');
      const paint = this.paired[this.paintId()];
      const pair = requested && /^[yerbsgliw][yerbg]$/.test(requested) ? requested : paint || 'er';
      this.car.set(pair.charAt(0));
      this.trailer.set(pair.charAt(1) || 'r');
    });
    const el = inject(ElementRef<HTMLElement>);
    if (this.route.snapshot.fragment === 'skif')
      afterNextRender(() => el.nativeElement.scrollIntoView({ block: 'start' }));
  }
}
