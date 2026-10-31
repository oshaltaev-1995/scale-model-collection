import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { SavedContentService, UnifiedSavedPageResponse } from '../core/saved-content.service';
import { SavedReturnContextService } from '../core/saved-return-context.service';
import { SavedPage } from './saved-page';

const publicPage: UnifiedSavedPageResponse = {
  items: [
    {
      source: 'public_content',
      saved_id: 'saved-public',
      saved_at: '2026-09-23T10:00:00Z',
      target_kind: 'physical_item',
      available: true,
      can_remove: true,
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
      post: null,
    },
    {
      source: 'post',
      saved_id: 'saved-private',
      saved_at: '2026-09-23T09:00:00Z',
      target_kind: 'community_post',
      available: false,
      can_remove: true,
      owner: null,
      collection: null,
      item: null,
      post: null,
    },
  ],
  next_cursor: 'next-cursor',
  total: 2,
  kind: 'all',
};

describe('SavedPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('renders mixed safe targets and a detail-free unavailable relationship', async () => {
    const { fixture } = await render(publicPage);
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Public model');
    expect(text).toContain('Public Owner');
    expect(text).toContain('Currently unavailable');
    expect(text).not.toContain('private title');
    expect(text).not.toContain('private owner');
    expect(text).toContain('Wishlist remains');
  });

  it('does not request a fallback for invalid URL state and recovers explicitly', async () => {
    const query = new BehaviorSubject(convertToParamMap({ kind: 'unknown', cursor: 'bad!' }));
    const { fixture, listUnified } = await render(publicPage, query);
    expect(listUnified).not.toHaveBeenCalled();
    expect(fixture.nativeElement.textContent).toContain('no longer valid');
    expect(fixture.nativeElement.textContent).toContain('Return to first page');
  });

  it('fences an obsolete list response after a filter change', async () => {
    const query = new BehaviorSubject(convertToParamMap({ kind: 'all' }));
    const oldRequest = new Subject<UnifiedSavedPageResponse>();
    const postsPage: UnifiedSavedPageResponse = {
      items: [],
      next_cursor: null,
      total: 0,
      kind: 'posts',
    };
    const listUnified = vi.fn().mockReturnValueOnce(oldRequest).mockReturnValueOnce(of(postsPage));
    const { fixture } = await render(publicPage, query, listUnified);
    query.next(convertToParamMap({ kind: 'posts' }));
    fixture.detectChanges();
    oldRequest.next(publicPage);
    oldRequest.complete();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Nothing saved here yet');
    expect(fixture.nativeElement.textContent).not.toContain('Public model');
  });

  it('keeps confirmed removal out when the following refresh fails', async () => {
    const removeUnified = vi.fn(() => of(undefined));
    const listUnified = vi
      .fn()
      .mockReturnValueOnce(of(publicPage))
      .mockReturnValueOnce(throwError(() => new Error('offline')));
    const { fixture } = await render(
      publicPage,
      new BehaviorSubject(convertToParamMap({ kind: 'all' })),
      listUnified,
      removeUnified,
    );
    const remove = [...fixture.nativeElement.querySelectorAll('button')].find((button: Element) =>
      button.textContent?.includes('Remove'),
    ) as HTMLButtonElement;
    remove.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(removeUnified).toHaveBeenCalledWith('public_content', 'saved-public');
    expect(fixture.nativeElement.textContent).not.toContain('Public model');
    expect(fixture.nativeElement.textContent).toContain('Saved unavailable');
  });

  it('treats the source and saved ID together as relationship identity', async () => {
    const collision: UnifiedSavedPageResponse = {
      ...publicPage,
      items: publicPage.items.map((entry) => ({ ...entry, saved_id: 'shared-saved-id' })),
      next_cursor: null,
    };
    const removeUnified = vi.fn(() => of(undefined));
    const listUnified = vi.fn(() => of(collision));
    const { fixture } = await render(
      collision,
      new BehaviorSubject(convertToParamMap({ kind: 'all' })),
      listUnified,
      removeUnified,
    );

    const buttons = [...fixture.nativeElement.querySelectorAll('button')].filter(
      (button: Element) => button.textContent?.trim() === 'Remove',
    ) as HTMLButtonElement[];
    buttons[0]?.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(removeUnified).toHaveBeenCalledWith('public_content', 'shared-saved-id');
    expect(fixture.nativeElement.textContent).not.toContain('Public model');
    expect(fixture.nativeElement.textContent).toContain('Currently unavailable');
    expect(
      [...fixture.nativeElement.querySelectorAll('button')].filter(
        (button: Element) => button.textContent?.trim() === 'Remove',
      ),
    ).toHaveLength(1);
  });

  it('refreshes the current first page without relying on same-URL navigation', async () => {
    const listUnified = vi.fn(() => of(publicPage));
    const { fixture } = await render(
      publicPage,
      new BehaviorSubject(convertToParamMap({ kind: 'all' })),
      listUnified,
    );

    const refresh = [...fixture.nativeElement.querySelectorAll('button')].find((button: Element) =>
      button.textContent?.includes('Refresh'),
    ) as HTMLButtonElement;
    refresh.click();
    await fixture.whenStable();

    expect(listUnified).toHaveBeenCalledTimes(2);
    expect(listUnified).toHaveBeenLastCalledWith('all', null);
  });
});

async function render(
  result: UnifiedSavedPageResponse,
  query = new BehaviorSubject(convertToParamMap({ kind: 'all' })),
  listUnified = vi.fn(() => of(result)),
  removeUnified = vi.fn(() => of(undefined)),
): Promise<{
  fixture: ComponentFixture<SavedPage>;
  listUnified: ReturnType<typeof vi.fn>;
}> {
  await TestBed.configureTestingModule({
    imports: [SavedPage],
    providers: [
      provideRouter([]),
      { provide: ActivatedRoute, useValue: { queryParamMap: query } },
      { provide: AuthService, useValue: { user: () => ({ id: 'viewer-a' }) } },
      {
        provide: SavedReturnContextService,
        useValue: {
          validKey: () => false,
          createKey: () => '11111111-1111-4111-8111-111111111111',
          save: vi.fn(),
          read: vi.fn(() => null),
        },
      },
      {
        provide: SavedContentService,
        useValue: {
          listUnified,
          removeUnified,
          stateInvalid: vi.fn(() => false),
          errorMessage: vi.fn(() => 'Saved unavailable'),
        },
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(SavedPage);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return { fixture, listUnified };
}
