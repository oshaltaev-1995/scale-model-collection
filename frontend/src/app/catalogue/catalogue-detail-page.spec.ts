import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueItemReference, CatalogueService } from '../core/catalogue.service';
import { CatalogueDetailPage } from './catalogue-detail-page';

const record: CatalogueItemReference = {
  id: 'catalogue-a',
  manufacturer: { id: 'maker-a', name: 'Тантал', created_at: '', updated_at: '' },
  brand: { id: 'brand-a', name: 'Москвич' },
  series: null,
  scale: { id: 'scale-a', denominator: 43, display_name: '1:43', created_at: '', updated_at: '' },
  name: 'Москвич-426',
  article_number: 'A1',
  issue_number: null,
  prototype_model: '426',
  colour_name: null,
  release_date: '1970-01-01',
  created_at: '',
  updated_at: '',
  aliases: ['Moskvich 426'],
  merged_into_id: null,
  merged_at: null,
  primary_image: null,
};

const provenance = {
  requested_catalogue_item_id: 'catalogue-a',
  catalogue_item_id: 'catalogue-a',
  summary: {
    fact_count: 1,
    supported_fact_count: 1,
    unsupported_fact_count: 0,
    conflicting_fact_count: 0,
    multiple_source_fact_count: 0,
    assertion_count: 1,
    truncated: false,
  },
  facts: [
    {
      fact_key: 'name',
      current_value: 'Москвич-426',
      status: 'supported' as const,
      supporting_source_count: 1,
      evidence: [],
    },
  ],
  specialized_evidence: {
    variants: 0,
    article_assignments: 0,
    price_evidence: 0,
    production_assignments: 0,
  },
  media_provenance_separate: true,
};

describe('CatalogueDetailPage', () => {
  let fixture: ComponentFixture<CatalogueDetailPage>;
  let params: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  let getItem: ReturnType<typeof vi.fn>;
  let isNotFound: ReturnType<typeof vi.fn>;

  async function configure(item: CatalogueItemReference = record): Promise<void> {
    params = new BehaviorSubject(convertToParamMap({ catalogueItemId: item.id }));
    getItem = vi.fn(() => of(item));
    isNotFound = vi.fn(() => false);
    await TestBed.configureTestingModule({
      imports: [CatalogueDetailPage],
      providers: [
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: params,
            snapshot: { paramMap: convertToParamMap({ catalogueItemId: item.id }) },
          },
        },
        {
          provide: CatalogueService,
          useValue: {
            getItem,
            getProvenance: () => of(provenance),
            isNotFound,
            errorMessage: () => 'Catalogue unavailable',
          },
        },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CatalogueDetailPage);
  }

  afterEach(() => TestBed.resetTestingModule());

  it('renders the reference identity, facts, correction CTA, and progressive provenance', async () => {
    await configure();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('h1')?.textContent).toContain('Москвич-426');
    expect(root.textContent).toContain('not a sale listing');
    expect(root.textContent).toContain('1:43');
    expect(root.textContent).toContain('No approved image');
    expect(root.textContent).toContain('Supported');
    expect(root.querySelector('details:not([open])')).not.toBeNull();
    expect(root.querySelector('a[href*="targetCatalogueItemId=catalogue-a"]')).not.toBeNull();
  });

  it('adopts the backend-provided canonical identity for a merged record', async () => {
    await configure({ ...record, id: 'retired-a', merged_into_id: 'canonical-b' });
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    fixture.detectChanges();
    await fixture.whenStable();
    expect(navigate).toHaveBeenCalledWith(['/catalogue/items', 'canonical-b'], {
      replaceUrl: true,
    });
  });

  it('renders a safe not-found state without leaking a record', async () => {
    await configure();
    getItem.mockReturnValueOnce(throwError(() => new Error('synthetic not found')));
    isNotFound.mockReturnValue(true);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Catalogue record not found');
    expect(root.textContent).not.toContain('Москвич-426');
  });
});
