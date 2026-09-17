import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { DiscussionService } from '../core/discussion.service';
import { PublicCollectionService } from '../core/public-collection.service';
import { PublicProfileService } from '../core/public-profile.service';
import { SavedContentService } from '../core/saved-content.service';
import { PublicItemPage } from './public-item-page';

describe('PublicItemPage', () => {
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
      catalogue: null,
      owner: { handle: 'collector-43', display_name: 'Collector 43' },
      collection: null,
    };
    const api = { getItem: vi.fn(() => of(item)), isNotFound: vi.fn(() => false) };
    await TestBed.configureTestingModule({
      imports: [PublicItemPage],
      providers: [
        provideRouter([]),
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
                    id: 'comment-1',
                    author: { handle: 'public-author', display_name: 'Public Author' },
                    body: '<script>alert("x")</script> & plain text',
                    created_at: '2026-09-24T10:00:00Z',
                  },
                ],
                page: 1,
                page_size: 20,
                total: 1,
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
    expect(text).toContain('No public image');
    expect(text).not.toContain('Private shelf');
    expect(text).not.toContain('purchase');
    expect(text).not.toContain('seller');
    expect(text).toContain('<script>alert("x")</script> & plain text');
    expect(fixture.nativeElement.querySelector('.comment-body script')).toBeNull();
    expect(text).toContain('Sign in to comment');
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
            list: () => of({ comments: [], page: 1, page_size: 20, total: 0 }),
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
          useValue: { list: () => of({ comments: [], page: 1, page_size: 20, total: 0 }) },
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
      .mockReturnValueOnce(of({ comments: [], page: 1, page_size: 20, total: 0 }));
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
                id: 'first-comment',
                author: { handle: 'another-author', display_name: 'Another Author' },
                body: 'First page',
                created_at: '2026-09-24T09:00:00Z',
              },
            ],
            page: 1,
            page_size: 20,
            total: 2,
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
});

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
