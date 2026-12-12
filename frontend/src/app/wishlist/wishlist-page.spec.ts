import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Observable, of, Subject, throwError } from 'rxjs';
import { CollectionService, WishlistItem, WishlistPageResult } from '../core/collection.service';
import { WishlistPage } from './wishlist-page';

const linked: WishlistItem = {
  id: 'wishlist-linked',
  name: 'Saved catalogue model',
  manufacturer: 'Maker',
  model_number: null,
  article_number: 'A12',
  series: 'Series',
  scale: '1:43',
  desired_variant: null,
  desired_condition: null,
  maximum_price: null,
  currency: null,
  priority: 'normal',
  notes: null,
  target_collection_id: null,
  catalogue_item_id: 'catalogue-a',
  state: 'active',
  fulfilled_at: null,
  fulfilled_collection_item_id: null,
  dismissed_at: null,
  created_at: '2026-08-28T10:00:00Z',
  updated_at: '2026-08-28T10:00:00Z',
  catalogue_preview: {
    issue_number: '42',
    image: {
      media_id: 'image-a',
      url: '/old.webp',
      url_expires_at: '2020-01-01T00:00:00Z',
      media_type: 'image/webp',
      width: 1536,
      height: 1024,
      view_type: null,
      content_kind: 'prototype_illustration',
      prototype_granularity: 'exact_modification',
      alt_text: 'Published illustration',
      attribution_required: true,
      public_attribution: 'Required credit',
    },
  },
};
const manual: WishlistItem = {
  ...linked,
  id: 'manual-private',
  name: 'Manual private record',
  catalogue_item_id: null,
  catalogue_preview: null,
};
const query = { state: 'active', catalogue_only: true, page: 1, page_size: 12 };
const result = (
  items: WishlistItem[] = [linked],
  page = 1,
  total = items.length,
): WishlistPageResult => ({ items, page, page_size: 12, total });
interface Harness {
  load(): void;
  goToPage(page: number): void;
  page(): number;
  pageCount(): number;
  total(): number;
  items(): WishlistItem[];
  removing(): WishlistItem | null;
  requestRemoval(item: WishlistItem): void;
  confirmRemoval(): void;
}
describe('WishlistPage active catalogue Favourites', () => {
  let fixture: ComponentFixture<WishlistPage>;
  let page: Harness;
  let root: HTMLElement;
  let api: {
    listWishlist: ReturnType<typeof vi.fn>;
    dismissWishlist: ReturnType<typeof vi.fn>;
    deleteWishlist: ReturnType<typeof vi.fn>;
    createWishlist: ReturnType<typeof vi.fn>;
    listCollections: ReturnType<typeof vi.fn>;
    addCatalogueWishlist: ReturnType<typeof vi.fn>;
  };
  beforeEach(async () => {
    api = {
      listWishlist: vi.fn((): Observable<WishlistPageResult> => of(result())),
      dismissWishlist: vi.fn(() => of({ ...linked, state: 'dismissed' })),
      deleteWishlist: vi.fn(),
      createWishlist: vi.fn(),
      listCollections: vi.fn(),
      addCatalogueWishlist: vi.fn(),
    };
    await TestBed.configureTestingModule({
      imports: [WishlistPage],
      providers: [provideRouter([]), { provide: CollectionService, useValue: api }],
    }).compileComponents();
    fixture = TestBed.createComponent(WishlistPage);
    page = fixture.componentInstance as unknown as Harness;
    root = fixture.nativeElement;
  });
  const render = (value = result()) => {
    api.listWishlist.mockReturnValueOnce(of(value));
    fixture.detectChanges();
  };
  const heart = () => root.querySelector<HTMLButtonElement>('.favourite-toggle')!;
  const open = () => {
    heart().focus();
    heart().click();
    fixture.detectChanges();
  };
  const confirm = () => root.querySelector<HTMLButtonElement>('.dialog .danger')!;

  it('uses the server catalogue-only count and shows no manual-management interface or mutations', () => {
    render(result([linked, manual, { ...linked, id: 'dismissed', state: 'dismissed' }], 1, 18));
    expect(api.listWishlist).toHaveBeenCalledExactlyOnceWith(query);
    expect(root.querySelectorAll('.wishlist-card')).toHaveLength(1);
    expect(root.querySelector('.saved-count')?.textContent).toContain('(18)');
    expect(root.textContent).not.toContain(manual.name);
    expect(root.querySelector('details')).toBeNull();
    expect(root.textContent).not.toMatch(/Manage Favourites|Add wanted model|Manual entries/);
    expect(api.listCollections).not.toHaveBeenCalled();
    expect(api.createWishlist).not.toHaveBeenCalled();
    expect(api.deleteWishlist).not.toHaveBeenCalled();
  });
  it('keeps real links, intrinsic illustration size, attribution and a square SVG heart', () => {
    render();
    expect(root.querySelector('.card-open-link')?.getAttribute('href')).toBe(
      '/catalogue/items/catalogue-a',
    );
    expect(root.querySelector('img')?.getAttribute('width')).toBe('1536');
    expect(root.querySelector('img')?.getAttribute('height')).toBe('1024');
    expect(root.querySelector('.card-metadata')?.textContent).toContain('1:43 · #42');
    expect(root.textContent).toContain('Required credit');
    const svg = heart().querySelector('svg')!;
    expect(svg.getAttribute('viewBox')).toBe('0 0 24 24');
    expect(svg.getAttribute('width')).toBe(svg.getAttribute('height'));
    expect(heart().getAttribute('aria-haspopup')).toBe('dialog');
  });
  it('opens confirmation without mutation; Cancel preserves data and returns focus to the heart', () => {
    render();
    const originalHeart = heart();
    open();
    expect(root.querySelector('[role="dialog"]')?.textContent).toContain(linked.name);
    expect(api.dismissWishlist).not.toHaveBeenCalled();
    root.querySelector<HTMLButtonElement>('[data-dialog-initial-focus]')!.click();
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(document.activeElement).toBe(originalHeart);
    expect(page.items()).toEqual([linked]);
    expect(page.total()).toBe(1);
    expect(api.dismissWishlist).not.toHaveBeenCalled();
  });
  it('allows Escape before confirmation without removing the record', () => {
    render();
    open();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(api.dismissWishlist).not.toHaveBeenCalled();
  });
  it('dismisses the Wishlist UUID only after confirmation and refreshes the filtered total', async () => {
    render();
    open();
    api.listWishlist.mockReturnValueOnce(of(result([], 1, 0)));
    confirm().click();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(api.dismissWishlist).toHaveBeenCalledExactlyOnceWith(linked.id);
    expect(api.deleteWishlist).not.toHaveBeenCalled();
    expect(api.addCatalogueWishlist).not.toHaveBeenCalled();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(root.querySelectorAll('.wishlist-card')).toHaveLength(0);
    expect(page.total()).toBe(0);
    expect(api.listWishlist).toHaveBeenLastCalledWith(query);
  });
  it('prevents duplicate confirmation/Escape while pending and keeps a failed removal retryable', () => {
    render();
    const pending = new Subject<WishlistItem>();
    api.dismissWishlist.mockReturnValueOnce(pending);
    open();
    confirm().click();
    page.confirmRemoval();
    fixture.detectChanges();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    fixture.detectChanges();
    expect(api.dismissWishlist).toHaveBeenCalledTimes(1);
    expect(confirm().disabled).toBe(false);
    expect(confirm().getAttribute('aria-disabled')).toBe('true');
    const tab = new KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true });
    confirm().dispatchEvent(tab);
    expect(tab.defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(confirm());
    expect(root.querySelector('[role="dialog"]')).not.toBeNull();
    expect(page.total()).toBe(1);
    pending.error(new Error('offline'));
    fixture.detectChanges();
    expect(root.querySelector('.dialog [role="alert"]')?.textContent).toContain('Could not remove');
    expect(page.items()).toEqual([linked]);
    expect(confirm().disabled).toBe(false);
  });
  it('does not send a removal for a manual or nonvisible record', () => {
    render();
    page.requestRemoval(manual);
    page.confirmRemoval();
    expect(page.removing()).toBeNull();
    expect(api.dismissWishlist).not.toHaveBeenCalled();
  });
  it('focuses the second-page heading only after the actual response has rendered', async () => {
    render(result([linked], 1, 18));
    const heading = root.querySelector<HTMLElement>('#saved-models-title')!;
    const focus = vi.spyOn(heading, 'focus');
    heading.scrollIntoView = vi.fn();
    const pending = new Subject<WishlistPageResult>();
    api.listWishlist.mockReturnValueOnce(pending);
    page.goToPage(2);
    fixture.detectChanges();
    expect(api.listWishlist).toHaveBeenLastCalledWith({ ...query, page: 2 });
    expect(focus).not.toHaveBeenCalled();
    expect(page.pageCount()).toBe(2);
    pending.next(result([{ ...linked, id: 'page-two' }], 2, 18));
    pending.complete();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(page.items()[0].id).toBe('page-two');
    expect(focus).toHaveBeenCalledExactlyOnceWith({ preventScroll: true });
    expect(heading.scrollIntoView).toHaveBeenCalledExactlyOnceWith({
      block: 'start',
      behavior: 'auto',
    });
  });
  it('does not focus the heading on initial load', async () => {
    const pending = new Subject<WishlistPageResult>();
    api.listWishlist.mockReturnValueOnce(pending);
    fixture.detectChanges();
    const focus = vi.spyOn(root.querySelector<HTMLElement>('#saved-models-title')!, 'focus');
    pending.next(result());
    pending.complete();
    fixture.detectChanges();
    await fixture.whenStable();
    expect(focus).not.toHaveBeenCalled();
  });
  it('returns to the last filtered server page when dismissal empties the former final page', () => {
    render(result([linked], 1, 13));
    api.listWishlist.mockReturnValueOnce(of(result([linked], 2, 13)));
    page.goToPage(2);
    fixture.detectChanges();
    open();
    api.listWishlist
      .mockReturnValueOnce(of(result([], 2, 12)))
      .mockReturnValueOnce(of(result([{ ...linked, id: 'remaining' }], 1, 12)));
    confirm().click();
    fixture.detectChanges();
    expect(page.page()).toBe(1);
    expect(page.pageCount()).toBe(1);
    expect(page.total()).toBe(12);
    expect(page.items()[0].id).toBe('remaining');
  });
  it('cancels stale page responses and keeps failure separate from the empty state', () => {
    render(result([linked], 1, 30));
    const old = new Subject<WishlistPageResult>();
    const current = new Subject<WishlistPageResult>();
    api.listWishlist.mockReturnValueOnce(old).mockReturnValueOnce(current);
    page.goToPage(2);
    page.goToPage(3);
    expect(old.observed).toBe(false);
    old.next(result([linked], 2, 30));
    expect(page.items()).toEqual([]);
    current.error(new Error('offline'));
    fixture.detectChanges();
    expect(root.textContent).toContain('Could not load Favourites');
    expect(root.textContent).not.toContain('No Favourites items in this view');
    expect(root.textContent).toContain('Retry');
  });
  it('renews only the filtered page and keeps an unconfirmed replacement link as a placeholder', () => {
    render();
    const pending = new Subject<WishlistPageResult>();
    api.listWishlist.mockReturnValueOnce(pending);
    root.querySelector('img')!.dispatchEvent(new Event('error'));
    expect(api.listWishlist).toHaveBeenLastCalledWith(query);
    pending.next(result([{ ...linked, catalogue_item_id: 'different-model' }]));
    pending.complete();
    fixture.detectChanges();
    expect(root.querySelector('.card-image > img')).toBeNull();
    expect(root.querySelector('app-catalogue-media-placeholder')).not.toBeNull();
    expect(api.listWishlist).toHaveBeenCalledTimes(2);
    expect(root.querySelector('.card-open-link')?.getAttribute('href')).toBe(
      '/catalogue/items/catalogue-a',
    );
  });
  it('unsubscribes pending removal when the route is destroyed', () => {
    render();
    const pending = new Subject<WishlistItem>();
    api.dismissWishlist.mockReturnValueOnce(pending);
    open();
    confirm().click();
    expect(pending.observed).toBe(true);
    fixture.destroy();
    expect(pending.observed).toBe(false);
    pending.next({ ...linked, state: 'dismissed' });
    expect(api.listWishlist).toHaveBeenCalledTimes(1);
  });
  it('retries list errors with only the intended visible-list filters', () => {
    api.listWishlist.mockReturnValueOnce(throwError(() => new Error('offline')));
    fixture.detectChanges();
    expect(root.querySelector('[role="alert"]')).not.toBeNull();
    api.listWishlist.mockReturnValueOnce(of(result()));
    root.querySelector<HTMLButtonElement>('.alert button')!.click();
    fixture.detectChanges();
    expect(api.listWishlist).toHaveBeenLastCalledWith(query);
    expect(root.querySelectorAll('.wishlist-card')).toHaveLength(1);
  });
});
