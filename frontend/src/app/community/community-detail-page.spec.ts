import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, Router, provideRouter } from '@angular/router';
import { BehaviorSubject, of } from 'rxjs';
import { vi } from 'vitest';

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
  it('renders detail and tombstones only after the owner confirms delete', async () => {
    const get = vi.fn(() => of(post));
    const remove = vi.fn(() => of(undefined));
    const navigate = vi.fn();
    const confirmation = vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    await TestBed.configureTestingModule({
      imports: [CommunityDetailPage],
      providers: [
        provideRouter([]),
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

    const deleteButton: HTMLButtonElement = fixture.nativeElement.querySelector('.danger-action');
    deleteButton.click();
    await fixture.whenStable();
    expect(remove).toHaveBeenCalledWith('post-a');
    expect(navigate).toHaveBeenCalledWith(['/community']);
    expect(confirmation).toHaveBeenCalledOnce();
    confirmation.mockRestore();
  });
});
