import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Subject, of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { FeedItem, FeedResponse, FeedService } from '../core/feed.service';
import { FeedPage } from './feed-page';

describe('FeedPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('renders all supported safe Activity cards without future interaction controls', async () => {
    const fixture = await createFixture({
      items: [
        activity(
          'collection-1',
          'collection_published',
          'collection',
          'Public shelf',
          '/u/a/collections/shelf',
        ),
        activity('item-1', 'item_published', 'item', 'Public model', '/u/a/items/item-1', true),
        activity(
          'contribution-1',
          'catalogue_contribution_published',
          'catalogue_contribution',
          'Catalogue model',
          null,
        ),
      ],
      next_cursor: null,
    });
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('New public collection from');
    expect(text).toContain('New public item from');
    expect(text).toContain('Catalogue contribution from');
    expect(text).toContain('Prototype illustration');
    expect(text).toContain('Catalogue identity is shown without a separate public Catalogue route');
    expect(text).not.toContain('Like');
    expect(text).not.toContain('Bookmark');
    expect(text).not.toContain('Comment');
  });

  it('distinguishes recommendation-free empty and failed states with retry', async () => {
    const empty = await createFixture({ items: [], next_cursor: null });
    const emptyText = (empty.nativeElement as HTMLElement).textContent ?? '';
    expect(emptyText).toContain('Your feed is empty');
    expect(emptyText).toContain('Follow public collectors');
    expect(emptyText).not.toContain('Suggested');
    TestBed.resetTestingModule();

    const service = {
      list: vi.fn(() => throwError(() => new Error('offline'))),
      errorMessage: () => 'Your feed could not be loaded. Try again.',
    };
    const failed = await configuredFixture(service);
    const text = (failed.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Your feed could not be loaded');
    expect(text).toContain('Retry');
  });

  it('appends cursor pages and ignores an older initial response after retry', async () => {
    const oldRequest = new Subject<FeedResponse>();
    const fresh = {
      items: [activity('new', 'item_published', 'item', 'Fresh item', '/u/a/items/new')],
      next_cursor: 'next',
    };
    const next = {
      items: [
        activity(
          'older',
          'collection_published',
          'collection',
          'Older shelf',
          '/u/a/collections/older',
        ),
      ],
      next_cursor: null,
    };
    const service = {
      list: vi
        .fn()
        .mockReturnValueOnce(oldRequest)
        .mockReturnValueOnce(of(fresh))
        .mockReturnValueOnce(of(next)),
      errorMessage: () => 'Feed unavailable',
    };
    const fixture = await configuredFixture(service);
    (fixture.componentInstance as unknown as { retry(): void }).retry();
    fixture.detectChanges();
    oldRequest.next({
      items: [activity('stale', 'item_published', 'item', 'Stale item', '/u/a/items/stale')],
      next_cursor: null,
    });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Fresh item');
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('Stale item');

    (fixture.componentInstance as unknown as { loadMore(): void }).loadMore();
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Fresh item');
    expect(text).toContain('Older shelf');
    expect(text).toContain('No more activity');
  });
});

function activity(
  id: string,
  type: 'collection_published' | 'item_published' | 'catalogue_contribution_published',
  kind: 'collection' | 'item' | 'catalogue_contribution',
  title: string,
  route: string | null,
  illustrated = false,
): FeedItem {
  return {
    activity_id: id,
    activity_type: type,
    created_at: '2026-09-21T12:00:00Z',
    actor: { handle: 'collector-a', display_name: 'Collector A' },
    subject: {
      kind,
      title,
      route,
      context: kind === 'catalogue_contribution' ? ('correction' as const) : null,
      catalogue:
        kind === 'collection'
          ? null
          : {
              name: 'Catalogue identity',
              manufacturer: 'Maker',
              brand: null,
              series: null,
              scale: '1:43',
              primary_image: illustrated
                ? {
                    media_id: 'media-1',
                    url: 'https://example.test/image.webp',
                    url_expires_at: '2026-09-21T13:00:00Z',
                    media_type: 'image/webp',
                    width: 320,
                    height: 240,
                    view_type: 'prototype',
                    content_kind: 'prototype_illustration' as const,
                    prototype_granularity: 'base_vehicle' as const,
                    alt_text: 'Prototype illustration',
                    attribution_required: false,
                    public_attribution: null,
                  }
                : null,
            },
    },
  };
}

async function createFixture(result: FeedResponse): Promise<ComponentFixture<FeedPage>> {
  return configuredFixture({
    list: vi.fn(() => of(result)),
    errorMessage: () => 'Feed unavailable',
  });
}

async function configuredFixture(service: {
  list: ReturnType<typeof vi.fn>;
  errorMessage: (error: unknown) => string;
}): Promise<ComponentFixture<FeedPage>> {
  await TestBed.configureTestingModule({
    imports: [FeedPage],
    providers: [provideRouter([]), { provide: FeedService, useValue: service }],
  }).compileComponents();
  const fixture = TestBed.createComponent(FeedPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}
