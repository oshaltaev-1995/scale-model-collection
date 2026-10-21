import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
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
      fixture.nativeElement.querySelector('a[href="/catalogue/media?catalogueItemId=a9"]'),
    ).not.toBeNull();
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

  it('renders one server page and requests the next page without retaining an editor', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelectorAll('.record-list li')).toHaveLength(24);
    expect(root.textContent).toContain('1042 records');

    (root.querySelector('.record-list li button') as HTMLButtonElement).click();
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
    expect(root.textContent).toContain('New Catalogue record');
  });
});
