import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { CollectionService, CollectionSummary, WishlistItem } from '../core/collection.service';
import { WishlistPage } from './wishlist-page';

const collections: CollectionSummary[] = [
  {
    id: 'default',
    name: 'My Collection',
    description: null,
    is_default: true,
    slug: 'my-collection',
    created_at: '2026-08-28T10:00:00Z',
    updated_at: '2026-08-28T10:00:00Z',
    archived_at: null,
    item_count: 1,
    duplicate_count: 0,
  },
  {
    id: 'archived',
    name: 'Archived shelf',
    description: 'Historical target',
    is_default: false,
    slug: 'archived-shelf',
    created_at: '2026-08-28T10:00:00Z',
    updated_at: '2026-08-28T11:00:00Z',
    archived_at: '2026-08-28T11:00:00Z',
    item_count: 0,
    duplicate_count: 0,
  },
];

const wishlistItem: WishlistItem = {
  id: 'wish-a',
  name: 'Wanted tram',
  manufacturer: null,
  model_number: null,
  article_number: null,
  scale: '1:43',
  desired_variant: null,
  desired_condition: null,
  maximum_price: null,
  currency: null,
  priority: 'normal',
  notes: null,
  target_collection_id: 'archived',
  state: 'active',
  fulfilled_at: null,
  fulfilled_collection_item_id: null,
  dismissed_at: null,
  created_at: '2026-08-28T10:00:00Z',
  updated_at: '2026-08-28T10:00:00Z',
};

interface WishlistHarness {
  targetCollectionId: string;
  unavailableTargetReset: () => boolean;
  edit(item: WishlistItem): void;
  save(): void;
}

describe('WishlistPage collection targets', () => {
  let fixture: ComponentFixture<WishlistPage>;
  let page: WishlistHarness;
  let api: {
    listCollections: ReturnType<typeof vi.fn>;
    listWishlist: ReturnType<typeof vi.fn>;
    updateWishlist: ReturnType<typeof vi.fn>;
    createWishlist: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    api = {
      listCollections: vi.fn(() => of(collections)),
      listWishlist: vi.fn(() => of({ items: [wishlistItem], page: 1, page_size: 24, total: 1 })),
      updateWishlist: vi.fn(() => of({ ...wishlistItem, target_collection_id: null })),
      createWishlist: vi.fn(() => of(wishlistItem)),
    };
    await TestBed.configureTestingModule({
      imports: [WishlistPage],
      providers: [provideRouter([]), { provide: CollectionService, useValue: api }],
    }).compileComponents();
    fixture = TestBed.createComponent(WishlistPage);
    page = fixture.componentInstance as unknown as WishlistHarness;
    fixture.detectChanges();
  });

  it('resets an archived edit preference without changing the record before submit', () => {
    page.edit(wishlistItem);
    fixture.detectChanges();

    expect(page.targetCollectionId).toBe('');
    expect(page.unavailableTargetReset()).toBe(true);
    expect(wishlistItem.target_collection_id).toBe('archived');
    expect(api.updateWishlist).not.toHaveBeenCalled();
    expect(fixture.nativeElement.textContent).toContain(
      'previous target is archived or unavailable',
    );

    page.save();
    expect(api.updateWishlist).toHaveBeenCalledWith(
      'wish-a',
      expect.objectContaining({ target_collection_id: null }),
    );
  });
});
