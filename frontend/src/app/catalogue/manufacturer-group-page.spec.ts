import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, Subject, throwError } from 'rxjs';

import { routes } from '../app.routes';
import { ReleaseFeatures } from '../core/release-features';
import { AuthService } from '../core/auth.service';
import {
  CatalogueManufacturer,
  CatalogueManufacturerGroup,
  CatalogueManufacturerPage,
  CatalogueService,
} from '../core/catalogue.service';
import { CatalogueManufacturerGroupPage } from './manufacturer-group-page';

const group: CatalogueManufacturerGroup = {
  key: 'soviet-factory-models',
  name: 'Soviet factory models',
  display_name: 'Soviet Factory Models',
  description: 'Scale models from Soviet factories.',
  item_count: 45,
  manufacturer_count: 14,
  navigation_kind: 'manufacturer_children',
  logo_url: '/factory-group-logo.webp',
};

function manufacturer(index: number): CatalogueManufacturer {
  return {
    id: `maker-${index}`,
    name: `Factory ${index} full canonical name`,
    navigation_label: `Factory ${index}`,
    item_count: 10,
    logo_url: index === 0 ? '/maker-logo.webp' : null,
    created_at: '',
    updated_at: '',
  };
}

function manufacturers(page = 1): CatalogueManufacturerPage {
  return {
    items: Array.from({ length: page === 1 ? 12 : 2 }, (_, index) =>
      manufacturer((page - 1) * 12 + index),
    ),
    total: 14,
    page,
    page_size: 12,
  };
}

describe('CatalogueManufacturerGroupPage', () => {
  let fixture: ComponentFixture<CatalogueManufacturerGroupPage> | undefined;
  let query: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let listGroups: ReturnType<typeof vi.fn>;
  let listManufacturers: ReturnType<typeof vi.fn>;
  let listItems: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    query = new BehaviorSubject(convertToParamMap({}));
    listGroups = vi.fn(() =>
      of({ items: [{ key: 'another-group', item_count: 999 }, group], total: 2 }),
    );
    listManufacturers = vi.fn((_key: string, page: number) => of(manufacturers(page)));
    listItems = vi.fn();
    await TestBed.configureTestingModule({
      imports: [CatalogueManufacturerGroupPage],
      providers: [
        provideRouter([]),
        {
          provide: ReleaseFeatures,
          useValue: {
            personalCollectionsEnabled: true,
            exchangeEnabled: true,
            socialEnabled: true,
            legacyWorkspaceEnabled: true,
          },
        },
        { provide: AuthService, useValue: { user: signal(null) } },
        {
          provide: ActivatedRoute,
          useValue: {
            data: of({ sectionKey: group.key }),
            queryParamMap: query,
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            listManufacturerGroups: listGroups,
            listGroupManufacturers: listManufacturers,
            listItems,
            errorMessage: () => 'Unavailable',
          },
        },
      ],
    }).compileComponents();
    vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
  });

  afterEach(() => {
    fixture?.destroy();
    fixture = undefined;
    vi.restoreAllMocks();
  });

  async function create(): Promise<HTMLElement> {
    fixture = TestBed.createComponent(CatalogueManufacturerGroupPage);
    fixture.detectChanges();
    await fixture.whenStable();
    return fixture.nativeElement as HTMLElement;
  }

  it('loads real manufacturers without fetching models, renders short names and counts the group distinctly', async () => {
    const root = await create();
    expect(listGroups).toHaveBeenCalledOnce();
    expect(listManufacturers).toHaveBeenCalledExactlyOnceWith(group.key, 1, 12);
    expect(listItems).not.toHaveBeenCalled();
    const back = root.querySelector('.catalogue-breadcrumb a');
    expect(back?.textContent?.trim()).toBe('Back to catalogue');
    expect(back?.getAttribute('href')).toBe('/catalogue');
    expect(root.querySelector('h1')?.textContent).toBe(group.display_name);
    expect(root.querySelector('.taxonomy-description')?.textContent).toBe(group.description);
    expect(root.querySelector('.taxonomy-logo img')?.getAttribute('src')).toBe(group.logo_url);
    expect(root.querySelector('.taxonomy-title app-catalogue-edit-link a')).toBeNull();
    expect(root.querySelector('.section-count')?.textContent).toBe('In the Catalogue: 45 models');
    const cards = [...root.querySelectorAll('.manufacturer-grid a')];
    expect(cards).toHaveLength(12);
    expect(cards[0].getAttribute('href')).toBe(
      '/catalogue/manufacturers/maker-0?fromGroup=soviet-factory-models',
    );
    expect(cards[0].querySelector('strong')?.textContent).toBe('Factory 0');
    expect(cards[0].querySelector('img')?.getAttribute('src')).toBe('/maker-logo.webp');
    expect(cards[1].querySelector('img')).toBeNull();
    expect(root.textContent).not.toContain('full canonical name');
    expect(root.querySelector('.all-models-link')?.getAttribute('href')).toBe(
      '/catalogue/search?maker=soviet-factory-models',
    );
    expect(root.querySelector('app-catalogue-pagination')?.textContent).toContain('Page 1 of 2');
  });

  it('uses the requested manufacturer page while keeping model filters separate and preserving collection intent', async () => {
    query.next(
      convertToParamMap({
        page: '2',
        page_size: '500',
        q: 'a model filter',
        maker: 'another-group',
        addToCollection: 'collection-a',
      }),
    );
    const root = await create();
    expect(listManufacturers).toHaveBeenCalledExactlyOnceWith(group.key, 2, 12);
    const cards = [...root.querySelectorAll('.manufacturer-grid a')];
    expect(cards).toHaveLength(2);
    expect(cards[0].getAttribute('href')).toBe(
      '/catalogue/manufacturers/maker-12?fromGroup=soviet-factory-models&groupPage=2&addToCollection=collection-a',
    );
    expect(root.querySelector('.all-models-link')?.getAttribute('href')).toBe(
      '/catalogue/search?maker=soviet-factory-models&addToCollection=collection-a',
    );
    expect(listItems).not.toHaveBeenCalled();
    for (const invalid of ['-1', '1.5', 'not-a-page', '1e300']) {
      query.next(convertToParamMap({ page: invalid }));
      fixture!.detectChanges();
      expect(listManufacturers).toHaveBeenLastCalledWith(group.key, 1, 12);
    }
  });

  it('keeps the source group page and collection intent when creating a manufacturer', async () => {
    const auth = TestBed.inject(AuthService) as unknown as {
      user: { set(value: { id: string; is_owner_admin: boolean }): void };
    };
    auth.user.set({ id: 'owner', is_owner_admin: true });
    query.next(convertToParamMap({ page: '2', addToCollection: 'collection-a' }));
    const root = await create();
    const creation = root.querySelector<HTMLAnchorElement>('app-catalogue-section-actions a')!;
    const target = new URL(creation.getAttribute('href')!, 'https://example.test');
    expect(target.searchParams.get('kind')).toBe('manufacturers');
    expect(target.searchParams.get('return')).toBe(
      '/catalogue/sections/soviet-factory-models?page=2&addToCollection=collection-a',
    );
  });

  it('lets an owner edit the section logo in the current web release', async () => {
    Object.assign(TestBed.inject(ReleaseFeatures), { legacyWorkspaceEnabled: false });
    const auth = TestBed.inject(AuthService) as unknown as {
      user: { set(value: { id: string; is_owner_admin: boolean }): void };
    };
    auth.user.set({ id: 'owner', is_owner_admin: true });
    const root = await create();
    const edit = root.querySelector<HTMLAnchorElement>('.taxonomy-title app-catalogue-edit-link a');
    expect(edit?.getAttribute('aria-label')).toBe('Edit section logo');
    const target = new URL(edit!.getAttribute('href')!, 'https://example.test');
    expect(target.pathname).toBe('/catalogue/logos');
    expect(target.searchParams.get('kind')).toBe('manufacturer_group');
    expect(target.searchParams.get('target')).toBe(group.key);
    expect(target.searchParams.get('locale_scope')).toBe('en');
  });

  it('does not forward legacy collection query state from current-web group links', async () => {
    Object.assign(TestBed.inject(ReleaseFeatures), { personalCollectionsEnabled: false });
    query.next(
      convertToParamMap({ page: '2', addToCollection: 'legacy-collection', ownership: 'owned' }),
    );
    const root = await create();
    expect(root.querySelector('a[href*="addToCollection"]')).toBeNull();
    expect(root.querySelector('.manufacturer-grid a')?.getAttribute('href')).toBe(
      '/catalogue/manufacturers/maker-12?fromGroup=soviet-factory-models&groupPage=2',
    );
    expect(root.querySelector('.all-models-link')?.getAttribute('href')).toBe(
      '/catalogue/search?maker=soviet-factory-models',
    );
  });

  it('cancels stale page requests and does not replace newer metadata or cards with late responses', async () => {
    const first = new Subject<CatalogueManufacturerPage>();
    const second = new Subject<CatalogueManufacturerPage>();
    listManufacturers
      .mockReturnValueOnce(first.asObservable())
      .mockReturnValueOnce(second.asObservable());
    const root = await create();
    expect(root.querySelector('[role="status"]')).not.toBeNull();
    query.next(convertToParamMap({ page: '2' }));
    fixture!.detectChanges();
    expect(first.observed).toBe(false);
    second.next(manufacturers(2));
    second.complete();
    first.next(manufacturers(1));
    first.complete();
    fixture!.detectChanges();
    expect(root.querySelector('.manufacturer-grid a')?.getAttribute('href')).toBe(
      '/catalogue/manufacturers/maker-12?fromGroup=soviet-factory-models&groupPage=2',
    );
    expect(root.querySelector('[role="status"]')).toBeNull();
    expect(root.querySelector('app-catalogue-pagination')?.textContent).toContain('Page 2 of 2');
  });

  it('retries a failed request and keeps a genuine empty group usable through its model link', async () => {
    listManufacturers
      .mockReturnValueOnce(throwError(() => new Error('offline')))
      .mockReturnValueOnce(of({ items: [], total: 0, page: 1, page_size: 12 }));
    const root = await create();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain('Unavailable');
    expect(root.querySelector('.manufacturer-grid')).toBeNull();
    root.querySelector<HTMLButtonElement>('[role="alert"] button')!.click();
    fixture!.detectChanges();
    expect(listManufacturers).toHaveBeenCalledTimes(2);
    expect(root.querySelector('.empty')?.textContent).toContain(
      'No manufacturers are available yet',
    );
    expect(root.querySelector('.all-models-link')).not.toBeNull();
    expect(root.querySelector('[role="alert"]')).toBeNull();
  });

  it('does not present an arbitrary group name or children when the requested group is missing', async () => {
    listGroups.mockReturnValueOnce(of({ items: [], total: 0 }));
    const root = await create();
    expect(root.querySelector('[role="alert"]')?.textContent).toContain(
      'This catalogue group is unavailable',
    );
    expect(root.querySelector('.manufacturer-grid')).toBeNull();
    expect(root.querySelector('h1')).toBeNull();
  });

  it('focuses the manufacturer heading only after explicit pagination has rendered and respects history navigation', async () => {
    const root = await create();
    const pending = new Subject<CatalogueManufacturerPage>();
    listManufacturers.mockReturnValueOnce(pending.asObservable());
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const originalScroll = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'scrollIntoView');
    const scroll = vi.fn();
    Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', {
      configurable: true,
      value: scroll,
    });
    const focus = vi.spyOn(HTMLElement.prototype, 'focus');
    try {
      root.querySelector<HTMLButtonElement>('button[aria-label="Next"]')!.click();
      expect(navigate).toHaveBeenCalledWith([], {
        relativeTo: TestBed.inject(ActivatedRoute),
        queryParams: { page: 2 },
        queryParamsHandling: 'merge',
      });
      query.next(convertToParamMap({ page: '2' }));
      fixture!.detectChanges();
      expect(scroll).not.toHaveBeenCalled();
      pending.next(manufacturers(2));
      pending.complete();
      fixture!.detectChanges();
      await fixture!.whenStable();
      expect(document.activeElement).toBe(root.querySelector('#group-manufacturers-title'));
      expect(focus).toHaveBeenCalledExactlyOnceWith({ preventScroll: true });
      expect(scroll).toHaveBeenCalledExactlyOnceWith({ block: 'start', behavior: 'auto' });
      query.next(convertToParamMap({ page: '1' }));
      fixture!.detectChanges();
      await fixture!.whenStable();
      expect(focus).toHaveBeenCalledTimes(1);
      expect(scroll).toHaveBeenCalledTimes(1);
    } finally {
      focus.mockRestore();
      if (originalScroll)
        Object.defineProperty(HTMLElement.prototype, 'scrollIntoView', originalScroll);
      else Reflect.deleteProperty(HTMLElement.prototype, 'scrollIntoView');
    }
  });

  it('unsubscribes pending public requests when leaving the group page', async () => {
    const pending = new Subject<CatalogueManufacturerPage>();
    listManufacturers.mockReturnValueOnce(pending.asObservable());
    await create();
    fixture!.destroy();
    fixture = undefined;
    expect(pending.observed).toBe(false);
  });

  it('maps only the factory group to this page and preserves the original two model section routes', async () => {
    const factoryRoute = routes.find((route) => route.path === `catalogue/sections/${group.key}`);
    expect(await factoryRoute?.loadComponent?.()).toBe(CatalogueManufacturerGroupPage);
    for (const key of ['nash-avtoprom', 'saratov-lineage']) {
      const section = routes.find((route) => route.path === `catalogue/sections/${key}`);
      expect(await section?.loadComponent?.()).not.toBe(CatalogueManufacturerGroupPage);
    }
  });
});
