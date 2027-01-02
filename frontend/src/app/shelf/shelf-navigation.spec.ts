import { Location } from '@angular/common';
import { provideLocationMocks } from '@angular/common/testing';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { of, Subject } from 'rxjs';
import { appConfig } from '../app.config';
import { pendingChangesGuard } from '../app.routes';
import { AuthService } from '../core/auth.service';
import { CatalogueItemPage, CatalogueService } from '../core/catalogue.service';
import { CollectionService } from '../core/collection.service';
import { TransferService } from '../core/transfer.service';
import { MOBILE_WORKSPACE } from '../mobile/mobile-mode';
import { ShelfPage } from './shelf-page';
import { ShelfModelPage } from './shelf-model-page';

@Component({ template: '' })
class SectionPage {}

it('returns to Duplicates after cancelling Back once and confirming the next Back', async () => {
  TestBed.configureTestingModule({
    providers: [
      ...appConfig.providers,
      provideLocationMocks(),
      { provide: AuthService, useValue: { user: () => ({ default_collection_id: 'main' }) } },
      { provide: CollectionService, useValue: {} },
    ],
  });
  const router = TestBed.inject(Router);
  const location = TestBed.inject(Location);
  router.resetConfig([
    { path: 'collections', component: SectionPage },
    { path: 'collections/new', component: ShelfModelPage, canDeactivate: [pendingChangesGuard] },
  ]);
  router.setUpLocationChangeListener();
  const harness = await RouterTestingHarness.create('/collections');
  const source = '/collections?section=duplicates&view=list';
  const editor = '/collections/new?section=duplicates&view=list';
  await harness.navigateByUrl(source);
  await harness.navigateByUrl(editor);
  const root = harness.routeNativeElement!;
  const name = root.querySelector<HTMLInputElement>('#shelf-name')!;
  name.value = 'Draft';
  name.dispatchEvent(new Event('input'));
  harness.detectChanges();

  const back = async (choice: string) => {
    location.back();
    await vi.waitFor(() => {
      harness.detectChanges();
      expect(root.querySelector('.editor-leave-dialog')).toBeTruthy();
    });
    root.querySelector<HTMLButtonElement>('.editor-leave-actions ' + choice)!.click();
    harness.detectChanges();
  };
  await back('.primary');
  await vi.waitFor(() => expect(location.path()).toBe(editor));
  expect(harness.routeNativeElement!.querySelector<HTMLInputElement>('#shelf-name')!.value).toBe(
    'Draft',
  );
  await back('.danger-outline');
  await vi.waitFor(() => expect(router.url).toBe(source));
  expect(location.path()).toBe(source);
});

it.each([
  { tab: 'collection', url: '/collections', compact: false },
  {
    tab: 'collection',
    url: '/collections?q=GAZ&view=list&page=2&manufacturer=Agat&sort=article#models',
    compact: true,
  },
  { tab: 'duplicates', url: '/collections?section=duplicates&q=GAZ&page=2', compact: false },
  { tab: 'archive', url: '/collections?section=archive&view=list', compact: true },
  { tab: 'trash', url: '/collections?section=archive&q=GAZ&view=list', compact: false },
])(
  'returns from catalogue results via the $tab tab (compact $compact)',
  async ({ tab, url, compact }) => {
    const request = new Subject<CatalogueItemPage>();
    const catalogue = { listItems: vi.fn(() => request) };
    const shelf = vi.fn(() => of({ items: [{ id: 'my-copy', name: 'GAZ-24' }], total: 60 }));
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'collections', component: ShelfPage }]),
        provideLocationMocks(),
        { provide: MOBILE_WORKSPACE, useValue: compact },
        { provide: CollectionService, useValue: { shelf } },
        { provide: CatalogueService, useValue: catalogue },
        { provide: TransferService, useValue: {} },
      ],
    });
    const harness = await RouterTestingHarness.create(url);
    const root = harness.routeNativeElement!;
    const settle = async () => {
      harness.detectChanges();
      await harness.fixture.whenStable();
      harness.detectChanges();
    };
    await settle();
    const search = root.querySelector<HTMLInputElement>('input[type=search]')!;
    if (compact) {
      search.value = 'Draft';
      search.dispatchEvent(new Event('input'));
      await settle();
    }
    const privateQuery = search.value;
    root.querySelector<HTMLButtonElement>('.search-scopes button:last-child')!.click();
    await settle();
    search.value = 'RAF';
    search.dispatchEvent(new Event('input'));
    search.form!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    await settle();
    expect(catalogue.listItems).toHaveBeenLastCalledWith(expect.objectContaining({ q: 'RAF' }));
    expect(root.querySelector('app-shelf-catalogue')).not.toBeNull();

    // Trash has no catalogue scope of its own. Its tab is reachable from any other shelf.
    const trash = tab === 'trash';
    const link = root.querySelector<HTMLAnchorElement>(
      trash ? '.tabs [href*="section=trash"]' : '.tabs [aria-current]',
    )!;
    // Opening the link in another tab must leave this search intact.
    const modified = new MouseEvent('click', { bubbles: true, cancelable: true, metaKey: true });
    modified.preventDefault();
    link.dispatchEvent(modified);
    await settle();
    expect(request.observed).toBe(true);
    link.click();
    await settle();
    expect(request.observed).toBe(false);
    expect(root.querySelector('app-shelf-catalogue')).toBeNull();
    expect(root.querySelector('.shelf-hero')?.getAttribute('data-section')).toBe(tab);
    expect(search.value).toBe(trash ? '' : privateQuery);
    expect(TestBed.inject(Router).url).toBe(trash ? '/collections?section=trash&view=list' : url);
    expect(shelf).toHaveBeenCalledTimes(trash ? 2 : 1);
    if (trash) expect(root.querySelector('app-shelf-trash')).not.toBeNull();
    else expect(root.querySelector('.model')?.textContent).toContain('GAZ-24');
  },
);
