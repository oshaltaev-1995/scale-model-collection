import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of } from 'rxjs';
import { AuthService } from '../core/auth.service';
import { CatalogueService } from '../core/catalogue.service';
import { CollectionService } from '../core/collection.service';
import { TransferService } from '../core/transfer.service';
import { MOBILE_WORKSPACE } from '../mobile/mobile-mode';
import { PHONE_QUERY } from '../ui/phone-layout';
import { WishlistPage } from '../wishlist/wishlist-page';
import { ShelfManufacturer } from './shelf-manufacturer';
import { ShelfPage } from './shelf-page';

describe('Phone tiles on the personal pages', () => {
  afterEach(() => {
    TestBed.resetTestingModule();
    vi.unstubAllGlobals();
  });

  function setup(mobile: boolean) {
    const media = new EventTarget();
    vi.stubGlobal('matchMedia', (q: string) =>
      Object.assign(q === PHONE_QUERY ? media : new EventTarget(), { matches: q === PHONE_QUERY }),
    );
    const resize = (matches: boolean) =>
      media.dispatchEvent(Object.assign(new Event('change'), { matches }));
    const rows = Array.from({ length: 51 }, (_, n) => ({
      id: 'copy-' + n,
      name: 'Model ' + n,
      catalogue_item_id: 'cat-' + n,
      manufacturer: 'Maker ' + n,
      manufacturer_id: 'maker-' + n,
      state: 'active',
      catalogue_section_key: n === 0 ? 'saratov-lineage' : null,
    }));
    const slice = (page: number, size: number) => ({
      page,
      page_size: size,
      items: rows.slice((page - 1) * size, page * size),
      total: rows.length,
    });
    const api = {
      shelf: vi.fn((page: number, size: number) => of(slice(page, size))),
      listWishlist: vi.fn(({ page, page_size }: { page: number; page_size: number }) =>
        of(slice(page, page_size)),
      ),
      listItems: vi.fn(({ page, pageSize }: { page: number; pageSize: number }) =>
        of(slice(page, pageSize)),
      ),
      dismissWishlist: vi.fn(() => of({})),
    };
    const params = new BehaviorSubject(convertToParamMap({}));
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: MOBILE_WORKSPACE, useValue: mobile },
        {
          provide: ActivatedRoute,
          useValue: { queryParamMap: params, snapshot: { queryParamMap: params.value } },
        },
        { provide: CollectionService, useValue: api },
        { provide: CatalogueService, useValue: api },
        { provide: AuthService, useValue: { user: signal({ id: 'owner' }) } },
        { provide: TransferService, useValue: {} },
      ],
    });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    return { api, params, navigate, resize };
  }

  it.each([false, true])(
    'pairs models across makers and keeps list pagination independent (offline %s)',
    (mobile) => {
      const { api, params, navigate, resize } = setup(mobile);
      const fixture = TestBed.createComponent(ShelfPage);
      const root: HTMLElement = fixture.nativeElement;
      fixture.detectChanges();
      expect(api.shelf).toHaveBeenCalledExactlyOnceWith(
        1,
        10,
        'collection',
        expect.any(Object),
        true,
      );
      expect(root.querySelectorAll('ul.phone-tiles')).toHaveLength(1);
      expect(root.querySelectorAll('.phone-tiles .model')).toHaveLength(10);
      expect(root.querySelector('.tile-maker a')?.getAttribute('href')).toBe(
        '/catalogue/sections/saratov-lineage',
      );
      expect(root.querySelector('li:nth-child(2) .tile-maker a')?.getAttribute('href')).toBe(
        '/catalogue/manufacturers/maker-1',
      );
      expect(root.querySelector('app-catalogue-pagination')?.textContent).toContain('6');
      params.next(convertToParamMap({ page: 6, section: 'duplicates' }));
      fixture.detectChanges();
      expect(root.querySelectorAll('.model')).toHaveLength(1);
      expect(root.querySelector('.model')?.getAttribute('href')).toContain(
        'copy-50?section=duplicates&page=6',
      );
      resize(true);
      fixture.detectChanges();
      expect(api.shelf).toHaveBeenCalledTimes(2);
      root.querySelector<HTMLButtonElement>('.switch button:last-child')!.click();
      expect(navigate).toHaveBeenLastCalledWith(
        [],
        expect.objectContaining({ queryParams: { view: 'list', page: 2 } }),
      );
      params.next(convertToParamMap({ page: 2, section: 'duplicates', view: 'list' }));
      fixture.detectChanges();
      expect(api.shelf).toHaveBeenLastCalledWith(2, 48, 'duplicates', expect.any(Object), true);
      expect(root.querySelectorAll('ul.list .model')).toHaveLength(3);
      params.next(convertToParamMap({ section: 'archive' }));
      fixture.detectChanges();
      expect(root.querySelectorAll('.phone-tiles .model')).toHaveLength(10);
      resize(false);
      fixture.detectChanges();
      expect(api.shelf).toHaveBeenLastCalledWith(1, 48, 'archive', expect.any(Object), true);
      expect(root.querySelectorAll('.model')).toHaveLength(48);
      expect(root.querySelectorAll('.phone-tiles')).toHaveLength(0);
    },
  );

  it('uses the same page size for the catalogue inside the shelf and refetches only on a breakpoint change', () => {
    const { api, resize } = setup(false);
    const fixture = TestBed.createComponent(ShelfPage);
    const root: HTMLElement = fixture.nativeElement;
    fixture.detectChanges();
    root.querySelector<HTMLInputElement>('input[type=search]')!.scrollIntoView = vi.fn();
    root.querySelector<HTMLButtonElement>('.shelf-hero button.light')!.click();
    fixture.detectChanges();
    expect(api.listItems).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({ pageSize: 10, page: 1 }),
    );
    expect(root.querySelectorAll('app-catalogue-card')).toHaveLength(10);
    resize(false);
    fixture.detectChanges();
    expect(api.listItems).toHaveBeenLastCalledWith(
      expect.objectContaining({ pageSize: 24, page: 1 }),
    );
    expect(root.querySelectorAll('app-catalogue-card')).toHaveLength(24);
  });

  it('fits the maker picker between native bars and follows the visible area when rotating', () => {
    setup(true);
    const fixture = TestBed.createComponent(ShelfManufacturer);
    fixture.componentRef.setInput('options', [{ label: 'Maker', value: 'name:Maker' }]);
    fixture.componentRef.setInput('value', '');
    fixture.detectChanges();
    const host: HTMLElement = fixture.nativeElement;
    const trigger = host.querySelector<HTMLButtonElement>('.trigger')!;
    const bar = document.createElement('header');
    bar.className = 'phone-bar';
    const tabs = document.createElement('nav');
    tabs.className = 'phone-tabs';
    host.append(bar, tabs);
    const viewport = Object.assign(new EventTarget(), { height: 375, offsetTop: 0 });
    vi.stubGlobal('visualViewport', viewport);
    bar.getBoundingClientRect = () => new DOMRect(0, 0, 667, 46);
    tabs.getBoundingClientRect = () => new DOMRect(0, viewport.height - 68, 667, 68);
    trigger.getBoundingClientRect = () => new DOMRect(0, 165, 216, 44);
    trigger.click();
    fixture.detectChanges();
    const panel = host.querySelector<HTMLElement>('#shelf-maker-popup')!;
    expect(panel.style.top).toBe('-113px');
    expect(panel.style.maxHeight).toBe('249px');
    viewport.height = 667;
    viewport.dispatchEvent(new Event('resize'));
    fixture.detectChanges();
    expect(panel.style.top).toBe('');
    expect(panel.style.maxHeight).toBe('372px');
    trigger.getBoundingClientRect = () => new DOMRect(0, 355, 216, 44);
    window.dispatchEvent(new Event('scroll'));
    fixture.detectChanges();
    expect(panel.classList.contains('above')).toBe(true);
    expect(panel.style.maxHeight).toBe('291px');
    tabs.getBoundingClientRect = () => new DOMRect();
    viewport.height = 220;
    viewport.offsetTop = 200;
    viewport.dispatchEvent(new Event('resize'));
    fixture.detectChanges();
    expect(panel.style.top).toBe('-149px');
    expect(panel.style.maxHeight).toBe('208px');
  });

  it('keeps the active favourite available during confirmation and resizes on closing', () => {
    const { api, resize } = setup(true);
    const fixture = TestBed.createComponent(WishlistPage);
    const root: HTMLElement = fixture.nativeElement;
    fixture.detectChanges();
    expect(api.listWishlist).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({ page: 1, page_size: 10 }),
    );
    expect(root.querySelectorAll('.wishlist-card')).toHaveLength(10);
    const last = [
      ...root.querySelectorAll<HTMLButtonElement>('app-catalogue-pagination button'),
    ].find((button) => button.textContent?.trim() === '6')!;
    last.click();
    fixture.detectChanges();
    expect(root.querySelectorAll('.wishlist-card')).toHaveLength(1);
    root.querySelector<HTMLButtonElement>('.favourite-toggle')!.click();
    fixture.detectChanges();
    resize(false);
    fixture.detectChanges();
    expect(root.querySelector('.removal-model-name')?.textContent).toContain('Model 50');
    expect(api.listWishlist).toHaveBeenCalledTimes(2);
    root.querySelector<HTMLButtonElement>('.dialog .danger')!.click();
    fixture.detectChanges();
    expect(api.dismissWishlist).toHaveBeenCalledExactlyOnceWith('copy-50');
    expect(api.listWishlist).toHaveBeenCalledTimes(3);
    expect(api.listWishlist).toHaveBeenLastCalledWith(
      expect.objectContaining({ page: 5, page_size: 12 }),
    );
  });
});
