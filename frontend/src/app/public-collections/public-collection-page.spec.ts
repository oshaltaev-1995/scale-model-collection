import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import {
  PublicCollectionPage as Projection,
  PublicCollectionService,
} from '../core/public-collection.service';
import { SavedContentService } from '../core/saved-content.service';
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

async function render(
  response: import('rxjs').Observable<Projection> = of(projection),
  authenticated = false,
  params: Record<string, string> = {},
) {
  query.next(convertToParamMap(params));
  const api = { getCollection: vi.fn(() => response), isNotFound: vi.fn(() => false) };
  const saved = {
    collectionState: vi.fn(() =>
      of({ can_save: true, viewer_saved: false, saved_id: null, reason: 'available' }),
    ),
    saveCollection: vi.fn(() =>
      of({ saved_id: 'saved-collection', target_kind: 'collection', viewer_saved: true }),
    ),
    remove: vi.fn(() => of(undefined)),
    errorMessage: vi.fn(() => 'Saved unavailable'),
  };
  await TestBed.configureTestingModule({
    imports: [PublicCollectionPage],
    providers: [
      provideRouter([]),
      { provide: PublicCollectionService, useValue: api },
      {
        provide: AuthService,
        useValue: { ensureInitialized: vi.fn(() => of(authenticated ? {} : null)) },
      },
      { provide: SavedContentService, useValue: saved },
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
  await fixture.whenStable();
  fixture.detectChanges();
  return { fixture, api, saved };
}

describe('PublicCollectionPage', () => {
  it('renders the public read projection without technical image overlays', async () => {
    const { fixture } = await render();
    const text = fixture.nativeElement.textContent;
    expect(text).toContain('Soviet models');
    expect(text).toContain('Collector 43');
    expect(text).toContain('ВАЗ-2101');
    expect(text).not.toContain('Prototype illustration');
    expect(text).not.toContain('Exact prototype');
    expect(fixture.nativeElement.querySelector('img').src).toContain('catalogue-safe.webp');
    expect(text).not.toContain('seller');
    expect(text).not.toContain('valuation');
  });

  it('uses only the guest projection during a visitor preview and falls back after photo revocation', async () => {
    const photo = { url: '/api/v1/items/example/public-photo', width: 800, height: 400 };
    const selected = { ...projection, items: [{ ...projection.items[0], selected_photo: photo }] };
    const id = 'c3317f9d-0ece-4f9e-921a-e10fd4795415';
    const { fixture, api, saved } = await render(of(selected), true, { preview: id });
    expect(api.getCollection).toHaveBeenCalledWith('collector-43', 'soviet-models', 1);
    expect(saved.collectionState).not.toHaveBeenCalled();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.preview-return')?.getAttribute('href')).toContain(
      'collection=' + id,
    );
    expect(root.querySelector('.item-card')?.getAttribute('href')).toContain('preview=' + id);
    const bitmap = root.querySelector('img')!;
    expect(bitmap.getAttribute('src')).toBe(photo.url);
    bitmap.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(root.querySelector('img')?.getAttribute('src')).toBe('/catalogue-safe.webp');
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

  it('keeps personalized Save state separate from the anonymous public projection', async () => {
    const { fixture, saved } = await render(of(projection), true);
    const button = (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>(
      '.save-action',
    );
    expect(button?.getAttribute('aria-pressed')).toBe('false');
    expect(button?.textContent).toContain('Add to bookmarks');
    button?.click();
    fixture.detectChanges();
    expect(saved.saveCollection).toHaveBeenCalledWith('collector-43', 'soviet-models');
    expect(button?.getAttribute('aria-pressed')).toBe('true');
    expect(button?.textContent).toContain('Remove from bookmarks');
  });
});
