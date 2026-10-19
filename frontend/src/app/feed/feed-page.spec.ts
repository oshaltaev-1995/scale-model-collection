import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Subject, of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { FeedItem, FeedResponse, FeedService } from '../core/feed.service';
import { SavedContentService } from '../core/saved-content.service';
import { FeedPage } from './feed-page';

describe('FeedPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('renders all supported safe Activity cards with only the minimal Like control', async () => {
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
    expect(text).not.toContain('Prototype illustration');
    expect(fixture.nativeElement.querySelector('app-info-disclosure')).not.toBeNull();
    expect(text).toContain('Catalogue identity is shown without a separate public Catalogue route');
    expect(text).toContain('Like');
    expect(text).not.toContain('Bookmark');
    expect(text).not.toContain('Comment');
    const buttons = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll<HTMLButtonElement>('.like-toggle'),
    );
    expect(buttons).toHaveLength(3);
    expect(buttons[0].getAttribute('aria-pressed')).toBe('false');
    const saveButtons = (fixture.nativeElement as HTMLElement).querySelectorAll('.save-toggle');
    expect(saveButtons).toHaveLength(2);
  });

  it('distinguishes recommendation-free empty and failed states with retry', async () => {
    const empty = await createFixture({ items: [], next_cursor: null });
    const emptyText = (empty.nativeElement as HTMLElement).textContent ?? '';
    expect(emptyText).toContain('Your feed is empty');
    expect(emptyText).toContain('Follow public collectors');
    expect(emptyText).not.toContain('Suggested');
    TestBed.resetTestingModule();

    const service = {
      ...serviceStub({ items: [], next_cursor: null }),
      list: vi.fn(() => throwError(() => new Error('offline'))),
      errorMessage: vi.fn(() => 'Your feed could not be loaded. Try again.'),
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
      ...serviceStub({ items: [], next_cursor: null }),
      list: vi
        .fn()
        .mockReturnValueOnce(oldRequest)
        .mockReturnValueOnce(of(fresh))
        .mockReturnValueOnce(of(next)),
      errorMessage: vi.fn(() => 'Feed unavailable'),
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

  it('applies authoritative Like state to only the targeted card', async () => {
    const service = serviceStub({
      items: [
        activity('item-1', 'item_published', 'item', 'First item', '/u/a/items/one'),
        activity('item-2', 'item_published', 'item', 'Second item', '/u/a/items/two'),
      ],
      next_cursor: null,
    });
    const mutation = new Subject<{
      activity_id: string;
      like_count: number;
      viewer_liked: boolean;
    }>();
    service.like.mockReturnValue(mutation);
    const fixture = await configuredFixture(service);
    const buttons = (fixture.nativeElement as HTMLElement).querySelectorAll<HTMLButtonElement>(
      '.like-toggle',
    );
    buttons[0].click();
    fixture.detectChanges();
    expect(service.like).toHaveBeenCalledWith('item-1');
    expect(buttons[0].disabled).toBe(true);
    mutation.next({ activity_id: 'item-1', like_count: 1, viewer_liked: true });
    fixture.detectChanges();
    expect(buttons[0].getAttribute('aria-pressed')).toBe('true');
    expect(buttons[0].textContent).toContain('Liked');
    expect(buttons[0].textContent).toContain('1');
    expect(buttons[1].getAttribute('aria-pressed')).toBe('false');

    service.unlike.mockReturnValue(
      of({ activity_id: 'item-1', like_count: 0, viewer_liked: false }),
    );
    buttons[0].click();
    fixture.detectChanges();
    expect(service.unlike).toHaveBeenCalledWith('item-1');
    expect(buttons[0].getAttribute('aria-pressed')).toBe('false');
  });

  it('keeps state on mutation failure and reports the error accessibly', async () => {
    const service = serviceStub({
      items: [activity('failed', 'item_published', 'item', 'Failed item', '/u/a/items/failed')],
      next_cursor: null,
    });
    service.like.mockReturnValue(throwError(() => new Error('offline')));
    service.reactionErrorMessage.mockReturnValue('Your Like could not be updated. Try again.');
    const fixture = await configuredFixture(service);
    const button = (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>(
      '.like-toggle',
    );
    button?.click();
    fixture.detectChanges();
    expect(button?.getAttribute('aria-pressed')).toBe('false');
    const alert = (fixture.nativeElement as HTMLElement).querySelector('[role="alert"]');
    expect(alert?.textContent).toContain('Your Like could not be updated');
  });

  it('refreshes the Feed when Save reports that a stale target is unavailable', async () => {
    const initial = {
      items: [activity('stale-save', 'item_published', 'item', 'Withdrawn item', '/u/a/items/x')],
      next_cursor: null,
    };
    const service = serviceStub(initial);
    const saved = {
      saveCollection: vi.fn(),
      saveItem: vi.fn(() =>
        throwError(
          () =>
            new HttpErrorResponse({
              status: 404,
              error: { detail: { code: 'SAVED_TARGET_UNAVAILABLE' } },
            }),
        ),
      ),
      remove: vi.fn(() => of(undefined)),
      errorMessage: vi.fn(() => 'This content is no longer available.'),
      targetUnavailable: vi.fn(() => true),
    };
    service.list
      .mockReset()
      .mockReturnValueOnce(of(initial))
      .mockReturnValueOnce(of({ items: [], next_cursor: null }));
    const fixture = await configuredFixture(service, saved);
    const button = (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>(
      '.save-toggle',
    );
    button?.click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(saved.targetUnavailable).toHaveBeenCalled();
    expect(service.list).toHaveBeenCalledTimes(2);
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('Withdrawn item');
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
    like_count: 0,
    viewer_liked: false,
    save_target:
      kind === 'collection'
        ? {
            kind: 'collection',
            collection_slug: 'public-shelf',
            public_item_id: null,
            viewer_saved: false,
            saved_id: null,
          }
        : kind === 'item'
          ? {
              kind: 'item',
              collection_slug: null,
              public_item_id: id,
              viewer_saved: false,
              saved_id: null,
            }
          : null,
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
  return configuredFixture(serviceStub(result));
}

function serviceStub(result: FeedResponse) {
  return {
    list: vi.fn(() => of(result)),
    like: vi.fn(() => of({ activity_id: '', like_count: 0, viewer_liked: false })),
    unlike: vi.fn(() => of({ activity_id: '', like_count: 0, viewer_liked: false })),
    errorMessage: vi.fn(() => 'Feed unavailable'),
    reactionErrorMessage: vi.fn(() => 'Like unavailable'),
    reactionUnavailable: vi.fn(() => false),
  };
}

async function configuredFixture(
  service: ReturnType<typeof serviceStub>,
  savedService: {
    saveCollection: ReturnType<typeof vi.fn>;
    saveItem: ReturnType<typeof vi.fn>;
    remove: ReturnType<typeof vi.fn>;
    errorMessage: ReturnType<typeof vi.fn>;
    targetUnavailable: ReturnType<typeof vi.fn>;
  } = {
    saveCollection: vi.fn(),
    saveItem: vi.fn(() => of({ saved_id: 'saved-1', target_kind: 'item', viewer_saved: true })),
    remove: vi.fn(() => of(undefined)),
    errorMessage: vi.fn(() => 'Saved unavailable'),
    targetUnavailable: vi.fn(() => false),
  },
): Promise<ComponentFixture<FeedPage>> {
  await TestBed.configureTestingModule({
    imports: [FeedPage],
    providers: [
      provideRouter([]),
      { provide: FeedService, useValue: service },
      { provide: SavedContentService, useValue: savedService },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(FeedPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}
