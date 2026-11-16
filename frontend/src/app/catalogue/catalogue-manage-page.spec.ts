import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueAuthoringService } from '../core/catalogue-authoring.service';
import { CatalogueService } from '../core/catalogue.service';
import { CatalogueManagePage } from './catalogue-manage-page';

const item = {
  id: 'a9',
  name: 'VAZ-2101',
  manufacturer_id: 'saratov',
  series_id: 'numbered',
  editorial_state: 'draft' as const,
  lock_version: 3,
};
const pageItems = [
  item,
  ...Array.from({ length: 23 }, (_, index) => ({
    ...item,
    id: `item-${index + 2}`,
    name: `Catalogue record ${index + 2}`,
  })),
];

describe('CatalogueManagePage', () => {
  let fixture: ComponentFixture<CatalogueManagePage>;
  let api: {
    overview: ReturnType<typeof vi.fn>;
    list: ReturnType<typeof vi.fn>;
    listItemsPage: ReturnType<typeof vi.fn>;
    get: ReturnType<typeof vi.fn>;
    update: ReturnType<typeof vi.fn>;
    create: ReturnType<typeof vi.fn>;
    action: ReturnType<typeof vi.fn>;
    isConflict: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
    materialsExportUrl: ReturnType<typeof vi.fn>;
    materialsExportPlan: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    api = {
      overview: vi.fn(() =>
        of({
          manufacturers: { draft: 0, published: 1, archived: 0 },
          series: { draft: 0, published: 1, archived: 0 },
          items: { draft: 1, published: 0, archived: 0 },
        }),
      ),
      list: vi.fn((kind) =>
        of(
          kind === 'manufacturers'
            ? [
                {
                  ...item,
                  id: 'saratov',
                  name: 'Saratov',
                  editorial_state: 'published',
                  series_id: null,
                },
              ]
            : kind === 'series'
              ? [
                  {
                    ...item,
                    id: 'numbered',
                    name: 'Numbered Saratov',
                    editorial_state: 'published',
                  },
                ]
              : [item],
        ),
      ),
      listItemsPage: vi.fn(() => of({ items: pageItems, page: 1, page_size: 24, total: 1042 })),
      get: vi.fn(() => of(item)),
      update: vi.fn((_kind, _record, input) => of({ ...item, ...input, lock_version: 4 })),
      create: vi.fn((_kind, input) => of({ ...item, ...input })),
      action: vi.fn((_kind, record, action) =>
        of({ ...record, editorial_state: action === 'publish' ? 'published' : 'archived' }),
      ),
      isConflict: vi.fn(() => false),
      errorMessage: vi.fn(() => 'Could not save'),
      materialsExportUrl: vi.fn(() => '/api/v1/catalogue/exports/materials'),
      materialsExportPlan: vi.fn(() => of({ scope_item_count: 1, part_count: 1, part_size: 500 })),
    };
    await TestBed.configureTestingModule({
      imports: [CatalogueManagePage],
      providers: [
        provideRouter([]),
        { provide: CatalogueAuthoringService, useValue: api },
        {
          provide: CatalogueService,
          useValue: {
            listBrands: () => of({ items: [], page: 1, page_size: 100, total: 0 }),
            listScales: () => of({ items: [], page: 1, page_size: 100, total: 0 }),
            listManufacturerGroups: () => of({ items: [], total: 0 }),
          },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueManagePage);
    fixture.detectChanges();
  });

  it('keeps publication separate from editing and exposes the protected image workflow', () => {
    const recordButton = fixture.nativeElement.querySelector(
      '.record-list li button',
    ) as HTMLButtonElement;
    recordButton.click();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Version 3');
    expect(fixture.nativeElement.textContent).toContain('Publish');
    expect(
      fixture.nativeElement.querySelector('a[href^="/catalogue/manage/items/a9"]'),
    ).not.toBeNull();
  });

  it('keeps the loading message visible until the first model page has settled', () => {
    const delayed = new Subject<{
      items: typeof pageItems;
      page: number;
      page_size: number;
      total: number;
    }>();
    api.listItemsPage.mockReturnValue(delayed);
    const fresh = TestBed.createComponent(CatalogueManagePage);
    fresh.detectChanges();
    const root = fresh.nativeElement as HTMLElement;
    expect(root.querySelector('.record-list [role="status"]')?.textContent).toContain('Loading');
    expect(root.querySelector('.result-summary')).toBeNull();
    delayed.next({ items: pageItems, page: 1, page_size: 24, total: 1042 });
    delayed.complete();
    fresh.detectChanges();
    expect(root.querySelector('.result-summary')?.textContent).toContain('1042');
    fresh.destroy();
  });

  it('creates an empty manufacturer and reports saving before separate publication', async () => {
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('#catalogue-kind-manufacturers')!.click();
    fixture.detectChanges();
    [...root.querySelectorAll<HTMLButtonElement>('button')]
      .find((button) => button.textContent?.trim() === 'Create manufacturer')!
      .click();
    fixture.detectChanges();
    await fixture.whenStable();
    const name = root.querySelector<HTMLInputElement>('#record-name')!;
    name.value = 'Technopark';
    name.dispatchEvent(new Event('input'));
    const placeholder = root.querySelector<HTMLInputElement>('#record-placeholder')!;
    placeholder.checked = true;
    placeholder.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('.editor-actions [type=submit]')!.click();
    fixture.detectChanges();

    expect(api.create).toHaveBeenCalledWith(
      'manufacturers',
      expect.objectContaining({
        name: 'Technopark',
        is_catalogue_placeholder: true,
      }),
    );
    expect(api.action).not.toHaveBeenCalled();
    expect(root.textContent).toContain('Catalogue record saved.');
  });

  it('updates through the authoring service without changing publication state', () => {
    (fixture.nativeElement.querySelector('.record-list li button') as HTMLButtonElement).click();
    fixture.detectChanges();
    const name = fixture.nativeElement.querySelector('#record-name-en') as HTMLInputElement;
    name.value = 'VAZ-2101 revised';
    name.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    (fixture.nativeElement.querySelector('.record-editor') as HTMLFormElement).dispatchEvent(
      new Event('submit'),
    );

    expect(api.update).toHaveBeenCalledWith(
      'items',
      expect.objectContaining({ id: 'a9', lock_version: 3 }),
      expect.objectContaining({ name: 'VAZ-2101', display_name_en: 'VAZ-2101 revised' }),
    );
    expect(api.action).not.toHaveBeenCalled();
  });

  it('renders one server page and returns to the same list before changing page', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelectorAll('.record-list li')).toHaveLength(24);
    expect(root.textContent).toContain('1042 records');

    (root.querySelector('.record-list li button') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(root.querySelector<HTMLElement>('.record-list')?.hidden).toBe(true);
    root.querySelector<HTMLButtonElement>('.record-return')!.click();
    fixture.detectChanges();
    const next = [...root.querySelectorAll<HTMLButtonElement>('.pagination button')].find(
      (button) => button.textContent?.trim() === 'Next',
    );
    if (!next) throw new Error('Missing next-page action');
    next.click();
    fixture.detectChanges();

    expect(api.listItemsPage).toHaveBeenLastCalledWith(
      expect.objectContaining({ page: 2, pageSize: 24 }),
    );
    expect(root.textContent).toContain('New model');
  });

  it('identifies each entity in the editor heading and exposes keyboard-operable tabs', async () => {
    const root = fixture.nativeElement as HTMLElement;
    const tablist = root.querySelector<HTMLElement>('[role="tablist"]');
    if (!tablist) throw new Error('Missing record-type tabs');

    expect(root.querySelector('[role="tab"][aria-selected="true"]')?.textContent).toContain(
      'Models',
    );
    expect(root.querySelector('.editor-heading h2')?.textContent).toContain('New model');

    tablist.dispatchEvent(new KeyboardEvent('keydown', { key: 'End', bubbles: true }));
    fixture.detectChanges();
    await flushFocus();

    const manufacturerTab = root.querySelector<HTMLElement>('#catalogue-kind-manufacturers');
    expect(manufacturerTab?.getAttribute('aria-selected')).toBe('true');
    expect(manufacturerTab?.getAttribute('tabindex')).toBe('0');
    expect(document.activeElement).toBe(manufacturerTab);
    expect(root.querySelector('.editor-heading h2')?.textContent).toContain('New manufacturer');
    root.querySelector<HTMLButtonElement>('.record-list li button')?.click();
    fixture.detectChanges();
    await flushFocus();
    expect(root.querySelector('.editor-heading h2')?.textContent).toContain(
      'Edit manufacturer: Saratov',
    );

    root.querySelector<HTMLButtonElement>('.record-return')!.click();
    fixture.detectChanges();
    await flushFocus();
    expect(document.activeElement?.id).toBe('catalogue-record-saratov');
    tablist.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft', bubbles: true }));
    fixture.detectChanges();
    await flushFocus();
    expect(root.querySelector('[role="tab"][aria-selected="true"]')?.textContent).toContain(
      'Series',
    );
    expect(root.querySelector('.editor-heading h2')?.textContent).toContain('New series');
    root.querySelector<HTMLButtonElement>('.record-list li button')?.click();
    fixture.detectChanges();
    await flushFocus();
    expect(root.querySelector('.editor-heading h2')?.textContent).toContain(
      'Edit series: Numbered Saratov',
    );
  });

  it('explains creation requirements and keeps canonical-name immutability visible before save', () => {
    const root = fixture.nativeElement as HTMLElement;
    const name = root.querySelector<HTMLInputElement>('#record-name');
    const manufacturer = root.querySelector<HTMLInputElement>(
      '.record-editor app-searchable-picker input',
    );
    const save = root.querySelector<HTMLButtonElement>('.editor-actions .primary');
    if (!name || !manufacturer || !save) throw new Error('Missing authoring controls');

    expect(root.textContent).toContain('This name becomes immutable when the record is created');
    expect(root.textContent).toContain(
      'Enter a canonical name and choose a manufacturer / publisher to enable saving.',
    );
    expect(manufacturer.getAttribute('aria-required')).toBe('true');
    expect(save.disabled).toBe(true);

    name.value = 'New documented model';
    name.dispatchEvent(new Event('input', { bubbles: true }));
    fixture.detectChanges();
    expect(root.textContent).toContain('Choose a manufacturer / publisher to enable saving.');

    manufacturer.dispatchEvent(new FocusEvent('focus', { bubbles: true }));
    fixture.detectChanges();
    const option = [...root.querySelectorAll<HTMLElement>('.record-editor [role="option"]')].find(
      (candidate) => candidate.textContent?.includes('Saratov'),
    );
    option?.click();
    fixture.detectChanges();
    expect(save.disabled).toBe(false);

    root
      .querySelector<HTMLFormElement>('.record-editor')
      ?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    fixture.detectChanges();
    expect(api.create).toHaveBeenCalledWith(
      'items',
      expect.objectContaining({ name: 'New documented model', manufacturer_id: 'saratov' }),
    );
    expect(api.action).not.toHaveBeenCalled();
    expect(root.querySelector('.editor-heading h2')?.textContent).toContain(
      'Edit model: New documented model',
    );
    expect(root.textContent).toContain('Publish');
  });

  it('reveals and focuses the editor for both edit and new actions, then returns to records', async () => {
    const root = fixture.nativeElement as HTMLElement;
    const heading = root.querySelector<HTMLElement>('.editor-heading h2');
    const record = root.querySelector<HTMLButtonElement>('.record-list li button');
    const create = root.querySelector<HTMLButtonElement>('.new-record');
    const back = root.querySelector<HTMLButtonElement>('.record-return');
    if (!heading || !record || !create || !back) throw new Error('Missing workspace controls');
    const scrollIntoView = vi.fn();
    heading.scrollIntoView = scrollIntoView;
    create.scrollIntoView = scrollIntoView;

    record.click();
    fixture.detectChanges();
    await flushFocus();
    expect(document.activeElement).toBe(heading);
    expect(heading.textContent).toContain('Edit model: VAZ-2101');
    expect(scrollIntoView).toHaveBeenCalledWith({ block: 'start' });

    back.click();
    fixture.detectChanges();
    await flushFocus();
    expect(document.activeElement).toBe(record);
    create.click();
    fixture.detectChanges();
    await flushFocus();
    expect(document.activeElement).toBe(heading);
    expect(heading.textContent).toContain('New model');

    back.click();
    fixture.detectChanges();
    await flushFocus();
    expect(document.activeElement).toBe(create);
  });

  it('does not steal focus from list controls when search resets the editor', async () => {
    const root = fixture.nativeElement as HTMLElement;
    const search = root.querySelector<HTMLInputElement>('#manage-search');
    const heading = root.querySelector<HTMLElement>('.editor-heading h2');
    if (!search || !heading) throw new Error('Missing search or editor heading');
    const focus = vi.spyOn(heading, 'focus');

    search.focus();
    root
      .querySelector<HTMLFormElement>('.record-list form')
      ?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    fixture.detectChanges();
    await flushFocus();

    expect(document.activeElement).toBe(search);
    expect(focus).not.toHaveBeenCalled();
  });

  it('keeps the optimistic-lock conflict recovery available after the editor changes', () => {
    api.update.mockReturnValue(throwError(() => new Error('stale')));
    api.isConflict.mockReturnValue(true);
    api.errorMessage.mockReturnValue('This record changed in another session.');
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('.record-list li button')?.click();
    fixture.detectChanges();
    root
      .querySelector<HTMLFormElement>('.record-editor')
      ?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    fixture.detectChanges();

    expect(root.querySelector('[role="alert"]')?.textContent).toContain(
      'This record changed in another session.',
    );
    const reload = [...root.querySelectorAll<HTMLButtonElement>('.record-editor button')].find(
      (button) => button.textContent?.includes('Reload latest version'),
    );
    reload?.click();
    expect(api.get).toHaveBeenCalledWith('items', 'a9');
  });
});

async function flushFocus(): Promise<void> {
  await new Promise<void>((resolve) => setTimeout(resolve));
}
