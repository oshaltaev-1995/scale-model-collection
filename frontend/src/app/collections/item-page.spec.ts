import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import {
  AcquisitionRecord,
  CharacteristicValue,
  CollectionItem,
  CollectionService,
  ItemMedia,
  PackagingRecord,
} from '../core/collection.service';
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

const acquisitionRecord: AcquisitionRecord = {
  id: 'acquisition-a',
  collection_item_id: 'item-a',
  acquisition_type: 'purchase',
  date: null,
  seller_name: 'Persisted seller',
  source: 'Persisted source',
  price: '12.3400',
  currency: 'EUR',
  notes: 'Persisted acquisition notes',
};

const packagingRecord: PackagingRecord = {
  id: 'packaging-created',
  collection_item_id: 'item-a',
  presence: 'present',
  kind: 'original',
  condition: 'normal',
  description: 'Canonical packaging',
  acquired_date: null,
  seller_name: null,
  source: null,
  acquisition_price: null,
  currency: null,
  notes: null,
  voided_at: null,
  void_reason: null,
  created_at: '2026-08-28T12:00:00Z',
  updated_at: '2026-08-28T12:00:00Z',
  is_current: true,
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

function makeApi(
  item: CollectionItem,
  withMedia = true,
  withCharacteristics = true,
  withHistory = false,
  acquisition: AcquisitionRecord | null = null,
) {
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
      of(
        withCharacteristics
          ? [
              {
                id: 'definition-a',
                collection_id: 'collection-a',
                name: 'Material',
                value_type: 'text',
                options: null,
                sort_order: 0,
                is_active: true,
              },
            ]
          : [],
      ),
    ),
    getValues: vi.fn(() =>
      of(withCharacteristics ? [{ definition_id: 'definition-a', value: 'Metal' }] : []),
    ),
    listValuations: vi.fn(() =>
      of(
        withHistory
          ? [
              {
                id: 'valuation-a',
                collection_item_id: item.id,
                date: {
                  start: '2026-01-01',
                  end: '2026-12-31',
                  precision: 'year',
                  display_text: '2026',
                },
                amount: '125.00',
                currency: 'EUR',
                source: 'Synthetic appraisal',
                notes: null,
                supersedes_valuation_id: null,
                voided_at: null,
                void_reason: null,
                created_at: '2026-01-02T00:00:00Z',
                is_current: true,
              },
            ]
          : [],
      ),
    ),
    listDispositions: vi.fn(() => of([])),
    listCustomEvents: vi.fn(() =>
      of(
        withHistory
          ? [
              {
                id: 'event-a',
                collection_item_id: item.id,
                event_type: 'restoration',
                date: {
                  start: '2025-01-01',
                  end: '2025-12-31',
                  precision: 'year',
                  display_text: '2025',
                },
                title: 'Restoration complete',
                notes: 'Synthetic repair note.',
                created_at: '2025-01-02T00:00:00Z',
                updated_at: '2025-01-02T00:00:00Z',
              },
            ]
          : [],
      ),
    ),
    getTimeline: vi.fn(() => of([])),
    getAcquisition: vi.fn(() => of(acquisition)),
    listPackaging: vi.fn(() =>
      of(
        withHistory
          ? [
              {
                id: 'packaging-new',
                collection_item_id: item.id,
                presence: 'present',
                kind: 'replacement',
                condition: 'normal',
                description: 'Replacement box',
                acquired_date: {
                  start: '2026-01-01',
                  end: null,
                  precision: 'exact_day',
                  display_text: '2026-01-01',
                },
                seller_name: null,
                source: null,
                acquisition_price: null,
                currency: null,
                notes: null,
                voided_at: null,
                void_reason: null,
                created_at: '2026-01-02T00:00:00Z',
                updated_at: '2026-01-02T00:00:00Z',
                is_current: true,
              },
              {
                id: 'packaging-old',
                collection_item_id: item.id,
                presence: 'present',
                kind: 'original',
                condition: 'damaged',
                description: 'Original box',
                acquired_date: null,
                seller_name: null,
                source: null,
                acquisition_price: null,
                currency: null,
                notes: null,
                voided_at: null,
                void_reason: null,
                created_at: '2025-01-02T00:00:00Z',
                updated_at: '2025-01-02T00:00:00Z',
                is_current: false,
              },
            ]
          : [],
      ),
    ),
    listMedia: vi.fn(() => of(withMedia ? media : [])),
    updateItem: vi.fn((_id: string, input: Partial<CollectionItem>) => of({ ...item, ...input })),
    putValues: vi.fn(() => of([] as CharacteristicValue[])),
    putAcquisition: vi.fn(() => of(acquisitionRecord)),
    createPackaging: vi.fn(() => of(packagingRecord)),
    correctPackaging: vi.fn(() => of(packagingRecord)),
    voidPackaging: vi.fn(() => of(packagingRecord)),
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

async function render(
  item: CollectionItem = baseItem,
  withMedia = true,
  withCharacteristics = true,
  withHistory = false,
  acquisition: AcquisitionRecord | null = null,
  overrides: Record<string, ReturnType<typeof vi.fn>> = {},
) {
  const api = makeApi(item, withMedia, withCharacteristics, withHistory, acquisition);
  Object.assign(api, overrides);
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

interface EditorHarness {
  editing: () => boolean;
  draft: () => CollectionItem | null;
  acquisitionSeller: string;
  acquisitionSource: string;
  acquisitionPrice: string;
  acquisitionCurrency: string;
  acquisitionNotes: string;
  packagingPresence: PackagingRecord['presence'];
  packagingKind: PackagingRecord['kind'];
  packagingCondition: PackagingRecord['condition'];
  packagingDescription: string;
  packagingNotes: string;
  packagingEditId: string;
  acquisitionPending: () => boolean;
  packagingPending: () => boolean;
  characteristicsPending: () => boolean;
  holdingRolePending: () => boolean;
  acquisitionError: () => string;
  packagingError: () => string;
  characteristicsError: () => string;
  holdingRoleError: () => string;
  editorDataError: () => boolean;
  values: () => Record<string, unknown>;
  item: () => CollectionItem | null;
  setValue(id: string, value: unknown): void;
  saveAcquisition(): void;
  savePackaging(): void;
  saveCharacteristics(): void;
  saveOverview(): void;
  cancelAcquisitionEdit(): void;
  cancelPackagingEdit(): void;
  cancelCharacteristicsEdit(): void;
  startEdit(): void;
  cancelEdit(): void;
  retryEditorData(): void;
  move(): void;
}

function editor(fixture: ComponentFixture<ItemPage>): EditorHarness {
  return fixture.componentInstance as unknown as EditorHarness;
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

  it('serializes a valid year intent to canonical API boundaries and keeps editing', async () => {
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
    expect(fixture.nativeElement.querySelector('input[name="name"]')).not.toBeNull();
  });

  it('keeps supporting drafts isolated and adopts authoritative section responses', async () => {
    const normalizedValues = [{ definition_id: 'definition-a', value: 'Die-cast metal' }];
    const authoritativeAcquisition = {
      ...acquisitionRecord,
      seller_name: 'Canonical seller',
      currency: 'EUR',
    };
    const { fixture, api } = await render(baseItem, true, true, false, acquisitionRecord);
    api.putValues.mockReturnValueOnce(of(normalizedValues));
    api.putAcquisition.mockReturnValueOnce(of(authoritativeAcquisition));
    click(fixture, 'Edit');
    const page = editor(fixture);

    page.acquisitionSeller = 'Unsaved acquisition seller';
    page.packagingPresence = 'present';
    page.packagingKind = 'original';
    page.packagingCondition = 'normal';
    page.packagingDescription = 'New packaging draft';
    page.savePackaging();
    expect(page.acquisitionSeller).toBe('Unsaved acquisition seller');
    expect(api.getAcquisition).toHaveBeenCalledTimes(1);

    page.packagingNotes = 'Unsaved packaging notes';
    page.acquisitionSeller = 'Submitted seller';
    page.saveAcquisition();
    expect(page.acquisitionSeller).toBe('Canonical seller');
    expect(page.packagingNotes).toBe('Unsaved packaging notes');

    page.acquisitionNotes = 'Another unsaved acquisition change';
    page.packagingNotes = 'Another unsaved packaging change';
    page.setValue('definition-a', 'Submitted material');
    page.saveCharacteristics();
    expect(page.values()['definition-a']).toBe('Die-cast metal');
    expect(page.acquisitionNotes).toBe('Another unsaved acquisition change');
    expect(page.packagingNotes).toBe('Another unsaved packaging change');
  });

  it('keeps the editor and supporting drafts open after an Overview save', async () => {
    const { fixture, api } = await render(baseItem, true, true, false, acquisitionRecord);
    click(fixture, 'Edit');
    const page = editor(fixture);
    page.acquisitionSeller = 'Unsaved acquisition seller';
    page.packagingNotes = 'Unsaved packaging notes';
    page.setValue('definition-a', 'Unsaved characteristic');
    page.draft()!.name = 'Updated overview name';

    page.saveOverview();

    expect(api.updateItem).toHaveBeenCalledTimes(1);
    expect(page.editing()).toBe(true);
    expect(page.draft()?.name).toBe('Updated overview name');
    expect(page.acquisitionSeller).toBe('Unsaved acquisition seller');
    expect(page.packagingNotes).toBe('Unsaved packaging notes');
    expect(page.values()['definition-a']).toBe('Unsaved characteristic');
  });

  it('cancels each supporting draft back to authoritative state and does not revive it', async () => {
    const { fixture } = await render(baseItem, true, true, false, acquisitionRecord);
    click(fixture, 'Edit');
    const page = editor(fixture);

    page.acquisitionSeller = 'Discard acquisition';
    page.cancelAcquisitionEdit();
    expect(page.acquisitionSeller).toBe('Persisted seller');

    page.packagingPresence = 'present';
    page.packagingKind = 'replacement';
    page.packagingDescription = 'Discard packaging';
    page.cancelPackagingEdit();
    expect(page.packagingPresence).toBe('unknown');
    expect(page.packagingKind).toBe('unknown');
    expect(page.packagingDescription).toBe('');

    page.setValue('definition-a', 'Discard characteristic');
    page.cancelCharacteristicsEdit();
    expect(page.values()['definition-a']).toBe('Metal');

    page.acquisitionSeller = 'Discard on close';
    page.packagingNotes = 'Discard on close';
    page.setValue('definition-a', 'Discard on close');
    page.cancelEdit();
    page.startEdit();
    expect(page.acquisitionSeller).toBe('Persisted seller');
    expect(page.packagingNotes).toBe('');
    expect(page.values()['definition-a']).toBe('Metal');
  });

  it('prevents duplicate supporting saves and preserves failed drafts for retry', async () => {
    const acquisitionPending = new Subject<AcquisitionRecord>();
    const packagingPending = new Subject<PackagingRecord>();
    const { fixture, api } = await render();
    api.putAcquisition.mockReturnValueOnce(acquisitionPending.asObservable());
    api.createPackaging.mockReturnValueOnce(packagingPending.asObservable());
    click(fixture, 'Edit');
    const page = editor(fixture);

    page.acquisitionSeller = 'Retry seller';
    page.saveAcquisition();
    page.saveAcquisition();
    expect(api.putAcquisition).toHaveBeenCalledTimes(1);
    expect(page.acquisitionPending()).toBe(true);
    acquisitionPending.error(new Error('synthetic acquisition failure'));
    expect(page.acquisitionPending()).toBe(false);
    expect(page.acquisitionSeller).toBe('Retry seller');
    expect(page.acquisitionError()).toBe('Could not save acquisition.');

    page.packagingPresence = 'present';
    page.packagingKind = 'replacement';
    page.packagingCondition = 'damaged';
    page.packagingNotes = 'Retry packaging';
    page.savePackaging();
    page.savePackaging();
    expect(api.createPackaging).toHaveBeenCalledTimes(1);
    expect(page.packagingPending()).toBe(true);
    packagingPending.error(new Error('synthetic packaging failure'));
    expect(page.packagingPending()).toBe(false);
    expect(page.packagingNotes).toBe('Retry packaging');
    expect(page.packagingError()).toBe('Could not save packaging.');
  });

  it('shows failed editor-data loading and recovers without inventing values', async () => {
    const getValues = vi
      .fn()
      .mockReturnValueOnce(throwError(() => new Error('synthetic metadata failure')))
      .mockReturnValueOnce(of([{ definition_id: 'definition-a', value: 'Recovered' }]));
    const { fixture } = await render(baseItem, true, true, false, null, { getValues });
    const page = editor(fixture);
    fixture.detectChanges();
    expect(page.editorDataError()).toBe(true);
    expect(fixture.nativeElement.textContent).toContain('Some item details could not be loaded.');

    page.retryEditorData();
    fixture.detectChanges();
    expect(page.editorDataError()).toBe(false);
    expect(page.values()['definition-a']).toBe('Recovered');
  });

  it('uses local pending and error state for the stable-id holding-role command', async () => {
    const pending = new Subject<CollectionItem>();
    const { fixture, api } = await render();
    api.setHoldingRole.mockReturnValueOnce(pending.asObservable());
    const page = editor(fixture);

    page.move();
    page.move();
    expect(api.setHoldingRole).toHaveBeenCalledTimes(1);
    expect(page.holdingRolePending()).toBe(true);
    pending.next({ ...baseItem, holding_role: 'duplicate' });
    pending.complete();
    expect(page.holdingRolePending()).toBe(false);
    expect(page.item()?.id).toBe('item-a');
    expect(page.item()?.holding_role).toBe('duplicate');

    api.setHoldingRole.mockReturnValueOnce(
      throwError(() => new Error('synthetic lifecycle conflict')),
    );
    page.move();
    expect(page.holdingRoleError()).toContain('Could not change the holding role.');
    expect(page.item()?.holding_role).toBe('duplicate');
  });

  it('aligns practical bounded inputs with the current item API contract', async () => {
    const { fixture } = await render();
    click(fixture, 'Edit');
    expect(
      (fixture.nativeElement.querySelector('input[name="manufacturer"]') as HTMLInputElement)
        .maxLength,
    ).toBe(160);
    expect(
      (fixture.nativeElement.querySelector('input[name="scale"]') as HTMLInputElement).maxLength,
    ).toBe(32);
    expect(
      (fixture.nativeElement.querySelector('textarea[name="privateNotes"]') as HTMLTextAreaElement)
        .maxLength,
    ).toBe(100000);
    expect(
      (fixture.nativeElement.querySelector('input[name="acquisitionCurrency"]') as HTMLInputElement)
        .pattern,
    ).toBe('[A-Za-z]{3}');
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

  it('consolidates advanced fields, custom history and valuation records in one disclosure', async () => {
    const { fixture } = await render(baseItem, true, true, true);
    const additional = fixture.nativeElement.querySelector(
      'details.item-additional',
    ) as HTMLDetailsElement;
    expect(additional).not.toBeNull();
    expect(additional.open).toBe(false);
    expect(additional.querySelector('summary')?.textContent?.trim()).toBe('Additional');
    expect(fixture.nativeElement.querySelector('.supporting-records')).toBeNull();
    expect(additional.textContent).toContain('VAZ');
    expect(additional.textContent).toContain('Metal');
    expect(additional.textContent).toContain('Restoration complete');
    expect(additional.textContent).toContain('125 EUR');
    expect(additional.textContent).toContain('Packaging history');
    expect(additional.textContent).toContain('Replacement');
  });

  it('exposes packaging correction and void actions without destructive deletion', async () => {
    const { fixture, api } = await render(baseItem, true, true, true);
    const history = fixture.nativeElement.querySelector('.packaging-history') as HTMLElement;
    vi.spyOn(globalThis, 'prompt').mockReturnValue('Wrong event');
    const voidButton = [...history.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Void',
    ) as HTMLButtonElement;
    voidButton.click();
    fixture.detectChanges();
    expect(api.voidPackaging).toHaveBeenCalledWith('item-a', 'packaging-new', 'Wrong event');
    const updatedHistory = fixture.nativeElement.querySelector('.packaging-history') as HTMLElement;
    const correct = [...updatedHistory.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Correct',
    ) as HTMLButtonElement;
    correct.click();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('select[name="packagingKind"]')).not.toBeNull();
  });

  it('does not render an Additional disclosure without secondary information', async () => {
    const { fixture } = await render(
      {
        ...baseItem,
        prototype_brand: null,
        prototype_model: null,
        series: null,
        vehicle_type: null,
      },
      false,
      false,
      false,
    );
    expect(fixture.nativeElement.querySelector('details.item-additional')).toBeNull();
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
    expect(rendered.fixture.nativeElement.textContent).toContain('Dispose');
    expect(rendered.fixture.nativeElement.textContent).toContain('Other disposition');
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
