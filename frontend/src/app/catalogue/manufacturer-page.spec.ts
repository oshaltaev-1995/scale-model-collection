import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject, of } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueService } from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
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
const expandedSeries = [
  ['best', 'Автолегенды СССР — Лучшее'],
  ['sport', 'Автолегенды СССР. Спецвыпуск «Спорт»'],
  ['militia', 'Автолегенды СССР — Милиция СССР'],
  ['socstran', 'Автолегенды СССР и Соцстран'],
  ['specials', 'Автолегенды СССР. Спецвыпуски'],
  ['uaz', 'Автолегенды СССР. УАЗ на службе'],
].map(([id, name], index) => ({
  ...series,
  id: `series-${id}`,
  name,
  display_name: name,
  item_count: [148, 9, 11, 133, 4, 8][index],
  logo_url: `https://media.example.test/${id}.webp`,
}));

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
          provide: AuthService,
          useValue: {
            user: signal({ id: 'viewer' }),
            ensureInitialized: () => of({ id: 'viewer' }),
          },
        },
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
            getManufacturer: () =>
              of({ manufacturer, series: [series, ...expandedSeries], item_count: 641 }),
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

  it('renders all six expanded series with managed logos and exact counts', () => {
    const element = fixture.nativeElement as HTMLElement;
    const cards = [...element.querySelectorAll<HTMLAnchorElement>('.taxonomy-cards a')];
    expect(cards).toHaveLength(7);
    for (const expected of expandedSeries) {
      const card = cards.find((value) => value.textContent?.includes(expected.name));
      expect(card).toBeDefined();
      expect(card?.querySelector('img')?.src).toBe(expected.logo_url);
      expect(card?.textContent).toContain(String(expected.item_count));
    }
  });
});
