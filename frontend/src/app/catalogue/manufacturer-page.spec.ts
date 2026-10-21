import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject, of } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueService } from '../core/catalogue.service';
import { CollectionService } from '../core/collection.service';
import { CatalogueManufacturerPage } from './manufacturer-page';

const manufacturer = { id: 'maker-a', name: 'DeAgostini', created_at: '', updated_at: '' };
const series = {
  id: 'series-a',
  manufacturer_id: 'maker-a',
  name: 'Autolegends USSR',
  item_count: 310,
  created_at: '',
  updated_at: '',
};

describe('CatalogueManufacturerPage', () => {
  let fixture: ComponentFixture<CatalogueManufacturerPage>;
  let listItems: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    listItems = vi.fn(() => of({ items: [], page: 4, page_size: 24, total: 310 }));
    await TestBed.configureTestingModule({
      imports: [CatalogueManufacturerPage],
      providers: [
        provideRouter([]),
        {
          provide: CollectionService,
          useValue: { addWishlistCatalogueItem: vi.fn(), removeWishlistCatalogueItem: vi.fn() },
        },
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: new BehaviorSubject(convertToParamMap({ manufacturerId: 'maker-a' })),
            queryParamMap: new BehaviorSubject(convertToParamMap({ page: '4' })),
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            getManufacturer: () => of({ manufacturer, series: [series], item_count: 310 }),
            listItems,
            errorMessage: () => 'Unavailable',
          },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueManufacturerPage);
    fixture.detectChanges();
  });

  it('does not silently truncate a large manufacturer page', () => {
    expect(listItems).toHaveBeenCalledWith({
      manufacturerId: 'maker-a',
      q: '',
      sort: 'catalogue',
      page: 4,
      pageSize: 24,
    });
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Page 4 of 13');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('310 records');
  });
});
