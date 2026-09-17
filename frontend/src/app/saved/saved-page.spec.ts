import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { SavedContentService, SavedPageResponse } from '../core/saved-content.service';
import { SavedPage } from './saved-page';

describe('SavedPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('renders public-safe targets and a detail-free unavailable relationship', async () => {
    const fixture = await render({
      items: [
        {
          saved_id: 'saved-public',
          saved_at: '2026-09-23T10:00:00Z',
          target_kind: 'item',
          available: true,
          owner: { handle: 'public-owner', display_name: 'Public Owner' },
          collection: null,
          item: {
            public_id: 'public-item',
            name: 'Public model',
            description: null,
            vehicle_type: null,
            prototype_brand: null,
            prototype_model: null,
            model_manufacturer: null,
            model_number: null,
            article_number: null,
            series: null,
            scale: '1:43',
            colour: null,
            colour_hex: null,
            production_date: null,
            condition: null,
            catalogue: null,
            collection: null,
          },
        },
        {
          saved_id: 'saved-private',
          saved_at: '2026-09-23T09:00:00Z',
          target_kind: 'collection',
          available: false,
          owner: null,
          collection: null,
          item: null,
        },
      ],
      page: 1,
      page_size: 24,
      total: 2,
    });
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Public model');
    expect(text).toContain('Public Owner');
    expect(text).toContain('Content unavailable');
    expect(text).not.toContain('private title');
    expect(text).not.toContain('private owner');
    expect(text).toContain('Wishlist tracks models you may want to acquire');
  });

  it('shows a recommendation-free empty state', async () => {
    const fixture = await render({ items: [], page: 1, page_size: 24, total: 0 });
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Nothing saved yet');
    expect(text).not.toContain('Suggested');
  });
});

async function render(result: SavedPageResponse): Promise<ComponentFixture<SavedPage>> {
  await TestBed.configureTestingModule({
    imports: [SavedPage],
    providers: [
      provideRouter([]),
      {
        provide: ActivatedRoute,
        useValue: { queryParamMap: of(convertToParamMap({})) },
      },
      {
        provide: SavedContentService,
        useValue: {
          list: vi.fn(() => of(result)),
          remove: vi.fn(() => of(undefined)),
          errorMessage: vi.fn(() => 'Saved unavailable'),
        },
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(SavedPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}
