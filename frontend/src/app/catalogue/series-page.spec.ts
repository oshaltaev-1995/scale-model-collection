import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueService } from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { CollectionService } from '../core/collection.service';
import { CatalogueSeriesPage } from './series-page';

const manufacturer = { id: 'maker-a', name: 'DeAgostini', created_at: '', updated_at: '' };
const series = {
  id: 'series-a',
  manufacturer_id: 'maker-a',
  name: 'Автолегенды СССР',
  display_name: 'Autolegends USSR',
  description: '150 numbered issues and 3 taxi specials.',
  catalogue_completeness: 'complete',
  release_state: 'completed',
  expected_item_count: 153,
  logo_url: '/catalogue-logos/autolegends.webp',
  created_at: '',
  updated_at: '',
};

describe('CatalogueSeriesPage', () => {
  let fixture: ComponentFixture<CatalogueSeriesPage>;
  let query: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let listItems: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    query = new BehaviorSubject(convertToParamMap({ page: '2' }));
    listItems = vi.fn(() => of({ items: [], page: 2, page_size: 12, total: 153 }));
    await TestBed.configureTestingModule({
      imports: [CatalogueSeriesPage],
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
            paramMap: new BehaviorSubject(convertToParamMap({ seriesId: 'series-a' })),
            queryParamMap: query,
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            getSeries: () => of({ series, manufacturer, item_count: 153 }),
            getSeriesProgress: () =>
              of({
                scope_kind: 'series',
                scope_key: 'series-a',
                label: 'Автолегенды СССР',
                route: '/catalogue/series/series-a',
                revision_number: 1,
                published_at: '2026-10-21T00:00:00Z',
                complete: false,
                ongoing: true,
                total_positions: 153,
                owned_positions: 2,
                missing_positions: 151,
              }),
            listItems,
            errorMessage: () => 'Unavailable',
          },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueSeriesPage);
    fixture.detectChanges();
  });

  it('loads a deep-linked server page and exposes all-page navigation', () => {
    expect(listItems).toHaveBeenCalledWith({
      seriesId: 'series-a',
      q: '',
      sort: 'catalogue',
      ownership: 'all',
      page: 2,
      pageSize: 12,
    });
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('app-catalogue-section-header h1')?.textContent).toBe(
      series.display_name,
    );
    expect(root.querySelector('.taxonomy-logo img')?.getAttribute('src')).toBe(series.logo_url);
    expect(root.textContent).toContain('Page 2 of 13');
    expect(root.querySelector('.section-count')?.textContent).toContain(
      'In the Catalogue: 153 models',
    );
    expect(root.querySelector('.series-progress')?.textContent).toContain(
      'In my collection: 2 of 153',
    );
  });

  it('shows the description directly without an information button or repeated release summary', () => {
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.taxonomy-description')?.textContent).toBe(series.description);
    expect(root.querySelector('app-catalogue-section-header app-info-disclosure')).toBeNull();
    expect(root.querySelector('.taxonomy-description')?.textContent).not.toContain(
      'The series has ended',
    );
  });

  it('refreshes a late card image with the displayed series filters and page', () => {
    const record = {
      id: 'record-a',
      name: 'Model A',
      manufacturer,
      series,
      primary_image: { url: '/series-stale.webp', alt_text: 'Model A' },
    };
    const page = { items: [record], page: 2, page_size: 12, total: 38 };
    listItems.mockReturnValueOnce(of(page)).mockReturnValueOnce(
      of({
        ...page,
        items: [{ ...record, primary_image: { ...record.primary_image, url: '/series-new.webp' } }],
      }),
    );
    query.next(
      convertToParamMap({ q: 'published model', sort: 'article', ownership: 'owned', page: '2' }),
    );
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector('.item-grid img[loading="lazy"]')!.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(listItems).toHaveBeenLastCalledWith({
      seriesId: 'series-a',
      q: 'published model',
      sort: 'article',
      ownership: 'owned',
      page: 2,
      pageSize: 12,
    });
    expect(root.querySelector('.item-grid img[loading="lazy"]')?.getAttribute('src')).toBe(
      '/series-new.webp',
    );
    expect(root.textContent).toContain('Page 2 of 4');
    expect(root.querySelector('.series-progress')?.textContent).toContain(
      'In my collection: 2 of 153',
    );
  });

  it('keeps paging in the route query state', () => {
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const next = [...fixture.nativeElement.querySelectorAll('button')].find(
      (button: HTMLButtonElement) => button.getAttribute('aria-label') === 'Next',
    ) as HTMLButtonElement;
    next.click();
    expect(navigate).toHaveBeenCalledWith(
      [],
      expect.objectContaining({ queryParams: { page: 3 }, queryParamsHandling: 'merge' }),
    );
  });
});
