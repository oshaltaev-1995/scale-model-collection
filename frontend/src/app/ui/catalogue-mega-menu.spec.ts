import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';

import { CatalogueSeries } from '../core/catalogue.service';
import { CatalogueMegaMenu } from './catalogue-mega-menu';
import {
  CatalogueNavigationData,
  CatalogueNavigationService,
} from './catalogue-navigation.service';

const data: CatalogueNavigationData = {
  groups: [
    { key: 'deagostini', item_count: 40, landing_manufacturer_id: 'publisher' },
    { key: 'nash-avtoprom', item_count: 30, landing_manufacturer_id: 'nap' },
    { key: 'saratov-lineage', item_count: 20 },
  ],
  manufacturers: [
    { id: 'b', name: 'Beta', item_count: 2, series_count: 0 },
    { id: 'publisher', name: 'Publisher duplicate', item_count: 40, series_count: 10 },
    { id: 'a', name: 'Alpha', item_count: 3, series_count: 2 },
    { id: 'different-id', name: 'DeAgostini', item_count: 1, series_count: 0 },
    { id: 'empty', name: 'Do not invent models', item_count: 0 },
    { id: 'placeholder', name: 'Upcoming', item_count: 0, is_catalogue_placeholder: true },
  ],
};
function series(id: string, name: string): CatalogueSeries {
  return { id, name, manufacturer_id: 'a', created_at: '', updated_at: '' };
}

describe('CatalogueMegaMenu', () => {
  let fixture: ComponentFixture<CatalogueMegaMenu> | undefined;
  let menu: ReturnType<typeof vi.fn>;
  let loadSeries: ReturnType<typeof vi.fn>;
  let requests: Subject<CatalogueSeries[]>[];

  beforeEach(async () => {
    menu = vi.fn(() => of(data));
    requests = [];
    loadSeries = vi.fn(() => {
      const request = new Subject<CatalogueSeries[]>();
      requests.push(request);
      return request.asObservable();
    });
    await TestBed.configureTestingModule({
      imports: [CatalogueMegaMenu],
      providers: [
        provideRouter([]),
        { provide: CatalogueNavigationService, useValue: { menu, series: loadSeries } },
      ],
    }).compileComponents();
    vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
  });
  afterEach(() => {
    fixture?.destroy();
    fixture = undefined;
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  async function create(): Promise<HTMLElement> {
    fixture = TestBed.createComponent(CatalogueMegaMenu);
    fixture.detectChanges();
    await fixture.whenStable();
    return fixture.nativeElement as HTMLElement;
  }
  async function toggle(root: HTMLElement, key: string): Promise<HTMLButtonElement> {
    const button = root.querySelector<HTMLButtonElement>(`button[data-section-key="${key}"]`)!;
    button.click();
    fixture!.detectChanges();
    await fixture!.whenStable();
    return button;
  }

  it('renders only real alphabetized sections, deduplicates exact group landing IDs and never eagerly loads series', async () => {
    const root = await create();
    expect(root.querySelector('#mila-catalogue-menu')?.getAttribute('aria-label')).toBe(
      'Catalogue',
    );
    const names = [...root.querySelectorAll('.manufacturer-list > li > a')].map((link) =>
      link.textContent?.trim().replace(/\s+/gu, ' '),
    );
    expect(names).toEqual([
      'Alpha',
      'Beta',
      'DeAgostini',
      'DeAgostini',
      'Nash Avtoprom (NAP)',
      'Saratov line',
      'Upcoming Coming soon',
    ]);
    expect(root.textContent).not.toContain('Publisher duplicate');
    expect(root.textContent).not.toContain('Do not invent models');
    expect(root.querySelector('a[href="/catalogue/manufacturers/different-id"]')).not.toBeNull();
    expect(root.querySelector('a[href="/catalogue/manufacturers/publisher"]')).not.toBeNull();
    expect(root.querySelector('a[href="/catalogue/sections/nash-avtoprom"]')).not.toBeNull();
    expect(root.querySelector('a[href="/catalogue/sections/saratov-lineage"]')).not.toBeNull();
    expect(root.querySelector('button[data-section-key="manufacturer:b"]')).toBeNull();
    expect(menu).toHaveBeenCalledOnce();
    expect(loadSeries).not.toHaveBeenCalled();
  });

  it('loads one selected scope, renders its series links, and dismisses on actual navigation links', async () => {
    const root = await create();
    const dismiss = vi.fn();
    fixture!.componentInstance.dismissed.subscribe(dismiss);
    const button = await toggle(root, 'manufacturer:a');
    expect(loadSeries).toHaveBeenCalledExactlyOnceWith({ kind: 'manufacturer', id: 'a' });
    expect(button.getAttribute('aria-expanded')).toBe('true');
    expect(root.querySelector('#catalogue-menu-series')?.textContent).toContain('Loading series');
    expect(dismiss).not.toHaveBeenCalled();
    requests[0].next([series('z', 'Zulu series'), series('f', 'First series')]);
    requests[0].complete();
    fixture!.detectChanges();
    expect(
      [...root.querySelectorAll('.series-list a')].map((link) => link.textContent?.trim()),
    ).toEqual(['First series', 'Zulu series']);
    expect(root.querySelector('.all-selected-models')?.getAttribute('href')).toBe(
      '/catalogue/manufacturers/a',
    );
    root.querySelector<HTMLAnchorElement>('.series-list a[href="/catalogue/series/f"]')!.click();
    expect(dismiss).toHaveBeenCalledOnce();
  });

  it('preserves the special group scope, its direct route and a stable chevron after a true empty response', async () => {
    const root = await create();
    const button = await toggle(root, 'group:saratov-lineage');
    expect(loadSeries).toHaveBeenCalledExactlyOnceWith({
      kind: 'group',
      key: 'saratov-lineage',
      landingManufacturerId: undefined,
    });
    requests[0].next([]);
    requests[0].complete();
    fixture!.detectChanges();
    expect(root.querySelector('#catalogue-menu-series')?.textContent).toContain('No series');
    expect(root.querySelector('.all-selected-models')?.getAttribute('href')).toBe(
      '/catalogue/sections/saratov-lineage',
    );
    expect(button.isConnected).toBe(true);
    expect(button.getAttribute('aria-expanded')).toBe('true');
  });

  it('cancels the previous scope and ignores its late results when another manufacturer is selected', async () => {
    const root = await create();
    await toggle(root, 'manufacturer:a');
    await toggle(root, 'group:deagostini');
    expect(loadSeries).toHaveBeenLastCalledWith({
      kind: 'group',
      key: 'deagostini',
      landingManufacturerId: 'publisher',
    });
    requests[0].next([series('old', 'Wrong old scope')]);
    requests[1].next([series('right', 'Right current scope')]);
    requests[1].complete();
    fixture!.detectChanges();
    expect(root.querySelector('.series-list')?.textContent).toContain('Right current scope');
    expect(root.textContent).not.toContain('Wrong old scope');
  });

  it('retries failed menu and selected-series requests without inventing content', async () => {
    menu.mockReturnValueOnce(throwError(() => new Error('unavailable')));
    const root = await create();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain(
      'Catalogue navigation is unavailable',
    );
    expect(root.querySelector('.manufacturer-list')).toBeNull();
    root.querySelector<HTMLButtonElement>('[role="alert"] button')!.click();
    fixture!.detectChanges();
    expect(menu).toHaveBeenCalledTimes(2);
    await toggle(root, 'manufacturer:a');
    requests[0].error(new Error('series unavailable'));
    fixture!.detectChanges();
    expect(root.querySelector('.series-panel [role="alert"]')?.textContent).toContain(
      'Series are unavailable',
    );
    root.querySelector<HTMLButtonElement>('.series-panel [role="alert"] button')!.click();
    requests[1].next([series('retry', 'Real retry series')]);
    requests[1].complete();
    fixture!.detectChanges();
    expect(root.querySelector('.series-list')?.textContent).toContain('Real retry series');
  });

  it('reveals the focused mobile level and restores its exact disclosure when going back', async () => {
    vi.stubGlobal('matchMedia', () => ({ matches: true }));
    const previous = Object.getOwnPropertyDescriptor(HTMLButtonElement.prototype, 'scrollIntoView');
    const scroll = vi.fn();
    Object.defineProperty(HTMLButtonElement.prototype, 'scrollIntoView', {
      configurable: true,
      value: scroll,
    });
    try {
      const root = await create();
      const button = await toggle(root, 'manufacturer:a');
      const back = root.querySelector<HTMLButtonElement>('.back-to-manufacturers')!;
      expect(document.activeElement).toBe(back);
      expect(scroll).toHaveBeenCalledExactlyOnceWith({ block: 'nearest' });
      expect(scroll.mock.contexts[0]).toBe(back);
      back.click();
      fixture!.detectChanges();
      await fixture!.whenStable();
      expect(root.querySelector('.series-panel')).toBeNull();
      expect(document.activeElement).toBe(button);
      expect(scroll).toHaveBeenCalledTimes(2);
      expect(scroll.mock.contexts[1]).toBe(button);
      requests[0].next([series('late', 'Late abandoned level')]);
      fixture!.detectChanges();
      expect(root.textContent).not.toContain('Late abandoned level');
    } finally {
      if (previous) Object.defineProperty(HTMLButtonElement.prototype, 'scrollIntoView', previous);
      else Reflect.deleteProperty(HTMLButtonElement.prototype, 'scrollIntoView');
    }
  });

  it('keeps global all-manufacturer and all-model links available and dismisses through them', async () => {
    const root = await create();
    const dismiss = vi.fn();
    fixture!.componentInstance.dismissed.subscribe(dismiss);
    expect(root.querySelector('.catalogue-menu-top a[href="/catalogue"]')).not.toBeNull();
    root
      .querySelector<HTMLAnchorElement>('.catalogue-menu-top a[href="/catalogue/search"]')!
      .click();
    expect(dismiss).toHaveBeenCalledOnce();
  });
});
