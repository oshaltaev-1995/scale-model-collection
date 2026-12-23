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

  it('labels only published line members, even when two cards share a factory', () => {
    const fixture = TestBed.createComponent(CatalogueCard);
    fixture.componentRef.setInput('query', {});
    fixture.componentRef.setInput('item', {
      ...record,
      catalogue_section: { key: 'saratov-lineage', display_name: 'Historic group' },
    });
    fixture.detectChanges();
    const label = () => fixture.nativeElement.querySelector('.card-maker').textContent.trim();
    expect(label()).toBe('Saratov line');
    fixture.componentRef.setInput('item', record);
    fixture.detectChanges();
    expect(label()).toBe('Maker');
  });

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

  it('shortens only an opted-in popular card using its explicit vehicle prototype', () => {
    const item = {
      ...record,
      name: 'Ikarus 256.54 — Red / White',
      prototype_model: 'Ikarus 256.54',
      colour_name: 'Red / White',
    };
    const fixture = TestBed.createComponent(CatalogueCard);
    fixture.componentRef.setInput('item', item);
    fixture.componentRef.setInput('query', {});
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('strong')?.textContent).toBe(item.name);
    expect(root.querySelector('.compact-vehicle-title')).toBeNull();

    fixture.componentRef.setInput('compactVehicleTitle', true);
    fixture.detectChanges();
    expect(root.querySelector('strong')?.textContent).toBe('Ikarus 256.54');
    expect(root.querySelector('strong')?.getAttribute('title')).toBe(item.name);
    expect(root.querySelector('a.catalogue-card')?.getAttribute('aria-label')).toBe(item.name);
    expect(item.name).toBe('Ikarus 256.54 — Red / White');

    fixture.componentRef.setInput('compactVehicleTitle', false);
    fixture.detectChanges();
    expect(root.querySelector('strong')?.textContent).toBe(item.name);
    expect(root.querySelector('a.catalogue-card')?.hasAttribute('aria-label')).toBe(false);
  });

  it.each([
    ['Russo-Balt S24/30 Double Phaeton', null],
    ['GAZ-21R ambulance', 'GAZ-21'],
    ['ZIL-130 early flatbed truck', 'ЗИЛ-130 ранний'],
    ['Moskvich-408', null],
  ])('retains meaningful base names without guessing a vehicle: %s', (name, prototype) => {
    const fixture = TestBed.createComponent(CatalogueCard);
    fixture.componentRef.setInput('item', { ...record, name, prototype_model: prototype });
    fixture.componentRef.setInput('query', {});
    fixture.componentRef.setInput('compactVehicleTitle', true);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('strong')?.textContent).toBe(name);
    expect(fixture.nativeElement.querySelector('strong')?.getAttribute('title')).toBe(name);
  });

  it.each([
    ['GAZ-14 Chaika — black', null, 'GAZ-14 Chaika'],
    ['GAZ-22G Volga, export version', 'GAZ-22G Volga, export version', 'GAZ-22G Volga'],
    ['GAZ-3102 Volga, original Gorky tooling — green', 'ГАЗ-3102 Волга', 'GAZ-3102 Volga'],
    ['ГАЗ-22Г Волга, экспортный вариант — синий / белый', null, 'ГАЗ-22Г Волга'],
    ['ГАЗ-14 Чайка – чёрный', null, 'ГАЗ-14 Чайка'],
  ])('omits explicitly separated homepage qualifiers for %s', (name, prototype, expected) => {
    const fixture = TestBed.createComponent(CatalogueCard);
    fixture.componentRef.setInput('item', { ...record, name, prototype_model: prototype });
    fixture.componentRef.setInput('query', {});
    fixture.componentRef.setInput('compactVehicleTitle', true);
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('strong')?.textContent).toBe(expected);
    expect(root.querySelector('strong')?.getAttribute('title')).toBe(name);
    expect(root.querySelector('.catalogue-card')?.getAttribute('aria-label')).toBe(name);

    fixture.componentRef.setInput('compactVehicleTitle', false);
    fixture.detectChanges();
    expect(root.querySelector('strong')?.textContent).toBe(name);
  });

  it('removes only an exact metadata colour suffix after a middle dot', () => {
    const fixture = TestBed.createComponent(CatalogueCard);
    fixture.componentRef.setInput('query', {});
    fixture.componentRef.setInput('compactVehicleTitle', true);
    fixture.componentRef.setInput('item', {
      ...record,
      name: 'Russo-Balt S24/30 Double Phaeton · Ivory',
      colour_name: 'Ivory',
    });
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('strong')?.textContent).toBe(
      'Russo-Balt S24/30 Double Phaeton',
    );

    fixture.componentRef.setInput('item', {
      ...record,
      name: 'Russo-Balt S24/30 Double Phaeton · Ivory / Blue',
      colour_name: 'Blue',
    });
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('strong')?.textContent).toBe(
      'Russo-Balt S24/30 Double Phaeton · Ivory / Blue',
    );
  });
});
