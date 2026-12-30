import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { CommunityAbuseService } from '../core/community-abuse.service';
import { DiscussionReportService } from '../core/discussion-report.service';
import { DiscussionService } from '../core/discussion.service';
import { ExchangeService } from '../core/exchange.service';
import { PublicCollectionService } from '../core/public-collection.service';
import { PublicProfileService } from '../core/public-profile.service';
import { SavedContentService } from '../core/saved-content.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { SubjectReport } from '../ui/subject-report';
import { PublicItemPage } from './public-item-page';

describe('PublicItemPage', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        {
          provide: RuntimeCapabilityService,
          useValue: {
            communityNetworkEnabled: signal(true),
            messagingExchangeEnabled: signal(true),
            load: () => of(true),
          },
        },
        {
          provide: ExchangeService,
          useValue: {
            getPublicItemOffer: vi.fn(() => of(null)),
            publicErrorMessage: () => 'Exchange unavailable',
          },
        },
        {
          provide: CommunityAbuseService,
          useValue: {
            currentPostingRestriction: vi.fn(() => of({ restricted: false, expires_at: null })),
          },
        },
        {
          provide: DiscussionReportService,
          useValue: {
            state: vi.fn(() => of({ reported_comment_ids: [] })),
            create: vi.fn(() => of({ reported: true })),
            errorMessage: vi.fn(() => 'Unable to submit report. Try again.'),
          },
        },
      ],
    });
  });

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
      catalogue: {
        name: 'Москвич-408',
        manufacturer: 'Тантал',
        brand: 'Москвич',
        series: 'Numbered',
        scale: '1:43',
        primary_image: {
          media_id: 'media-detail',
          url: 'https://media.invalid/catalogue-detail.webp',
          zoom_url: 'https://media.invalid/zoom.webp',
          url_expires_at: '2026-10-20T10:00:00Z',
          media_type: 'image/webp',
          width: 1600,
          height: 1200,
          view_type: 'general',
          content_kind: 'prototype_illustration',
          prototype_granularity: 'exact_modification',
          alt_text: 'Тантал Москвич-408',
          attribution_required: false,
          public_attribution: null,
        },
      },
      owner: { handle: 'collector-43', display_name: 'Collector 43' },
      collection: null,
    };
    const api = { getItem: vi.fn(() => of(item)), isNotFound: vi.fn(() => false) };
    await TestBed.configureTestingModule({
      imports: [PublicItemPage],
      providers: [
        provideRouter([]),
        {
          provide: ExchangeService,
          useValue: {
            getPublicItemOffer: vi.fn(() =>
              of({
                offer_id: 'offer-a',
                offered_at: '2026-10-05T10:00:00Z',
                proposal_state: 'sign_in',
                collector: item.owner,
                item: {
                  public_id: item.public_id,
                  name: item.name,
                  condition: item.condition,
                  catalogue: {
                    id: 'catalogue-a',
                    name: 'Москвич-408',
                    manufacturer: 'Тантал',
                    brand: null,
                    series: 'Numbered',
                    scale: '1:43',
                    primary_image: null,
                  },
                },
              }),
            ),
            publicErrorMessage: () => 'Exchange unavailable',
          },
        },
        { provide: PublicCollectionService, useValue: api },
        { provide: AuthService, useValue: { ensureInitialized: vi.fn(() => of(null)) } },
        {
          provide: SavedContentService,
          useValue: { itemState: vi.fn(), saveItem: vi.fn(), remove: vi.fn() },
        },
        {
          provide: DiscussionService,
          useValue: {
            list: vi.fn(() =>
              of({
                comments: [
                  {
                    kind: 'comment',
                    id: 'comment-1',
                    author: { handle: 'public-author', display_name: 'Public Author' },
                    body: '<script>alert("x")</script> & plain text',
                    created_at: '2026-09-24T10:00:00Z',
                    edited_at: null,
                    mentions: [],
                    replies: [],
                    reply_count: 0,
                    has_more_replies: false,
                  },
                ],
                page: 1,
                page_size: 20,
                total: 1,
                comment_count: 1,
              }),
            ),
          },
        },
        { provide: PublicProfileService, useValue: { getOwn: vi.fn() } },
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
    expect(text).toContain('Excellent');
    expect(
      [...fixture.nativeElement.querySelectorAll('dd')].map((node: Element) =>
        node.textContent?.trim(),
      ),
    ).not.toContain('excellent');
    const image = fixture.nativeElement.querySelector('.image-frame img') as HTMLImageElement;
    expect(image.getAttribute('src')).toBe('https://media.invalid/catalogue-detail.webp');
    expect(image.getAttribute('width')).toBe('1600');
    expect(image.getAttribute('height')).toBe('1200');
    expect(image.dispatchEvent(new Event('contextmenu', { cancelable: true, bubbles: true }))).toBe(
      false,
    );
    image.click();
    fixture.detectChanges();
    const zoom = fixture.nativeElement.querySelector('.photo-viewer img') as HTMLImageElement;
    expect(zoom.getAttribute('src')).toBe('https://media.invalid/zoom.webp');
    expect(zoom.dispatchEvent(new Event('contextmenu', { cancelable: true, bubbles: true }))).toBe(
      true,
    );
    fixture.nativeElement.querySelector('.viewer-close').click();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('app-info-disclosure')).not.toBeNull();
    expect(text).not.toContain('Prototype illustration');
    expect(text).not.toContain('No public image');
    expect(text).not.toContain('Private shelf');
    expect(text).not.toContain('purchase');
    expect(text).not.toContain('seller');
    expect(text).toContain('<script>alert("x")</script> & plain text');
    expect(fixture.nativeElement.querySelector('.comment-body script')).toBeNull();
    expect(text).toContain('Sign in to comment');
    expect(text).toContain('Available for exchange');
    expect(text).not.toContain('Propose exchange');
    expect(text).not.toContain('item is private');
  });

  it('offers one report action for the listing and the visible photos alongside the bookmark', async () => {
    const photos = [1, 2].map((n) => ({
      url: '/items/exchange-item/photos/00000000-0000-4000-8000-00000000000' + n + '/detail',
      width: 900,
      height: 600,
    }));
    const item = {
      ...publicItem('exchange-item'),
      selected_photo: photos[0],
      selected_photos: photos,
    };
    const remove = vi.fn(() => of(undefined));
    await TestBed.configureTestingModule({
      imports: [PublicItemPage],
      providers: [
        provideRouter([]),
        { provide: ActivatedRoute, useValue: publicItemRoute(item.public_id) },
        { provide: AuthService, useValue: { ensureInitialized: () => of({}) } },
        { provide: PublicCollectionService, useValue: { getItem: () => of(item) } },
        { provide: PublicProfileService, useValue: { getOwn: () => of(activeProfile('viewer')) } },
        {
          provide: DiscussionService,
          useValue: {
            list: () => of({ comments: [], page: 1, page_size: 20, total: 0, comment_count: 0 }),
          },
        },
        {
          provide: ExchangeService,
          useValue: {
            getPublicItemOffer: () =>
              of({ offer_id: 'offer', proposal_state: 'available', collector: item.owner }),
          },
        },
        {
          provide: SavedContentService,
          useValue: {
            itemState: () =>
              of({
                can_save: true,
                viewer_saved: true,
                saved_id: 'saved-item',
                reason: 'available',
              }),
            remove,
          },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(PublicItemPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const root: HTMLElement = fixture.nativeElement;
    expect(root.querySelector('.exchange-status + .owner a')?.textContent).toContain('Owner');
    expect(root.querySelectorAll('.item-card .report-action')).toHaveLength(1);
    const flag = root.querySelector(
      '.item-actions .save-action + app-subject-report .report-action',
    );
    expect(flag?.textContent).toContain('Report');
    expect(root.querySelector('.showcase-photos .report-action')).toBeNull();
    const report = fixture.debugElement
      .query(By.directive(SubjectReport))
      .injector.get(SubjectReport);
    const offer = { kind: 'offer', identity: 'offer' };
    const images = photos.map(({ url }) => ({ kind: 'showcase_photo', identity: url }));
    expect(report.targets()).toEqual([offer, ...images]);
    const bookmark = root.querySelector<HTMLButtonElement>(
      '.item-actions > .exchange-propose-action + .save-action',
    );
    expect(bookmark?.getAttribute('aria-pressed')).toBe('true');
    expect(bookmark?.textContent).toContain('Bookmarked');
    expect(bookmark?.title).toBe('Remove from bookmarks');
    bookmark?.click();
    fixture.detectChanges();
    expect(remove).toHaveBeenCalledWith('saved-item');
    expect(bookmark?.getAttribute('aria-pressed')).toBe('false');
    expect(bookmark?.textContent).toContain('Save');
    expect(bookmark?.title).toBe('Add to bookmarks');
    expect(root.querySelector('.item-actions .report-action')).toBe(flag);
    root.querySelector('.showcase-thumbnail img')?.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(report.targets()).toEqual([offer, images[1]]);

    fixture.componentInstance['item'].set({ ...item, can_report: false });
    fixture.detectChanges();
    expect(root.querySelector('.item-card app-subject-report')).toBeNull();
    expect(root.querySelector('.item-actions .save-action')).toBe(bookmark);
    expect(root.querySelector('.item-actions .exchange-propose-action')).not.toBeNull();
  });

  it('does not offer self-save when the owner state forbids it', async () => {
    const item = {
      public_id: 'item-own',
      name: 'Owner model',
      description: null,
      vehicle_type: null,
      prototype_brand: null,
      prototype_model: null,
      model_manufacturer: null,
      model_number: null,
      article_number: null,
      series: null,
      scale: null,
      colour: null,
      colour_hex: null,
      production_date: null,
      condition: null,
      catalogue: null,
      owner: { handle: 'owner', display_name: 'Owner' },
      collection: null,
    };
    await TestBed.configureTestingModule({
      imports: [PublicItemPage],
      providers: [
        provideRouter([]),
        {
          provide: PublicCollectionService,
          useValue: { getItem: () => of(item), isNotFound: () => false },
        },
        { provide: AuthService, useValue: { ensureInitialized: () => of({}) } },
        {
          provide: SavedContentService,
          useValue: {
            itemState: () =>
              of({ can_save: false, viewer_saved: false, saved_id: null, reason: 'self' }),
          },
        },
        {
          provide: DiscussionService,
          useValue: {
            list: () => of({ comments: [], page: 1, page_size: 20, total: 0, comment_count: 0 }),
          },
        },
        {
          provide: PublicProfileService,
          useValue: {
            getOwn: () =>
              of({
                handle: 'owner',
                display_name: 'Owner',
                bio: null,
                location: null,
                interests: [],
                links: [],
                joined_at: '2026-09-24T10:00:00Z',
                status: 'active',
                updated_at: '2026-09-24T10:00:00Z',
              }),
          },
        },
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: {
              paramMap: convertToParamMap({ handle: 'owner', publicItemId: 'item-own' }),
            },
          },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(PublicItemPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.save-action')).toBeNull();
    expect(fixture.nativeElement.querySelector('.comment-composer')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.exchange-status')).toBeNull();
    expect(fixture.nativeElement.textContent).not.toContain('item is private');
  });

  it('shows private expiry guidance while preserving read and delete controls', async () => {
    const own = normalComment('restricted-own', 'restricted-author', 'Existing content');
    await TestBed.configureTestingModule({
      imports: [PublicItemPage],
      providers: [
        provideRouter([]),
        {
          provide: CommunityAbuseService,
          useValue: {
            currentPostingRestriction: () =>
              of({ restricted: true, expires_at: '2026-10-02T10:00:00Z' }),
          },
        },
        {
          provide: PublicCollectionService,
          useValue: { getItem: () => of(publicItem('restricted-item')), isNotFound: () => false },
        },
        { provide: AuthService, useValue: { ensureInitialized: () => of({}) } },
        {
          provide: SavedContentService,
          useValue: {
            itemState: () =>
              of({ can_save: true, viewer_saved: false, saved_id: null, reason: 'available' }),
          },
        },
        {
          provide: DiscussionService,
          useValue: {
            list: () =>
              of({
                comments: [{ ...own, replies: [], reply_count: 0, has_more_replies: false }],
                page: 1,
                page_size: 20,
                total: 1,
                comment_count: 1,
              }),
            remove: vi.fn(() => of(undefined)),
          },
        },
        {
          provide: PublicProfileService,
          useValue: { getOwn: () => of(activeProfile('restricted-author')) },
        },
        { provide: ActivatedRoute, useValue: publicItemRoute('restricted-item') },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(PublicItemPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Community posting is temporarily restricted');
    expect(text).toContain('Existing content');
    expect(fixture.nativeElement.querySelector('.comment-composer')).toBeNull();
    expect(text).not.toContain('Reply');
    expect(text).not.toContain('Edit');
    expect(text).toContain('Delete comment');
  });

  it('requires an active public profile to show the composer', async () => {
    const item = {
      public_id: 'item-foreign',
      name: 'Foreign model',
      description: null,
      vehicle_type: null,
      prototype_brand: null,
      prototype_model: null,
      model_manufacturer: null,
      model_number: null,
      article_number: null,
      series: null,
      scale: null,
      colour: null,
      colour_hex: null,
      production_date: null,
      condition: null,
      catalogue: null,
      owner: { handle: 'foreign-owner', display_name: 'Foreign Owner' },
      collection: null,
    };
    await TestBed.configureTestingModule({
      imports: [PublicItemPage],
      providers: [
        provideRouter([]),
        {
          provide: PublicCollectionService,
          useValue: { getItem: () => of(item), isNotFound: () => false },
        },
        { provide: AuthService, useValue: { ensureInitialized: () => of({}) } },
        {
          provide: SavedContentService,
          useValue: {
            itemState: () =>
              of({ can_save: true, viewer_saved: false, saved_id: null, reason: 'available' }),
          },
        },
        {
          provide: DiscussionService,
          useValue: {
            list: () => of({ comments: [], page: 1, page_size: 20, total: 0, comment_count: 0 }),
          },
        },
        {
          provide: PublicProfileService,
          useValue: { getOwn: () => throwError(() => new Error('not found')) },
        },
        {
          provide: ActivatedRoute,
          useValue: {
            snapshot: {
              paramMap: convertToParamMap({
                handle: 'foreign-owner',
                publicItemId: 'item-foreign',
              }),
            },
          },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(PublicItemPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.comment-composer')).toBeNull();
    expect(fixture.nativeElement.textContent).toContain(
      'Create and activate a public profile to join the discussion.',
    );
  });

  it('distinguishes a comment load failure from the empty state and retries', async () => {
    const list = vi
      .fn()
      .mockReturnValueOnce(throwError(() => new Error('offline')))
      .mockReturnValueOnce(
        of({ comments: [], page: 1, page_size: 20, total: 0, comment_count: 0 }),
      );
    await TestBed.configureTestingModule({
      imports: [PublicItemPage],
      providers: [
        provideRouter([]),
        {
          provide: PublicCollectionService,
          useValue: { getItem: () => of(publicItem('retry-item')), isNotFound: () => false },
        },
        { provide: AuthService, useValue: { ensureInitialized: () => of(null) } },
        { provide: SavedContentService, useValue: { itemState: vi.fn() } },
        { provide: DiscussionService, useValue: { list } },
        { provide: PublicProfileService, useValue: { getOwn: vi.fn() } },
        { provide: ActivatedRoute, useValue: publicItemRoute('retry-item') },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(PublicItemPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Unable to load comments.');
    expect(fixture.nativeElement.textContent).not.toContain('No comments yet.');

    (fixture.nativeElement.querySelector('.discussion-state button') as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(list).toHaveBeenCalledTimes(2);
    expect(fixture.nativeElement.textContent).toContain('No comments yet.');
  });

  it('keeps a draft when posting fails and reports a pagination failure separately', async () => {
    const list = vi.fn((_handle: string, _itemId: string, page: number) =>
      page === 1
        ? of({
            comments: [
              {
                kind: 'comment',
                id: 'first-comment',
                author: { handle: 'another-author', display_name: 'Another Author' },
                body: 'First page',
                created_at: '2026-09-24T09:00:00Z',
                edited_at: null,
                mentions: [],
                replies: [],
                reply_count: 0,
                has_more_replies: false,
              },
            ],
            page: 1,
            page_size: 20,
            total: 2,
            comment_count: 1,
          })
        : throwError(() => new Error('next page failed')),
    );
    const create = vi.fn(() => throwError(() => new Error('post failed')));
    await TestBed.configureTestingModule({
      imports: [PublicItemPage],
      providers: [
        provideRouter([]),
        {
          provide: PublicCollectionService,
          useValue: { getItem: () => of(publicItem('failure-item')), isNotFound: () => false },
        },
        { provide: AuthService, useValue: { ensureInitialized: () => of({}) } },
        {
          provide: SavedContentService,
          useValue: {
            itemState: () =>
              of({ can_save: true, viewer_saved: false, saved_id: null, reason: 'available' }),
          },
        },
        {
          provide: DiscussionService,
          useValue: {
            list,
            create,
            errorMessage: () => 'Unable to post comment',
          },
        },
        {
          provide: PublicProfileService,
          useValue: { getOwn: () => of(activeProfile('comment-author')) },
        },
        { provide: ActivatedRoute, useValue: publicItemRoute('failure-item') },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(PublicItemPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    (fixture.nativeElement.querySelector('.load-more') as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Unable to load comments.');
    expect(fixture.nativeElement.textContent).toContain('First page');

    const textarea = fixture.nativeElement.querySelector('textarea') as HTMLTextAreaElement;
    expect(textarea.maxLength).toBe(2000);
    textarea.value = 'Keep this draft';
    textarea.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    (fixture.nativeElement.querySelector('.comment-composer button') as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(create).toHaveBeenCalledWith('owner', 'failure-item', 'Keep this draft');
    expect(textarea.value).toBe('Keep this draft');
    expect(fixture.nativeElement.textContent).toContain('Unable to post comment');
  });

  it('renders shallow edited threads, neutral tombstones, and bounded reply expansion', async () => {
    const listReplies = vi.fn(() =>
      of({
        replies: [normalComment('reply-1', 'other', 'Reply one')],
        page: 1,
        page_size: 20,
        total: 1,
      }),
    );
    const threads = [
      {
        ...normalComment('root-1', 'other', '<img onerror=alert(1)> root'),
        edited_at: '2026-09-25T11:00:00Z',
        replies: [],
        reply_count: 1,
        has_more_replies: true,
      },
      {
        kind: 'unavailable' as const,
        id: 'root-2',
        replies: [normalComment('reply-2', 'other', 'Preserved reply')],
        reply_count: 1,
        has_more_replies: false,
      },
    ];
    await TestBed.configureTestingModule({
      imports: [PublicItemPage],
      providers: [
        provideRouter([]),
        {
          provide: PublicCollectionService,
          useValue: { getItem: () => of(publicItem('thread-item')), isNotFound: () => false },
        },
        { provide: AuthService, useValue: { ensureInitialized: () => of(null) } },
        { provide: SavedContentService, useValue: { itemState: vi.fn() } },
        {
          provide: DiscussionService,
          useValue: {
            list: () =>
              of({
                comments: threads,
                page: 1,
                page_size: 20,
                total: 2,
                comment_count: 3,
              }),
            listReplies,
          },
        },
        { provide: PublicProfileService, useValue: { getOwn: vi.fn() } },
        { provide: ActivatedRoute, useValue: publicItemRoute('thread-item') },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(PublicItemPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = fixture.nativeElement.textContent;
    expect(text).toContain('<img onerror=alert(1)> root');
    expect(fixture.nativeElement.querySelector('.comment-body img')).toBeNull();
    expect(text).toContain('Edited');
    expect(text).toContain('Comment unavailable');
    expect(text).toContain('Preserved reply');
    expect(fixture.nativeElement.querySelectorAll('.reply-list').length).toBe(1);
    expect(text).not.toContain('Reply to reply');

    (fixture.nativeElement.querySelector('.show-replies') as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(listReplies).toHaveBeenCalledWith('root-1', 1);
    expect(fixture.nativeElement.textContent).toContain('Reply one');
    expect(fixture.nativeElement.querySelector('.show-replies')).toBeNull();
  });

  it('keeps reply, edit, and structure-aware delete state isolated', async () => {
    const root = {
      ...normalComment('own-root', 'comment-author', 'Original root'),
      replies: [],
      reply_count: 0,
      has_more_replies: false,
    };
    const reply = vi.fn(() =>
      of(normalComment('new-reply', 'comment-author', '<script>reply</script>')),
    );
    const edit = vi.fn((_id: string, body: string) =>
      of({
        ...normalComment('own-root', 'comment-author', body),
        edited_at: '2026-09-25T12:00:00Z',
      }),
    );
    const remove = vi.fn(() => of(undefined));
    await TestBed.configureTestingModule({
      imports: [PublicItemPage],
      providers: [
        provideRouter([]),
        {
          provide: PublicCollectionService,
          useValue: { getItem: () => of(publicItem('mutate-thread')), isNotFound: () => false },
        },
        { provide: AuthService, useValue: { ensureInitialized: () => of({}) } },
        {
          provide: SavedContentService,
          useValue: {
            itemState: () =>
              of({ can_save: true, viewer_saved: false, saved_id: null, reason: 'available' }),
          },
        },
        {
          provide: DiscussionService,
          useValue: {
            list: () =>
              of({
                comments: [root],
                page: 1,
                page_size: 20,
                total: 1,
                comment_count: 1,
              }),
            reply,
            edit,
            remove,
            errorMessage: () => 'Mutation failed',
          },
        },
        {
          provide: PublicProfileService,
          useValue: { getOwn: () => of(activeProfile('comment-author')) },
        },
        { provide: ActivatedRoute, useValue: publicItemRoute('mutate-thread') },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(PublicItemPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    clickButton(fixture.nativeElement, 'Reply');
    fixture.detectChanges();
    const replyBox = fixture.nativeElement.querySelector('.reply-composer textarea');
    replyBox.value = '<script>reply</script>';
    replyBox.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    reply.mockReturnValueOnce(throwError(() => new Error('Rejected')));
    clickButton(fixture.nativeElement, 'Post reply');
    fixture.detectChanges();
    await fixture.whenStable();
    expect(
      fixture.nativeElement.querySelector('.reply-composer [role="alert"]')?.textContent,
    ).toContain('Mutation failed');
    expect(replyBox.value).toBe('<script>reply</script>');
    clickButton(fixture.nativeElement, 'Post reply');
    await fixture.whenStable();
    fixture.detectChanges();
    expect(reply).toHaveBeenCalledWith('own-root', '<script>reply</script>');
    expect(fixture.nativeElement.querySelector('.reply-card script')).toBeNull();

    clickButton(fixture.nativeElement, 'Edit');
    fixture.detectChanges();
    const editBox = fixture.nativeElement.querySelector('.comment-edit textarea');
    editBox.value = 'Edited root';
    editBox.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    edit.mockReturnValueOnce(throwError(() => new Error('Rejected')));
    clickButton(fixture.nativeElement, 'Save changes');
    fixture.detectChanges();
    await fixture.whenStable();
    expect(
      fixture.nativeElement.querySelector('.comment-edit [role="alert"]')?.textContent,
    ).toContain('Mutation failed');
    expect(editBox.value).toBe('Edited root');
    clickButton(fixture.nativeElement, 'Save changes');
    await fixture.whenStable();
    fixture.detectChanges();
    expect(edit).toHaveBeenCalledWith('own-root', 'Edited root');
    expect(fixture.nativeElement.textContent).toContain('Edited root');
    expect(fixture.nativeElement.textContent).toContain('Edited');

    clickButton(fixture.nativeElement, 'Delete comment');
    await fixture.whenStable();
    fixture.detectChanges();
    expect(remove).toHaveBeenCalledWith('own-root');
    expect(fixture.nativeElement.textContent).toContain('Comment unavailable');
    expect(fixture.nativeElement.textContent).toContain('<script>reply</script>');
    expect(fixture.nativeElement.textContent).not.toContain('Edited root');
  });

  it('lets an authenticated no-profile viewer privately report foreign roots and keeps failed drafts', async () => {
    const create = vi
      .fn()
      .mockReturnValueOnce(throwError(() => new Error('offline')))
      .mockReturnValueOnce(of({ reported: true }));
    const state = vi.fn(() => of({ reported_comment_ids: [] }));
    const root = {
      ...normalComment('report-root', 'foreign-author', 'Visible content remains'),
      replies: [normalComment('report-reply', 'foreign-author', 'Reply content')],
      reply_count: 1,
      has_more_replies: false,
    };
    const protectedRoot = {
      ...root,
      id: 'protected-root',
      can_report: false,
      replies: [
        {
          ...normalComment('protected-reply', 'protected-author', 'More details'),
          can_report: false,
        },
      ],
    };
    await TestBed.configureTestingModule({
      imports: [PublicItemPage],
      providers: [
        provideRouter([]),
        {
          provide: PublicCollectionService,
          useValue: { getItem: () => of(publicItem('report-item')), isNotFound: () => false },
        },
        { provide: AuthService, useValue: { ensureInitialized: () => of({}) } },
        {
          provide: SavedContentService,
          useValue: {
            itemState: () =>
              of({ can_save: true, viewer_saved: false, saved_id: null, reason: 'available' }),
          },
        },
        {
          provide: DiscussionService,
          useValue: {
            list: () =>
              of({
                comments: [root, protectedRoot],
                page: 1,
                page_size: 20,
                total: 2,
                comment_count: 4,
              }),
          },
        },
        {
          provide: DiscussionReportService,
          useValue: { state, create, errorMessage: () => 'Unable to submit report. Try again.' },
        },
        {
          provide: PublicProfileService,
          useValue: { getOwn: () => throwError(() => new Error('no profile')) },
        },
        { provide: ActivatedRoute, useValue: publicItemRoute('report-item') },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(PublicItemPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(state).toHaveBeenCalled();
    expect(fixture.nativeElement.textContent).toContain('More details');
    expect(fixture.nativeElement.querySelectorAll('.report-action')).toHaveLength(2);
    (fixture.nativeElement.querySelector('.report-action') as HTMLButtonElement).focus();
    clickButton(fixture.nativeElement, 'Report');
    fixture.detectChanges();
    let dialog = fixture.nativeElement.querySelector('[role="dialog"]') as HTMLElement;
    expect(dialog.getAttribute('aria-labelledby')).toBe('report-dialog-title');
    dialog.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="dialog"]')).toBeNull();
    expect(document.activeElement).toBe(fixture.nativeElement.querySelector('.report-action'));
    (fixture.nativeElement.querySelector('.report-action') as HTMLButtonElement).click();
    fixture.detectChanges();
    dialog = fixture.nativeElement.querySelector('[role="dialog"]') as HTMLElement;
    const reason = dialog.querySelector('select') as HTMLSelectElement;
    reason.value = 'other';
    reason.dispatchEvent(new Event('change'));
    const details = dialog.querySelector('textarea') as HTMLTextAreaElement;
    details.value = '<script>private plain-text context</script>';
    details.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    clickButton(dialog, 'Submit report');
    await fixture.whenStable();
    fixture.detectChanges();
    expect(create).toHaveBeenCalledWith(
      'report-root',
      'other',
      '<script>private plain-text context</script>',
    );
    expect(fixture.nativeElement.querySelector('[role="dialog"]')).not.toBeNull();
    expect(fixture.nativeElement.textContent).toContain('Unable to submit report. Try again.');
    expect(
      (fixture.nativeElement.querySelector('.report-dialog textarea') as HTMLTextAreaElement).value,
    ).toContain('private plain-text context');

    clickButton(fixture.nativeElement, 'Submit report');
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="dialog"]')).toBeNull();
    expect(fixture.nativeElement.textContent).toContain('Reported');
    expect(fixture.nativeElement.textContent).toContain('Visible content remains');
  });
});

function normalComment(id: string, handle: string, body: string) {
  return {
    kind: 'comment' as const,
    id,
    author: { handle, display_name: handle },
    body,
    created_at: '2026-09-25T10:00:00Z',
    edited_at: null,
    mentions: [],
  };
}

function clickButton(root: HTMLElement, label: string): void {
  const button = [...root.querySelectorAll<HTMLButtonElement>('button')].find(
    (candidate) => candidate.textContent?.trim() === label,
  );
  expect(button).toBeTruthy();
  button?.click();
}

function publicItem(id: string) {
  return {
    public_id: id,
    name: 'Public model',
    description: null,
    vehicle_type: null,
    prototype_brand: null,
    prototype_model: null,
    model_manufacturer: null,
    model_number: null,
    article_number: null,
    series: null,
    scale: null,
    colour: null,
    colour_hex: null,
    production_date: null,
    condition: null,
    catalogue: null,
    owner: { handle: 'owner', display_name: 'Owner' },
    collection: null,
  };
}

function publicItemRoute(id: string) {
  return {
    snapshot: { paramMap: convertToParamMap({ handle: 'owner', publicItemId: id }) },
  };
}

function activeProfile(handle: string) {
  return {
    handle,
    display_name: 'Comment Author',
    bio: null,
    location: null,
    interests: [],
    links: [],
    joined_at: '2026-09-24T10:00:00Z',
    status: 'active',
    updated_at: '2026-09-24T10:00:00Z',
  };
}
