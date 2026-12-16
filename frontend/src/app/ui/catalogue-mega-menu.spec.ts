import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';

import { CatalogueSeries } from '../core/catalogue.service';
import { CatalogueMegaMenu } from './catalogue-mega-menu';
import {
  CatalogueNavigationData,
  CatalogueNavigationService,
  NavigationManufacturer,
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
    { id: 'nap', name: 'Legacy NAP container', item_count: 30, series_count: 1 },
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
  let loadManufacturers: ReturnType<typeof vi.fn>;
  let requests: Subject<CatalogueSeries[]>[];
  let manufacturerRequests: Subject<NavigationManufacturer[]>[];

  beforeEach(async () => {
    menu = vi.fn(() => of(data));
    requests = [];
    manufacturerRequests = [];
    loadSeries = vi.fn(() => {
      const request = new Subject<CatalogueSeries[]>();
      requests.push(request);
      return request.asObservable();
    });
    loadManufacturers = vi.fn(() => {
      const request = new Subject<NavigationManufacturer[]>();
      manufacturerRequests.push(request);
      return request.asObservable();
    });
    await TestBed.configureTestingModule({
      imports: [CatalogueMegaMenu],
      providers: [
        provideRouter([]),
        {
          provide: CatalogueNavigationService,
          useValue: { menu, series: loadSeries, manufacturers: loadManufacturers },
        },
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
    expect(loadManufacturers).not.toHaveBeenCalled();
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
      '/catalogue/manufacturers/a#maker-series-title',
    );
    root.querySelector<HTMLAnchorElement>('.series-list a[href="/catalogue/series/f"]')!.click();
    expect(dismiss).toHaveBeenCalledOnce();
  });

  it('links legacy model-only groups directly without offering an empty series level', async () => {
    const root = await create();
    expect(root.querySelector('button[data-section-key="group:saratov-lineage"]')).toBeNull();
    expect(root.querySelector('button[data-section-key="group:nash-avtoprom"]')).toBeNull();
    expect(root.querySelector('a[href="/catalogue/sections/saratov-lineage"]')).not.toBeNull();
    expect(root.querySelector('a[href="/catalogue/sections/nash-avtoprom"]')).not.toBeNull();
    // Older APIs can still expose the real series count through the group's landing maker.
    expect(root.querySelector('button[data-section-key="group:deagostini"]')).not.toBeNull();
    expect(root.querySelector('#catalogue-menu-series')).toBeNull();
    expect(loadSeries).not.toHaveBeenCalled();
  });

  it('respects explicit zero real series and localized navigation labels without changing maker routes', async () => {
    menu.mockReturnValueOnce(
      of({
        groups: data.groups.map((group) => ({ ...group, series_count: 0 })),
        manufacturers: [
          ...data.manufacturers,
          {
            id: 'kyiv',
            public_slug: 'kyiv-toy-factory',
            name: 'Kyiv Toy Factory named after Vatutin',
            display_name: 'Kyiv Toy Factory named after Vatutin',
            navigation_label: 'Kyiv Toy Factory',
            item_count: 1,
            series_count: 0,
          },
          { id: 'remakes', name: 'Soviet Remakes', item_count: 54, series_count: 0 },
        ],
      }),
    );
    const root = await create();
    expect(root.querySelector('button[data-section-key="group:deagostini"]')).toBeNull();
    expect(root.querySelector('button[data-section-key="manufacturer:a"]')).not.toBeNull();
    expect(root.querySelector('button[data-section-key="manufacturer:remakes"]')).toBeNull();
    const kyiv = root.querySelector('a[href="/catalogue/manufacturers/kyiv-toy-factory"]');
    expect(kyiv?.textContent?.trim()).toBe('Kyiv Toy Factory');
    expect(root.textContent).not.toContain('named after Vatutin');
    expect(root.querySelector('a[href="/catalogue/manufacturers/remakes"]')).not.toBeNull();
  });

  function withFactoryGroup(): CatalogueNavigationData {
    return {
      ...data,
      groups: [
        ...data.groups,
        {
          key: 'soviet-factory-models',
          display_name: 'Soviet factory models',
          item_count: 7,
          navigation_kind: 'manufacturer_children',
          manufacturer_count: 2,
          series_count: 0,
        },
      ],
    };
  }

  it('opens a manufacturer group lazily, links model-only children directly and returns through real series levels', async () => {
    vi.stubGlobal('matchMedia', () => ({ matches: true }));
    menu.mockReturnValueOnce(of(withFactoryGroup()));
    const root = await create();
    expect(loadManufacturers).not.toHaveBeenCalled();
    const groupButton = await toggle(root, 'group:soviet-factory-models');
    expect(loadManufacturers).toHaveBeenCalledExactlyOnceWith('soviet-factory-models');
    expect(loadSeries).not.toHaveBeenCalled();
    expect(root.querySelector('.series-panel [role="status"]')?.textContent).toContain(
      'Loading manufacturers',
    );
    expect(root.querySelector('.all-selected-models')?.getAttribute('href')).toBe(
      '/catalogue/sections/soviet-factory-models#group-manufacturers-title',
    );
    expect(
      root.querySelector('a[href="/catalogue/sections/soviet-factory-models"]'),
    ).not.toBeNull();
    const children = [data.manufacturers[0], data.manufacturers.find((row) => row.id === 'a')!];
    manufacturerRequests[0].next(children);
    manufacturerRequests[0].complete();
    fixture!.detectChanges();
    await fixture!.whenStable();
    expect(
      [...root.querySelectorAll('.child-manufacturer-list a')].map((link) =>
        link.textContent?.trim(),
      ),
    ).toEqual(['Beta', 'Alpha']);
    expect(root.querySelector('.child-manufacturer-list a')?.getAttribute('href')).toBe(
      '/catalogue/manufacturers/b',
    );
    expect(
      root.querySelector('.child-manufacturer-list button[data-section-key="manufacturer:b"]'),
    ).toBeNull();
    const originalRootAlpha = root.querySelector('button[data-section-key="manufacturer:a"]');
    await toggle(root.querySelector<HTMLElement>('.series-panel')!, 'manufacturer:a');
    expect(loadSeries).toHaveBeenCalledExactlyOnceWith({ kind: 'manufacturer', id: 'a' });
    expect(groupButton.getAttribute('aria-expanded')).toBe('true');
    expect(root.querySelector('.back-to-manufacturers')?.textContent?.trim()).toBe(
      'Back to Soviet factory models',
    );
    expect(root.querySelector('.all-selected-models')?.getAttribute('href')).toBe(
      '/catalogue/manufacturers/a#maker-series-title',
    );
    requests[0].next([series('factory-series', 'A real product line')]);
    requests[0].complete();
    fixture!.detectChanges();
    expect(root.querySelector('.series-list a')?.getAttribute('href')).toBe(
      '/catalogue/series/factory-series',
    );
    root.querySelector<HTMLButtonElement>('.back-to-manufacturers')!.click();
    manufacturerRequests[1].next(children);
    manufacturerRequests[1].complete();
    fixture!.detectChanges();
    await fixture!.whenStable();
    const restoredChild = root.querySelector(
      '.child-manufacturer-list button[data-section-key="manufacturer:a"]',
    );
    expect(document.activeElement).toBe(restoredChild);
    expect(document.activeElement).not.toBe(originalRootAlpha);
    root.querySelector<HTMLButtonElement>('.back-to-manufacturers')!.click();
    fixture!.detectChanges();
    await fixture!.whenStable();
    expect(root.querySelector('.series-panel')).toBeNull();
    expect(document.activeElement).toBe(groupButton);
  });

  it('cancels a pending manufacturer group when switching to another real series scope', async () => {
    menu.mockReturnValueOnce(of(withFactoryGroup()));
    const root = await create();
    await toggle(root, 'group:soviet-factory-models');
    await toggle(root, 'manufacturer:a');
    expect(manufacturerRequests[0].observed).toBe(false);
    manufacturerRequests[0].next([{ id: 'wrong', name: 'Stale factory', item_count: 1 }]);
    requests[0].next([series('right', 'Current series')]);
    requests[0].complete();
    fixture!.detectChanges();
    expect(root.textContent).not.toContain('Stale factory');
    expect(root.querySelector('.series-list')?.textContent).toContain('Current series');
  });

  it('retries manufacturer group failures and reports an empty group without a misleading series label', async () => {
    menu.mockReturnValueOnce(of(withFactoryGroup()));
    const root = await create();
    await toggle(root, 'group:soviet-factory-models');
    manufacturerRequests[0].error(new Error('unavailable'));
    fixture!.detectChanges();
    expect(root.querySelector('.series-panel [role="alert"]')?.textContent).toContain(
      'Manufacturers are unavailable',
    );
    root.querySelector<HTMLButtonElement>('.series-panel [role="alert"] button')!.click();
    manufacturerRequests[1].next([]);
    manufacturerRequests[1].complete();
    fixture!.detectChanges();
    expect(loadManufacturers).toHaveBeenCalledTimes(2);
    expect(root.querySelector('.series-panel')?.textContent).toContain(
      'No manufacturers are available yet',
    );
    expect(root.querySelector('.series-panel')?.textContent).not.toContain('No series');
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

  it('shows manufacturers without redundant global shortcuts and names the selected series level', async () => {
    const root = await create();
    expect(root.querySelector('.catalogue-menu-top h2')?.textContent?.trim()).toBe('Manufacturers');
    expect(root.querySelector('.catalogue-menu-top a')).toBeNull();
    await toggle(root, 'manufacturer:a');
    const overview = root.querySelector<HTMLAnchorElement>('.all-selected-models')!;
    expect(overview.textContent?.trim()).toBe('All series');
    expect(overview.getAttribute('href')).toBe('/catalogue/manufacturers/a#maker-series-title');
    const dismiss = vi.fn();
    fixture!.componentInstance.dismissed.subscribe(dismiss);
    overview.click();
    expect(dismiss).toHaveBeenCalledOnce();
  });
});
