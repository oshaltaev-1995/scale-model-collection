import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { PublicCollectionService } from '../core/public-collection.service';
import { PublicItemPage } from './public-item-page';

describe('PublicItemPage', () => {
  it('shows a standalone public item without inventing private parent or owner data', async () => {
    const item = {
      public_id: 'item-public',
      name: 'Москвич-408',
      description: 'Factory model',
      vehicle_type: 'car',
      prototype_brand: 'Москвич',
      prototype_model: '408',
      model_manufacturer: 'Тантал',
      model_number: 'A1',
      article_number: null,
      series: 'Numbered',
      scale: '1:43',
      colour: 'Blue',
      colour_hex: '#0000AA',
      production_date: null,
      condition: 'excellent',
      catalogue: null,
      owner: { handle: 'collector-43', display_name: 'Collector 43' },
      collection: null,
    };
    const api = { getItem: vi.fn(() => of(item)), isNotFound: vi.fn(() => false) };
    await TestBed.configureTestingModule({
      imports: [PublicItemPage],
      providers: [
        provideRouter([]),
        { provide: PublicCollectionService, useValue: api },
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: {
              paramMap: convertToParamMap({ handle: 'collector-43', publicItemId: 'item-public' }),
            },
          },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(PublicItemPage);
    fixture.detectChanges();
    const text = fixture.nativeElement.textContent;
    expect(text).toContain('Москвич-408');
    expect(text).toContain('Collector 43');
    expect(text).toContain('No public image');
    expect(text).not.toContain('Private shelf');
    expect(text).not.toContain('purchase');
    expect(text).not.toContain('seller');
  });
});
