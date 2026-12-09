import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter, Router } from '@angular/router';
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
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    TestBed.resetTestingModule();
  });

  it('renders mixed safe targets and a detail-free unavailable relationship', async () => {
    const { fixture } = await render(publicPage);
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Public model');
    expect(text).toContain('Public Owner');
    expect(text).toContain('This content is currently unavailable');
    expect(text).not.toContain('private title');
    expect(text).not.toContain('private owner');
    expect(text).toContain('Favourites remain');
  });

  it('uses compact text-first rows when Saved content has no image', async () => {
    const { fixture } = await render(publicPage);
    const cards = [
      ...(fixture.nativeElement as HTMLElement).querySelectorAll<HTMLElement>('.saved-card'),
    ];
    expect(cards).toHaveLength(2);
    expect(cards[0]?.classList).toContain('no-media');
    expect(cards[0]?.querySelector('.image-frame')).toBeNull();
    expect(cards[1]?.classList).toContain('unavailable');
    expect(cards[1]?.querySelector('.image-frame')).toBeNull();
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

  it('does not present rows, totals or pagination from another filter after a failed read', async () => {
    const query = new BehaviorSubject(convertToParamMap({ kind: 'all' }));
    const postsPage: UnifiedSavedPageResponse = {
      items: [],
      next_cursor: null,
      total: 0,
      kind: 'posts',
    };
    const listUnified = vi
      .fn()
      .mockReturnValueOnce(of(publicPage))
      .mockReturnValueOnce(throwError(() => new Error('posts unavailable')))
      .mockReturnValueOnce(of(postsPage));
    const { fixture } = await render(publicPage, query, listUnified);

    query.next(convertToParamMap({ kind: 'posts' }));
    await fixture.whenStable();
    fixture.detectChanges();

    const failedText = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(failedText).toContain('Saved unavailable');
    expect(failedText).not.toContain('Public model');
    expect(fixture.nativeElement.querySelector('.saved-count')).toBeNull();
    expect(failedText).not.toContain('Next');

    const retry = [...fixture.nativeElement.querySelectorAll('button')].find((button: Element) =>
      button.textContent?.includes('Retry'),
    ) as HTMLButtonElement;
    retry.click();
    await fixture.whenStable();
    expect(listUnified).toHaveBeenLastCalledWith('posts', null);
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
      (button: Element) => button.textContent?.trim() === 'Remove from Saved',
    ) as HTMLButtonElement[];
    buttons[0]?.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(removeUnified).toHaveBeenCalledWith('public_content', 'shared-saved-id');
    expect(fixture.nativeElement.textContent).not.toContain('Public model');
    expect(fixture.nativeElement.textContent).toContain('This content is currently unavailable');
    expect(
      [...fixture.nativeElement.querySelectorAll('button')].filter(
        (button: Element) => button.textContent?.trim() === 'Remove from Saved',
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

  it('does not double-decrement a fresh visit when an old removal completes late', async () => {
    const query = new BehaviorSubject(convertToParamMap({ kind: 'all' }));
    const removeResponse = new Subject<undefined>();
    const postsPage: UnifiedSavedPageResponse = {
      items: [],
      next_cursor: null,
      total: 0,
      kind: 'posts',
    };
    const freshAll: UnifiedSavedPageResponse = {
      ...publicPage,
      items: [publicPage.items[1]],
      next_cursor: null,
      total: 1,
    };
    const listUnified = vi
      .fn()
      .mockReturnValueOnce(of(publicPage))
      .mockReturnValueOnce(of(postsPage))
      .mockReturnValueOnce(of(freshAll))
      .mockReturnValueOnce(throwError(() => new Error('refresh unavailable')));
    const { fixture } = await render(
      publicPage,
      query,
      listUnified,
      vi.fn(() => removeResponse),
    );

    const remove = [...fixture.nativeElement.querySelectorAll('button')].find((button: Element) =>
      button.textContent?.includes('Remove'),
    ) as HTMLButtonElement;
    remove.click();
    query.next(convertToParamMap({ kind: 'posts' }));
    query.next(convertToParamMap({ kind: 'all' }));
    await fixture.whenStable();
    fixture.detectChanges();

    removeResponse.next(undefined);
    removeResponse.complete();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(fixture.nativeElement.querySelector('.saved-count strong')?.textContent).toBe('1');
    expect(text).toContain('This content is currently unavailable');
    expect(text).not.toContain('The content was removed from Saved.');
    expect(listUnified).toHaveBeenCalledTimes(3);
  });

  it('does not double-decrement after a same-view refresh already reflects a pending removal', async () => {
    const removeResponse = new Subject<undefined>();
    const freshAll: UnifiedSavedPageResponse = {
      ...publicPage,
      items: [publicPage.items[1]],
      next_cursor: null,
      total: 1,
    };
    const listUnified = vi
      .fn()
      .mockReturnValueOnce(of(publicPage))
      .mockReturnValueOnce(of(freshAll))
      .mockReturnValueOnce(throwError(() => new Error('refresh unavailable')));
    const { fixture } = await render(
      publicPage,
      new BehaviorSubject(convertToParamMap({ kind: 'all' })),
      listUnified,
      vi.fn(() => removeResponse),
    );

    const buttons = [...fixture.nativeElement.querySelectorAll('button')] as HTMLButtonElement[];
    buttons.find((button) => button.textContent?.includes('Remove'))?.click();
    buttons.find((button) => button.textContent?.includes('Refresh'))?.click();
    await fixture.whenStable();
    removeResponse.next(undefined);
    removeResponse.complete();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('.saved-count strong')?.textContent).toBe('1');
  });

  it('does not use arbitrary browser history as the previous Saved page', async () => {
    const historyBack = vi.spyOn(window.history, 'back').mockImplementation(() => undefined);
    const query = new BehaviorSubject(convertToParamMap({ kind: 'all', cursor: 'direct-page' }));
    const { fixture } = await render(
      { ...publicPage, next_cursor: null },
      query,
      vi.fn(() => of({ ...publicPage, next_cursor: null })),
    );
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);

    const previous = [...fixture.nativeElement.querySelectorAll('button')].find((button: Element) =>
      button.textContent?.includes('Return to first page'),
    ) as HTMLButtonElement;
    previous.click();

    expect(historyBack).not.toHaveBeenCalled();
    expect(navigate).toHaveBeenCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: { kind: 'all', cursor: null, savedReturn: null },
    });
  });

  it('records the current Saved page as the predecessor before following Next', async () => {
    const rememberPredecessor = vi.fn();
    const { fixture } = await render(
      publicPage,
      new BehaviorSubject(convertToParamMap({ kind: 'all' })),
      vi.fn(() => of(publicPage)),
      vi.fn(() => of(undefined)),
      { rememberPredecessor },
    );

    const next = [...fixture.nativeElement.querySelectorAll('a')].find((link: Element) =>
      link.textContent?.includes('Next'),
    ) as HTMLAnchorElement;
    next.click();

    expect(rememberPredecessor).toHaveBeenCalledWith('viewer-a', 'all', 'next-cursor', null);
  });

  it('uses the account-scoped Saved predecessor after returning from a target', async () => {
    const query = new BehaviorSubject(
      convertToParamMap({
        kind: 'posts',
        cursor: 'page-2',
        savedReturn: '11111111-1111-4111-8111-111111111111',
      }),
    );
    const { fixture } = await render(
      { ...publicPage, kind: 'posts', next_cursor: null },
      query,
      vi.fn(() => of({ ...publicPage, kind: 'posts', next_cursor: null })),
      vi.fn(() => of(undefined)),
      { predecessor: vi.fn(() => ({ cursor: 'page-1' })), validKey: () => true },
    );
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);

    const previous = [...fixture.nativeElement.querySelectorAll('button')].find((button: Element) =>
      button.textContent?.includes('Previous'),
    ) as HTMLButtonElement;
    previous.click();

    expect(navigate).toHaveBeenCalledWith([], {
      relativeTo: TestBed.inject(ActivatedRoute),
      queryParams: { kind: 'posts', cursor: 'page-1', savedReturn: null },
    });
  });

  it('offers the known Previous page when a cursor page becomes empty', async () => {
    const query = new BehaviorSubject(convertToParamMap({ kind: 'posts', cursor: 'page-2' }));
    const emptyPage: UnifiedSavedPageResponse = {
      items: [],
      next_cursor: null,
      total: 24,
      kind: 'posts',
    };
    const { fixture } = await render(
      emptyPage,
      query,
      vi.fn(() => of(emptyPage)),
      undefined,
      {
        predecessor: vi.fn(() => ({ cursor: 'page-1' })),
      },
    );

    const previous = [...fixture.nativeElement.querySelectorAll('button')].find((button: Element) =>
      button.textContent?.includes('Previous'),
    );
    expect(previous).toBeTruthy();
  });

  it('drops queued return focus after the route visit changes', async () => {
    vi.stubGlobal('CSS', { escape: (value: string) => value });
    const callbacks: FrameRequestCallback[] = [];
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback) => {
      callbacks.push(callback);
      return callbacks.length;
    });
    const scrollTo = vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined);
    const query = new BehaviorSubject(
      convertToParamMap({
        kind: 'all',
        savedReturn: '11111111-1111-4111-8111-111111111111',
      }),
    );
    const postsPage: UnifiedSavedPageResponse = {
      items: [],
      next_cursor: null,
      total: 0,
      kind: 'posts',
    };
    const { fixture } = await render(
      publicPage,
      query,
      vi.fn().mockReturnValueOnce(of(publicPage)).mockReturnValueOnce(of(postsPage)),
      undefined,
      {
        validKey: () => true,
        read: vi.fn(() => ({
          version: 1,
          userId: 'viewer-a',
          savedAt: Date.now(),
          kind: 'all',
          cursor: null,
          scrollY: 640,
          focusEntryKey: 'public_content:saved-public',
        })),
      },
    );
    const queuedBeforeNavigation = [...callbacks];
    expect(queuedBeforeNavigation.length).toBeGreaterThan(0);

    query.next(convertToParamMap({ kind: 'posts' }));
    await fixture.whenStable();
    fixture.detectChanges();
    queuedBeforeNavigation.forEach((callback) => callback(0));

    expect(scrollTo).not.toHaveBeenCalled();
    expect(document.activeElement?.textContent).not.toContain('Public model');
  });

  it('keeps two overlapping confirmed removals authoritative when refreshes fail', async () => {
    const first = new Subject<undefined>();
    const second = new Subject<undefined>();
    const listUnified = vi
      .fn()
      .mockReturnValueOnce(of(publicPage))
      .mockReturnValue(throwError(() => new Error('refresh unavailable')));
    const removeUnified = vi
      .fn()
      .mockImplementationOnce(() => first)
      .mockImplementationOnce(() => second);
    const { fixture } = await render(
      publicPage,
      new BehaviorSubject(convertToParamMap({ kind: 'all' })),
      listUnified,
      removeUnified,
    );
    const buttons = [
      ...fixture.nativeElement.querySelectorAll('.remove-action'),
    ] as HTMLButtonElement[];
    buttons.forEach((button) => button.click());

    first.next(undefined);
    first.complete();
    second.next(undefined);
    second.complete();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('.saved-count strong')?.textContent).toBe('0');
    expect(fixture.nativeElement.querySelectorAll('.saved-card')).toHaveLength(0);
    expect(removeUnified).toHaveBeenCalledTimes(2);
  });

  it('leaves a relationship available for retry after Remove fails', async () => {
    const failure = new Subject<undefined>();
    const { fixture } = await render(
      publicPage,
      new BehaviorSubject(convertToParamMap({ kind: 'all' })),
      vi.fn(() => of(publicPage)),
      vi.fn(() => failure),
    );
    const remove = fixture.nativeElement.querySelector('.remove-action') as HTMLButtonElement;
    remove.click();
    failure.error(new Error('remove unavailable'));
    await fixture.whenStable();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Public model');
    expect(fixture.nativeElement.querySelector('.saved-count strong')?.textContent).toBe('2');
    expect(remove.disabled).toBe(false);
    expect(fixture.nativeElement.textContent).toContain('Saved unavailable');
  });

  it('isolates a late Remove confirmation from a different signed-in account', async () => {
    const response = new Subject<undefined>();
    const listUnified = vi.fn(() => of(publicPage));
    const { fixture, authUser } = await render(
      publicPage,
      new BehaviorSubject(convertToParamMap({ kind: 'all' })),
      listUnified,
      vi.fn(() => response),
    );
    (fixture.nativeElement.querySelector('.remove-action') as HTMLButtonElement).click();

    authUser.set({ id: 'viewer-b' });
    fixture.detectChanges();
    await fixture.whenStable();
    response.next(undefined);
    response.complete();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Public model');
    expect(fixture.nativeElement.querySelector('.saved-count strong')?.textContent).toBe('2');
    expect(fixture.nativeElement.textContent).not.toContain('The content was removed from Saved.');
  });

  it('drops pending list and Remove callbacks when the page is destroyed', async () => {
    const listResponse = new Subject<UnifiedSavedPageResponse>();
    const removeResponse = new Subject<undefined>();
    const { fixture } = await render(
      publicPage,
      new BehaviorSubject(convertToParamMap({ kind: 'all' })),
      vi.fn().mockReturnValueOnce(of(publicPage)).mockReturnValueOnce(listResponse),
      vi.fn(() => removeResponse),
    );
    (fixture.nativeElement.querySelector('.remove-action') as HTMLButtonElement).click();
    const refresh = [...fixture.nativeElement.querySelectorAll('button')].find((button: Element) =>
      button.textContent?.includes('Refresh'),
    ) as HTMLButtonElement;
    refresh.click();
    fixture.destroy();

    expect(() => {
      listResponse.next(publicPage);
      listResponse.complete();
      removeResponse.next(undefined);
      removeResponse.complete();
    }).not.toThrow();
  });
});

async function render(
  result: UnifiedSavedPageResponse,
  query = new BehaviorSubject(convertToParamMap({ kind: 'all' })),
  listUnified = vi.fn(() => of(result)),
  removeUnified = vi.fn(() => of(undefined)),
  returnContextOverrides: Record<string, unknown> = {},
): Promise<{
  fixture: ComponentFixture<SavedPage>;
  listUnified: ReturnType<typeof vi.fn>;
  authUser: ReturnType<typeof signal<{ id: string } | null>>;
}> {
  const authUser = signal<{ id: string } | null>({ id: 'viewer-a' });
  await TestBed.configureTestingModule({
    imports: [SavedPage],
    providers: [
      provideRouter([]),
      { provide: ActivatedRoute, useValue: { queryParamMap: query } },
      { provide: AuthService, useValue: { user: authUser } },
      {
        provide: SavedReturnContextService,
        useValue: {
          validKey: () => false,
          createKey: () => '11111111-1111-4111-8111-111111111111',
          save: vi.fn(),
          read: vi.fn(() => null),
          rememberPredecessor: vi.fn(),
          predecessor: vi.fn(() => null),
          ...returnContextOverrides,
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
  return { fixture, listUnified, authUser };
}
