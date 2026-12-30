import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { CollectionService } from '../core/collection.service';
import { PrivacyOverview, PrivacyOverviewService } from '../core/privacy-overview.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { PrivacyPage } from './privacy-page';

const timestamp = '2026-09-19T10:00:00Z';

function overview(): PrivacyOverview {
  return {
    profile: {
      exists: true,
      status: 'inactive',
      handle: 'privacy-owner',
      display_name: 'Privacy Owner',
    },
    public_collection_count: 1,
    public_item_count: 1,
    active_share_link_count: 1,
    wishlist: {
      visibility: 'private',
      effectively_public: false,
      reason: 'resource_private',
      updated_at: timestamp,
    },
    public_collections: [
      {
        id: 'collection-a',
        name: 'Public cabinet',
        slug: 'public-cabinet',
        visibility: 'public',
        effectively_public: false,
        reason: 'profile_inactive',
        updated_at: timestamp,
        archived_at: null,
        public_item_count: 0,
        active_share_link: false,
      },
    ],
    collections_page: 1,
    collections_page_size: 8,
    public_items: [
      {
        id: 'item-a',
        name: 'Standalone model',
        visibility: 'public',
        effectively_public: false,
        reason: 'profile_inactive',
        updated_at: timestamp,
        archived_at: null,
        collection_id: 'collection-private',
        collection_name: 'Private shelf',
        collection_visibility: 'private',
        active_share_link: true,
      },
    ],
    items_page: 1,
    items_page_size: 12,
    active_share_links: [
      {
        target_type: 'item',
        target_id: 'item-a',
        target_name: 'Standalone model',
        target_visibility: 'public',
        accessible: true,
        access_reason: 'available',
        token_hint: 'abcd1234',
        created_at: timestamp,
        updated_at: timestamp,
      },
    ],
    share_links_page: 1,
    share_links_page_size: 12,
  };
}

describe('PrivacyPage', () => {
  let fixture: ComponentFixture<PrivacyPage>;
  let overviewApi: { getOverview: ReturnType<typeof vi.fn> };
  let collectionApi: {
    setCollectionVisibility: ReturnType<typeof vi.fn>;
    setItemVisibility: ReturnType<typeof vi.fn>;
    revokeShareLink: ReturnType<typeof vi.fn>;
    regenerateShareLink: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    overviewApi = { getOverview: vi.fn(() => of(overview())) };
    collectionApi = {
      setCollectionVisibility: vi.fn(() =>
        of({
          visibility: 'private',
          effectively_public: false,
          reason: 'resource_private',
          updated_at: timestamp,
        }),
      ),
      setItemVisibility: vi.fn(() =>
        of({
          visibility: 'private',
          effectively_public: false,
          reason: 'resource_private',
          updated_at: timestamp,
        }),
      ),
      revokeShareLink: vi.fn(() =>
        of({
          target_type: 'item',
          active: false,
          token_hint: null,
          created_at: null,
          updated_at: null,
        }),
      ),
      regenerateShareLink: vi.fn(() =>
        of({
          target_type: 'item',
          active: true,
          token_hint: 'newtoken',
          created_at: timestamp,
          updated_at: timestamp,
          share_path: '/s/new-private-token',
        }),
      ),
    };
    await TestBed.configureTestingModule({
      imports: [PrivacyPage],
      providers: [
        provideRouter([]),
        { provide: RuntimeCapabilityService, useValue: { messagingExchangeEnabled: () => false } },
        { provide: PrivacyOverviewService, useValue: overviewApi },
        { provide: CollectionService, useValue: collectionApi },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(PrivacyPage);
    fixture.detectChanges();
  });

  afterEach(() => vi.restoreAllMocks());

  it('explains independent visibility and link exposure without a private toggle matrix', () => {
    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('Privacy & sharing');
    expect(text).toContain('Public cabinet');
    expect(text).toContain('Standalone model');
    expect(text).toContain('private Collection');
    expect(text).toContain('Active share links remain accessible');
    expect(text).toContain('original address is shown only');
    expect(text).not.toContain('Make all');
    expect(fixture.nativeElement.querySelector('app-blocked-collectors')).toBeNull();
  });

  it('keeps the active profile preview and one navigation path to the editor', () => {
    const active = overview();
    active.profile.status = 'active';
    overviewApi.getOverview.mockReturnValue(of(active));
    const page = TestBed.createComponent(PrivacyPage);
    page.detectChanges();
    const root = page.nativeElement as HTMLElement;
    expect(root.querySelector('.profile-view')?.getAttribute('href')).toBe('/u/privacy-owner');
    expect(root.querySelector('.summary-grid a[href="/profile"]')).toBeNull();
    expect(root.querySelector('app-account-nav')).not.toBeNull();
    expect(root.querySelector('.pagination')).toBeNull();
    expect(root.textContent).toContain('Active share links continue to work');
    expect(
      root.querySelector('.resource-actions a[href="/collections/models/item-a"]'),
    ).not.toBeNull();
    page.destroy();
  });

  it('pages only the group that has more results', () => {
    overviewApi.getOverview.mockReturnValue(of({ ...overview(), public_item_count: 13 }));
    const page = TestBed.createComponent(PrivacyPage);
    page.detectChanges();
    const root = page.nativeElement as HTMLElement;
    expect(root.querySelectorAll('.pagination')).toHaveLength(1);
    root.querySelector<HTMLButtonElement>('.pagination button:last-child')?.click();
    expect(overviewApi.getOverview).toHaveBeenLastCalledWith(1, 2, 1);
    page.destroy();
  });

  it('uses stale-safe existing visibility mutation and warns that a share link survives', () => {
    const confirm = vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    const buttons = Array.from(
      fixture.nativeElement.querySelectorAll('button') as NodeListOf<HTMLButtonElement>,
    );
    const itemPrivate = buttons.filter((button) => button.textContent?.includes('Make private'))[1];
    itemPrivate.click();
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('share link will keep working'));
    expect(collectionApi.setItemVisibility).toHaveBeenCalledWith('item-a', 'private', timestamp);
  });

  it('regenerates with the existing audited API and displays the raw URL only in memory', () => {
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    const regenerate = Array.from(
      fixture.nativeElement.querySelectorAll('button') as NodeListOf<HTMLButtonElement>,
    ).find((button) => button.textContent?.includes('Create new link'));
    regenerate?.click();
    fixture.detectChanges();
    expect(collectionApi.regenerateShareLink).toHaveBeenCalledWith('items', 'item-a', timestamp);
    const input = fixture.nativeElement.querySelector('.generated-link input') as HTMLInputElement;
    expect(input.value).toContain('/s/new-private-token');
    expect(fixture.nativeElement.textContent).toContain('After a refresh');
  });
});
