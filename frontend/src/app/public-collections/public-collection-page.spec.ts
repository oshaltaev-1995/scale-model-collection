import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { PublicCollectionService } from '../core/public-collection.service';
import { PublicCollectionPage } from './public-collection-page';

const query = new BehaviorSubject(convertToParamMap({}));
const projection = {
  slug: 'soviet-models',
  name: 'Soviet models',
  description: 'A public shelf',
  owner: { handle: 'collector-43', display_name: 'Collector 43' },
  items: [
    {
      public_id: 'item-public',
      name: 'ВАЗ-2101',
      description: null,
      vehicle_type: 'car',
      prototype_brand: 'ВАЗ',
      prototype_model: '2101',
      model_manufacturer: 'Тантал',
      model_number: 'A9',
      article_number: null,
      series: 'Numbered',
      scale: '1:43',
      colour: 'Red',
      colour_hex: '#AA0000',
      production_date: null,
      condition: 'excellent',
      catalogue: {
        name: 'ВАЗ-2101',
        manufacturer: 'Тантал',
        brand: 'ВАЗ',
        series: null,
        scale: '1:43',
        primary_image: {
          media_id: 'media-safe',
          url: '/catalogue-safe.webp',
          url_expires_at: '2026-09-16T12:00:00Z',
          media_type: 'image/webp',
          width: 320,
          height: 200,
          view_type: 'general',
          content_kind: 'prototype_illustration' as const,
          prototype_granularity: 'exact_modification' as const,
          alt_text: 'ВАЗ-2101 prototype',
          attribution_required: false,
          public_attribution: null,
        },
      },
    },
  ],
  page: 1,
  page_size: 24,
  total: 1,
};

async function render(response = of(projection)) {
  const api = { getCollection: vi.fn(() => response), isNotFound: vi.fn(() => false) };
  await TestBed.configureTestingModule({
    imports: [PublicCollectionPage],
    providers: [
      provideRouter([]),
      { provide: PublicCollectionService, useValue: api },
      {
        provide: ActivatedRoute,
        useValue: {
          snapshot: {
            paramMap: convertToParamMap({
              handle: 'collector-43',
              collectionSlug: 'soviet-models',
            }),
          },
          queryParamMap: query.asObservable(),
        },
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(PublicCollectionPage);
  fixture.detectChanges();
  return { fixture, api };
}

describe('PublicCollectionPage', () => {
  it('renders only the public read projection with prototype semantics', async () => {
    const { fixture } = await render();
    const text = fixture.nativeElement.textContent;
    expect(text).toContain('Soviet models');
    expect(text).toContain('Collector 43');
    expect(text).toContain('ВАЗ-2101');
    expect(text).toContain('Prototype illustration');
    expect(text).toContain('Exact prototype');
    expect(fixture.nativeElement.querySelector('img').src).toContain('catalogue-safe.webp');
    expect(text).not.toContain('seller');
    expect(text).not.toContain('valuation');
  });

  it('uses the same neutral unavailable view for a missing resource', async () => {
    const failure = throwError(() => new Error('not found'));
    const { fixture, api } = await render(failure);
    api.isNotFound.mockReturnValue(true);
    fixture.componentInstance.ngOnInit();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('This public collection is not available');
    expect(fixture.nativeElement.textContent).not.toContain('private');
  });
});
