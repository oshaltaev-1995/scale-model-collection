import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { CatalogueService } from '../core/catalogue.service';
import { CollectionService } from '../core/collection.service';
import { CommunityPost, CommunityService } from '../core/community.service';
import { PublicProfileService } from '../core/public-profile.service';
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
  is_owner: true,
  reaction_count: 0,
  comment_count: 0,
  viewer_reacted: false,
  viewer_saved: false,
};

describe('CommunityPage', () => {
  let fixture: ComponentFixture<CommunityPage>;
  const create = vi.fn(() => of(post));
  const listFeed = vi.fn(() =>
    of({ source: 'latest' as 'latest' | 'following', items: [post], next_cursor: null }),
  );

  beforeEach(async () => {
    create.mockClear();
    listFeed.mockClear();
    await TestBed.configureTestingModule({
      imports: [CommunityPage],
      providers: [
        provideRouter([]),
        {
          provide: CommunityService,
          useValue: {
            create,
            listFeed,
            listSaved: () => of({ items: [], next_cursor: null }),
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

  it('loads Latest and publishes required plain text with audience', async () => {
    await fixture.whenStable();
    fixture.detectChanges();
    expect(listFeed).toHaveBeenCalledWith('latest', null);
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
      of({ source: 'following' as const, items: [], next_cursor: null }),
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
});
