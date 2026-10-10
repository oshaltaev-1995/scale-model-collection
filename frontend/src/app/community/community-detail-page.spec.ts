import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, Router, provideRouter } from '@angular/router';
import { BehaviorSubject, of } from 'rxjs';
import { vi } from 'vitest';

import { CommunityPost, CommunityService } from '../core/community.service';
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
            listComments: () => of({ items: [], next_cursor: null }),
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

    const deleteButton: HTMLButtonElement = fixture.nativeElement.querySelector('.danger-action');
    deleteButton.click();
    await fixture.whenStable();
    expect(remove).toHaveBeenCalledWith('post-a');
    expect(navigate).toHaveBeenCalledWith(['/community']);
    expect(confirmation).toHaveBeenCalledOnce();
    confirmation.mockRestore();
  });
});
