import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, Subject, throwError } from 'rxjs';
import { AuthService } from '../core/auth.service';
import {
  CatalogueItemPage,
  CatalogueItemReference,
  CatalogueService,
} from '../core/catalogue.service';
import { CollectionService } from '../core/collection.service';
import { TransferService } from '../core/transfer.service';
import { MOBILE_WORKSPACE } from '../mobile/mobile-mode';
import { GarageAction } from './garage-action';
import { ShelfPage } from './shelf-page';

const item = {
  id: 'cat',
  name: 'РАФ-2203',
  manufacturer: { name: 'Агат' },
} as CatalogueItemReference;
const session = { id: 'user', default_collection_id: 'main' };

describe('Catalogue search on My collection', () => {
  function setup(compact = false) {
    const params = new BehaviorSubject(
      convertToParamMap({
        q: 'РАФ',
        manufacturer: 'Агат',
        sort: 'article',
        view: 'list',
        page: '2',
      }),
    );
    const api = {
      shelf: vi.fn(() =>
        of({
          items: [{ id: 'mine', name: 'Мой РАФ', manufacturer: 'Агат' }],
          total: 2500,
          manufacturers: ['Агат', 'Саратовская линия', 'constructor'],
          has_missing_manufacturer: true,
          manufacturer_counts: { Агат: 2500, 'Саратовская линия': 500, '': 12 },
        }),
      ),
      createPersonalModel: vi.fn(() => of({ id: 'new-copy' })),
    };
    const catalogue = {
      listOwnedCopies: vi.fn(() => of({ items: [], has_more: false })),
      listItems: vi.fn<CatalogueService['listItems']>((query) => {
        const page = query?.page ?? 1;
        const pageSize = query?.pageSize ?? 24;
        const length = Math.min(pageSize, 2500 - (page - 1) * pageSize);
        const items = Array.from({ length }, (_, i) => ({
          ...item,
          id: 'cat-' + ((page - 1) * pageSize + i),
        }));
        return of({ items, page, total: 2500, page_size: pageSize });
      }),
    };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: MOBILE_WORKSPACE, useValue: compact },
        {
          provide: ActivatedRoute,
          useValue: { queryParamMap: params, snapshot: { queryParamMap: params.value } },
        },
        { provide: CollectionService, useValue: api },
        { provide: CatalogueService, useValue: catalogue },
        { provide: AuthService, useValue: { user: signal(session) } },
        { provide: TransferService, useValue: {} },
      ],
    });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const fixture = TestBed.createComponent(ShelfPage);
    const root: HTMLElement = fixture.nativeElement;
    const settle = async () => {
      fixture.detectChanges();
      await fixture.whenStable();
      fixture.detectChanges();
    };
    fixture.detectChanges();
    const search = root.querySelector<HTMLInputElement>('input[type=search]')!;
    search.scrollIntoView = vi.fn();
    const type = (value: string) => {
      search.value = value;
      search.dispatchEvent(new Event('input'));
    };
    const open = async () => {
      root.querySelector<HTMLButtonElement>('.shelf-hero button.light')!.click();
      await settle();
    };
    const submit = async (term: string) => {
      type(term);
      search.form!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
      await settle();
    };
    return { api, catalogue, navigate, root, settle, search, type, open, submit, params };
  }

  it('uses the entire shelf for quick counts, searches locally and starts a new maker on page one', async () => {
    const { root, settle, navigate, api } = setup();
    await settle();
    const trigger = root.querySelector<HTMLButtonElement>('app-shelf-manufacturer .trigger')!;
    expect(root.querySelector('.maker small')?.textContent).toBe('(2,500)');
    expect(root.querySelector('app-searchable-picker')).toBeNull();
    expect(root.querySelector('.search-scopes button')?.textContent).toContain('In my collection');
    trigger.click();
    await settle();
    const panel = root.querySelector<HTMLElement>('#shelf-maker-popup')!;
    expect(trigger.getAttribute('aria-expanded')).toBe('true');
    expect([...panel.querySelectorAll('small')].map((e) => e.textContent)).toEqual([
      '3,012',
      '2,500',
      '500',
      '0',
      '12',
    ]);
    expect(panel.querySelector('[aria-pressed=true] span')?.textContent).toBe('Агат');
    const field = panel.querySelector('input')!;
    const key = (node: Element, key: string) =>
      node.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
    expect(document.activeElement).toBe(field);
    key(field, 'ArrowDown');
    expect(document.activeElement).toBe(panel.querySelector('button'));
    key(document.activeElement!, 'ArrowUp');
    expect(document.activeElement).toBe(field);
    field.value = 'нИчЕгО';
    field.dispatchEvent(new Event('input'));
    await settle();
    expect(panel.querySelector('[role=status]')?.textContent).toBe('No matches');
    key(field, 'Enter');
    expect(navigate).not.toHaveBeenCalled();
    field.value = ' сАРаТоВ ';
    field.dispatchEvent(new Event('input'));
    await settle();
    expect(panel.querySelectorAll('button')).toHaveLength(1);
    expect(api.shelf).toHaveBeenCalledTimes(1);
    key(field, 'Enter');
    await settle();
    expect(root.querySelector('#shelf-maker-popup')).toBeNull();
    expect(document.activeElement).toBe(trigger);
    expect(navigate).toHaveBeenCalledWith(
      [],
      expect.objectContaining({
        queryParams: {
          q: 'РАФ',
          view: 'list',
          sort: 'article',
          manufacturer: 'Саратовская линия',
          missing_manufacturer: null,
          section: null,
        },
      }),
    );
  });
  it('retains the compact maker control without expanding search and keeps the original trash picker', async () => {
    const { root, settle, params, navigate, open } = setup();
    params.next(convertToParamMap({ section: 'duplicates', manufacturer: 'Агат' }));
    await settle();
    const trigger = root.querySelector<HTMLButtonElement>('app-shelf-manufacturer .trigger')!;
    expect(root.querySelector('.search-scopes button')?.textContent).toContain('In duplicates');
    expect(root.querySelector('details')?.open).toBe(false);
    trigger.click();
    await settle();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    await settle();
    expect(trigger.getAttribute('aria-expanded')).toBe('false');
    expect(document.activeElement).toBe(trigger);
    expect(navigate).not.toHaveBeenCalled();
    trigger.click();
    await settle();
    root.dispatchEvent(new FocusEvent('focusin', { bubbles: true }));
    await settle();
    root.querySelector<HTMLButtonElement>('#shelf-maker-popup button:last-child')!.click();
    expect(navigate).toHaveBeenCalledWith(
      [],
      expect.objectContaining({
        queryParams: expect.objectContaining({
          section: 'duplicates',
          manufacturer: null,
          missing_manufacturer: 1,
        }),
      }),
    );
    params.next(convertToParamMap({ section: 'duplicates', missing_manufacturer: '1' }));
    await settle();
    expect(root.querySelector('details')?.open).toBe(false);
    expect(trigger.textContent).toContain('Manufacturer not specified');
    trigger.click();
    await settle();
    root.querySelector<HTMLButtonElement>('#shelf-maker-popup button')!.click();
    expect(navigate).toHaveBeenLastCalledWith(
      [],
      expect.objectContaining({
        queryParams: expect.objectContaining({
          section: 'duplicates',
          manufacturer: null,
          missing_manufacturer: null,
        }),
      }),
    );
    params.next(convertToParamMap({ section: 'archive' }));
    await settle();
    expect(root.querySelector('.search-scopes button')?.textContent).toContain('In the archive');
    await open();
    expect(root.querySelector('app-shelf-manufacturer')).toBeNull();
    params.next(convertToParamMap({ section: 'trash' }));
    await settle();
    expect(root.querySelector('.search-scopes')).toBeNull();
    expect(root.querySelector('app-shelf-manufacturer')).toBeNull();
    expect(root.querySelector('app-searchable-picker')).not.toBeNull();
  });
  it.each([false, true])(
    'opens and focuses the same search while keeping private filters and drafts (compact %s)',
    async (compact) => {
      const { api, catalogue, navigate, root, settle, search, type, open, submit } = setup(compact);
      await settle();
      expect(search.value).toBe('РАФ');
      expect(root.querySelector('#model-title')?.textContent).toContain('2,500');
      expect(root.querySelector('app-catalogue-pagination')?.textContent).toContain('53');
      expect(catalogue.listItems).not.toHaveBeenCalled();
      type('РАФ мой черновик');
      const details = root.querySelector('details')!;
      if (details.open) {
        details.open = false;
        details.dispatchEvent(new Event('toggle'));
        await settle();
      }
      await open();
      expect(root.querySelector('input[type=search]')).toBe(search);
      expect(document.activeElement).toBe(search);
      expect(search.scrollIntoView).toHaveBeenCalledWith({ block: 'center', behavior: 'auto' });
      expect(details.open).toBe(true);
      expect(root.querySelector('.search-scopes [aria-pressed=true]')?.textContent).toContain(
        'In the catalogue',
      );
      expect(root.querySelector('app-searchable-picker')).toBeNull();
      expect(root.querySelector('#model-title')?.textContent).toContain('2,500');
      expect(search.value).toBe('');
      expect(catalogue.listItems).toHaveBeenCalledExactlyOnceWith({
        q: '',
        page: 1,
        pageSize: 24,
        sort: 'catalogue',
      });
      expect(root.querySelectorAll('app-catalogue-card')).toHaveLength(24);
      await submit(' РАФ-2203 ');
      expect(catalogue.listItems).toHaveBeenLastCalledWith({
        q: 'РАФ-2203',
        page: 1,
        pageSize: 24,
        sort: 'catalogue',
      });
      const order = root.querySelector<HTMLSelectElement>('#shelf-sort')!;
      order.value = 'title';
      order.dispatchEvent(new Event('change'));
      await settle();
      const heading = root.querySelector<HTMLElement>('#model-title')!;
      heading.scrollIntoView = vi.fn();
      const last = [
        ...root.querySelectorAll<HTMLButtonElement>('app-catalogue-pagination button'),
      ].find((button) => button.textContent?.trim() === '105')!;
      last.click();
      await settle();
      expect(catalogue.listItems).toHaveBeenLastCalledWith({
        q: 'РАФ-2203',
        page: 105,
        pageSize: 24,
        sort: 'title',
      });
      expect(root.querySelectorAll('app-catalogue-card')).toHaveLength(4);
      expect(root.querySelector('app-catalogue-pagination [aria-current]')?.textContent).toContain(
        '105',
      );
      expect(document.activeElement).toBe(heading);
      expect(navigate).not.toHaveBeenCalled();

      const panel = root.querySelector<HTMLDialogElement>('app-garage-action dialog')!;
      panel.showModal = () => {
        panel.open = true;
      };
      panel.close = () => {
        panel.open = false;
      };
      const garage = root.querySelector<HTMLButtonElement>('.garage-toggle')!;
      garage.click();
      await settle();
      expect(panel.querySelector('app-shelf-picker')).toBeNull();
      expect(panel.querySelector('.remove-copy')).toBeNull();
      const packaging = panel.querySelector('textarea')!;
      packaging.value = 'Original box';
      packaging.dispatchEvent(new Event('input'));
      panel.querySelector<HTMLButtonElement>('button.accent')!.click();
      await settle();
      expect(api.createPersonalModel).toHaveBeenCalledExactlyOnceWith(
        'main',
        expect.objectContaining({
          catalogue_item_id: 'cat-2496',
          shelf_section: 'collection',
          copy_history: { packaging: 'Original box' },
        }),
        expect.any(String),
      );
      panel.querySelector<HTMLButtonElement>('.close-dialog')!.click();
      await settle();
      expect(garage.title).toBe('Manage model in my collection');
      expect(api.shelf).toHaveBeenCalledTimes(2);
      expect(api.shelf).toHaveBeenLastCalledWith(
        2,
        48,
        'collection',
        { q: 'РАФ', manufacturer: 'Агат', sort: 'article' },
        true,
      );
      expect(root.querySelector('app-catalogue-pagination [aria-current]')?.textContent).toContain(
        '105',
      );

      root.querySelector<HTMLButtonElement>('.search-scopes button')!.click();
      await settle();
      expect(search.value).toBe('РАФ мой черновик');
      expect(order.value).toBe('article');
      expect(root.querySelector('app-shelf-manufacturer .caption')?.textContent?.trim()).toBe(
        'Агат',
      );
      expect(
        root.querySelector('app-catalogue-pagination [aria-current]')?.textContent?.trim(),
      ).toBe('2');
      const href = root.querySelector('ul.list .model')!.getAttribute('href')!;
      expect(decodeURIComponent(href)).toContain(
        'view=list&page=2&q=РАФ&manufacturer=Агат&sort=article',
      );
      expect(navigate).not.toHaveBeenCalled();
    },
  );

  it('cancels stale catalogue results and retries without clearing the personal shelf', async () => {
    const { catalogue, root, settle, open, submit } = setup();
    const previous = new Subject<CatalogueItemPage>();
    catalogue.listItems
      .mockReturnValueOnce(previous)
      .mockReturnValueOnce(throwError(() => new Error('offline')));
    await open();
    expect(root.querySelector('app-shelf-catalogue [role=status]')?.textContent).toContain(
      'Loading',
    );
    await submit('408');
    expect(previous.observed).toBe(false);
    expect(root.querySelector('[role=alert]')?.textContent).toContain('could not load');
    catalogue.listItems.mockReturnValueOnce(of({ items: [], page: 1, total: 0, page_size: 24 }));
    root.querySelector<HTMLButtonElement>('[role=alert] button')!.click();
    await settle();
    expect(catalogue.listItems).toHaveBeenLastCalledWith(expect.objectContaining({ q: '408' }));
    expect(root.querySelector('app-shelf-catalogue [role=status]')?.textContent).toContain(
      'No matching models',
    );
    root.querySelector<HTMLButtonElement>('app-shelf-catalogue button')!.click();
    await settle();
    expect(catalogue.listItems).toHaveBeenLastCalledWith(expect.objectContaining({ q: '' }));
    root.querySelector<HTMLButtonElement>('.search-scopes button')!.click();
    await settle();
    expect(root.querySelector('.model')?.textContent).toContain('Мой РАФ');
  });
});

describe('Managing catalogue copies from the garage', () => {
  function open(several = false) {
    const viewer = signal(session);
    const copy = {
      id: 'one',
      name: 'My first copy',
      collection_name: 'Main',
      created_at: '2026-03-10T09:00:00Z',
    };
    const another = { ...copy, id: 'two', name: 'My other copy' };
    const snapshot = {
      ...(several ? another : copy),
      catalogue_item_id: item.id,
      lifecycle_status: 'owned',
      holding_role: 'duplicate',
      colour: 'Red',
      updated_at: '2026-04-04T00:00:00Z',
      deletion_generation_id: 'previous-deletion',
    };
    const catalogue = {
      listOwnedCopies: vi.fn((_id: string, page: number) =>
        of({
          items: page === 1 ? [copy] : [another],
          has_more: page === 1 && several,
        }),
      ),
    };
    const api = {
      getItem: vi.fn(() => of(snapshot)),
      softDeleteItem: vi.fn(() => of({ ...snapshot, deleted_at: 'now' })),
    };
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { user: viewer } },
        { provide: CatalogueService, useValue: catalogue },
        { provide: CollectionService, useValue: api },
      ],
    });
    const fixture = TestBed.createComponent(GarageAction);
    fixture.componentRef.setInput('item', { ...item, owned: true });
    const changed = vi.fn();
    fixture.componentInstance.collectionChanged.subscribe(changed);
    fixture.detectChanges();
    const root: HTMLElement = fixture.nativeElement;
    const panel = root.querySelector('dialog')!;
    panel.showModal = () => {
      panel.open = true;
    };
    panel.close = () => {
      panel.open = false;
    };
    const garage = root.querySelector('button')!;
    garage.click();
    fixture.detectChanges();
    const click = (selector: string) => {
      panel.querySelector<HTMLElement>(selector)!.click();
      fixture.detectChanges();
    };
    return { api, catalogue, fixture, panel, click, changed, garage, viewer, snapshot };
  }

  it('requires an explicit choice across pages, confirms the exact copy and keeps the remaining garage filled', () => {
    const { api, catalogue, panel, click, changed, garage, snapshot } = open(true);
    expect(panel.querySelector('.remove-copy')).toBeNull();
    expect(panel.querySelector('.shelf-actions a')).toBeNull();
    click('.copy-list button');
    expect(catalogue.listOwnedCopies).toHaveBeenLastCalledWith(item.id, 2, true);
    click('.copy-list label:last-child input');
    expect(panel.querySelector('a')?.href).toContain('/collections/models/two');
    click('.remove-copy');
    expect(api.getItem).toHaveBeenCalledExactlyOnceWith('two');
    const confirm = panel.querySelector('app-confirm-action')!;
    expect(confirm.textContent).toContain('My other copy');
    expect(confirm.textContent).toContain('Red');
    expect(confirm.textContent).toContain('30 days');
    click('app-confirm-action .cancel');
    expect(api.softDeleteItem).not.toHaveBeenCalled();
    click('.remove-copy');
    click('app-confirm-action .confirm');
    expect(api.softDeleteItem).toHaveBeenCalledExactlyOnceWith(snapshot, 'mistaken_entry');
    expect(panel.querySelector('[role=status]')?.textContent).toContain('Moved to trash');
    expect(panel.querySelector('a')?.href).toContain('/collections?section=trash');
    expect(changed).not.toHaveBeenCalled();
    click('.close-dialog');
    expect(changed).toHaveBeenCalledOnce();
    expect(garage.classList.contains('owned')).toBe(true);
  });

  it('clears stale catalogue ownership when the final copy goes to trash', () => {
    const { garage, click } = open();
    expect(garage.title).toBe('Manage model in my collection');
    click('.remove-copy');
    click('app-confirm-action .confirm');
    click('.close-dialog');
    expect(garage.title).toBe('Add to my collection');
    expect(garage.classList.contains('owned')).toBe(false);
  });

  it('never retries a conflicted deletion or removes an unlinked copy', () => {
    const { api, snapshot, catalogue, click, panel } = open();
    api.softDeleteItem.mockReturnValueOnce(throwError(() => ({ status: 409 })));
    click('.remove-copy');
    click('app-confirm-action .confirm');
    expect(panel.querySelector('[role=alert]')).not.toBeNull();
    click('[role=alert] + button');
    expect(catalogue.listOwnedCopies).toHaveBeenCalledTimes(2);
    api.getItem.mockReturnValueOnce(of({ ...snapshot, catalogue_item_id: 'different' }));
    click('.remove-copy');
    expect(panel.querySelector('app-confirm-action')).toBeNull();
    expect(api.softDeleteItem).toHaveBeenCalledOnce();
  });

  it('drops a pending confirmation on account change', () => {
    const { fixture, viewer, api, panel, click } = open();
    click('.remove-copy');
    viewer.set({ ...session, id: 'other' });
    fixture.detectChanges();
    expect(panel.querySelector('app-confirm-action')).toBeNull();
    expect(panel.textContent).not.toContain('My first copy');
    expect(api.softDeleteItem).not.toHaveBeenCalled();
  });
});
