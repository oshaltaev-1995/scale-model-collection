import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { vi } from 'vitest';

import { CollectionItem, CollectionService, ItemMedia } from '../core/collection.service';
import { ItemPage } from './item-page';

const baseItem: CollectionItem = {
  id: 'item-a',
  collection_id: 'collection-a',
  name: 'Long collector model name',
  lifecycle_status: 'owned',
  holding_role: 'collection',
  vehicle_type: 'car',
  prototype_brand: 'VAZ',
  prototype_model: '2108',
  model_manufacturer: 'Example Works',
  model_number: 'A-14',
  article_number: 'ART-42',
  series: 'Magazine series',
  scale: '1:43',
  colour: 'Deep red',
  production_date: null,
  condition: 'excellent',
  category_id: 'category-a',
  description: 'A long description of the physical collectible.',
  private_notes: 'Private provenance and working notes.',
  archived_at: null,
  deleted_at: null,
  purge_after: null,
  primary_media_id: 'media-a',
  primary_thumbnail_url: null,
  primary_thumbnail_expires_at: null,
};

const media: ItemMedia[] = [
  {
    id: 'media-a',
    collection_item_id: 'item-a',
    original_filename: 'front.jpg',
    declared_media_type: 'image/jpeg',
    detected_media_type: 'image/jpeg',
    byte_size: 1000,
    width: 1200,
    height: 900,
    processing_status: 'ready',
    error_code: null,
    photo_type: 'front',
    sort_order: 0,
    is_primary: true,
    upload_expires_at: '2026-08-26T00:00:00Z',
    derivatives: [
      {
        kind: 'thumbnail',
        media_type: 'image/webp',
        byte_size: 50,
        width: 240,
        height: 180,
        url: '/thumb-a',
        url_expires_at: '2026-08-26T00:00:00Z',
      },
      {
        kind: 'gallery',
        media_type: 'image/webp',
        byte_size: 100,
        width: 800,
        height: 600,
        url: '/gallery-a',
        url_expires_at: '2026-08-26T00:00:00Z',
      },
      {
        kind: 'detail',
        media_type: 'image/webp',
        byte_size: 150,
        width: 1200,
        height: 900,
        url: '/detail-a',
        url_expires_at: '2026-08-26T00:00:00Z',
      },
    ],
  },
  {
    id: 'media-b',
    collection_item_id: 'item-a',
    original_filename: 'rear.jpg',
    declared_media_type: 'image/jpeg',
    detected_media_type: 'image/jpeg',
    byte_size: 1000,
    width: 1200,
    height: 900,
    processing_status: 'ready',
    error_code: null,
    photo_type: 'rear',
    sort_order: 1,
    is_primary: false,
    upload_expires_at: '2026-08-26T00:00:00Z',
    derivatives: [
      {
        kind: 'thumbnail',
        media_type: 'image/webp',
        byte_size: 50,
        width: 240,
        height: 180,
        url: '/thumb-b',
        url_expires_at: '2026-08-26T00:00:00Z',
      },
      {
        kind: 'gallery',
        media_type: 'image/webp',
        byte_size: 100,
        width: 800,
        height: 600,
        url: '/gallery-b',
        url_expires_at: '2026-08-26T00:00:00Z',
      },
      {
        kind: 'detail',
        media_type: 'image/webp',
        byte_size: 150,
        width: 1200,
        height: 900,
        url: '/detail-b',
        url_expires_at: '2026-08-26T00:00:00Z',
      },
    ],
  },
];

function makeApi(item: CollectionItem, withMedia = true) {
  return {
    getItem: vi.fn(() => of(item)),
    listCategories: vi.fn(() =>
      of([
        {
          id: 'category-a',
          collection_id: 'collection-a',
          name: 'Rare',
          sort_order: 0,
          is_active: true,
        },
      ]),
    ),
    listDefinitions: vi.fn(() =>
      of([
        {
          id: 'definition-a',
          collection_id: 'collection-a',
          name: 'Material',
          value_type: 'text',
          options: null,
          sort_order: 0,
          is_active: true,
        },
      ]),
    ),
    getValues: vi.fn(() => of([{ definition_id: 'definition-a', value: 'Metal' }])),
    listValuations: vi.fn(() => of([])),
    listDispositions: vi.fn(() => of([])),
    listCustomEvents: vi.fn(() => of([])),
    getTimeline: vi.fn(() => of([])),
    getAcquisition: vi.fn(() => of(null)),
    getPackaging: vi.fn(() => of(null)),
    listMedia: vi.fn(() => of(withMedia ? media : [])),
    updateItem: vi.fn((_id: string, input: Partial<CollectionItem>) => of({ ...item, ...input })),
    putValues: vi.fn(() => of([])),
    putAcquisition: vi.fn(() => of({})),
    putPackaging: vi.fn(() => of({})),
    setHoldingRole: vi.fn(() => of({ ...item, holding_role: 'duplicate' })),
    getMediaReadGrant: vi.fn(() =>
      of({
        media_id: 'media-a',
        kind: 'detail',
        url: '/detail',
        expires_at: '2026-08-26T00:00:00Z',
      }),
    ),
    setPrimaryMedia: vi.fn(() => of(media[1])),
    reorderMedia: vi.fn(() => of(media)),
    updateMediaType: vi.fn((_id: string, photoType: string | null) =>
      of({ ...media[1], photo_type: photoType }),
    ),
    deleteMedia: vi.fn(() => of(undefined)),
    restoreItem: vi.fn(() => of({ ...item, deleted_at: null })),
  };
}

async function render(item: CollectionItem = baseItem, withMedia = true) {
  const api = makeApi(item, withMedia);
  await TestBed.configureTestingModule({
    imports: [ItemPage],
    providers: [
      provideRouter([]),
      { provide: CollectionService, useValue: api },
      {
        provide: ActivatedRoute,
        useValue: {
          snapshot: {
            paramMap: convertToParamMap({ itemId: item.id }),
            queryParamMap: convertToParamMap({}),
          },
        },
      },
    ],
  }).compileComponents();
  const fixture = TestBed.createComponent(ItemPage);
  fixture.detectChanges();
  return { fixture, api };
}

function click(fixture: ComponentFixture<ItemPage>, text: string): void {
  const button = [...fixture.nativeElement.querySelectorAll('button')].find(
    (candidate: HTMLButtonElement) => candidate.textContent?.trim() === text,
  ) as HTMLButtonElement;
  button.click();
  fixture.detectChanges();
}

describe('ItemPage collector view and edit modes', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('opens in read-only View mode and omits empty optional cards', async () => {
    const { fixture } = await render(
      {
        ...baseItem,
        production_date: null,
        article_number: null,
        description: null,
        private_notes: null,
        category_id: null,
      },
      false,
    );
    expect(fixture.nativeElement.querySelector('input[name="name"]')).toBeNull();
    expect(fixture.nativeElement.querySelector('.collector-record')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('[role="tablist"]')).toBeNull();
    expect(fixture.nativeElement.textContent).not.toContain('Article number');
  });

  it('opens explicit Edit mode, keeps advanced fields collapsed, and cancels without persistence', async () => {
    const { fixture, api } = await render();
    click(fixture, 'Edit');
    const name = fixture.nativeElement.querySelector('input[name="name"]') as HTMLInputElement;
    name.value = 'Uncommitted name';
    name.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    const additional = fixture.nativeElement.querySelector(
      'details.additional-fields',
    ) as HTMLDetailsElement;
    expect(additional.open).toBe(false);
    const editSections = [
      ...fixture.nativeElement.querySelectorAll('details.edit-disclosure'),
    ] as HTMLDetailsElement[];
    expect(editSections).toHaveLength(3);
    expect(editSections.every((section) => !section.open)).toBe(true);
    click(fixture, 'Cancel');
    expect(api.updateItem).not.toHaveBeenCalled();
    expect(fixture.nativeElement.querySelector('h1').textContent).toContain(baseItem.name);
  });

  it('serializes a valid year intent to canonical API boundaries and returns to View mode', async () => {
    const { fixture, api } = await render();
    click(fixture, 'Edit');
    (fixture.componentInstance as unknown as { productionPrecision: string }).productionPrecision =
      'year';
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    (fixture.componentInstance as unknown as { productionStart: string }).productionStart =
      '1978-06-15';
    fixture.detectChanges();
    click(fixture, 'Save item information');
    expect(api.updateItem.mock.calls[0][1].production_date).toEqual({
      start: '1978-01-01',
      end: '1978-12-31',
      precision: 'year',
      display_text: '1978',
    });
    expect(fixture.nativeElement.querySelector('input[name="name"]')).toBeNull();
  });
});

describe('ItemPage unified view, photos, and contextual actions', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('presents facts, collector information and photos in one unified record without tabs', async () => {
    const { fixture } = await render();
    expect(fixture.nativeElement.querySelector('[role="tablist"]')).toBeNull();
    expect(fixture.nativeElement.querySelector('details.collector-facts')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.supporting-records')).toBeNull();
    expect(fixture.nativeElement.querySelector('.hero-gallery')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.hero-thumbnails')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.photo-section')).toBeNull();
    expect(fixture.nativeElement.textContent).not.toContain('Personal physical item');
    expect(fixture.nativeElement.textContent).not.toContain('Collection record');
    expect(fixture.nativeElement.textContent).not.toContain('Details about this model');
    expect(fixture.nativeElement.textContent).not.toContain('Model facts');
    expect(fixture.nativeElement.textContent).not.toContain('Collector details');
  });

  it('keeps the gallery clean until Manage photos is explicitly selected', async () => {
    const { fixture, api } = await render();
    expect(fixture.nativeElement.querySelector('.hero-thumbnails')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.hero-gallery select')).toBeNull();
    click(fixture, 'Manage photos');
    expect(fixture.nativeElement.querySelector('[role="dialog"]')).not.toBeNull();
    expect(fixture.nativeElement.querySelectorAll('.manage-card select')).toHaveLength(2);
    click(fixture, 'Primary');
    expect(api.setPrimaryMedia).toHaveBeenCalledWith('media-b');
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    (
      fixture.nativeElement.querySelector('button[aria-label="Delete photo"]') as HTMLButtonElement
    ).click();
    fixture.detectChanges();
    expect(api.deleteMedia).toHaveBeenCalledWith('media-a');
    click(fixture, 'Done managing');
    expect(fixture.nativeElement.querySelector('.hero-thumbnails')).not.toBeNull();
  });

  it('shows state-valid actions for owned, former archived, and deleted items', async () => {
    let rendered = await render();
    click(rendered.fixture, '•••');
    expect(rendered.fixture.nativeElement.textContent).toContain('Move to duplicates');
    expect(rendered.fixture.nativeElement.textContent).toContain('Sell');
    TestBed.resetTestingModule();

    rendered = await render({
      ...baseItem,
      lifecycle_status: 'sold',
      archived_at: '2026-08-25T00:00:00Z',
    });
    click(rendered.fixture, '•••');
    expect(rendered.fixture.nativeElement.textContent).toContain('Unarchive');
    expect(rendered.fixture.nativeElement.textContent).not.toContain('Mark lost');
    TestBed.resetTestingModule();

    rendered = await render({
      ...baseItem,
      lifecycle_status: 'sold',
      archived_at: '2026-08-25T00:00:00Z',
      deleted_at: '2026-08-25T01:00:00Z',
    });
    expect(rendered.fixture.nativeElement.textContent).toContain('Restore');
    expect(rendered.fixture.nativeElement.textContent).not.toContain('Edit');
  });
});
