import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueService } from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { CollectionService } from '../core/collection.service';
import { CommunityFeedPage, CommunityPost, CommunityService } from '../core/community.service';
import { PublicProfileService } from '../core/public-profile.service';
import { ReleaseFeatures } from '../core/release-features';
import { CommunityPage } from './community-page';

const post: CommunityPost = {
  id: 'post-a',
  author: { state: 'active', handle: 'collector', display_name: 'Collector' },
  body: 'A first community note.',
  audience: 'public',
  created_at: '2026-10-09T12:00:00Z',
  updated_at: '2026-10-09T12:00:00Z',
  edited_at: null,
  linked_objects: [],
  media: [],
  is_owner: false,
  reaction_count: 0,
  comment_count: 0,
  viewer_reacted: false,
  viewer_saved: false,
};

describe('CommunityPage', () => {
  const release = { socialEnabled: false };
  let fixture: ComponentFixture<CommunityPage>;
  const get = vi.fn(() => of(post));
  const create = vi.fn(() => of(post));
  const acknowledgeImpressions = vi.fn(() => of({ accepted: 1 }));
  const setPostRecommendationPreference = vi.fn(() =>
    of({ id: 'preference-a', kind: 'not_interested' as const }),
  );
  const clearPostRecommendationPreference = vi.fn(() => of(undefined));
  const suppressRecommendationAuthor = vi.fn(() =>
    of({ id: 'author-preference-a', kind: 'suppress' as const }),
  );
  const clearRecommendationAuthor = vi.fn(() => of(undefined));
  const listSaved = vi.fn(() => of({ items: [], next_cursor: null }));
  const listFeed = vi.fn(() =>
    of<CommunityFeedPage>({
      source: 'for_you',
      items: [post],
      next_cursor: null,
      impression_tokens: { 'post-a': 'signed-token-a' },
    }),
  );

  beforeEach(async () => {
    release.socialEnabled = false;
    sessionStorage.clear();
    get.mockReset();
    create.mockClear();
    listFeed.mockClear();
    acknowledgeImpressions.mockClear();
    setPostRecommendationPreference.mockClear();
    clearPostRecommendationPreference.mockClear();
    suppressRecommendationAuthor.mockClear();
    clearRecommendationAuthor.mockClear();
    listSaved.mockClear();
    await TestBed.configureTestingModule({
      imports: [CommunityPage],
      providers: [
        provideRouter([]),
        { provide: ReleaseFeatures, useValue: release },
        { provide: AuthService, useValue: { user: () => ({ id: 'viewer-a' }) } },
        {
          provide: CommunityService,
          useValue: {
            get,
            create,
            listFeed,
            acknowledgeImpressions,
            setPostRecommendationPreference,
            clearPostRecommendationPreference,
            suppressRecommendationAuthor,
            clearRecommendationAuthor,
            listSaved,
            errorMessage: () => 'Community unavailable',
          },
        },
        {
          provide: PublicProfileService,
          useValue: {
            getOwn: () => of({ handle: 'collector' }),
            isNotFound: () => false,
          },
        },
        { provide: CollectionService, useValue: { listCollections: () => of([]) } },
        { provide: CatalogueService, useValue: { listItems: () => of({ items: [] }) } },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(CommunityPage);
    fixture.detectChanges();
  });

  afterEach(() => {
    sessionStorage.clear();
    TestBed.resetTestingModule();
  });

  it('retains the post and its audience after a wording rejection', async () => {
    await fixture.whenStable();
    const page = fixture.componentInstance;
    page['body'] = 'Test post';
    page['audience'] = 'followers';
    create.mockReturnValueOnce(
      throwError(
        () =>
          new HttpErrorResponse({
            status: 422,
            error: { detail: { code: 'COMMUNITY_WORDING_REJECTED' } },
          }),
      ),
    );
    await page['publish']();
    expect(page['body']).toBe('Test post');
    expect(page['audience']).toBe('followers');
    expect(page['postingRestricted']()).toBe(false);
    expect(page['publishing']()).toBe(false);
    expect(create).toHaveBeenCalledTimes(1);
  });

  it('loads For You by default and publishes required plain text with audience', async () => {
    await fixture.whenStable();
    fixture.detectChanges();
    expect(listFeed).toHaveBeenCalledWith('for_you', null);
    expect(fixture.nativeElement.textContent).toContain('A first community note.');

    const textarea: HTMLTextAreaElement = fixture.nativeElement.querySelector('textarea');
    textarea.value = 'A new collector observation.';
    textarea.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    const buttons = fixture.nativeElement.querySelectorAll(
      'button',
    ) as NodeListOf<HTMLButtonElement>;
    const publish = Array.from(buttons).find((button) =>
      button.textContent?.includes('Publish'),
    ) as HTMLButtonElement;
    publish.click();
    await fixture.whenStable();

    expect(create).toHaveBeenCalledWith({
      body: 'A new collector observation.',
      audience: 'public',
      links: [],
    });
    expect(fixture.nativeElement.textContent).toContain('Your post was shared.');
  });

  it('keeps the feed content-first behind a compact accessible composer disclosure', async () => {
    await fixture.whenStable();
    fixture.detectChanges();
    const composer = (fixture.nativeElement as HTMLElement).querySelector<HTMLDetailsElement>(
      'details.composer',
    );
    expect(composer).not.toBeNull();
    expect(composer?.open).toBe(false);
    expect(composer?.querySelector('summary')?.textContent).toContain('Share with the community');
    expect(composer?.querySelector('button.primary')?.textContent).toContain('Publish');
  });

  it.each(['missing', 'inactive'])('keeps a readable feed when a profile is %s', async (state) => {
    fixture.destroy();
    release.socialEnabled = true;
    Object.assign(TestBed.inject(PublicProfileService), {
      getOwn: () =>
        state === 'missing' ? throwError(() => ({ status: 404 })) : of({ status: 'inactive' }),
      isNotFound: (error: { status: number }) => error.status === 404,
    });
    listFeed.mockClear();
    fixture = TestBed.createComponent(CommunityPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root: HTMLElement = fixture.nativeElement;
    expect(root.querySelector('.compose-toggle')).toBeNull();
    expect(root.querySelector('#feed-composer')).toBeNull();
    expect(root.querySelector('.profile-gate a')).not.toBeNull();
    expect(root.querySelector('.feed-section')?.textContent).toContain(post.body);
    expect(listFeed).toHaveBeenCalledOnce();
  });

  it('keeps a compact two-tab feed and preserves a draft when the profile shortcut is collapsed', async () => {
    fixture.destroy();
    release.socialEnabled = true;
    listFeed.mockClear();
    fixture = TestBed.createComponent(CommunityPage);
    fixture.detectChanges();
    await fixture.whenStable();
    const root: HTMLElement = fixture.nativeElement;
    const toggle = root.querySelector<HTMLButtonElement>('.community-heading .compose-toggle')!;
    const composer = root.querySelector<HTMLElement>('#feed-composer')!;
    expect(toggle.getAttribute('aria-controls')).toBe(composer.id);
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    expect(composer.hidden).toBe(true);
    expect(root.querySelectorAll('[role="tab"]')).toHaveLength(2);
    expect(root.querySelector('a[href="/collectors"]')).toBeNull();
    const router = TestBed.inject(Router);
    await router.navigateByUrl('/?compose=1');
    fixture.detectChanges();
    expect(composer.hidden).toBe(false);
    const body = composer.querySelector('textarea')!;
    body.value = 'Draft from my collection';
    body.dispatchEvent(new Event('input'));
    toggle.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(composer.hidden).toBe(true);
    expect(router.url).toBe('/');
    toggle.click();
    fixture.detectChanges();
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    expect(composer.querySelector('textarea')?.value).toBe('Draft from my collection');
    const tools = composer.querySelectorAll<HTMLButtonElement>('.post-tool');
    body.setSelectionRange(0, 5);
    tools[2].click();
    fixture.detectChanges();
    composer.querySelector<HTMLButtonElement>('.post-emoji button')!.click();
    fixture.detectChanges();
    expect(body.value).toBe('😀 from my collection');
    expect(composer.querySelector('.post-emoji')).toBeNull();
    tools[1].click();
    fixture.detectChanges();
    expect(composer.querySelector('#community-catalogue-search')).not.toBeNull();
    expect(body.value).toBe('😀 from my collection');
    expect(listFeed).toHaveBeenCalledOnce();
  });

  it('uses Unified Saved as the only Saved destination without loading a duplicate list', async () => {
    await fixture.whenStable();
    fixture.detectChanges();
    const link = [...fixture.nativeElement.querySelectorAll('a')].find((anchor: Element) =>
      anchor.textContent?.includes('Open bookmarked posts'),
    ) as HTMLAnchorElement;
    expect(link.getAttribute('href')).toContain('/saved?kind=posts');
    expect(listSaved).not.toHaveBeenCalled();
  });

  it('records an account-scoped return key on the canonical post link', async () => {
    await fixture.whenStable();
    fixture.detectChanges();
    const link = [...fixture.nativeElement.querySelectorAll('a')].find((anchor: Element) =>
      anchor.textContent?.includes('Open post'),
    ) as HTMLAnchorElement;
    expect(link.getAttribute('href')).toMatch(
      /^\/community\/posts\/post-a\?socialReturn=[0-9a-f-]+$/u,
    );
    (
      fixture.componentInstance as unknown as {
        rememberPostReturn(value: CommunityPost): void;
      }
    ).rememberPostReturn(post);

    const key = Array.from({ length: sessionStorage.length }, (_, index) =>
      sessionStorage.key(index),
    ).find((candidate) => candidate?.startsWith('oma-verstas.social-return.v1.'));
    expect(key).toBeTruthy();
    expect(JSON.parse(sessionStorage.getItem(key ?? '') ?? '{}')).toMatchObject({
      userId: 'viewer-a',
      source: 'community',
      feed: 'for_you',
      focusId: 'post-a',
    });
  });

  it('keeps publish disabled when the body is blank', () => {
    const buttons = fixture.nativeElement.querySelectorAll(
      'button',
    ) as NodeListOf<HTMLButtonElement>;
    const publish = Array.from(buttons).find((button) =>
      button.textContent?.includes('Publish'),
    ) as HTMLButtonElement;
    expect(publish.disabled).toBe(true);
  });

  it('switches to Following and explains its empty state', async () => {
    listFeed.mockReturnValueOnce(
      of<CommunityFeedPage>({
        source: 'following',
        items: [],
        next_cursor: null,
        impression_tokens: {},
      }),
    );
    const following = [...fixture.nativeElement.querySelectorAll('[role="tab"]')].find(
      (button: Element) => button.textContent?.includes('Following'),
    ) as HTMLButtonElement;
    following.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(listFeed).toHaveBeenLastCalledWith('following', null);
    expect(fixture.nativeElement.textContent).toContain('Follow collectors');
    expect(fixture.nativeElement.textContent).toContain('Explore Latest');
  });

  it('keeps the For You empty and request-failure states calm and score-free', async () => {
    listFeed.mockReturnValueOnce(
      of<CommunityFeedPage>({
        source: 'latest',
        items: [],
        next_cursor: null,
        impression_tokens: {},
      }),
    );
    const tabs = [...fixture.nativeElement.querySelectorAll('[role="tab"]')] as HTMLButtonElement[];
    tabs.find((button) => button.textContent?.includes('Latest'))?.click();
    await fixture.whenStable();
    fixture.detectChanges();

    listFeed.mockReturnValueOnce(
      of<CommunityFeedPage>({
        source: 'for_you',
        items: [],
        next_cursor: null,
        impression_tokens: {},
      }),
    );
    tabs.find((button) => button.textContent?.includes('For You'))?.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('No recommendations are available yet');
    expect(fixture.nativeElement.textContent).not.toMatch(/score|match percentage|affinity/i);

    listFeed.mockReturnValueOnce(throwError(() => new Error('network')));
    tabs.find((button) => button.textContent?.includes('Latest'))?.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Community unavailable');
  });

  it('removes feedback from For You, offers undo, and restores via the server', async () => {
    await fixture.whenStable();
    fixture.detectChanges();
    const menu = fixture.nativeElement.querySelector('.recommendation-menu');
    const notInterested = menu.querySelector('button') as HTMLButtonElement;
    notInterested.click();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(setPostRecommendationPreference).toHaveBeenCalledWith('post-a', 'not_interested');
    expect(fixture.nativeElement.textContent).not.toContain('A first community note.');
    expect(fixture.nativeElement.textContent).toContain('recommendations have been adjusted');

    const undo = Array.from(
      fixture.nativeElement.querySelectorAll('.workspace-message button'),
    )[0] as HTMLButtonElement;
    undo.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(clearPostRecommendationPreference).toHaveBeenCalledWith('post-a');
    expect(listFeed).toHaveBeenLastCalledWith('for_you', null);
  });

  function feedback(label: number) {
    fixture.nativeElement.querySelectorAll('.recommendation-menu button')[label].click();
    fixture.detectChanges();
  }

  function undoWithEmptyRanking() {
    listFeed.mockReturnValueOnce(
      of<CommunityFeedPage>({
        source: 'for_you',
        items: [],
        next_cursor: null,
        impression_tokens: {},
      }),
    );
    fixture.nativeElement.querySelector('.workspace-message button').click();
    fixture.detectChanges();
  }

  it.each([0, 1, 2])('restores a seen card with fresh content on undo for action %i', (action) => {
    feedback(action);
    get.mockReturnValueOnce(of({ ...post, body: 'Fresh after undo' }));
    undoWithEmptyRanking();
    expect(get).toHaveBeenCalledWith(post.id);
    expect(fixture.nativeElement.textContent).toContain('Fresh after undo');
    expect(fixture.nativeElement.textContent).not.toContain(post.body);
  });

  it('skips missing or followers-only posts when undoing author suppression', () => {
    const page = fixture.componentInstance as unknown as {
      posts: { set(posts: CommunityPost[]): void };
    };
    page.posts.set([post, { ...post, id: 'hidden' }, { ...post, id: 'visible' }]);
    fixture.detectChanges();
    feedback(2);
    get
      .mockReturnValueOnce(throwError(() => new Error('gone')))
      .mockReturnValueOnce(of({ ...post, id: 'hidden', audience: 'followers' as const }))
      .mockReturnValueOnce(of({ ...post, id: 'visible', body: 'Still visible' }));
    undoWithEmptyRanking();
    expect(fixture.nativeElement.querySelectorAll('.community-post')).toHaveLength(1);
    expect(fixture.nativeElement.textContent).toContain('Still visible');
    expect(fixture.nativeElement.textContent).not.toContain(post.body);
  });

  it('does not inject a late undo into Following', () => {
    const delayed = new Subject<CommunityPost>();
    feedback(1);
    get.mockReturnValueOnce(delayed);
    undoWithEmptyRanking();
    listFeed.mockReturnValueOnce(
      of<CommunityFeedPage>({
        source: 'following',
        items: [],
        next_cursor: null,
        impression_tokens: {},
      }),
    );
    const following = [...fixture.nativeElement.querySelectorAll('[role="tab"]')].find(
      (button: Element) => button.textContent?.includes('Following'),
    );
    following.click();
    expect(listFeed).toHaveBeenLastCalledWith('following', null);
    delayed.next(post);
    delayed.complete();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).not.toContain(post.body);
  });

  it('batches rendered impression tokens without showing ranking metadata', () => {
    vi.useFakeTimers();
    const page = fixture.componentInstance as unknown as {
      observeRecommendation(token: string): void;
    };
    page.observeRecommendation('signed-token-a');
    page.observeRecommendation('signed-token-a');
    vi.advanceTimersByTime(600);
    expect(acknowledgeImpressions).toHaveBeenCalledOnce();
    expect(acknowledgeImpressions).toHaveBeenCalledWith(['signed-token-a']);
    expect(fixture.nativeElement.textContent).not.toMatch(/ranking version|score|affinity/i);
    vi.useRealTimers();
  });

  it('drops a queued impression when feedback removes that recommendation', async () => {
    vi.useFakeTimers();
    const page = fixture.componentInstance as unknown as {
      observeRecommendation(token: string): void;
    };
    page.observeRecommendation('signed-token-a');

    await fixture.whenStable();
    fixture.detectChanges();
    const notInterested = fixture.nativeElement.querySelector(
      '.recommendation-menu button',
    ) as HTMLButtonElement;
    notInterested.click();
    fixture.detectChanges();
    vi.advanceTimersByTime(600);

    expect(acknowledgeImpressions).not.toHaveBeenCalled();
    vi.useRealTimers();
  });

  it('does not let a late previous-feed response replace the current tab', async () => {
    const latest = new Subject<CommunityFeedPage>();
    const following = new Subject<CommunityFeedPage>();
    listFeed.mockReturnValueOnce(latest).mockReturnValueOnce(following);
    const tabs = [...fixture.nativeElement.querySelectorAll('[role="tab"]')] as HTMLButtonElement[];
    tabs.find((button) => button.textContent?.includes('Latest'))?.click();
    tabs.find((button) => button.textContent?.includes('Following'))?.click();

    following.next({
      source: 'following',
      items: [{ ...post, id: 'following-post', body: 'Current Following post' }],
      next_cursor: null,
      impression_tokens: {},
    });
    following.complete();
    latest.next({
      source: 'latest',
      items: [{ ...post, id: 'late-post', body: 'Late Latest post' }],
      next_cursor: null,
      impression_tokens: {},
    });
    latest.complete();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Current Following post');
    expect(fixture.nativeElement.textContent).not.toContain('Late Latest post');
  });
});
