import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { CatalogueItemReference, CatalogueService } from '../core/catalogue.service';
import { CollectionService } from '../core/collection.service';
import { CatalogueCard } from './catalogue-card';

const record: CatalogueItemReference = {
  id: 'model-a',
  name: 'Moskvich-408',
  manufacturer: { id: 'maker-a', name: 'Maker', created_at: '', updated_at: '' },
  owned: false,
  aliases: [],
  brand: null,
  series: null,
  scale: null,
  article_number: null,
  issue_number: null,
  prototype_model: null,
  colour_name: null,
  release_date: null,
  created_at: '',
  updated_at: '',
  primary_image: null,
};

describe('Catalogue execution search matches', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [CatalogueCard],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { user: signal(null) } },
        { provide: CollectionService, useValue: {} },
        { provide: CatalogueService, useValue: {} },
        {
          provide: ActivatedRoute,
          useValue: {
            queryParamMap: of(convertToParamMap({ addToCollection: 'stale-intent' })),
            snapshot: { queryParamMap: convertToParamMap({ addToCollection: 'stale-intent' }) },
          },
        },
      ],
    }).compileComponents();
  });
  afterEach(() => TestBed.resetTestingModule());

  it('explains an execution match and links to that execution without changing the base card identity', () => {
    const fixture = TestBed.createComponent(CatalogueCard);
    fixture.componentRef.setInput('item', {
      ...record,
      matched_executions: [{ id: 'taxi-a', name: 'Taxi, tampo print' }],
    });
    fixture.componentRef.setInput('query', { q: 'taxi' });
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.card-matches')?.textContent).toContain('Taxi, tampo print');
    expect(root.querySelector('a.catalogue-card')?.getAttribute('href')).toBe(
      '/catalogue/items/model-a',
    );
    const match = new URL(
      root.querySelector('.card-matches a')!.getAttribute('href')!,
      'https://example.test',
    );
    expect(match.pathname).toBe('/catalogue/items/model-a');
    expect(match.searchParams.get('execution')).toBe('taxi-a');
    expect(match.searchParams.has('addToCollection')).toBe(false);
    expect(root.querySelector('a a')).toBeNull();
  });

  it('leaves browsing cards unchanged and hides stale match metadata when the query is cleared', () => {
    const fixture = TestBed.createComponent(CatalogueCard);
    fixture.componentRef.setInput('item', {
      ...record,
      matched_executions: [{ id: 'taxi-a', name: 'Taxi' }],
    });
    fixture.componentRef.setInput('query', { q: 'taxi' });
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.card-matches')).not.toBeNull();
    fixture.componentRef.setInput('query', {});
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.card-matches')).toBeNull();
  });
});
