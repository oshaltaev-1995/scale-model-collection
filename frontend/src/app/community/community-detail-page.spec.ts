import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, Router, provideRouter } from '@angular/router';
import { BehaviorSubject, Observable, of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { CommunityComment, CommunityPost, CommunityService } from '../core/community.service';
import { CommunityDetailPage } from './community-detail-page';

const post: CommunityPost = {
  id: 'post-a',
  author: { state: 'active', handle: 'collector', display_name: 'Collector' },
  body: 'Community detail body.',
  audience: 'followers',
  created_at: '2026-10-09T12:00:00Z',
  updated_at: '2026-10-09T12:00:00Z',
  edited_at: null,
  linked_objects: [],
  media: [],
  is_owner: true,
  reaction_count: 0,
  comment_count: 0,
  viewer_reacted: false,
  viewer_saved: false,
};

const comment: CommunityComment = {
  id: 'comment-a',
  post_id: post.id,
  parent_comment_id: null,
  author: { state: 'active', handle: 'reader', display_name: 'Reader' },
  state: 'available',
  body: 'Readable timestamp.',
  created_at: '2026-10-18T14:12:23.331039Z',
  updated_at: '2026-10-18T14:12:23.331039Z',
  edited_at: null,
  is_owner: false,
};

describe('CommunityDetailPage', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('shows rejected comments, edits and replies next to the correct draft', async () => {
    const reject = () => throwError(() => new Error('Rejected'));
    const rootComment = { ...comment, is_owner: true };
    const reply = { ...rootComment, id: 'my-reply', parent_comment_id: comment.id };
    await TestBed.configureTestingModule({
      imports: [CommunityDetailPage],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { user: () => ({ id: 'viewer-a' }) } },
        {
          provide: ActivatedRoute,
          useValue: { paramMap: of(convertToParamMap({ postId: post.id })) },
        },
        {
          provide: CommunityService,
          useValue: {
            get: () => of(post),
            listComments: () => of({ items: [rootComment, reply], next_cursor: null }),
            createComment: reject,
            updateComment: reject,
            errorMessage: () => 'Please rephrase',
          },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(CommunityDetailPage);
    fixture.detectChanges();
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    const page = fixture.componentInstance;
    page['commentBody'] = 'My comment';
    page['submitComment']();
    fixture.detectChanges();
    expect(root.querySelector('#discussion form [role=alert]')?.textContent).toContain(
      'Please rephrase',
    );
    expect(page['commentBody']).toBe('My comment');
    for (const target of [rootComment, reply]) {
      page['startEdit'](target);
      page['editBody'] = 'My changes';
      page['submitEdit']();
      fixture.detectChanges();
      await fixture.whenStable();
      expect(
        root.querySelector('.comment textarea')?.closest('article')?.querySelector('[role=alert]')
          ?.textContent,
      ).toContain('Please rephrase');
      expect(page['editBody']).toBe('My changes');
    }
    expect(page['commentBody']).toBe('My comment');
    expect(page['comments']()).toEqual([rootComment, reply]);
  });

  it('renders detail and tombstones only after the owner confirms delete', async () => {
    const get = vi.fn(() => of(post));
    const remove = vi.fn(() => of(undefined));
    const navigate = vi.fn();
    const confirmation = vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    await TestBed.configureTestingModule({
      imports: [CommunityDetailPage],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { user: () => ({ id: 'viewer-a' }) } },
        {
          provide: ActivatedRoute,
          useValue: { paramMap: new BehaviorSubject(convertToParamMap({ postId: 'post-a' })) },
        },
        {
          provide: CommunityService,
          useValue: {
            get,
            remove,
            listComments: () => of({ items: [comment], next_cursor: null }),
            errorMessage: () => 'Community unavailable',
          },
        },
      ],
    })
      .overrideProvider(Router, { useValue: { navigate } })
      .compileComponents();

    const fixture = TestBed.createComponent(CommunityDetailPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(get).toHaveBeenCalledWith('post-a');
    expect(fixture.nativeElement.textContent).toContain('Community detail body.');
    const commentTime = (fixture.nativeElement as HTMLElement).querySelector<HTMLTimeElement>(
      '.comment time',
    );
    expect(commentTime?.dateTime).toBe(comment.created_at);
    expect(commentTime?.textContent).not.toContain('2026-10-18T14:12:23.331039Z');

    const root = fixture.nativeElement as HTMLElement;
    const reportTrigger = [...root.querySelectorAll<HTMLButtonElement>('.comment button')].find(
      (button) => button.textContent?.trim() === 'Report',
    )!;
    reportTrigger.focus();
    reportTrigger.click();
    fixture.detectChanges();
    const reportDialog = root.querySelector<HTMLElement>('[role="dialog"]')!;
    const firstControl = reportDialog.querySelector<HTMLSelectElement>('select')!;
    const cancelReport = [...reportDialog.querySelectorAll<HTMLButtonElement>('button')].at(-1)!;
    expect(document.activeElement).toBe(firstControl);
    cancelReport.focus();
    cancelReport.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }));
    expect(document.activeElement).toBe(firstControl);
    firstControl.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true }),
    );
    expect(document.activeElement).toBe(cancelReport);
    cancelReport.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    fixture.detectChanges();
    expect(root.querySelector('[role="dialog"]')).toBeNull();
    expect(document.activeElement).toBe(reportTrigger);

    const deleteButton: HTMLButtonElement = fixture.nativeElement.querySelector('.danger-action');
    deleteButton.click();
    await fixture.whenStable();
    expect(remove).toHaveBeenCalledWith('post-a');
    expect(navigate).toHaveBeenCalledWith(['/community']);
    expect(confirmation).toHaveBeenCalledOnce();
    confirmation.mockRestore();
  });

  it('counts only successful deletions of comments and replies, keeping the thread', async () => {
    const removeComment = vi.fn(() => of(undefined));
    const reply = { ...comment, id: 'reply-a', is_owner: true, parent_comment_id: comment.id };
    const source = new BehaviorSubject(convertToParamMap({ postId: post.id }));
    await TestBed.configureTestingModule({
      imports: [CommunityDetailPage],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { user: () => ({ id: 'viewer-a' }) } },
        { provide: ActivatedRoute, useValue: { paramMap: source } },
        {
          provide: CommunityService,
          useValue: {
            get: () => of({ ...post, comment_count: 2 }),
            listComments: () =>
              of({ items: [{ ...comment, is_owner: true }, reply], next_cursor: null }),
            removeComment,
            errorMessage: () => 'Try again',
          },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(CommunityDetailPage);
    fixture.detectChanges();
    await fixture.whenStable();
    const root = fixture.nativeElement as HTMLElement;
    const count = () => root.querySelector('app-community-post-card a .count')?.textContent?.trim();
    const remove = (selector: string) => {
      const buttons = root.querySelectorAll<HTMLButtonElement>(selector + ' button');
      [...buttons].find((button) => button.textContent?.trim() === 'Delete')!.click();
      fixture.detectChanges();
    };
    expect(count()).toBe('2');
    removeComment.mockReturnValueOnce(throwError(() => new Error('offline')));
    remove('.comment:not(.reply)');
    expect(count()).toBe('2');
    remove('.comment:not(.reply)');
    expect(count()).toBe('1');
    expect(root.querySelector('.reply')?.textContent).toContain(reply.body);
    remove('.reply');
    expect(count()).toBe('0');
    expect(root.querySelectorAll('.comment-tombstone')).toHaveLength(2);
  });

  it('cancels a stale post request when the route parameter changes', async () => {
    const params = new BehaviorSubject(convertToParamMap({ postId: 'post-a' }));
    const first = new Subject<CommunityPost>();
    const second = new Subject<CommunityPost>();
    const newer = { ...post, id: 'post-b', body: 'New route post body.' };
    const get = vi.fn((postId: string): Observable<CommunityPost> =>
      postId === 'post-a' ? first : second,
    );
    await TestBed.configureTestingModule({
      imports: [CommunityDetailPage],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { user: () => ({ id: 'viewer-a' }) } },
        { provide: ActivatedRoute, useValue: { paramMap: params } },
        {
          provide: CommunityService,
          useValue: {
            get,
            listComments: () => of({ items: [], next_cursor: null }),
            errorMessage: () => 'Community unavailable',
          },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(CommunityDetailPage);
    fixture.detectChanges();

    params.next(convertToParamMap({ postId: 'post-b' }));
    second.next(newer);
    second.complete();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('New route post body.');

    first.next(post);
    first.complete();
    fixture.detectChanges();
    expect(get).toHaveBeenNthCalledWith(1, 'post-a');
    expect(get).toHaveBeenNthCalledWith(2, 'post-b');
    expect(fixture.nativeElement.textContent).toContain('New route post body.');
    expect(fixture.nativeElement.textContent).not.toContain('Community detail body.');
  });

  it('keeps an unavailable post failure neutral', async () => {
    await TestBed.configureTestingModule({
      imports: [CommunityDetailPage],
      providers: [
        provideRouter([]),
        { provide: AuthService, useValue: { user: () => ({ id: 'viewer-a' }) } },
        {
          provide: ActivatedRoute,
          useValue: { paramMap: of(convertToParamMap({ postId: 'private-post' })) },
        },
        {
          provide: CommunityService,
          useValue: {
            get: () => throwError(() => new Error('PRIVATE AUTHOR DATA')),
            listComments: () => of({ items: [], next_cursor: null }),
            errorMessage: () => 'This post is unavailable.',
          },
        },
      ],
    }).compileComponents();
    const fixture = TestBed.createComponent(CommunityDetailPage);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('This post is unavailable.');
    expect(fixture.nativeElement.textContent).not.toContain('PRIVATE AUTHOR DATA');
  });
});
