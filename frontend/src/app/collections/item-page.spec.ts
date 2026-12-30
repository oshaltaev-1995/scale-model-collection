import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import {
  ActivatedRoute,
  convertToParamMap,
  NavigationEnd,
  provideRouter,
  Router,
} from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import {
  BehaviorSubject,
  filter,
  firstValueFrom,
  Observable,
  of,
  Subject,
  take,
  throwError,
} from 'rxjs';
import { vi } from 'vitest';

import {
  AcquisitionRecord,
  CatalogueItemReference,
  CharacteristicValue,
  CollectionItem,
  CollectionSummary,
  CollectionService,
  CustomEvent,
  Disposition,
  ItemMedia,
  ItemPublicPhotosState,
  PackagingRecord,
  TimelineEntry,
  Valuation,
} from '../core/collection.service';
import { CatalogueItemPage, CatalogueItemQuery, CatalogueService } from '../core/catalogue.service';
import { AuthService } from '../core/auth.service';
import { CollectionReturnContextService } from '../core/collection-return-context.service';
import { ExchangeService } from '../core/exchange.service';
import { NavigationScrollService } from '../core/navigation-scroll.service';
import { OnboardingService } from '../core/onboarding.service';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { CollectionsPage } from './collections-page';
import { ItemPage } from './item-page';
import { pendingChangesGuard } from '../app.routes';

@Component({ template: '<h1>Collection list</h1>' })
class CollectionRouteTarget {}

const baseItem: CollectionItem = {
  id: 'item-a',
  collection_id: 'collection-a',
  catalogue_item_id: null,
  name: 'Long collector model name',
  lifecycle_status: 'owned',
  holding_role: 'collection',
  vehicle_type: 'car',
  prototype_brand: 'VAZ',
  prototype_model: '2108',
  model_manufacturer: 'Example Works',
  model_number: 'A-14',
  issue_number: null,
  article_number: 'ART-42',
  series: 'Magazine series',
  scale: '1:43',
  colour: 'Deep red',
  colour_hex: null,
  production_date: null,
  condition: 'excellent',
  category_id: 'category-a',
  description: 'A long description of the physical collectible.',
  private_notes: 'Private provenance and working notes.',
  archived_at: null,
  deleted_at: null,
  purge_after: null,
  deletion_generation_id: null,
  updated_at: '2026-10-30T10:00:00Z',
  primary_media_id: 'media-a',
  primary_thumbnail_url: null,
  primary_thumbnail_expires_at: null,
  display_image: null,
  display_delivery_state: 'none',
  personal_media_state: 'none',
  personal_media_summary: { ready_count: 0, processing_count: 0, failed_count: 0 },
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

const catalogueReference: CatalogueItemReference = {
  id: 'catalogue-a',
  manufacturer: {
    id: 'manufacturer-a',
    name: 'DeAgostini',
    created_at: '2026-08-31T10:00:00Z',
    updated_at: '2026-08-31T10:00:00Z',
  },
  brand: { id: 'brand-a', name: 'Москвич' },
  series: {
    id: 'series-a',
    manufacturer_id: 'manufacturer-a',
    name: 'Автолегенды СССР',
    created_at: '2026-08-31T10:00:00Z',
    updated_at: '2026-08-31T10:00:00Z',
  },
  scale: {
    id: 'scale-a',
    denominator: 43,
    display_name: '1:43',
    created_at: '2026-08-31T10:00:00Z',
    updated_at: '2026-08-31T10:00:00Z',
  },
  name: 'Москвич-407',
  article_number: null,
  issue_number: '1',
  prototype_model: '407',
  colour_name: 'Красный',
  release_date: null,
  created_at: '2026-08-31T10:00:00Z',
  updated_at: '2026-08-31T10:00:00Z',
  aliases: ['Moskvich 407'],
  primary_image: {
    media_id: 'catalogue-media-a',
    url: '/prototype-a.webp',
    url_expires_at: '2026-09-30T10:00:00Z',
    media_type: 'image/webp',
    width: 1200,
    height: 800,
    view_type: 'front_three_quarter',
    content_kind: 'prototype_illustration',
    prototype_granularity: 'exact_modification',
    alt_text: 'Illustration of Moskvich 407 prototype',
    attribution_required: false,
    public_attribution: null,
  },
};

const catalogueProvenance = {
  requested_catalogue_item_id: 'catalogue-a',
  catalogue_item_id: 'catalogue-a',
  summary: {
    fact_count: 5,
    supported_fact_count: 4,
    unsupported_fact_count: 1,
    conflicting_fact_count: 0,
    multiple_source_fact_count: 0,
    assertion_count: 4,
    truncated: false,
  },
  facts: [
    {
      fact_key: 'name',
      current_value: 'Москвич-407',
      status: 'supported' as const,
      supporting_source_count: 1,
      evidence: [
        {
          id: 'assertion-a',
          value: 'Москвич-407',
          supports_current_value: true,
          origin: 'external_dataset',
          status: 'supported' as const,
          source_title: 'Factory schedule',
          source_reference: 'issue:1',
          source_url: 'https://example.test/issue-1',
          source_record_id: 'record-a',
          contribution_id: null,
          created_at: '2026-09-16T00:00:00Z',
        },
      ],
    },
    {
      fact_key: 'colour_name',
      current_value: 'Красный',
      status: 'unsupported' as const,
      supporting_source_count: 0,
      evidence: [],
    },
  ],
  specialized_evidence: {
    variants: 0,
    article_assignments: 0,
    price_evidence: 0,
    production_assignments: 0,
  },
  media_provenance_separate: true,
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

const collectionSummary: CollectionSummary = {
  id: 'collection-a',
  name: 'Main display cabinet',
  description: null,
  is_default: false,
  slug: 'main-display-cabinet',
  created_at: '2026-08-28T10:00:00Z',
  updated_at: '2026-08-28T10:00:00Z',
  archived_at: null,
  item_count: 1,
  duplicate_count: 0,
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
    getOwnPublicProfile: vi.fn(() =>
      of({
        handle: 'owner-43',
        display_name: 'Owner 43',
        bio: null,
        location: null,
        interests: [],
        links: [],
        joined_at: '2026-09-18T00:00:00Z',
        status: 'active',
        updated_at: '2026-09-18T00:00:00Z',
      }),
    ),
    getItemPublicPhotos: vi.fn(() =>
      of({
        collection_id: item.collection_id,
        image_mode: 'selected_photos',
        effectively_public: true,
        selected_media_ids: withMedia ? ['media-a'] : [],
        cover_media_id: withMedia ? 'media-a' : null,
        updated_at: item.updated_at,
      }),
    ),
    setItemPublicPhotos: vi.fn(() =>
      of({
        collection_id: item.collection_id,
        image_mode: 'selected_photos',
        effectively_public: true,
        selected_media_ids: ['media-a', 'media-b'],
        cover_media_id: 'media-b',
        updated_at: item.updated_at,
      }),
    ),
    getItemVisibility: vi.fn(() =>
      of({
        visibility: 'private',
        effectively_public: false,
        reason: 'resource_private',
        updated_at: '2026-09-18T00:00:00Z',
      }),
    ),
    setItemVisibility: vi.fn(() =>
      of({
        visibility: 'public',
        effectively_public: true,
        reason: 'public_eligible',
        updated_at: '2026-09-18T01:00:00Z',
      }),
    ),
    getShareLinkState: vi.fn(() =>
      of({
        target_type: 'item',
        active: false,
        token_hint: null,
        created_at: null,
        updated_at: null,
      }),
    ),
    createShareLink: vi.fn(() =>
      of({
        target_type: 'item',
        active: true,
        token_hint: '12345678',
        created_at: '2026-09-18T00:00:00Z',
        updated_at: '2026-09-18T00:00:00Z',
        share_path: '/s/abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQ',
      }),
    ),
    revokeShareLink: vi.fn(),
    regenerateShareLink: vi.fn(),
    getItem: vi.fn(() => of(item)),
    getCatalogueItem: vi.fn(() => of(catalogueReference)),
    getCatalogueItemProvenance: vi.fn(() => of(catalogueProvenance)),
    getCatalogueSuggestions: vi.fn(() => of({ state: 'unlinked', suggestions: [] })),
    dismissCatalogueSuggestion: vi.fn(() => of(undefined)),
    searchCatalogueItems: vi.fn((query: CatalogueItemQuery) => {
      void query;
      return of({ items: [catalogueReference], page: 1, page_size: 8, total: 1 });
    }),
    setCatalogueLink: vi.fn(() => of({ ...item, catalogue_item_id: null })),
    listCollections: vi.fn(() => of([collectionSummary])),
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
    getTimeline: vi.fn(() =>
      of<TimelineEntry[]>(
        withHistory
          ? [
              {
                kind: 'custom_event',
                source_id: 'event-a',
                event_type: 'restoration',
                date: {
                  start: '2025-01-01',
                  end: '2025-12-31',
                  precision: 'year',
                  display_text: '2025',
                },
                status: 'active',
                title: 'Restoration complete',
                notes: 'Synthetic repair note.',
                amount: null,
                currency: null,
                created_at: '2025-01-02T00:00:00Z',
              },
              {
                kind: 'packaging',
                source_id: 'packaging-new',
                event_type: 'present',
                date: {
                  start: '2026-01-01',
                  end: null,
                  precision: 'exact_day',
                  display_text: '2026-01-01',
                },
                status: 'active',
                title: 'Replacement box',
                notes: null,
                amount: null,
                currency: null,
                created_at: '2026-01-02T00:00:00Z',
              },
              {
                kind: 'valuation',
                source_id: 'valuation-a',
                event_type: 'valuation',
                date: {
                  start: '2026-01-01',
                  end: '2026-12-31',
                  precision: 'year',
                  display_text: '2026',
                },
                status: 'active',
                title: 'Synthetic appraisal',
                notes: null,
                amount: '125.00',
                currency: 'EUR',
                created_at: '2026-01-02T00:00:00Z',
              },
            ]
          : [],
      ),
    ),
    getAcquisition: vi.fn(() => of(acquisition)),
    listTags: vi.fn(() =>
      of([
        {
          id: 'tag-a',
          name: 'Favourite',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          usage_count: 1,
        },
        {
          id: 'tag-b',
          name: 'СССР',
          created_at: '2026-08-28T10:00:00Z',
          updated_at: '2026-08-28T10:00:00Z',
          usage_count: 0,
        },
      ]),
    ),
    listItemTags: vi.fn(() => of([{ id: 'tag-a', name: 'Favourite' }])),
    replaceItemTags: vi.fn((_itemId: string, input: { tag_ids: string[] }) =>
      of(
        input.tag_ids.map((id) => ({
          id,
          name: id === 'tag-a' ? 'Favourite' : 'СССР',
        })),
      ),
    ),
    createTag: vi.fn(() =>
      of({
        id: 'tag-created',
        name: 'Restoration',
        created_at: '2026-08-28T10:00:00Z',
        updated_at: '2026-08-28T10:00:00Z',
        usage_count: 0,
      }),
    ),
    renameTag: vi.fn((_id: string, name: string) =>
      of({
        id: 'tag-a',
        name,
        created_at: '2026-08-28T10:00:00Z',
        updated_at: '2026-08-28T10:00:00Z',
        usage_count: 1,
      }),
    ),
    deleteTag: vi.fn(() => of(undefined)),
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
    createUploadIntent: vi.fn((_itemId: string, filename: string, mediaType: string) =>
      of({
        media: {
          ...media[0],
          id: `upload-${filename}`,
          original_filename: filename,
          declared_media_type: mediaType,
          detected_media_type: null,
          processing_status: 'awaiting_upload' as const,
          derivatives: [],
        },
        upload: {
          url: '/private-upload',
          fields: { key: filename },
          expires_at: '2026-08-28T13:00:00Z',
          maximum_bytes: 20 * 1024 * 1024,
        },
      }),
    ),
    finalizeUpload: vi.fn(() => of({ ...media[0], processing_status: 'quarantined' as const })),
    updateItem: vi.fn((_id: string, input: Partial<CollectionItem>) => of({ ...item, ...input })),
    putValues: vi.fn(() => of([] as CharacteristicValue[])),
    putAcquisition: vi.fn(() => of(acquisitionRecord)),
    createPackaging: vi.fn(() => of(packagingRecord)),
    correctPackaging: vi.fn(() => of(packagingRecord)),
    voidPackaging: vi.fn(() => of(packagingRecord)),
    addValuation: vi.fn(() => of(undefined)),
    correctValuation: vi.fn(() => of(undefined)),
    voidValuation: vi.fn(() => of(undefined)),
    disposeItem: vi.fn(() => of(undefined)),
    voidDisposition: vi.fn(() => of(undefined)),
    archiveItem: vi.fn(() => of(item)),
    unarchiveItem: vi.fn(() => of(item)),
    softDeleteItem: vi.fn(() => of(item)),
    createCustomEvent: vi.fn(() => of(undefined)),
    updateCustomEvent: vi.fn(() => of(undefined)),
    deleteCustomEvent: vi.fn(() => of(undefined)),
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
  exchangeOverrides: Record<string, ReturnType<typeof vi.fn>> = {},
  capabilityEnabled = true,
  routeStreams?: {
    paramMap: Observable<ReturnType<typeof convertToParamMap>>;
    queryParamMap: Observable<ReturnType<typeof convertToParamMap>>;
  },
) {
  const api = makeApi(item, withMedia, withCharacteristics, withHistory, acquisition);
  Object.assign(api, overrides);
  const exchangeApi = {
    getOwnerState: vi.fn(() =>
      of({ offered: false, effectively_public: false, reason: 'no_offer', offer: null }),
    ),
    offer: vi.fn(),
    withdraw: vi.fn(),
    ownerErrorMessage: () => 'Exchange unavailable',
    ...exchangeOverrides,
  };
  await TestBed.configureTestingModule({
    imports: [ItemPage],
    providers: [
      provideRouter([]),
      { provide: CollectionService, useValue: api },
      {
        provide: CatalogueService,
        useValue: {
          getItem: api.getCatalogueItem,
          getProvenance: api.getCatalogueItemProvenance,
          listItems: api.searchCatalogueItems,
        },
      },
      {
        provide: ExchangeService,
        useValue: exchangeApi,
      },
      {
        provide: RuntimeCapabilityService,
        useValue: {
          messagingExchangeEnabled: signal(capabilityEnabled),
          load: () => of(capabilityEnabled),
        },
      },
      {
        provide: ActivatedRoute,
        useValue: {
          paramMap: routeStreams?.paramMap ?? of(convertToParamMap({ itemId: item.id })),
          queryParamMap: routeStreams?.queryParamMap ?? of(convertToParamMap({})),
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
  return { fixture, api, exchangeApi };
}

function click(fixture: ComponentFixture<ItemPage>, text: string): void {
  const button = [...fixture.nativeElement.querySelectorAll('button')].find(
    (candidate: HTMLButtonElement) => candidate.textContent?.trim() === text,
  ) as HTMLButtonElement;
  button.click();
  fixture.detectChanges();
}

function menuButton(fixture: ComponentFixture<ItemPage>, label: string): HTMLButtonElement {
  const root = fixture.nativeElement as HTMLElement;
  const trigger = root.querySelector<HTMLButtonElement>('#item-action-trigger')!;
  if (trigger.getAttribute('aria-expanded') !== 'true') {
    trigger.click();
    fixture.detectChanges();
  }
  return [...root.querySelectorAll<HTMLButtonElement>('#item-action-disclosure button')].find(
    (button) => button.textContent?.trim() === label,
  )!;
}

function chooseItemAction(fixture: ComponentFixture<ItemPage>, label: string): void {
  menuButton(fixture, label).click();
  fixture.detectChanges();
}

async function typeCatalogueSearch(
  fixture: ComponentFixture<ItemPage>,
  query: string,
): Promise<void> {
  if (!fixture.nativeElement.querySelector('#catalogue-search')) {
    chooseItemAction(
      fixture,
      editor(fixture).item()?.catalogue_item_id ? 'Change Catalogue link' : 'Link to Catalogue',
    );
    await fixture.whenStable();
  }
  const input = fixture.nativeElement.querySelector('#catalogue-search') as HTMLInputElement;
  input.value = query;
  input.dispatchEvent(new Event('input'));
  fixture.detectChanges();
}

interface EditorHarness {
  editing: () => boolean;
  loading: () => boolean;
  error: () => string;
  draft: { (): CollectionItem | null; set(value: CollectionItem | null): void };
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
  setColourHex(value: string): void;
  resetColourHex(): void;
  cancelAcquisitionEdit(): void;
  cancelPackagingEdit(): void;
  cancelCharacteristicsEdit(): void;
  startEdit(): void;
  cancelEdit(): void;
  retryEditorData(): void;
  canDeactivate(): boolean | Promise<boolean>;
  hasDirtyDrafts(): boolean;
  sectionDirty(
    section: 'overview' | 'acquisition' | 'packaging' | 'tags' | 'characteristics',
  ): boolean;
  warnBeforeUnload(event: BeforeUnloadEvent): void;
  stayOnItem(): void;
  discardUnsavedChanges(): void;
  saveUnsavedChangesAndLeave(): Promise<void>;
  unsavedSaveError: () => string;
  publicPhotoDirty: () => boolean;
  publicPhotoIds: () => string[];
  publicPhotoCover: () => string | null;
  openPhotoManagement(trigger?: EventTarget | null): void;
  closePhotoManagement(): void;
  togglePublicPhoto(row: ItemMedia, checked: boolean): void;
  choosePublicPhotoCover(row: ItemMedia): void;
  assignedTags: () => { id: string; name: string }[];
  tagDraftIds: () => string[];
  tagsStatus: () => string;
  newTagName: string;
  setTagChecked(id: string, checked: boolean): void;
  saveTags(): void;
  cancelTagEdit(): void;
  createTag(): void;
  removeTagLabel(tag: { id: string; name: string }): string;
  confirmCatalogue(catalogueItemId: string): void;
  unlinkCatalogue(): void;
  move(): void;
}

interface MediaHarness {
  media: () => ItemMedia[];
  item: () => CollectionItem | null;
  mediaMessage: () => string;
  mediaActionError: () => string;
  ownerProjectionPending: () => boolean;
  ownerProjectionError: () => boolean;
  mediaLoadError: () => boolean;
  selectedMediaId: () => string;
  photoViewerMediaId: () => string;
  openPhotoViewer(row: ItemMedia | null): Promise<void>;
  changePhotoType: (row: ItemMedia, photoType: ItemMedia['photo_type']) => void;
  movePhoto: (row: ItemMedia, offset: -1 | 1) => void;
  removePhoto: (row: ItemMedia) => void;
  uploadFiles: (event: Event) => Promise<void>;
}

interface HistoryHarness {
  valuationAmount: string;
  valuationCorrectionId: string;
  customEventEditId: string;
  customEventTitle: string;
  customEventStart: string;
  dispositionAmount: string;
  dispositionStart: string;
  timeline: () => TimelineEntry[];
  timelineError: () => boolean;
  historyActionError: () => string;
  closeDialog(): void;
  saveCustomEvent(): void;
}

function editor(fixture: ComponentFixture<ItemPage>): EditorHarness {
  return fixture.componentInstance as unknown as EditorHarness;
}

function history(fixture: ComponentFixture<ItemPage>): HistoryHarness {
  return fixture.componentInstance as unknown as HistoryHarness;
}

describe('ItemPage collector view and edit modes', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('hides only Exchange while preserving owner visibility and sharing controls when off', async () => {
    const { fixture } = await render(baseItem, false, false, false, null, {}, {}, false);

    expect(fixture.nativeElement.querySelector('.visibility-control')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.exchange-control')).toBeNull();
  });

  it('adopts authoritative private Exchange intent without auto-publishing or auto-linking', async () => {
    const created = {
      offered: true,
      effectively_public: false,
      reason: 'item_private' as const,
      offer: {
        id: 'offer-a',
        created_at: '2026-10-05T10:00:00Z',
        updated_at: '2026-10-05T10:00:00Z',
      },
    };
    const offer = vi.fn(() => of(created));
    const { fixture, api } = await render(baseItem, false, false, false, null, {}, { offer });
    const toggle = fixture.nativeElement.querySelector('#item-exchange-toggle') as HTMLInputElement;
    toggle.click();
    await fixture.whenStable();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(offer).toHaveBeenCalledWith('item-a');
    expect(fixture.nativeElement.textContent).toContain(
      'Marked for exchange, but the item is private.',
    );
    expect(toggle.checked).toBe(true);
    expect(api.setItemVisibility).not.toHaveBeenCalled();
    expect(api.setCatalogueLink).not.toHaveBeenCalled();
  });

  it('serializes owner mutation and keeps the previous authoritative state after failure', async () => {
    const pending = new Subject<never>();
    const offer = vi.fn(() => pending);
    const { fixture } = await render(baseItem, false, false, false, null, {}, { offer });
    const toggle = fixture.nativeElement.querySelector('#item-exchange-toggle') as HTMLInputElement;
    toggle.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(toggle.disabled).toBe(true);
    toggle.click();
    expect(offer).toHaveBeenCalledTimes(1);

    pending.error(new Error('synthetic mutation failure'));
    fixture.detectChanges();
    expect(toggle.checked).toBe(false);
    expect(fixture.nativeElement.textContent).toContain('Exchange unavailable');
  });

  it('shows stored non-owned intent as hidden while preserving withdrawal control', async () => {
    const state = {
      offered: true,
      effectively_public: false,
      reason: 'item_not_owned' as const,
      offer: {
        id: 'offer-a',
        created_at: '2026-10-05T10:00:00Z',
        updated_at: '2026-10-05T10:00:00Z',
      },
    };
    const withdraw = vi.fn(() =>
      of({ offered: false, effectively_public: false, reason: 'no_offer', offer: null }),
    );
    const { fixture } = await render(
      { ...baseItem, lifecycle_status: 'sold' },
      false,
      false,
      false,
      null,
      {},
      { getOwnerState: vi.fn(() => of(state)), withdraw },
    );
    const toggle = fixture.nativeElement.querySelector('#item-exchange-toggle') as HTMLInputElement;
    expect(toggle.checked).toBe(true);
    expect(toggle.disabled).toBe(false);
    expect(fixture.nativeElement.textContent).toContain('no longer owned');
    toggle.click();
    expect(withdraw).toHaveBeenCalledWith('item-a');
  });

  it('translates authoritative effective-state reasons without exposing reason codes', async () => {
    const { fixture } = await render(baseItem, false, false);
    const page = fixture.componentInstance as unknown as {
      exchangeState: {
        set(value: {
          offered: boolean;
          effectively_public: boolean;
          reason: string;
          offer: null;
        }): void;
      };
      exchangeStatusTitle(): string;
      exchangeStatusHelper(): string;
    };
    const state = (reason: string, effectivelyPublic = false) => ({
      offered: true,
      effectively_public: effectivelyPublic,
      reason,
      offer: null,
    });

    page.exchangeState.set(state('public_eligible', true));
    expect(page.exchangeStatusTitle()).toBe('Visible in the exchange fund');
    page.exchangeState.set(state('public_profile_unavailable'));
    expect(page.exchangeStatusHelper()).toContain('public profile is not active');
    page.exchangeState.set(state('catalogue_link_missing'));
    expect(page.exchangeStatusHelper()).toContain('not linked to the Catalogue');
    page.exchangeState.set(state('catalogue_item_unavailable'));
    expect(page.exchangeStatusHelper()).toContain('Catalogue record is unavailable');
    expect(page.exchangeStatusHelper()).not.toContain('catalogue_item_unavailable');
  });

  it('keeps photo choices and the public cover after a failed save, independently of primary', async () => {
    const { fixture, api } = await render();
    const root = fixture.nativeElement as HTMLElement;
    root.querySelector<HTMLButtonElement>('[data-photo-manager-trigger]')!.click();
    fixture.detectChanges();
    const manager = root.querySelector<HTMLElement>('.photo-management')!;
    const save = manager.querySelector<HTMLButtonElement>('.photo-showcase-actions .primary')!;
    expect(save.disabled).toBe(true);

    const unselected = manager.querySelector<HTMLInputElement>(
      '[data-media-id="media-b"] input[type="checkbox"]',
    )!;
    expect(unselected.checked).toBe(false);
    unselected.click();
    fixture.detectChanges();
    const cover = manager.querySelector<HTMLInputElement>(
      '[data-media-id="media-b"] input[type="radio"]',
    )!;
    cover.click();
    fixture.detectChanges();
    expect(cover.checked).toBe(true);

    api.setItemPublicPhotos.mockReturnValueOnce(
      throwError(() => new HttpErrorResponse({ status: 503 })),
    );
    save.click();
    fixture.detectChanges();
    expect(manager.textContent).toContain('Your choices are still here.');
    expect(unselected.checked).toBe(true);
    expect(cover.checked).toBe(true);
    expect(save.disabled).toBe(false);

    save.click();
    fixture.detectChanges();
    expect(api.setItemPublicPhotos).toHaveBeenLastCalledWith(
      'item-a',
      expect.objectContaining({ collection_id: 'collection-a', cover_media_id: 'media-a' }),
      ['media-a', 'media-b'],
      'media-b',
    );
    expect(api.setPrimaryMedia).not.toHaveBeenCalled();
    expect(manager.textContent).toContain('Public photo selection saved');
    expect(manager.textContent).toContain('Photos visitors will see: 2');
  });

  it('changes Item visibility stale-safely and shows the effective public preview', async () => {
    const { fixture, api } = await render();
    const page = fixture.componentInstance as unknown as {
      loadItemSharingContext(event: Event): void;
      setItemVisibility(visibility: 'private' | 'public'): void;
    };
    page.loadItemSharingContext({ currentTarget: { open: true } } as unknown as Event);
    page.setItemVisibility('public');
    fixture.detectChanges();
    expect(api.setItemVisibility).toHaveBeenCalledWith('item-a', 'public', '2026-09-18T00:00:00Z');
    const preview = fixture.nativeElement.querySelector('a[href="/u/owner-43/items/item-a"]');
    expect(preview?.textContent).toContain('View public page');
  });

  it('creates an unlisted Item share link without changing public visibility', async () => {
    const { fixture, api } = await render();
    const page = fixture.componentInstance as unknown as {
      loadItemSharingContext(event: Event): void;
      createItemShareLink(): void;
    };
    page.loadItemSharingContext({ currentTarget: { open: true } } as unknown as Event);
    page.createItemShareLink();
    fixture.detectChanges();
    expect(api.createShareLink).toHaveBeenCalledWith('items', 'item-a');
    expect(api.setItemVisibility).not.toHaveBeenCalled();
    expect(fixture.nativeElement.querySelector('#item-share-url').value).toContain('/s/');
  });

  it('shows the explicit unlinked Catalogue state without loading global data', async () => {
    const { fixture, api } = await render(baseItem, false, false);

    expect(fixture.nativeElement.textContent).toContain('Catalogue');
    expect(fixture.nativeElement.textContent).toContain('Not linked');
    expect(api.getCatalogueItem).not.toHaveBeenCalled();
    expect(api.getCatalogueSuggestions).toHaveBeenCalledWith(baseItem.id);
    expect(fixture.nativeElement.querySelector('a[href="/catalogue/contributions"]')).toBeNull();
  });

  it('keeps matching advisory until the collector confirms and supports durable dismissal', async () => {
    const suggestion = {
      catalogue_item: {
        id: catalogueReference.id,
        manufacturer: 'DeAgostini',
        brand: 'Москвич',
        series: 'Автолегенды СССР',
        scale: '1:43',
        name: 'Москвич-407',
        article_number: null,
        issue_number: '1',
        prototype_model: '407',
        colour_name: 'Красный',
        release_date: null,
      },
      strength: 'strong' as const,
      ambiguous: false,
      reasons: ['exact_series_issue' as const, 'scale_match' as const],
    };
    const linked = { ...baseItem, catalogue_item_id: catalogueReference.id };
    const setCatalogueLink = vi.fn(() => of(linked));
    const dismissCatalogueSuggestion = vi.fn(() => of(undefined));
    const { fixture } = await render(baseItem, false, false, false, null, {
      getCatalogueSuggestions: vi.fn(() =>
        of({ state: 'unlinked' as const, suggestions: [suggestion] }),
      ),
      setCatalogueLink,
      dismissCatalogueSuggestion,
    });

    expect(fixture.nativeElement.textContent).toContain('Strong match');
    expect(fixture.nativeElement.textContent).toContain('exact series and issue');
    expect(editor(fixture).item()?.catalogue_item_id).toBeNull();
    click(fixture, 'Not this model');
    expect(dismissCatalogueSuggestion).toHaveBeenCalledWith(baseItem.id, catalogueReference.id);
    expect(fixture.nativeElement.textContent).toContain('No reliable suggestions found.');

    fixture.destroy();
    TestBed.resetTestingModule();
    const { fixture: confirmFixture } = await render(baseItem, false, false, false, null, {
      getCatalogueSuggestions: vi.fn(() =>
        of({ state: 'unlinked' as const, suggestions: [suggestion] }),
      ),
      setCatalogueLink,
    });
    click(confirmFixture, 'Link reference');
    expect(setCatalogueLink).toHaveBeenCalledWith(baseItem.id, catalogueReference.id);
    expect(editor(confirmFixture).item()?.catalogue_item_id).toBe(catalogueReference.id);
    expect(editor(confirmFixture).item()?.colour).toBe('Deep red');
  });

  it('offers manual Catalogue search when deterministic evidence has no candidate', async () => {
    const localized = { ...catalogueReference, name: 'Москвич-407, ранний выпуск' };
    const searchCatalogueItems = vi.fn(() =>
      of({ items: [localized], page: 1, page_size: 8, total: 1 }),
    );
    const setCatalogueLink = vi.fn(() => of({ ...baseItem, catalogue_item_id: localized.id }));
    const { fixture } = await render(baseItem, false, false, false, null, {
      searchCatalogueItems,
      setCatalogueLink,
      getCatalogueItem: vi.fn(() => of(localized)),
    });
    await typeCatalogueSearch(fixture, 'Москвич');
    click(fixture, 'Search');
    expect(searchCatalogueItems).toHaveBeenCalledWith({ q: 'Москвич', page: 1, pageSize: 8 });
    expect(fixture.nativeElement.textContent).toContain(
      'Москвич-407, ранний выпуск — DeAgostini · Автолегенды СССР · #1',
    );
    click(fixture, 'Link reference');
    expect(setCatalogueLink).toHaveBeenCalledWith(baseItem.id, localized.id);
    expect(editor(fixture).item()?.name).toBe(baseItem.name);
    expect(fixture.nativeElement.textContent).toContain(localized.name);
  });

  it.each(['Москвич 412', 'Москвич-412'])(
    'offers the ninth result for %s and clears old pages when the query changes',
    async (query) => {
      const variants = Array.from({ length: 10 }, (_, index) => ({
        ...catalogueReference,
        id: `variant-${index}`,
        name: 'Москвич-412',
        manufacturer: {
          ...catalogueReference.manufacturer,
          name: 'Saratov legacy',
          display_name: 'Саратов',
        },
        series: {
          ...catalogueReference.series!,
          name: 'Numbered models legacy',
          display_name: 'Номерные модели',
        },
        issue_number: null,
        article_number: index === 0 ? 'A10' : index === 8 ? 'A2' : `B${index}`,
      }));
      const searchCatalogueItems = vi.fn(({ q, page = 1 }: CatalogueItemQuery) => {
        const results = q === query ? variants : [catalogueReference];
        return of({
          items: results.slice((page - 1) * 8, page * 8),
          page,
          page_size: 8,
          total: results.length,
        });
      });
      const { fixture, api } = await render(baseItem, false, false, false, null, {
        searchCatalogueItems,
      });
      const root = fixture.nativeElement as HTMLElement;
      await typeCatalogueSearch(fixture, query);
      click(fixture, 'Search');
      expect(root.textContent).toContain('Showing 8 of 10 results');
      expect(root.querySelector('#catalogue-link-variant-8')).toBeNull();
      click(fixture, 'Load more Catalogue results');
      expect(searchCatalogueItems).toHaveBeenLastCalledWith({ q: query, page: 2, pageSize: 8 });
      expect(root.textContent).toContain('Showing 10 of 10 results');
      expect(root.querySelector('#catalogue-link-variant-0')?.parentElement?.textContent).toContain(
        'Москвич-412 — Саратов · Номерные модели · A10',
      );
      expect(root.querySelector('#catalogue-link-variant-8')?.parentElement?.textContent).toContain(
        'Москвич-412 — Саратов · Номерные модели · A2',
      );
      expect(root.textContent).not.toContain('Numbered models legacy');
      expect(root.querySelector('#catalogue-load-more')).toBeNull();
      expect(api.setCatalogueLink).not.toHaveBeenCalled();
      await typeCatalogueSearch(fixture, '407');
      expect(root.querySelector('.catalogue-search-results')).toBeNull();
      click(fixture, 'Search');
      expect(searchCatalogueItems).toHaveBeenLastCalledWith({ q: '407', page: 1, pageSize: 8 });
      expect(root.textContent).toContain('Showing 1 of 1 results');
      expect(root.querySelector('#catalogue-link-variant-8')).toBeNull();
    },
  );

  it('retains the first page on a next-page error and discards an obsolete next-page request', async () => {
    const late = new Subject<CatalogueItemPage>();
    const firstPage = { items: [catalogueReference], page: 1, page_size: 8, total: 9 };
    const searchCatalogueItems = vi
      .fn()
      .mockReturnValueOnce(of(firstPage))
      .mockReturnValueOnce(throwError(() => new Error('next page failed')))
      .mockReturnValueOnce(late)
      .mockReturnValueOnce(of({ ...firstPage, items: [], total: 0 }));
    const { fixture } = await render(baseItem, false, false, false, null, {
      searchCatalogueItems,
    });
    const root = fixture.nativeElement as HTMLElement;
    await typeCatalogueSearch(fixture, '407');
    click(fixture, 'Search');
    click(fixture, 'Load more Catalogue results');
    expect(root.querySelector('.catalogue-search-results li')).not.toBeNull();
    expect(root.querySelector('.catalogue-workspace [role="alert"]')?.textContent).toContain(
      'Catalogue search failed.',
    );
    click(fixture, 'Load more Catalogue results');
    click(fixture, 'Load more Catalogue results');
    expect(searchCatalogueItems).toHaveBeenCalledTimes(3);
    await typeCatalogueSearch(fixture, '412');
    click(fixture, 'Search');
    late.next({ items: [catalogueReference], page: 2, page_size: 8, total: 9 });
    late.complete();
    fixture.detectChanges();
    expect(root.querySelector('.catalogue-search-results')).toBeNull();
    expect(root.querySelector('.catalogue-workspace [role="alert"]')).toBeNull();
    expect(root.textContent).toContain('No models found. Try another name or article.');
  });

  it('keeps manual Catalogue search actionable after suggestions fail and can replace a link', async () => {
    const setCatalogueLink = vi.fn(() =>
      of({ ...baseItem, catalogue_item_id: catalogueReference.id }),
    );
    const { fixture, api } = await render(baseItem, false, false, false, null, {
      getCatalogueSuggestions: vi.fn(() => throwError(() => new Error('suggestion failure'))),
      setCatalogueLink,
    });
    const root = fixture.nativeElement as HTMLElement;
    expect(
      menuButton(fixture, 'Link to Catalogue').hasAttribute('data-catalogue-link-action'),
    ).toBe(true);
    expect(root.textContent).toContain('Catalogue suggestions are unavailable');
    await typeCatalogueSearch(fixture, 'Moskvich');
    click(fixture, 'Search');
    expect(api.searchCatalogueItems).toHaveBeenCalledWith({ q: 'Moskvich', page: 1, pageSize: 8 });
    click(fixture, 'Link reference');
    expect(setCatalogueLink).toHaveBeenCalledWith(baseItem.id, catalogueReference.id);
    expect(
      menuButton(fixture, 'Change Catalogue link').hasAttribute('data-catalogue-link-action'),
    ).toBe(true);
    expect(root.querySelector('#catalogue-search')).toBeNull();
    expect(root.querySelector('#catalogue-link-saved')?.textContent).toContain(
      'Catalogue reference linked.',
    );
    expect(root.textContent).not.toContain('No models found');
    chooseItemAction(fixture, 'Change Catalogue link');
    expect(root.querySelector<HTMLInputElement>('#catalogue-search')?.value).toBe('');
    expect(root.querySelector('#catalogue-link-saved')).toBeNull();
  });

  it('reopens the linked item with its own fields, photos and acquisition intact', async () => {
    let stored = baseItem;
    const params = new BehaviorSubject(convertToParamMap({ itemId: baseItem.id }));
    const { fixture, api } = await render(
      baseItem,
      true,
      false,
      false,
      acquisitionRecord,
      {
        getItem: vi.fn((id: string) => of({ ...stored, id })),
        setCatalogueLink: vi.fn((_id: string, catalogueItemId: string) => {
          stored = { ...stored, catalogue_item_id: catalogueItemId };
          return of(stored);
        }),
      },
      {},
      true,
      { paramMap: params, queryParamMap: of(convertToParamMap({})) },
    );
    const root = fixture.nativeElement as HTMLElement;
    await typeCatalogueSearch(fixture, '407');
    click(fixture, 'Search');
    click(fixture, 'Link reference');
    expect(root.querySelector('#catalogue-link-saved')?.textContent).toContain(
      'Catalogue reference linked.',
    );
    await vi.waitFor(() => expect(document.activeElement?.id).toBe('item-action-trigger'));
    params.next(convertToParamMap({ itemId: 'item-b' }));
    fixture.detectChanges();
    params.next(convertToParamMap({ itemId: baseItem.id }));
    fixture.detectChanges();
    expect(root.querySelector('.catalogue-identity a')?.getAttribute('href')).toBe(
      `/catalogue/items/${catalogueReference.id}`,
    );
    expect(root.querySelector('.media-hero img')?.getAttribute('src')).toBe('/detail-a');
    expect(root.querySelector('#catalogue-link-saved')).toBeNull();
    expect(editor(fixture).item()).toEqual({
      ...baseItem,
      catalogue_item_id: catalogueReference.id,
    });
    chooseItemAction(fixture, 'Edit details');
    expect(editor(fixture).acquisitionSeller).toBe(acquisitionRecord.seller_name);
    expect(editor(fixture).acquisitionNotes).toBe(acquisitionRecord.notes);
    expect(api.updateItem).not.toHaveBeenCalled();
    expect(api.putAcquisition).not.toHaveBeenCalled();
  });

  it('keeps a saved link truthful when the follow-up Catalogue read fails', async () => {
    const { fixture } = await render(baseItem, false, false, false, null, {
      setCatalogueLink: vi.fn(() => of({ ...baseItem, catalogue_item_id: catalogueReference.id })),
      getCatalogueItem: vi.fn(() => throwError(() => new Error('Catalogue read failed'))),
    });
    const root = fixture.nativeElement as HTMLElement;
    await typeCatalogueSearch(fixture, '407');
    click(fixture, 'Search');
    click(fixture, 'Link reference');
    expect(root.querySelector('.catalogue-workspace [role="alert"]')?.textContent).toContain(
      'Catalogue reference is unavailable.',
    );
    expect(root.querySelector('#catalogue-link-saved')?.textContent).toContain(
      'Catalogue reference linked.',
    );
    expect(root.querySelector('.catalogue-workspace')?.textContent).not.toContain('Not linked');
  });

  it('explains missing legal acknowledgement with an Account return path while retaining transient Retry', async () => {
    const getOwnerState = vi
      .fn()
      .mockReturnValueOnce(
        throwError(
          () =>
            new HttpErrorResponse({
              status: 403,
              error: { detail: { code: 'LEGAL_ACCEPTANCE_REQUIRED' } },
            }),
        ),
      )
      .mockReturnValueOnce(throwError(() => new HttpErrorResponse({ status: 503 })));
    const { fixture } = await render(baseItem, false, false, false, null, {}, { getOwnerState });
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.exchange-feedback a')?.getAttribute('href')).toBe(
      '/account?exchangeItem=item-a#legal-title',
    );
    expect(root.querySelector('.exchange-feedback')?.textContent).toContain(
      'current Terms and Privacy',
    );
    expect(root.querySelector('.exchange-feedback button')).toBeNull();
    (fixture.componentInstance as unknown as { retryExchangeState(): void }).retryExchangeState();
    fixture.detectChanges();
    expect(root.querySelector('.exchange-feedback button')?.textContent).toContain('Retry');
    expect(root.querySelector('.exchange-feedback a')).toBeNull();
  });

  it('labels a possible ambiguous suggestion and keeps suggestion-load failure separate', async () => {
    const possible = {
      catalogue_item: {
        id: catalogueReference.id,
        manufacturer: 'DeAgostini',
        brand: null,
        series: null,
        scale: '1:43',
        name: 'Москвич-407',
        article_number: 'С-СО-51Д',
        issue_number: null,
        prototype_model: '407',
        colour_name: null,
        release_date: null,
      },
      strength: 'possible' as const,
      ambiguous: true,
      reasons: ['article_match' as const, 'article_reused' as const],
    };
    const { fixture } = await render(baseItem, false, false, false, null, {
      getCatalogueSuggestions: vi.fn(() =>
        of({ state: 'unlinked' as const, suggestions: [possible] }),
      ),
    });
    expect(fixture.nativeElement.textContent).toContain('Possible match');
    expect(fixture.nativeElement.textContent).toContain('other candidates share this evidence');

    fixture.destroy();
    TestBed.resetTestingModule();
    const { fixture: errorFixture } = await render(baseItem, false, false, false, null, {
      getCatalogueSuggestions: vi.fn(() =>
        throwError(() => new Error('synthetic suggestions failure')),
      ),
    });
    expect(errorFixture.nativeElement.textContent).toContain(
      'Catalogue suggestions are unavailable.',
    );
  });

  it('shows and unlinks a compact Catalogue reference without changing personal metadata', async () => {
    const linked = { ...baseItem, catalogue_item_id: catalogueReference.id };
    const setCatalogueLink = vi.fn(() => of({ ...linked, catalogue_item_id: null }));
    const { fixture, api } = await render(linked, false, false, false, null, {
      setCatalogueLink,
    });

    expect(api.getCatalogueItem).toHaveBeenCalledWith(catalogueReference.id);
    expect(api.getCatalogueItemProvenance).toHaveBeenCalledWith(catalogueReference.id);
    expect(fixture.nativeElement.textContent).toContain(
      'Москвич-407 — DeAgostini · Автолегенды СССР · #1',
    );
    expect(
      fixture.nativeElement.querySelector(`a[href="/catalogue/items/${catalogueReference.id}"]`),
    ).not.toBeNull();
    expect(fixture.nativeElement.textContent).toContain('Some facts are not confirmed');
    expect(fixture.nativeElement.textContent).toContain('Sources');
    expect(fixture.nativeElement.querySelector('a[href^="/catalogue/contributions"]')).toBeNull();
    chooseItemAction(fixture, 'Change Catalogue link');
    click(fixture, 'Unlink');
    expect(setCatalogueLink).toHaveBeenCalledWith(baseItem.id, null);
    expect(editor(fixture).item()?.catalogue_item_id).toBeNull();
    expect(editor(fixture).item()?.colour).toBe('Deep red');
    expect(editor(fixture).item()?.series).toBe('Magazine series');
    expect(fixture.nativeElement.textContent).toContain('Not linked');
  });

  it('keeps the Catalogue reference usable when provenance cannot be loaded', async () => {
    const linked = { ...baseItem, catalogue_item_id: catalogueReference.id };
    const { fixture } = await render(linked, false, false, false, null, {
      getCatalogueItemProvenance: vi.fn(() =>
        throwError(() => new Error('synthetic provenance failure')),
      ),
    });

    expect(fixture.nativeElement.textContent).toContain(
      'Москвич-407 — DeAgostini · Автолегенды СССР · #1',
    );
    expect(fixture.nativeElement.textContent).toContain('Provenance unavailable');
  });

  it('shows the authoritative deleted Catalogue link without requesting its public record', async () => {
    const linked = {
      ...baseItem,
      catalogue_item_id: catalogueReference.id,
      catalogue_link_state: 'deleted' as const,
    };
    const setCatalogueLink = vi.fn(() =>
      of({ ...linked, catalogue_item_id: null, catalogue_link_state: null }),
    );
    const { fixture, api } = await render(linked, false, false, false, null, { setCatalogueLink });

    expect(fixture.nativeElement.textContent).toContain('Catalogue record deleted');
    expect(fixture.nativeElement.textContent).not.toContain('Catalogue reference is unavailable.');
    expect(api.getCatalogueItem).not.toHaveBeenCalled();
    expect(editor(fixture).item()?.catalogue_item_id).toBe(catalogueReference.id);
    expect(editor(fixture).item()?.colour).toBe(linked.colour);
    chooseItemAction(fixture, 'Change Catalogue link');
    click(fixture, 'Unlink');
    expect(setCatalogueLink).toHaveBeenCalledWith(baseItem.id, null);
    expect(fixture.nativeElement.textContent).toContain('Not linked');
  });

  it('keeps the linked reference visible when unlink fails', async () => {
    const linked = { ...baseItem, catalogue_item_id: catalogueReference.id };
    const { fixture } = await render(linked, false, false, false, null, {
      setCatalogueLink: vi.fn(() => throwError(() => new Error('synthetic unlink failure'))),
    });

    chooseItemAction(fixture, 'Change Catalogue link');
    click(fixture, 'Unlink');
    expect(fixture.nativeElement.textContent).toContain(
      'Could not unlink the Catalogue reference.',
    );
    expect(fixture.nativeElement.textContent).toContain(
      'Москвич-407 — DeAgostini · Автолегенды СССР · #1',
    );
  });

  it('does not revive an old Catalogue source after unlink while recovery is in flight', async () => {
    const linked: CollectionItem = {
      ...baseItem,
      catalogue_item_id: catalogueReference.id,
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-old-source',
        content_kind: 'prototype_illustration',
        url: '/catalogue-old.webp',
        url_expires_at: '2026-10-29T18:00:00Z',
        media_type: 'image/webp',
        width: 1200,
        height: 800,
        alt_text: 'Old linked Catalogue source',
        public_attribution: null,
        attribution_required: false,
        is_primary: null,
      },
      display_delivery_state: 'ready',
    };
    const unlinked: CollectionItem = {
      ...linked,
      catalogue_item_id: null,
      display_image: null,
      display_delivery_state: 'none',
    };
    const oldRecovery = new Subject<CollectionItem>();
    const getItem = vi
      .fn()
      .mockReturnValueOnce(of(linked))
      .mockReturnValueOnce(of(linked))
      .mockReturnValueOnce(oldRecovery)
      .mockReturnValueOnce(of(unlinked));
    const { fixture } = await render(linked, false, false, false, null, {
      getItem,
      setCatalogueLink: vi.fn(() => of(unlinked)),
    });
    (
      fixture.nativeElement.querySelector('.prototype-hero-image') as HTMLImageElement
    ).dispatchEvent(new Event('error'));
    fixture.detectChanges();

    chooseItemAction(fixture, 'Change Catalogue link');
    click(fixture, 'Unlink');
    oldRecovery.next({
      ...linked,
      display_image: { ...linked.display_image!, url: '/catalogue-old-renewed.webp' },
    });
    oldRecovery.complete();
    fixture.detectChanges();

    expect(editor(fixture).item()?.catalogue_item_id).toBeNull();
    expect(editor(fixture).item()?.display_image).toBeNull();
    expect(fixture.nativeElement.querySelector('img[src^="/catalogue-old"]')).toBeNull();
  });

  it('bounds detail-image recovery across a renewed grant and requires an explicit retry', async () => {
    const linked: CollectionItem = {
      ...baseItem,
      catalogue_item_id: catalogueReference.id,
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-bounded-source',
        content_kind: 'prototype_illustration',
        url: '/detail-bounded-expired.webp',
        url_expires_at: '2026-10-29T18:00:00Z',
        media_type: 'image/webp',
        width: 1200,
        height: 800,
        alt_text: 'Bounded Catalogue source',
        public_attribution: null,
        attribution_required: false,
        is_primary: null,
      },
      display_delivery_state: 'ready',
    };
    const renewed: CollectionItem = {
      ...linked,
      display_image: {
        ...linked.display_image!,
        url: '/detail-bounded-renewed.webp',
        url_expires_at: '2026-10-29T19:00:00Z',
      },
    };
    const retried: CollectionItem = {
      ...linked,
      display_image: {
        ...linked.display_image!,
        url: '/detail-bounded-manual.webp',
        url_expires_at: '2026-10-29T20:00:00Z',
      },
    };
    const getItem = vi
      .fn()
      .mockReturnValueOnce(of(linked))
      .mockReturnValueOnce(of(linked))
      .mockReturnValueOnce(of(renewed))
      .mockReturnValueOnce(of(retried));
    const { fixture } = await render(linked, false, false, false, null, { getItem });

    (
      fixture.nativeElement.querySelector('.prototype-hero-image') as HTMLImageElement
    ).dispatchEvent(new Event('error'));
    fixture.detectChanges();
    const renewedImage = fixture.nativeElement.querySelector(
      'img[src="/detail-bounded-renewed.webp"]',
    ) as HTMLImageElement;
    expect(renewedImage).not.toBeNull();

    renewedImage.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(getItem).toHaveBeenCalledTimes(3);
    expect(fixture.nativeElement.textContent).toContain('Image temporarily unavailable');

    click(fixture, 'Retry');
    expect(getItem).toHaveBeenCalledTimes(4);
    expect(
      fixture.nativeElement.querySelector('img[src="/detail-bounded-manual.webp"]'),
    ).not.toBeNull();
  });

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

  it('uses truthful disclosure semantics and contextual Tag and photo action names', async () => {
    const { fixture } = await render();
    const more = fixture.nativeElement.querySelector(
      'button[aria-controls="item-action-disclosure"]',
    ) as HTMLButtonElement;
    more.click();
    fixture.detectChanges();
    expect(more.getAttribute('aria-expanded')).toBe('true');
    expect(fixture.nativeElement.querySelector('[role="menu"]')).toBeNull();
    expect(fixture.nativeElement.querySelector('[role="menuitem"]')).toBeNull();
    expect(fixture.nativeElement.querySelector('#item-action-disclosure button')).not.toBeNull();

    chooseItemAction(fixture, 'Edit details');
    expect(editor(fixture).removeTagLabel({ id: 'tag-a', name: 'Favourite' })).toBe(
      'Remove tag Favourite',
    );

    click(fixture, 'Cancel');
    click(fixture, 'Manage photos');
    expect(
      fixture.nativeElement.querySelector('button[aria-label="Delete photo 1"]'),
    ).not.toBeNull();
    expect(
      fixture.nativeElement.querySelector('button[aria-label="Move photo 2 left"]'),
    ).not.toBeNull();
  });

  it('edits the linked copy name and description without changing the catalogue reference', async () => {
    const linked = { ...baseItem, catalogue_item_id: catalogueReference.id };
    const { fixture, api } = await render(linked);
    chooseItemAction(fixture, 'Edit details');
    await fixture.whenStable();
    const root: HTMLElement = fixture.nativeElement;
    const info = root.querySelector<HTMLButtonElement>('.item-editor-title .info-trigger')!;
    expect(info.getAttribute('aria-expanded')).toBe('false');
    expect(root.querySelector('.edit-workspace')?.textContent).not.toContain('The catalogue name');
    info.click();
    fixture.detectChanges();
    expect(root.querySelector('.item-editor-title [role=note]')?.textContent).toContain(
      'The catalogue name and description will stay the same.',
    );
    root.querySelector<HTMLInputElement>('[name="name"]')!.click();
    fixture.detectChanges();
    expect(info.getAttribute('aria-expanded')).toBe('false');
    expect(api.updateItem).not.toHaveBeenCalled();
    expect(root.querySelector<HTMLDetailsElement>('.narrative-fields')?.open).toBe(true);
    for (const [field, value] of [
      ['name', 'My saloon'],
      ['description', 'Left headlight replaced'],
    ]) {
      const input = root.querySelector<HTMLInputElement>('[name="' + field + '"]')!;
      input.value = value;
      input.dispatchEvent(new Event('input'));
    }
    fixture.detectChanges();
    click(fixture, 'Save item information');
    await fixture.whenStable();
    expect(api.updateItem).toHaveBeenCalledWith(
      linked.id,
      expect.objectContaining({ name: 'My saloon', description: 'Left headlight replaced' }),
    );
    expect(api.setCatalogueLink).not.toHaveBeenCalled();
    expect(editor(fixture).item()?.catalogue_item_id).toBe(linked.catalogue_item_id);
  });

  it('opens explicit Edit mode, keeps advanced fields collapsed, and cancels without persistence', async () => {
    const { fixture, api } = await render();
    chooseItemAction(fixture, 'Edit details');
    expect(fixture.nativeElement.querySelector('.item-editor-title .info-trigger')).toBeNull();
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
    expect(editSections).toHaveLength(4);
    expect(editSections.every((section) => !section.open)).toBe(true);
    click(fixture, 'Cancel');
    expect(api.updateItem).not.toHaveBeenCalled();
    expect(fixture.nativeElement.querySelector('h1').textContent).toContain(baseItem.name);
  });

  it('keeps the newest route identity when an older item and its history finish late', async () => {
    const params = new BehaviorSubject(convertToParamMap({ itemId: 'item-a' }));
    const queries = new BehaviorSubject(convertToParamMap({}));
    const itemA = new Subject<CollectionItem>();
    const itemB = new Subject<CollectionItem>();
    const historyA = new Subject<TimelineEntry[]>();
    const getItem = vi.fn((id: string, derivative?: string) => {
      if (derivative) return of({ ...baseItem, id, name: id === 'item-b' ? 'Item B' : 'Item A' });
      return id === 'item-a' ? itemA : itemB;
    });
    const getTimeline = vi.fn((id: string) => (id === 'item-a' ? historyA : of([])));
    const { fixture } = await render(
      baseItem,
      false,
      false,
      false,
      null,
      { getItem, getTimeline },
      {},
      true,
      { paramMap: params, queryParamMap: queries },
    );

    params.next(convertToParamMap({ itemId: 'item-b' }));
    itemB.next({ ...baseItem, id: 'item-b', name: 'Item B' });
    fixture.detectChanges();
    expect(editor(fixture).item()?.id).toBe('item-b');
    expect(fixture.nativeElement.querySelector('#item-title')?.textContent).toContain('Item B');

    itemA.next({ ...baseItem, name: 'Late Item A' });
    historyA.next([
      {
        kind: 'custom_event',
        source_id: 'event-a',
        event_type: 'note',
        status: 'active',
        date: {
          precision: 'exact_day',
          start: '2026-01-01',
          end: null,
          display_text: null,
        },
        created_at: '2026-01-01T00:00:00Z',
        title: 'Late A history',
        notes: null,
        amount: null,
        currency: null,
      },
    ]);
    fixture.detectChanges();
    expect(editor(fixture).item()?.id).toBe('item-b');
    expect(fixture.nativeElement.textContent).not.toContain('Late Item A');
    expect(fixture.nativeElement.textContent).not.toContain('Late A history');
  });

  it('ignores an older route error and finalizer while the next item is still loading', async () => {
    const params = new BehaviorSubject(convertToParamMap({ itemId: 'item-a' }));
    const queries = new BehaviorSubject(convertToParamMap({}));
    const itemA = new Subject<CollectionItem>();
    const itemB = new Subject<CollectionItem>();
    const { fixture } = await render(
      baseItem,
      false,
      false,
      false,
      null,
      {
        getItem: vi.fn((id: string, derivative?: string) =>
          derivative ? of({ ...baseItem, id }) : id === 'item-a' ? itemA : itemB,
        ),
      },
      {},
      true,
      { paramMap: params, queryParamMap: queries },
    );
    const page = editor(fixture);

    params.next(convertToParamMap({ itemId: 'item-b' }));
    itemA.error(new Error('late A failure'));
    fixture.detectChanges();
    expect(page.loading()).toBe(true);
    expect(page.error()).toBe('');

    itemB.next({ ...baseItem, id: 'item-b', name: 'Item B' });
    itemB.complete();
    fixture.detectChanges();
    expect(page.loading()).toBe(false);
    expect(page.item()?.id).toBe('item-b');
  });

  it('uses an accessible leave-or-stay dialog only for dirty drafts', async () => {
    const { fixture } = await render(baseItem, false, false);
    chooseItemAction(fixture, 'Edit details');
    editor(fixture).draft()!.name = 'Unsaved collector name';
    fixture.detectChanges();
    const page = editor(fixture);
    expect(page.hasDirtyDrafts()).toBe(true);

    const stayDecision = page.canDeactivate() as Promise<boolean>;
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="alertdialog"]')).not.toBeNull();
    page.stayOnItem();
    await expect(stayDecision).resolves.toBe(false);
    expect(page.editing()).toBe(true);

    const leaveDecision = page.canDeactivate() as Promise<boolean>;
    fixture.detectChanges();
    page.discardUnsavedChanges();
    await expect(leaveDecision).resolves.toBe(true);
  });

  it('guards a cover-only photo draft outside the editor and restores the initiating focus on Stay', async () => {
    const published: ItemPublicPhotosState = {
      collection_id: baseItem.collection_id,
      image_mode: 'catalogue_only',
      effectively_public: false,
      selected_media_ids: [media[0].id, media[1].id],
      cover_media_id: media[0].id,
      updated_at: baseItem.updated_at,
    };
    const { fixture, api } = await render(baseItem, true, false, false, null, {
      getItemPublicPhotos: vi.fn(() => of(published)),
    });
    const page = editor(fixture);
    page.openPhotoManagement();
    await fixture.whenStable();
    fixture.detectChanges();
    const settings = fixture.nativeElement.querySelector(
      '.photo-showcase-heading a',
    ) as HTMLAnchorElement;
    settings.focus();
    page.choosePublicPhotoCover(media[1]);
    expect(page.editing()).toBe(false);
    expect(page.publicPhotoDirty()).toBe(true);
    const refresh = {
      preventDefault: vi.fn(),
      returnValue: undefined,
    } as unknown as BeforeUnloadEvent;
    page.warnBeforeUnload(refresh);
    expect(refresh.preventDefault).toHaveBeenCalledOnce();

    const stay = page.canDeactivate();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="alertdialog"]')).not.toBeNull();
    page.stayOnItem();
    fixture.detectChanges();
    await expect(stay).resolves.toBe(false);
    await new Promise((resolve) => setTimeout(resolve));
    expect(document.activeElement).toBe(settings);
    expect(page.publicPhotoCover()).toBe(media[1].id);
    page.closePhotoManagement();
    page.openPhotoManagement();
    fixture.detectChanges();
    expect(page.publicPhotoCover()).toBe(media[1].id);
    // Leaving the ordinary edit UI is an independent action.
    page.startEdit();
    page.cancelEdit();
    expect(page.publicPhotoDirty()).toBe(true);

    const discard = page.canDeactivate();
    page.discardUnsavedChanges();
    await expect(discard).resolves.toBe(true);
    expect(page.publicPhotoIds()).toEqual(published.selected_media_ids);
    expect(page.publicPhotoCover()).toBe(published.cover_media_id);
    expect(api.setItemPublicPhotos).not.toHaveBeenCalled();
  });

  it('holds navigation until explicit saves for both the photo and item drafts succeed', async () => {
    const savedPhoto = new Subject<ItemPublicPhotosState>();
    const savedOverview = new Subject<CollectionItem>();
    const { fixture, api } = await render(baseItem, true, false, false, null, {
      setItemPublicPhotos: vi.fn(() => savedPhoto),
      updateItem: vi.fn(() => savedOverview),
    });
    const page = editor(fixture);
    page.startEdit();
    page.draft()!.name = 'Committed collector name';
    page.openPhotoManagement();
    page.togglePublicPhoto(media[1], true);
    page.choosePublicPhotoCover(media[1]);

    const leave = page.canDeactivate();
    const decision = vi.fn();
    void Promise.resolve(leave).then(decision);
    expect(api.setItemPublicPhotos).not.toHaveBeenCalled();
    const save = page.saveUnsavedChangesAndLeave();
    expect(api.setItemPublicPhotos).toHaveBeenCalledWith(
      baseItem.id,
      expect.objectContaining({ updated_at: baseItem.updated_at }),
      [media[0].id, media[1].id],
      media[1].id,
    );
    expect(api.updateItem).not.toHaveBeenCalled();
    expect(decision).not.toHaveBeenCalled();
    savedPhoto.next({
      collection_id: baseItem.collection_id,
      image_mode: 'selected_photos',
      effectively_public: true,
      selected_media_ids: [media[0].id, media[1].id],
      cover_media_id: media[1].id,
      updated_at: '2026-10-30T10:01:00Z',
    });
    await Promise.resolve();
    expect(api.updateItem).toHaveBeenCalledWith(
      baseItem.id,
      expect.objectContaining({ name: 'Committed collector name' }),
    );
    expect(decision).not.toHaveBeenCalled();
    savedOverview.next({ ...baseItem, name: 'Committed collector name' });
    await save;
    await expect(leave).resolves.toBe(true);
    expect(page.hasDirtyDrafts()).toBe(false);
  });

  it('keeps navigation pending and preserves the photo selections on save failure', async () => {
    const setItemPublicPhotos = vi.fn(() =>
      throwError(() => new HttpErrorResponse({ status: 503 })),
    );
    const { fixture, api } = await render(baseItem, true, false, false, null, {
      setItemPublicPhotos,
    });
    const page = editor(fixture);
    page.openPhotoManagement();
    page.togglePublicPhoto(media[1], true);
    page.choosePublicPhotoCover(media[1]);
    const leave = page.canDeactivate();
    const decision = vi.fn();
    void Promise.resolve(leave).then(decision);

    await page.saveUnsavedChangesAndLeave();
    expect(page.unsavedSaveError()).toContain('Could not save your selection.');
    expect(page.publicPhotoDirty()).toBe(true);
    expect(page.publicPhotoIds()).toEqual([media[0].id, media[1].id]);
    expect(page.publicPhotoCover()).toBe(media[1].id);
    expect(api.updateItem).not.toHaveBeenCalled();
    expect(decision).not.toHaveBeenCalled();

    page.stayOnItem();
    await expect(leave).resolves.toBe(false);
    expect(page.publicPhotoDirty()).toBe(true);
  });

  it('warns on refresh only for a real draft and clears only the section that was saved', async () => {
    const { fixture, api } = await render(baseItem, true, true, false, acquisitionRecord);
    const page = editor(fixture);
    const cleanEvent = {
      preventDefault: vi.fn(),
      returnValue: undefined,
    } as unknown as BeforeUnloadEvent;
    page.warnBeforeUnload(cleanEvent);
    expect(cleanEvent.preventDefault).not.toHaveBeenCalled();

    page.startEdit();
    page.draft()!.name = 'Saved overview';
    page.draft()!.issue_number = '007';
    page.acquisitionSeller = 'Unsaved seller';
    expect(page.sectionDirty('overview')).toBe(true);
    expect(page.sectionDirty('acquisition')).toBe(true);
    const dirtyEvent = {
      preventDefault: vi.fn(),
      returnValue: undefined,
    } as unknown as BeforeUnloadEvent;
    page.warnBeforeUnload(dirtyEvent);
    expect(dirtyEvent.preventDefault).toHaveBeenCalledOnce();

    page.saveOverview();
    expect(api.updateItem).toHaveBeenLastCalledWith(
      'item-a',
      expect.objectContaining({ issue_number: '007' }),
    );
    expect(page.sectionDirty('overview')).toBe(false);
    expect(page.sectionDirty('acquisition')).toBe(true);
    expect(page.hasDirtyDrafts()).toBe(true);
  });

  it('does not let a completed write for item A overwrite item B', async () => {
    const params = new BehaviorSubject(convertToParamMap({ itemId: 'item-a' }));
    const queries = new BehaviorSubject(convertToParamMap({}));
    const update = new Subject<CollectionItem>();
    const getItem = vi.fn((id: string) =>
      of({ ...baseItem, id, name: id === 'item-a' ? 'Item A' : 'Item B' }),
    );
    const { fixture } = await render(
      baseItem,
      false,
      false,
      false,
      null,
      { getItem, updateItem: vi.fn(() => update) },
      {},
      true,
      { paramMap: params, queryParamMap: queries },
    );
    chooseItemAction(fixture, 'Edit details');
    editor(fixture).draft()!.name = 'Saved A';
    editor(fixture).saveOverview();

    params.next(convertToParamMap({ itemId: 'item-b' }));
    fixture.detectChanges();
    update.next({ ...baseItem, name: 'Saved A' });
    update.complete();
    fixture.detectChanges();

    expect(editor(fixture).item()?.id).toBe('item-b');
    expect(editor(fixture).item()?.name).toBe('Item B');
  });

  it('edits, saves, and resets an optional visual shade independently of Colour text', async () => {
    const { fixture, api } = await render({ ...baseItem, colour: 'Green', colour_hex: null });
    const state = editor(fixture);
    state.startEdit();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const picker = fixture.nativeElement.querySelector(
      'input[name="colourHex"]',
    ) as HTMLInputElement;
    expect(picker.type).toBe('color');
    expect(picker.value).toBe('#52765b');
    expect(fixture.nativeElement.textContent).not.toContain('Automatic shade');
    expect(fixture.nativeElement.querySelector('.colour-editor-controls button')).toBeNull();

    state.setColourHex('#123abc');
    fixture.detectChanges();
    expect(state.draft()?.colour).toBe('Green');
    expect(state.draft()?.colour_hex).toBe('#123ABC');
    expect(fixture.nativeElement.textContent).not.toContain('Custom shade');
    state.saveOverview();
    expect(api.updateItem).toHaveBeenLastCalledWith(
      'item-a',
      expect.objectContaining({ colour: 'Green', colour_hex: '#123ABC' }),
    );

    (
      fixture.nativeElement.querySelector('button[aria-label="Reset shade"]') as HTMLButtonElement
    ).click();
    fixture.detectChanges();
    expect(state.draft()?.colour_hex).toBeNull();
    expect(state.draft()?.colour).toBe('Green');
  });

  it('loads, assigns, cancels, saves, and creates private Tags without changing the overview draft', async () => {
    const { fixture, api } = await render();
    const state = editor(fixture);
    expect(state.assignedTags()).toEqual([{ id: 'tag-a', name: 'Favourite' }]);
    state.startEdit();
    const originalDraft = structuredClone(state.draft());
    state.setTagChecked('tag-b', true);
    state.cancelTagEdit();
    expect(state.tagDraftIds()).toEqual(['tag-a']);
    state.setTagChecked('tag-b', true);
    state.saveTags();
    expect(api.replaceItemTags).toHaveBeenCalledWith('item-a', {
      tag_ids: ['tag-a', 'tag-b'],
    });
    expect(state.assignedTags().map((tag) => tag.id)).toEqual(['tag-a', 'tag-b']);
    state.newTagName = 'Restoration';
    state.createTag();
    expect(api.createTag).toHaveBeenCalledWith('Restoration');
    expect(state.tagDraftIds()).toContain('tag-created');
    expect(state.draft()).toEqual(originalDraft);
  });

  it('announces Tags saves in the workspace that remains visible', async () => {
    const { fixture } = await render();
    const root = fixture.nativeElement as HTMLElement;
    chooseItemAction(fixture, 'Edit details');
    root
      .querySelector<HTMLDetailsElement>('.tag-editor')
      ?.closest('details')
      ?.setAttribute('open', '');
    click(fixture, 'Save Tags');
    expect(root.querySelector('.tag-editor [role="status"]')?.textContent).toContain('Tags saved.');
    expect(root.querySelector('.item-workspace > .success')).toBeNull();
    root.querySelector<HTMLButtonElement>('.edit-workspace > .section-heading > button')!.click();
    fixture.detectChanges();

    chooseItemAction(fixture, 'Tags');
    click(fixture, 'Save Tags');
    expect(root.querySelector('.tag-editor')).toBeNull();
    expect(root.querySelector('.item-workspace > .success')?.textContent).toContain('Tags saved.');
    await vi.waitFor(() => expect(document.activeElement?.id).toBe('item-action-trigger'));
  });

  it('serializes a valid year intent to canonical API boundaries and restores the action trigger', async () => {
    const { fixture, api } = await render();
    chooseItemAction(fixture, 'Edit details');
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
    await vi.waitFor(() => expect(document.activeElement?.id).toBe('item-action-trigger'));
  });

  it('submits an untouched historical characteristic and false alongside a changed value', async () => {
    const historical = {
      start: '1976-05-01',
      end: '1976-08-31',
      precision: 'approximate',
      display_text: 'середина 1976 г.',
    };
    const definitions = [
      { id: 'definition-a', name: 'Material', value_type: 'text' },
      { id: 'date-a', name: 'Historical', value_type: 'date' },
      { id: 'flag-a', name: 'Repainted', value_type: 'boolean' },
    ].map((definition) => ({
      ...definition,
      collection_id: 'collection-a',
      options: null,
      sort_order: 0,
      is_active: true,
    }));
    const { fixture, api } = await render(baseItem, true, true, false, null, {
      listDefinitions: vi.fn(() => of(definitions)),
      getValues: vi.fn(() =>
        of([
          { definition_id: 'definition-a', value: 'Metal' },
          { definition_id: 'date-a', value: historical },
          { definition_id: 'flag-a', value: false },
        ]),
      ),
    });
    chooseItemAction(fixture, 'Edit details');
    const page = editor(fixture);
    page.setValue('definition-a', 'Alloy');
    page.saveCharacteristics();
    expect(api.putValues).toHaveBeenCalledWith(baseItem.id, [
      { definition_id: 'definition-a', value: 'Alloy' },
      { definition_id: 'date-a', value: historical },
      { definition_id: 'flag-a', value: false },
    ]);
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
    chooseItemAction(fixture, 'Edit details');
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
    chooseItemAction(fixture, 'Edit details');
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

  it('keeps unsaved overview fields when an unrelated Catalogue command completes', async () => {
    const linked = { ...baseItem, catalogue_item_id: catalogueReference.id };
    const link = new Subject<CollectionItem>();
    const unlink = new Subject<CollectionItem>();
    const { fixture } = await render(baseItem, true, true, false, acquisitionRecord, {
      setCatalogueLink: vi
        .fn()
        .mockReturnValueOnce(link.asObservable())
        .mockReturnValueOnce(unlink.asObservable()),
    });
    chooseItemAction(fixture, 'Edit details');
    const page = editor(fixture);
    page.draft.set({
      ...page.draft()!,
      name: 'Unsaved collector wording',
      private_notes: 'Unsaved private note',
    });
    fixture.detectChanges();
    expect(page.editing()).toBe(true);
    expect(page.draft()?.name).toBe('Unsaved collector wording');
    expect(page.draft()?.private_notes).toBe('Unsaved private note');

    page.confirmCatalogue(catalogueReference.id);
    link.next(linked);
    link.complete();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(page.item()?.catalogue_item_id).toBe(catalogueReference.id);
    expect(page.draft()?.catalogue_item_id).toBe(catalogueReference.id);
    expect(
      (fixture.nativeElement.querySelector('input[name="name"]') as HTMLInputElement).value,
    ).toBe('Unsaved collector wording');
    expect(
      (fixture.nativeElement.querySelector('textarea[name="privateNotes"]') as HTMLTextAreaElement)
        .value,
    ).toBe('Unsaved private note');
    expect(page.sectionDirty('overview')).toBe(true);

    page.draft.set({ ...page.draft()!, name: 'Still unsaved after unlink' });
    fixture.detectChanges();
    page.unlinkCatalogue();
    unlink.next({ ...baseItem, catalogue_item_id: null });
    unlink.complete();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(
      (fixture.nativeElement.querySelector('input[name="name"]') as HTMLInputElement).value,
    ).toBe('Still unsaved after unlink');
    expect(
      (fixture.nativeElement.querySelector('textarea[name="privateNotes"]') as HTMLTextAreaElement)
        .value,
    ).toBe('Unsaved private note');

    const decision = page.canDeactivate() as Promise<boolean>;
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="alertdialog"]')).not.toBeNull();
    page.stayOnItem();
    await expect(decision).resolves.toBe(false);
  });

  it('marks only submitted section values clean when typing continues during saves', async () => {
    const overview = new Subject<CollectionItem>();
    const acquisition = new Subject<AcquisitionRecord>();
    const packaging = new Subject<PackagingRecord>();
    const characteristics = new Subject<CharacteristicValue[]>();
    const { fixture, api } = await render(baseItem, true, true, false, acquisitionRecord, {
      updateItem: vi.fn(() => overview),
      putAcquisition: vi.fn(() => acquisition),
      createPackaging: vi.fn(() => packaging),
      putValues: vi.fn(() => characteristics),
    });
    chooseItemAction(fixture, 'Edit details');
    const page = editor(fixture);

    const name = fixture.nativeElement.querySelector('input[name="name"]') as HTMLInputElement;
    name.value = 'Submitted overview';
    name.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    await fixture.whenStable();
    page.saveOverview();
    name.value = 'Typed after overview submit';
    name.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    await fixture.whenStable();
    overview.next({ ...baseItem, name: 'Submitted overview' });
    overview.complete();
    fixture.detectChanges();
    expect(name.value).toBe('Typed after overview submit');
    expect(page.sectionDirty('overview')).toBe(true);

    page.acquisitionSeller = 'Submitted seller';
    page.saveAcquisition();
    page.acquisitionSeller = 'Typed after acquisition submit';
    acquisition.next({ ...acquisitionRecord, seller_name: 'Submitted seller' });
    acquisition.complete();
    expect(page.acquisitionSeller).toBe('Typed after acquisition submit');
    expect(page.sectionDirty('acquisition')).toBe(true);

    page.packagingPresence = 'present';
    page.packagingKind = 'original';
    page.packagingDescription = 'Submitted packaging';
    page.savePackaging();
    page.packagingDescription = 'Typed after packaging submit';
    packaging.next({ ...packagingRecord, description: 'Submitted packaging' });
    packaging.complete();
    expect(page.packagingDescription).toBe('Typed after packaging submit');
    expect(page.sectionDirty('packaging')).toBe(true);

    page.setValue('definition-a', 'Submitted material');
    page.saveCharacteristics();
    page.setValue('definition-a', 'Typed after characteristics submit');
    characteristics.next([{ definition_id: 'definition-a', value: 'Submitted material' }]);
    characteristics.complete();
    expect(page.values()['definition-a']).toBe('Typed after characteristics submit');
    expect(page.sectionDirty('characteristics')).toBe(true);
    expect(api.updateItem).toHaveBeenCalledTimes(1);
  });

  it('cancels each supporting draft back to authoritative state and does not revive it', async () => {
    const { fixture } = await render(baseItem, true, true, false, acquisitionRecord);
    chooseItemAction(fixture, 'Edit details');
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
    fixture.detectChanges();
    click(fixture, 'Leave without saving');
    chooseItemAction(fixture, 'Edit details');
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
    chooseItemAction(fixture, 'Edit details');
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
    page.startEdit();
    page.draft()!.private_notes = 'Unsaved lifecycle note';

    page.move();
    page.move();
    expect(api.setHoldingRole).toHaveBeenCalledTimes(1);
    expect(page.holdingRolePending()).toBe(true);
    pending.next({ ...baseItem, holding_role: 'duplicate' });
    pending.complete();
    expect(page.holdingRolePending()).toBe(false);
    expect(page.item()?.id).toBe('item-a');
    expect(page.item()?.holding_role).toBe('duplicate');
    expect(page.draft()?.holding_role).toBe('duplicate');
    expect(page.draft()?.private_notes).toBe('Unsaved lifecycle note');
    expect(page.sectionDirty('overview')).toBe(true);

    api.setHoldingRole.mockReturnValueOnce(
      throwError(() => new Error('synthetic lifecycle conflict')),
    );
    page.move();
    expect(page.holdingRoleError()).toContain('Could not change the holding role.');
    expect(page.item()?.holding_role).toBe('duplicate');
  });

  it('aligns practical bounded inputs with the current item API contract', async () => {
    const { fixture } = await render();
    chooseItemAction(fixture, 'Edit details');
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
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
    TestBed.resetTestingModule();
  });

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

  it('offers the added destination and brings the existing details editor above the hero', async () => {
    const { fixture } = await render(baseItem, true, true, false, null, {}, {}, true, {
      paramMap: of(convertToParamMap({ itemId: baseItem.id })),
      queryParamMap: of(convertToParamMap({ added: '1' })),
    });
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.first-success [role="status"]')?.textContent?.trim()).toBe(
      `Model added to “${collectionSummary.name}”.`,
    );
    const continuation = root.querySelector<HTMLAnchorElement>('.first-success a');
    expect(continuation?.textContent).toContain('Continue');
    expect(continuation?.getAttribute('href')).toContain(`collectionId=${baseItem.collection_id}`);
    click(fixture, 'Fill in details');
    expect(root.querySelector('#edit-title')?.textContent).toContain('Edit item information');
    const editor = root.querySelector('.edit-workspace')!;
    const hero = root.querySelector('.item-hero')!;
    expect(editor.compareDocumentPosition(hero) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('opens the requested details editor directly from the Catalogue continuation', async () => {
    const { fixture } = await render(baseItem, true, true, false, null, {}, {}, true, {
      paramMap: of(convertToParamMap({ itemId: baseItem.id })),
      queryParamMap: of(convertToParamMap({ editDetails: '1' })),
    });
    await fixture.whenStable();
    expect(fixture.nativeElement.querySelector('.edit-workspace [name="name"]')).not.toBeNull();
  });

  it('opens only the chosen collector form and protects its unsaved changes', async () => {
    const { fixture } = await render(baseItem, true, true, false, acquisitionRecord);
    const root = fixture.nativeElement as HTMLElement;
    chooseItemAction(fixture, 'Acquisition');
    expect(root.querySelector('#edit-title')?.textContent).toContain('Acquisition');
    const sections = [
      ...root.querySelectorAll<HTMLDetailsElement>('.edit-sections details.edit-disclosure'),
    ];
    expect(sections.filter((section) => !section.hidden).map((section) => section.open)).toEqual([
      true,
    ]);
    await fixture.whenStable();
    const seller = root.querySelector<HTMLInputElement>('[name="acquisitionSeller"]')!;
    seller.value = 'Unsaved collector note';
    seller.dispatchEvent(new Event('input', { bubbles: true }));
    await fixture.whenStable();
    expect(editor(fixture).acquisitionSeller).toBe('Unsaved collector note');
    root.querySelector<HTMLButtonElement>('.edit-workspace > .section-heading > button')?.click();
    fixture.detectChanges();
    expect(root.querySelector('.unsaved-dialog[role="alertdialog"]')).not.toBeNull();
  });

  it('uses semantic summary order and presents one ordered item disclosure', async () => {
    const { fixture, api } = await render();
    const summary = fixture.nativeElement.querySelector('.item-summary') as HTMLElement;
    const title = summary.querySelector('h1')!;
    const trigger = summary.querySelector('#item-action-trigger')!;
    const details = summary.querySelector('.identity-grid')!;
    const tags = summary.querySelector('.tag-chips')!;
    expect(trigger.compareDocumentPosition(title) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(title.compareDocumentPosition(details) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(details.compareDocumentPosition(tags) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(tags.textContent).toContain('Favourite');
    expect(summary.querySelector('#item-tags-title')).toBeNull();
    expect(summary.querySelector('[data-edit-item]')).toBeNull();
    const remove = menuButton(fixture, 'Remove model');
    expect(
      [...summary.querySelectorAll('#item-action-disclosure button')]
        .slice(0, 6)
        .map((button) => button.textContent?.trim()),
    ).toEqual([
      'Edit details',
      'Acquisition',
      'Packaging',
      'Link to Catalogue',
      'Tags',
      'Remove model',
    ]);
    expect(remove.classList).toContain('danger');
    remove.click();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('#dialog-title')?.textContent).toContain(
      'Remove model',
    );
    expect(api.softDeleteItem).not.toHaveBeenCalled();
    expect(trigger.getAttribute('aria-expanded')).toBe('false');
    expect(summary.querySelector('.share-control > h2')?.textContent).toContain('Share link');
  });

  it('returns focus to the same trigger when cancelling a menu form or Catalogue search', async () => {
    const { fixture } = await render();
    const root = fixture.nativeElement as HTMLElement;
    const trigger = root.querySelector<HTMLButtonElement>('#item-action-trigger')!;
    chooseItemAction(fixture, 'Acquisition');
    expect(root.querySelector('#item-action-disclosure')).toBeNull();
    expect(root.querySelector('#edit-title')?.textContent).toContain('Acquisition');
    await vi.waitFor(() => expect(document.activeElement?.id).toBe('edit-title'));
    root
      .querySelector<HTMLButtonElement>(
        '.edit-sections details[open] .record-actions button[type="button"]',
      )!
      .click();
    fixture.detectChanges();
    expect(root.querySelector('.edit-workspace')).toBeNull();
    await vi.waitFor(() => expect(document.activeElement).toBe(trigger));

    chooseItemAction(fixture, 'Link to Catalogue');
    await vi.waitFor(() => expect(document.activeElement?.id).toBe('catalogue-search'));
    click(fixture, 'Cancel');
    expect(root.querySelector('#catalogue-search')).toBeNull();
    await vi.waitFor(() => expect(document.activeElement).toBe(trigger));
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
    expect(additional.textContent).toContain('Chronological history');
    expect(additional.textContent).toContain('Replacement');
  });

  it('exposes packaging correction and void actions without destructive deletion', async () => {
    const { fixture, api } = await render(baseItem, true, true, true);
    const history = fixture.nativeElement.querySelector('.owner-timeline') as HTMLElement;
    vi.spyOn(globalThis, 'prompt').mockReturnValue('Wrong event');
    const packagingEntry = [...history.querySelectorAll('li')].find((entry) =>
      entry.textContent?.includes('Replacement box'),
    ) as HTMLElement;
    const voidButton = [...packagingEntry.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Void',
    ) as HTMLButtonElement;
    voidButton.click();
    fixture.detectChanges();
    expect(api.voidPackaging).toHaveBeenCalledWith('item-a', 'packaging-new', 'Wrong event');
    const updatedHistory = fixture.nativeElement.querySelector('.owner-timeline') as HTMLElement;
    const updatedPackagingEntry = [...updatedHistory.querySelectorAll('li')].find((entry) =>
      entry.textContent?.includes('Replacement box'),
    ) as HTMLElement;
    const correct = [...updatedPackagingEntry.querySelectorAll('button')].find(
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
    expect(fixture.nativeElement.textContent).toContain(
      'No history has been recorded for this item yet.',
    );
  });

  it('keeps the gallery clean until Manage photos is explicitly selected', async () => {
    let rows = media;
    const { fixture, api } = await render(baseItem, true, true, false, null, {
      listMedia: vi.fn(() => of(rows)),
      setPrimaryMedia: vi.fn((id: string) => {
        rows = rows.map((photo) => ({ ...photo, is_primary: photo.id === id }));
        return of(rows.find((photo) => photo.id === id));
      }),
    });
    expect(fixture.nativeElement.querySelector('.hero-thumbnails')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.hero-gallery select')).toBeNull();
    click(fixture, 'Manage photos');
    expect(fixture.nativeElement.querySelector('[role="dialog"]')).not.toBeNull();
    expect(fixture.nativeElement.querySelectorAll('.manage-card select')).toHaveLength(2);
    expect(fixture.nativeElement.querySelectorAll('.manage-card > .manage-preview')).toHaveLength(
      2,
    );
    expect(
      fixture.nativeElement.querySelectorAll('.manage-card .manage-photo-type select'),
    ).toHaveLength(2);
    expect(fixture.nativeElement.querySelectorAll('.media-actions + .manage-primary')).toHaveLength(
      2,
    );
    click(fixture, 'Make primary');
    expect(api.setPrimaryMedia).toHaveBeenCalledWith('media-b');
    expect(
      fixture.nativeElement.querySelector('[data-media-id="media-b"] .manage-primary .badge')
        ?.textContent,
    ).toContain('Primary');
    expect(
      fixture.nativeElement.querySelector('[data-media-id="media-a"] .manage-primary button')
        ?.textContent,
    ).toContain('Make primary');
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    (
      fixture.nativeElement.querySelector('button[aria-label^="Delete photo"]') as HTMLButtonElement
    ).click();
    fixture.detectChanges();
    expect(api.deleteMedia).toHaveBeenCalledWith('media-a');
    const close = fixture.nativeElement.querySelector(
      '.photo-management [data-media-dialog-focus]',
    ) as HTMLButtonElement;
    expect(close.textContent?.trim()).toBe('Close');
    close.click();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.hero-thumbnails')).not.toBeNull();
  });

  it('uses personal media ahead of Catalogue artwork and integrates photo management', async () => {
    const linked = { ...baseItem, catalogue_item_id: catalogueReference.id };
    const { fixture } = await render(linked);
    const hero = fixture.nativeElement.querySelector('.media-hero img') as HTMLImageElement;
    expect(hero.getAttribute('src')).toBe('/detail-a');
    expect(fixture.nativeElement.querySelector('.prototype-hero-label')).toBeNull();
    expect(
      fixture.nativeElement.querySelector('.hero-add-photo[aria-label="Add or manage photos"]'),
    ).not.toBeNull();
  });

  it('shows a quiet Catalogue indication without covering ordinary OMA artwork', async () => {
    const linked: CollectionItem = {
      ...baseItem,
      catalogue_item_id: catalogueReference.id,
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-media-a',
        content_kind: 'prototype_illustration',
        url: '/prototype-a.webp',
        url_expires_at: '2026-08-28T13:00:00Z',
        media_type: 'image/webp',
        width: 1200,
        height: 800,
        alt_text: 'Illustration of Moskvich 407 prototype',
        public_attribution: null,
        attribution_required: false,
        is_primary: null,
      },
      display_delivery_state: 'ready',
    };
    const { fixture } = await render(linked, false);
    const hero = fixture.nativeElement.querySelector('.prototype-hero-image') as HTMLImageElement;
    expect(hero.getAttribute('src')).toBe('/prototype-a.webp');
    expect(hero.getAttribute('alt')).toBe('Illustration of Moskvich 407 prototype');
    expect(fixture.nativeElement.querySelector('.prototype-hero-label')).toBeNull();
    expect(fixture.nativeElement.querySelector('.catalogue-image-context').textContent).toContain(
      'From Catalogue',
    );
    expect(
      fixture.nativeElement
        .querySelector('.catalogue-image-context')
        .getAttribute('data-content-kind'),
    ).toBe('prototype_illustration');
    const information = fixture.nativeElement.querySelector(
      'app-info-disclosure button',
    ) as HTMLButtonElement;
    information.click();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.info-popover').textContent).toContain(
      'not a photo of your physical item',
    );
    expect(fixture.nativeElement.querySelector('.prototype-add-photo')).not.toBeNull();
    expect(fixture.nativeElement.querySelector('.hero-thumbnails')).toBeNull();
  });

  it('keeps a Catalogue photograph visible while a personal upload is processing', async () => {
    const linked: CollectionItem = {
      ...baseItem,
      catalogue_item_id: catalogueReference.id,
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-photo-a',
        content_kind: 'photograph',
        url: '/catalogue-photo.webp',
        url_expires_at: '2026-10-29T20:00:00Z',
        media_type: 'image/webp',
        width: 1200,
        height: 800,
        alt_text: 'Published Catalogue photograph',
        public_attribution: 'OMA VERSTAS fixture',
        attribution_required: true,
        is_primary: null,
      },
      display_delivery_state: 'ready',
      personal_media_state: 'processing',
      personal_media_summary: { ready_count: 0, processing_count: 1, failed_count: 0 },
    };
    const { fixture } = await render(linked, false);
    expect(
      (fixture.nativeElement.querySelector('.prototype-hero-image') as HTMLImageElement).src,
    ).toContain('/catalogue-photo.webp');
    expect(fixture.nativeElement.textContent).toContain('From Catalogue');
    expect(fixture.nativeElement.textContent).not.toContain('Catalogue photograph');
    expect(fixture.nativeElement.textContent).toContain('remains visible for now');
    expect(fixture.nativeElement.textContent).toContain('OMA VERSTAS fixture');
    const context = fixture.nativeElement.querySelector('.catalogue-image-context') as HTMLElement;
    expect(context.getAttribute('data-content-kind')).toBe('photograph');
    expect(context.classList).toContain('has-required-credit');
    expect(context.querySelector('.catalogue-image-attribution')?.textContent).toContain(
      'OMA VERSTAS fixture',
    );
  });

  it('keeps a known but unavailable Catalogue source distinct from no image', async () => {
    const linked: CollectionItem = {
      ...baseItem,
      catalogue_item_id: catalogueReference.id,
      display_image: {
        source: 'catalogue',
        media_id: 'catalogue-photo-a',
        content_kind: 'photograph',
        url: null,
        url_expires_at: null,
        media_type: 'image/webp',
        width: 1200,
        height: 800,
        alt_text: 'Published Catalogue photograph',
        public_attribution: null,
        attribution_required: false,
        is_primary: null,
      },
      display_delivery_state: 'unavailable',
    };
    const { fixture } = await render(linked, false);
    expect(fixture.nativeElement.textContent).toContain('From Catalogue');
    expect(fixture.nativeElement.textContent).not.toContain('Catalogue photograph');
    expect(fixture.nativeElement.textContent).toContain('Image temporarily unavailable');
    expect(fixture.nativeElement.querySelector('.empty-media')).toBeNull();
  });

  it('uses the intentional empty-media state when neither media source exists', async () => {
    const { fixture } = await render(baseItem, false);
    const empty = fixture.nativeElement.querySelector('.empty-media') as HTMLElement;
    expect(empty.getAttribute('aria-label')).toBe('No personal or Catalogue image');
    expect(empty.textContent).toContain('Make this item yours');
    expect(empty.querySelector('button')?.textContent).toContain('Add photo');
    expect(fixture.nativeElement.querySelector('.hero-thumbnails')).toBeNull();
  });

  it('keeps the first-item success notice in document flow', async () => {
    const params = new BehaviorSubject(convertToParamMap({ itemId: 'item-a' }));
    const queries = new BehaviorSubject(convertToParamMap({ firstSuccess: '1' }));
    const { fixture } = await render(baseItem, true, true, false, null, {}, {}, true, {
      paramMap: params,
      queryParamMap: queries,
    });
    fixture.detectChanges();

    const notice = fixture.nativeElement.querySelector('.first-success') as HTMLElement;
    expect(notice).not.toBeNull();
    expect(notice.dataset['layout']).toBe('flow');
  });

  it('renews protected detail grants for every ready photo before opening the viewer', async () => {
    const getMediaReadGrant = vi.fn((mediaId: string) =>
      of({
        media_id: mediaId,
        kind: 'detail',
        url: `/fresh-${mediaId}.webp`,
        expires_at: '2026-11-10T15:00:00Z',
      }),
    );
    const { fixture, api } = await render(baseItem, true, true, false, null, {
      getMediaReadGrant,
    });
    const page = fixture.componentInstance as unknown as MediaHarness;

    await page.openPhotoViewer(media[0]);

    expect(api.getMediaReadGrant).toHaveBeenCalledWith('media-a', 'detail');
    expect(api.getMediaReadGrant).toHaveBeenCalledWith('media-b', 'detail');
    expect(
      page.media().map((row) => row.derivatives.find((value) => value.kind === 'detail')?.url),
    ).toEqual(['/fresh-media-a.webp', '/fresh-media-b.webp']);
    expect(page.photoViewerMediaId()).toBe('media-a');
  });

  it('does not let an older viewer grant request replace a newer photo choice', async () => {
    interface Grant {
      media_id: string;
      kind: string;
      url: string;
      expires_at: string;
    }
    const firstA = new Subject<Grant>();
    const firstB = new Subject<Grant>();
    const secondA = new Subject<Grant>();
    const secondB = new Subject<Grant>();
    const pending = new Map<string, Subject<Grant>[]>([
      ['media-a', [firstA, secondA]],
      ['media-b', [firstB, secondB]],
    ]);
    const getMediaReadGrant = vi.fn((mediaId: string) => pending.get(mediaId)!.shift()!);
    const { fixture } = await render(baseItem, true, true, false, null, {
      getMediaReadGrant,
    });
    const page = fixture.componentInstance as unknown as MediaHarness;

    const olderOpen = page.openPhotoViewer(media[0]);
    const newerOpen = page.openPhotoViewer(media[1]);
    secondA.next({
      media_id: 'media-a',
      kind: 'detail',
      url: '/second-a.webp',
      expires_at: '2026-11-10T15:00:00Z',
    });
    secondA.complete();
    secondB.next({
      media_id: 'media-b',
      kind: 'detail',
      url: '/second-b.webp',
      expires_at: '2026-11-10T15:00:00Z',
    });
    secondB.complete();
    await newerOpen;

    firstA.next({
      media_id: 'media-a',
      kind: 'detail',
      url: '/obsolete-a.webp',
      expires_at: '2026-11-10T14:00:00Z',
    });
    firstA.complete();
    firstB.next({
      media_id: 'media-b',
      kind: 'detail',
      url: '/obsolete-b.webp',
      expires_at: '2026-11-10T14:00:00Z',
    });
    firstB.complete();
    await olderOpen;

    expect(page.photoViewerMediaId()).toBe('media-b');
    expect(
      page.media().map((row) => row.derivatives.find((value) => value.kind === 'detail')?.url),
    ).toEqual(['/second-a.webp', '/second-b.webp']);
  });

  it('marks the selected thumbnail and recovers an expired detail grant only once', async () => {
    const { fixture, api } = await render();
    const selected = fixture.nativeElement.querySelector(
      '.hero-thumbnail.selected',
    ) as HTMLButtonElement;
    expect(selected.getAttribute('aria-pressed')).toBe('true');

    let hero = fixture.nativeElement.querySelector('.media-hero img') as HTMLImageElement;
    hero.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(api.getMediaReadGrant).toHaveBeenCalledWith('media-a', 'detail');

    hero = fixture.nativeElement.querySelector('.media-hero img') as HTMLImageElement;
    hero.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(api.getMediaReadGrant).toHaveBeenCalledTimes(1);
    expect(fixture.nativeElement.querySelector('.media-hero').textContent).toContain(
      'Photo unavailable',
    );
  });

  it('keeps media load failure scoped to the gallery and provides an authoritative retry', async () => {
    const mediaRequest = new Subject<ItemMedia[]>();
    const { fixture, api } = await render(baseItem, true, true, false, null, {
      listMedia: vi.fn(() => mediaRequest),
    });
    expect(fixture.nativeElement.querySelector('.media-hero').textContent).toContain(
      'Loading photos',
    );

    mediaRequest.error(new Error('synthetic media outage'));
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.media-hero').textContent).toContain(
      'Could not load private photos',
    );
    expect(fixture.nativeElement.querySelector('.item-summary h1').textContent).toContain(
      baseItem.name,
    );

    api.listMedia.mockReturnValueOnce(of(media));
    const retry = fixture.nativeElement.querySelector(
      '.media-load-fallback button',
    ) as HTMLButtonElement;
    retry.click();
    fixture.detectChanges();
    expect(api.listMedia).toHaveBeenCalledTimes(2);
    expect(fixture.nativeElement.querySelector('.media-hero img')).not.toBeNull();
  });

  it('shows the definitive no-photo state only after a successful empty response', async () => {
    const mediaRequest = new Subject<ItemMedia[]>();
    const { fixture } = await render(baseItem, false, true, false, null, {
      listMedia: vi.fn(() => mediaRequest),
    });
    expect(fixture.nativeElement.querySelector('.media-hero').textContent).not.toContain(
      'No photo',
    );
    mediaRequest.next([]);
    mediaRequest.complete();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.media-hero').textContent).toContain(
      'Make this item yours',
    );
  });

  it('bounds processing polling and leaves a manual status refresh', async () => {
    vi.useFakeTimers();
    const processing = [
      {
        ...media[0],
        processing_status: 'processing' as const,
        derivatives: [],
      },
    ];
    const { fixture, api } = await render(baseItem, true, true, false, null, {
      listMedia: vi.fn(() => of(processing)),
    });

    await vi.advanceTimersByTimeAsync(32_000);
    fixture.detectChanges();
    expect(api.listMedia).toHaveBeenCalledTimes(7);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(api.listMedia).toHaveBeenCalledTimes(7);

    click(fixture, 'Manage photos');
    expect(fixture.nativeElement.querySelector('[role="dialog"]').textContent).toContain(
      'Some photos are still processing',
    );
    expect(fixture.nativeElement.querySelector('[role="dialog"]').textContent).toContain(
      'Refresh status',
    );
  });

  it('cancels the previous item media poll when route identity changes', async () => {
    vi.useFakeTimers();
    const params = new BehaviorSubject(convertToParamMap({ itemId: 'item-a' }));
    const queries = new BehaviorSubject(convertToParamMap({}));
    const processing = [
      {
        ...media[0],
        collection_item_id: 'item-a',
        processing_status: 'processing' as const,
        derivatives: [],
      },
    ];
    const listMedia = vi.fn((itemId: string) => of(itemId === 'item-a' ? processing : []));
    await render(
      baseItem,
      true,
      true,
      false,
      null,
      {
        getItem: vi.fn((id: string) => of({ ...baseItem, id })),
        listMedia,
      },
      {},
      true,
      { paramMap: params, queryParamMap: queries },
    );

    params.next(convertToParamMap({ itemId: 'item-b' }));
    await vi.advanceTimersByTimeAsync(20_000);

    expect(listMedia.mock.calls.filter(([itemId]) => itemId === 'item-a')).toHaveLength(1);
    expect(listMedia.mock.calls.filter(([itemId]) => itemId === 'item-b')).toHaveLength(1);
  });

  it('polls to backend-authoritative ready state and recovers a polling failure manually', async () => {
    vi.useFakeTimers();
    const processing = [{ ...media[0], processing_status: 'processing' as const, derivatives: [] }];
    const ready = [{ ...media[0] }];
    const listMedia = vi
      .fn()
      .mockReturnValueOnce(of(processing))
      .mockReturnValueOnce(throwError(() => new Error('poll unavailable')))
      .mockReturnValueOnce(of(ready));
    const { fixture } = await render(baseItem, true, true, false, null, { listMedia });

    await vi.advanceTimersByTimeAsync(1500);
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.media-hero').textContent).toContain(
      'Could not load private photos',
    );
    const retry = fixture.nativeElement.querySelector(
      '.media-load-fallback button',
    ) as HTMLButtonElement;
    retry.click();
    fixture.detectChanges();
    expect(listMedia).toHaveBeenCalledTimes(3);
    expect(fixture.nativeElement.querySelector('.media-hero img')).not.toBeNull();
  });

  it('guards a pending primary mutation and reports failure inside photo management', async () => {
    const pending = new Subject<ItemMedia>();
    const { fixture, api } = await render(baseItem, true, true, false, null, {
      setPrimaryMedia: vi.fn(() => pending),
    });
    click(fixture, 'Manage photos');
    const primary = [...fixture.nativeElement.querySelectorAll('.manage-card button')].find(
      (button: HTMLButtonElement) => button.textContent?.trim() === 'Make primary',
    ) as HTMLButtonElement;
    primary.click();
    primary.click();
    fixture.detectChanges();
    expect(api.setPrimaryMedia).toHaveBeenCalledTimes(1);
    expect(primary.disabled).toBe(true);

    pending.error(new Error('synthetic mutation failure'));
    fixture.detectChanges();
    expect(
      fixture.nativeElement.querySelector('.media-feedback[role="alert"]').textContent,
    ).toContain('Could not set the primary photo');
    expect(fixture.nativeElement.querySelector('[role="dialog"]')).not.toBeNull();
  });

  it('adopts the authoritative primary response and refreshed gallery state', async () => {
    const authoritative = [
      { ...media[0], is_primary: false },
      { ...media[1], is_primary: true },
    ];
    const listMedia = vi.fn().mockReturnValueOnce(of(media)).mockReturnValue(of(authoritative));
    const { fixture } = await render(baseItem, true, true, false, null, { listMedia });
    click(fixture, 'Manage photos');
    click(fixture, 'Make primary');
    expect(
      (fixture.nativeElement.querySelector('.media-hero img') as HTMLImageElement).getAttribute(
        'src',
      ),
    ).toBe('/detail-b');
    expect(
      fixture.nativeElement.querySelector('.manage-card:nth-child(2) .badge').textContent,
    ).toContain('Primary');
  });

  it('supports retrying finalization without re-uploading the file', async () => {
    const awaiting: ItemMedia = {
      ...media[0],
      id: 'media-awaiting',
      original_filename: 'waiting.jpg',
      processing_status: 'awaiting_upload',
      is_primary: false,
      derivatives: [],
    };
    const pending = new Subject<ItemMedia>();
    const { fixture, api } = await render(baseItem, true, true, false, null, {
      listMedia: vi.fn(() => of([awaiting])),
      finalizeUpload: vi.fn(() => pending),
    });
    click(fixture, 'Manage photos');
    const retry = [...fixture.nativeElement.querySelectorAll('.manage-card button')].find(
      (button: HTMLButtonElement) => button.textContent?.trim() === 'Retry finalization',
    ) as HTMLButtonElement;
    retry.click();
    retry.click();
    fixture.detectChanges();
    expect(api.finalizeUpload).toHaveBeenCalledTimes(1);
    expect(api.createUploadIntent).not.toHaveBeenCalled();
    expect(retry.disabled).toBe(true);

    pending.next({ ...awaiting, processing_status: 'quarantined' });
    pending.complete();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('[role="dialog"]').textContent).toContain(
      'Finalization resumed',
    );
  });

  it('represents terminal processing failure and keeps remove/re-upload recovery available', async () => {
    const failed: ItemMedia = {
      ...media[0],
      id: 'media-failed',
      processing_status: 'failed',
      error_code: 'MEDIA_CORRUPT',
      is_primary: false,
      derivatives: [],
    };
    const { fixture } = await render(baseItem, true, true, false, null, {
      listMedia: vi.fn(() => of([failed])),
    });
    click(fixture, 'Manage photos');
    expect(fixture.nativeElement.querySelector('.manage-placeholder').textContent).toContain(
      'corrupt',
    );
    expect(fixture.nativeElement.querySelector('input[type="file"]').disabled).toBe(false);
    expect(
      fixture.nativeElement.querySelector('button[aria-label^="Delete photo"]'),
    ).not.toBeNull();
  });

  it('renders successful upload status and resets the native input for same-file reuse', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 204 }));
    const { fixture, api } = await render(baseItem, false);
    click(fixture, 'Add photo');
    const input = fixture.nativeElement.querySelector('input[type="file"]') as HTMLInputElement;
    Object.defineProperty(input, 'files', {
      configurable: true,
      value: [new File(['one'], 'same.jpg', { type: 'image/jpeg' })],
    });
    await (fixture.componentInstance as unknown as MediaHarness).uploadFiles({
      target: input,
    } as unknown as Event);
    fixture.detectChanges();
    expect(api.createUploadIntent).toHaveBeenCalledTimes(1);
    expect(input.value).toBe('');
    expect(
      fixture.nativeElement.querySelector('.media-feedback[role="status"]').textContent,
    ).toContain('Upload complete');
  });

  it('replaces upload-processing feedback with the truthful terminal worker failure', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 204 }));
    const failed: ItemMedia = {
      ...media[0],
      id: 'upload-corrupt.jpg',
      processing_status: 'failed',
      error_code: 'MEDIA_CORRUPT',
      is_primary: false,
      derivatives: [],
    };
    const { fixture } = await render(baseItem, false, true, false, null, {
      listMedia: vi.fn(() => of([failed])),
    });
    click(fixture, 'Add photo');
    const input = fixture.nativeElement.querySelector('input[type="file"]') as HTMLInputElement;
    Object.defineProperty(input, 'files', {
      configurable: true,
      value: [new File(['bad'], 'corrupt.jpg', { type: 'image/jpeg' })],
    });

    await (fixture.componentInstance as unknown as MediaHarness).uploadFiles({
      target: input,
    } as unknown as Event);
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('[role="alert"]').textContent).toContain(
      '0 ready; 1 failed',
    );
    expect(fixture.nativeElement.textContent).not.toContain('Private derivatives are processing');
  });

  it('finalizes an ambiguously accepted direct upload instead of deleting it', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'));
    const { fixture, api } = await render(baseItem, false);
    click(fixture, 'Add photo');
    const input = fixture.nativeElement.querySelector('input[type="file"]') as HTMLInputElement;
    Object.defineProperty(input, 'files', {
      configurable: true,
      value: [new File(['one'], 'accepted-without-readable-response.jpg', { type: 'image/jpeg' })],
    });

    await (fixture.componentInstance as unknown as MediaHarness).uploadFiles({
      target: input,
    } as unknown as Event);
    fixture.detectChanges();

    expect(api.finalizeUpload).toHaveBeenCalledTimes(1);
    expect(api.deleteMedia).not.toHaveBeenCalled();
    expect(
      fixture.nativeElement.querySelector('.media-feedback[role="status"]').textContent,
    ).toContain('Upload complete');
  });

  it('shows a safe terminal finalization error without starting automatic retry', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 204 }));
    const terminal = new HttpErrorResponse({
      status: 409,
      error: { detail: { code: 'MEDIA_CORRUPT' } },
    });
    const { fixture, api } = await render(baseItem, false, true, false, null, {
      finalizeUpload: vi.fn(() => throwError(() => terminal)),
    });
    click(fixture, 'Add photo');
    const input = document.createElement('input');
    Object.defineProperty(input, 'files', {
      configurable: true,
      value: [new File(['bad'], 'terminal.jpg', { type: 'image/jpeg' })],
    });
    await (fixture.componentInstance as unknown as MediaHarness).uploadFiles({
      target: input,
    } as unknown as Event);
    fixture.detectChanges();
    expect(api.createUploadIntent).toHaveBeenCalledTimes(1);
    expect(api.finalizeUpload).toHaveBeenCalledTimes(1);
    expect(fixture.nativeElement.querySelector('[role="dialog"]').textContent).toContain('corrupt');
    expect(fixture.nativeElement.querySelector('[role="dialog"]').textContent).not.toContain(
      'do not upload it again',
    );
  });

  it('reports partial multi-file progress and cleans up a failed direct upload', async () => {
    const fetchMock = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(new Response(null, { status: 500 }));
    const { fixture, api } = await render(baseItem, false);
    click(fixture, 'Add photo');
    const files = [
      new File(['one'], 'one.jpg', { type: 'image/jpeg' }),
      new File(['two'], 'two.jpg', { type: 'image/jpeg' }),
      new File(['three'], 'three.jpg', { type: 'image/jpeg' }),
    ];
    const input = document.createElement('input');
    Object.defineProperty(input, 'files', { value: files });

    await (fixture.componentInstance as unknown as MediaHarness).uploadFiles({
      target: input,
    } as unknown as Event);
    fixture.detectChanges();

    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(api.createUploadIntent).toHaveBeenCalledTimes(2);
    expect(api.finalizeUpload).toHaveBeenCalledTimes(1);
    expect(api.deleteMedia).toHaveBeenCalledWith('upload-two.jpg');
    expect(fixture.nativeElement.textContent).toContain('two.jpg');
    expect(fixture.nativeElement.textContent).toContain('1 completed; 1 not uploaded');
  });

  it('guards reorder overlap and reloads authoritative order after failure', async () => {
    const pending = new Subject<ItemMedia[]>();
    const listMedia = vi.fn(() => of(media));
    const { fixture, api } = await render(baseItem, true, true, false, null, {
      listMedia,
      reorderMedia: vi.fn(() => pending),
    });
    const page = fixture.componentInstance as unknown as MediaHarness;
    page.movePhoto(media[0], 1);
    page.movePhoto(media[0], 1);
    expect(api.reorderMedia).toHaveBeenCalledTimes(1);
    pending.error(new Error('synthetic reorder conflict'));
    fixture.detectChanges();
    expect(listMedia).toHaveBeenCalledTimes(2);
    expect(page.media().map((row) => row.id)).toEqual(['media-a', 'media-b']);
    expect(page.mediaActionError()).toContain('Could not reorder photos');
  });

  it('adopts the authoritative reorder response', async () => {
    const reordered = [
      { ...media[1], sort_order: 0 },
      { ...media[0], sort_order: 1 },
    ];
    const { fixture } = await render(baseItem, true, true, false, null, {
      reorderMedia: vi.fn(() => of(reordered)),
    });
    const page = fixture.componentInstance as unknown as MediaHarness;
    page.movePhoto(media[0], 1);
    expect(page.media().map((row) => row.id)).toEqual(['media-b', 'media-a']);
  });

  it('guards photo-type overlap and reloads the authoritative value after failure', async () => {
    const pending = new Subject<ItemMedia>();
    const listMedia = vi.fn(() => of(media));
    const { fixture, api } = await render(baseItem, true, true, false, null, {
      listMedia,
      updateMediaType: vi.fn(() => pending),
    });
    const page = fixture.componentInstance as unknown as MediaHarness;
    page.changePhotoType(media[1], 'front');
    page.changePhotoType(media[1], 'side');
    expect(api.updateMediaType).toHaveBeenCalledTimes(1);
    pending.error(new Error('synthetic type conflict'));
    fixture.detectChanges();
    expect(listMedia).toHaveBeenCalledTimes(2);
    expect(page.media().find((row) => row.id === 'media-b')?.photo_type).toBe('rear');
    expect(page.mediaActionError()).toContain('Could not update the photo type');
  });

  it('guards delete, adopts primary fallback, and focuses the next card action', async () => {
    const remaining = [{ ...media[1], is_primary: true, sort_order: 0 }];
    const listMedia = vi.fn().mockReturnValueOnce(of(media)).mockReturnValue(of(remaining));
    const pending = new Subject<void>();
    const { fixture, api } = await render(baseItem, true, true, false, null, {
      listMedia,
      deleteMedia: vi.fn(() => pending),
    });
    click(fixture, 'Manage photos');
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    const page = fixture.componentInstance as unknown as MediaHarness;
    page.removePhoto(media[0]);
    page.removePhoto(media[0]);
    expect(api.deleteMedia).toHaveBeenCalledTimes(1);
    pending.next();
    pending.complete();
    fixture.detectChanges();
    await new Promise((resolve) => setTimeout(resolve));
    fixture.detectChanges();
    expect(page.media()).toEqual(remaining);
    expect(page.media()[0].is_primary).toBe(true);
    expect(
      (document.activeElement?.closest('[data-media-id]') as HTMLElement)?.dataset['mediaId'],
    ).toBe('media-b');
  });

  it('removes a successfully deleted photo even when the authoritative refresh fails', async () => {
    const listMedia = vi
      .fn()
      .mockReturnValueOnce(of(media))
      .mockReturnValueOnce(throwError(() => new Error('synthetic refresh failure')));
    const { fixture } = await render(baseItem, true, true, false, null, {
      listMedia,
      deleteMedia: vi.fn(() => of(undefined)),
    });
    click(fixture, 'Manage photos');
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    const page = fixture.componentInstance as unknown as MediaHarness;
    await page.openPhotoViewer(media[0]);
    expect(page.photoViewerMediaId()).toBe('media-a');

    page.removePhoto(media[0]);
    fixture.detectChanges();

    expect(page.media().map((row) => row.id)).toEqual(['media-b']);
    expect(page.selectedMediaId()).not.toBe('media-a');
    expect(page.photoViewerMediaId()).toBe('');
    expect(page.mediaLoadError()).toBe(true);
    expect(fixture.nativeElement.querySelector('[data-media-id="media-a"]')).toBeNull();
    expect(fixture.nativeElement.textContent).toContain('Retry');
  });

  it('never keeps a deleted personal source visible when fallback refresh fails', async () => {
    const personalItem: CollectionItem = {
      ...baseItem,
      catalogue_item_id: catalogueReference.id,
      display_image: {
        source: 'personal',
        media_id: 'media-a',
        content_kind: 'personal_photo',
        url: '/detail-a',
        url_expires_at: '2026-10-29T20:00:00Z',
        media_type: 'image/webp',
        width: 1200,
        height: 900,
        alt_text: 'Personal model photo',
        public_attribution: null,
        attribution_required: false,
        is_primary: true,
      },
      display_delivery_state: 'ready',
      personal_media_state: 'ready',
      personal_media_summary: { ready_count: 1, processing_count: 0, failed_count: 0 },
    };
    const listMedia = vi
      .fn()
      .mockReturnValueOnce(of([media[0]]))
      .mockReturnValueOnce(of([]));
    const getItem = vi
      .fn()
      .mockReturnValueOnce(of(personalItem))
      .mockReturnValueOnce(of(personalItem))
      .mockReturnValueOnce(throwError(() => new Error('synthetic projection failure')))
      .mockReturnValueOnce(
        of({
          ...personalItem,
          display_image: {
            source: 'catalogue',
            media_id: 'catalogue-restored',
            content_kind: 'prototype_illustration',
            url: '/catalogue-restored.webp',
            url_expires_at: '2026-10-29T21:00:00Z',
            media_type: 'image/webp',
            width: 1200,
            height: 800,
            alt_text: 'Restored Catalogue fallback',
            public_attribution: null,
            attribution_required: false,
            is_primary: null,
          },
          display_delivery_state: 'ready',
          personal_media_state: 'none',
          personal_media_summary: { ready_count: 0, processing_count: 0, failed_count: 0 },
        }),
      );
    const { fixture } = await render(personalItem, true, true, false, null, {
      listMedia,
      getItem,
      deleteMedia: vi.fn(() => of(undefined)),
    });
    click(fixture, 'Manage photos');
    vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
    const page = fixture.componentInstance as unknown as MediaHarness;
    page.removePhoto(media[0]);
    fixture.detectChanges();

    expect(page.media()).toEqual([]);
    expect(page.item()?.display_image?.media_id).not.toBe('media-a');
    expect(fixture.nativeElement.querySelector('img[src="/detail-a"]')).toBeNull();
    expect(fixture.nativeElement.textContent).toContain('Could not update the display image');
    expect(fixture.nativeElement.textContent).toContain('Retry');

    click(fixture, 'Retry');
    expect(fixture.nativeElement.querySelector('img[src="/detail-a"]')).toBeNull();
    expect(
      fixture.nativeElement.querySelector('img[src="/catalogue-restored.webp"]'),
    ).not.toBeNull();
  });

  it('keeps a required replacement refresh through an overlapping media poll', async () => {
    vi.useFakeTimers();
    try {
      const personalItem: CollectionItem = {
        ...baseItem,
        catalogue_item_id: catalogueReference.id,
        display_image: {
          source: 'personal',
          media_id: 'media-a',
          content_kind: 'personal_photo',
          url: '/detail-a',
          url_expires_at: '2026-10-29T20:00:00Z',
          media_type: 'image/webp',
          width: 1200,
          height: 900,
          alt_text: 'Personal model photo',
          public_attribution: null,
          attribution_required: false,
          is_primary: true,
        },
        display_delivery_state: 'ready',
        personal_media_state: 'ready',
        personal_media_summary: { ready_count: 1, processing_count: 0, failed_count: 0 },
      };
      const processing: ItemMedia = {
        ...media[1],
        id: 'media-processing',
        processing_status: 'processing',
        is_primary: false,
        derivatives: [],
      };
      const requiredRefresh = new Subject<CollectionItem>();
      const pollRefresh = new Subject<CollectionItem>();
      const restored: CollectionItem = {
        ...personalItem,
        display_image: {
          source: 'catalogue',
          media_id: 'catalogue-restored-after-poll',
          content_kind: 'prototype_illustration',
          url: '/catalogue-restored-after-poll.webp',
          url_expires_at: '2026-10-29T21:00:00Z',
          media_type: 'image/webp',
          width: 1200,
          height: 800,
          alt_text: 'Restored Catalogue fallback',
          public_attribution: null,
          attribution_required: false,
          is_primary: null,
        },
        display_delivery_state: 'ready',
        personal_media_state: 'processing',
        personal_media_summary: { ready_count: 0, processing_count: 1, failed_count: 0 },
      };
      const listMedia = vi
        .fn()
        .mockReturnValueOnce(of([media[0], processing]))
        .mockReturnValueOnce(of([processing]))
        .mockReturnValueOnce(of([processing]));
      const getItem = vi
        .fn()
        .mockReturnValueOnce(of(personalItem))
        .mockReturnValueOnce(of(personalItem))
        .mockReturnValueOnce(requiredRefresh)
        .mockReturnValueOnce(pollRefresh)
        .mockReturnValueOnce(of(restored));
      const { fixture } = await render(personalItem, true, true, false, null, {
        listMedia,
        getItem,
        deleteMedia: vi.fn(() => of(undefined)),
      });
      vi.spyOn(globalThis, 'confirm').mockReturnValue(true);
      const page = fixture.componentInstance as unknown as MediaHarness;

      page.removePhoto(media[0]);
      fixture.detectChanges();
      expect(page.ownerProjectionPending()).toBe(true);
      expect(fixture.nativeElement.querySelector('img[src="/detail-a"]')).toBeNull();

      await vi.advanceTimersByTimeAsync(1500);
      fixture.detectChanges();
      requiredRefresh.error(new Error('superseded required refresh failure'));
      pollRefresh.error(new Error('current polling refresh failure'));
      fixture.detectChanges();

      expect(page.ownerProjectionPending()).toBe(false);
      expect(page.ownerProjectionError()).toBe(true);
      expect(fixture.nativeElement.textContent).toContain('Could not update the display image');
      expect(fixture.nativeElement.querySelector('img[src="/detail-a"]')).toBeNull();

      click(fixture, 'Retry');
      expect(page.ownerProjectionError()).toBe(false);
      expect(
        fixture.nativeElement.querySelector('img[src="/catalogue-restored-after-poll.webp"]'),
      ).not.toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it('reports the current upload attempt independently from an older failed row', async () => {
    const oldFailure: ItemMedia = {
      ...media[0],
      id: 'old-failed-media',
      original_filename: 'old-corrupt.jpg',
      processing_status: 'failed',
      error_code: 'MEDIA_CORRUPT',
      is_primary: false,
      derivatives: [],
    };
    const readyUpload: ItemMedia = {
      ...media[0],
      id: 'upload-new-photo.png',
      original_filename: 'new-photo.png',
      processing_status: 'ready',
    };
    const listMedia = vi
      .fn()
      .mockReturnValueOnce(of([oldFailure]))
      .mockReturnValueOnce(of([oldFailure, readyUpload]));
    const { fixture } = await render(baseItem, true, true, false, null, { listMedia });
    const page = fixture.componentInstance as unknown as MediaHarness;
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(null, { status: 204 })),
    );
    const input = document.createElement('input');
    Object.defineProperty(input, 'files', {
      value: [new File(['valid synthetic bytes'], 'new-photo.png', { type: 'image/png' })],
    });

    await page.uploadFiles({ target: input } as unknown as Event);
    fixture.detectChanges();

    expect(page.mediaActionError()).toBe('');
    expect(page.mediaMessage()).toContain('private photo is ready');
    vi.unstubAllGlobals();
  });

  it('reports mixed current-batch outcomes without blaming retained historical failures', async () => {
    const oldFailure: ItemMedia = {
      ...media[0],
      id: 'old-failed-media',
      original_filename: 'old-corrupt.jpg',
      processing_status: 'failed',
      error_code: 'MEDIA_CORRUPT',
      is_primary: false,
      derivatives: [],
    };
    const currentReady: ItemMedia = {
      ...media[0],
      id: 'upload-ready.png',
      original_filename: 'ready.png',
      processing_status: 'ready',
    };
    const currentFailed: ItemMedia = {
      ...media[0],
      id: 'upload-failed.png',
      original_filename: 'failed.png',
      processing_status: 'failed',
      error_code: 'MEDIA_CORRUPT',
      is_primary: false,
      derivatives: [],
    };
    const listMedia = vi
      .fn()
      .mockReturnValueOnce(of([oldFailure]))
      .mockReturnValueOnce(of([oldFailure, currentReady, currentFailed]));
    const { fixture } = await render(baseItem, true, true, false, null, { listMedia });
    const page = fixture.componentInstance as unknown as MediaHarness;
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(null, { status: 204 })),
    );
    const input = document.createElement('input');
    Object.defineProperty(input, 'files', {
      value: [
        new File(['ready bytes'], 'ready.png', { type: 'image/png' }),
        new File(['failed bytes'], 'failed.png', { type: 'image/png' }),
      ],
    });

    await page.uploadFiles({ target: input } as unknown as Event);
    fixture.detectChanges();

    expect(page.mediaMessage()).toBe('');
    expect(page.mediaActionError()).toContain('1 ready; 1 failed; 0 not uploaded');
    vi.unstubAllGlobals();
  });

  it('includes a validation failure without a media ID in the settled upload outcome', async () => {
    const readyUpload: ItemMedia = {
      ...media[0],
      id: 'upload-valid.png',
      original_filename: 'valid.png',
      processing_status: 'ready',
    };
    const listMedia = vi
      .fn()
      .mockReturnValueOnce(of([]))
      .mockReturnValueOnce(of([readyUpload]));
    const { fixture } = await render(baseItem, false, true, false, null, { listMedia });
    const page = fixture.componentInstance as unknown as MediaHarness;
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(null, { status: 204 })),
    );
    const oversized = new File(['x'], 'too-large.jpg', { type: 'image/jpeg' });
    Object.defineProperty(oversized, 'size', { value: 20 * 1024 * 1024 + 1 });
    const input = document.createElement('input');
    Object.defineProperty(input, 'files', {
      value: [new File(['valid bytes'], 'valid.png', { type: 'image/png' }), oversized],
    });

    await page.uploadFiles({ target: input } as unknown as Event);
    fixture.detectChanges();

    expect(page.mediaMessage()).toBe('');
    expect(page.mediaActionError()).toContain('1 ready; 1 failed; 0 not uploaded');
    vi.unstubAllGlobals();
  });

  it('accounts for a direct-upload failure without a retained ID and later skipped files', async () => {
    const readyUpload: ItemMedia = {
      ...media[0],
      id: 'upload-ready.png',
      original_filename: 'ready.png',
      processing_status: 'ready',
    };
    const listMedia = vi
      .fn()
      .mockReturnValueOnce(of([]))
      .mockReturnValueOnce(of([readyUpload]));
    const { fixture, api } = await render(baseItem, false, true, false, null, { listMedia });
    const page = fixture.componentInstance as unknown as MediaHarness;
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(new Response(null, { status: 500 }));
    vi.stubGlobal('fetch', fetchMock);
    const input = document.createElement('input');
    Object.defineProperty(input, 'files', {
      value: [
        new File(['ready bytes'], 'ready.png', { type: 'image/png' }),
        new File(['failed bytes'], 'failed.png', { type: 'image/png' }),
        new File(['skipped bytes'], 'skipped.png', { type: 'image/png' }),
      ],
    });

    await page.uploadFiles({ target: input } as unknown as Event);
    fixture.detectChanges();

    expect(api.deleteMedia).toHaveBeenCalledWith('upload-failed.png');
    expect(page.mediaMessage()).toBe('');
    expect(page.mediaActionError()).toContain('1 ready; 1 failed; 1 not uploaded');
    vi.unstubAllGlobals();
  });

  it('blocks upload at the authoritative active-photo quota and announces the limit', async () => {
    const full = Array.from({ length: 5 }, (_, index) => ({
      ...media[0],
      id: `media-${index}`,
      sort_order: index,
      is_primary: index === 0,
    }));
    const { fixture } = await render(baseItem, true, true, false, null, {
      listMedia: vi.fn(() => of(full)),
    });
    click(fixture, 'Manage photos');
    expect(
      (fixture.nativeElement.querySelector('input[type="file"]') as HTMLInputElement).disabled,
    ).toBe(true);
    expect(fixture.nativeElement.querySelector('[role="dialog"]').textContent).toContain(
      'at most 5 active photos',
    );
  });

  it('shows state-valid actions for owned, former archived, and deleted items', async () => {
    let rendered = await render();
    click(rendered.fixture, '•••');
    expect(rendered.fixture.nativeElement.textContent).toContain('Move to duplicates');
    expect(rendered.fixture.nativeElement.textContent).toContain('Remove');
    expect(rendered.fixture.nativeElement.textContent).not.toContain('Mark lost');
    TestBed.resetTestingModule();

    rendered = await render(
      {
        ...baseItem,
        lifecycle_status: 'sold',
        archived_at: '2026-08-25T00:00:00Z',
      },
      true,
      true,
      true,
    );
    click(rendered.fixture, '•••');
    expect(rendered.fixture.nativeElement.textContent).toContain('Unarchive');
    expect(rendered.fixture.nativeElement.textContent).not.toContain('Mark lost');
    expect(rendered.fixture.nativeElement.querySelectorAll('.owner-timeline li')).toHaveLength(3);
    TestBed.resetTestingModule();

    rendered = await render({
      ...baseItem,
      lifecycle_status: 'sold',
      archived_at: '2026-08-25T00:00:00Z',
      deleted_at: '2026-08-25T01:00:00Z',
      purge_after: '2099-09-24T01:00:00Z',
    });
    expect(rendered.fixture.nativeElement.textContent).toContain('Restore');
    expect(rendered.fixture.nativeElement.textContent).not.toContain('Edit');
    TestBed.resetTestingModule();

    rendered = await render({
      ...baseItem,
      lifecycle_status: 'sold',
      archived_at: '2026-08-25T00:00:00Z',
      deleted_at: '2026-08-25T01:00:00Z',
      purge_after: '2026-09-24T01:00:00Z',
    });
    expect(rendered.fixture.nativeElement.textContent).toContain('recovery period has ended');
    expect(rendered.fixture.nativeElement.textContent).not.toContain('Restore');
  });

  it('uses one Remove decision flow and sends an exact mistaken-entry command', async () => {
    const deleted = {
      ...baseItem,
      deleted_at: '2026-10-30T10:05:00Z',
      purge_after: '2026-11-29T10:05:00Z',
      deletion_generation_id: '11111111-1111-4111-8111-111111111111',
    };
    const rendered = await render(baseItem, true, true, false, null, {
      softDeleteItem: vi.fn(() => of(deleted)),
    });
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);

    click(rendered.fixture, '•••');
    click(rendered.fixture, 'Remove model');
    expect(rendered.fixture.nativeElement.textContent).toContain('What happened to this model?');
    click(rendered.fixture, 'I added it by mistake');
    expect(rendered.fixture.nativeElement.textContent).toContain('30 days');
    expect(rendered.fixture.nativeElement.textContent).toContain('personal photos');
    click(rendered.fixture, 'Move to Recently Deleted');

    expect(rendered.api.softDeleteItem).toHaveBeenCalledOnce();
    expect(rendered.api.softDeleteItem).toHaveBeenCalledWith(baseItem, 'mistaken_entry');
  });

  it('moves focus through Remove steps, traps the dialog, and returns to a surviving trigger', async () => {
    const rendered = await render();

    click(rendered.fixture, '•••');
    const trigger = rendered.fixture.nativeElement.querySelector('.icon-action') as HTMLElement;
    click(rendered.fixture, 'Remove model');
    await new Promise((resolve) => setTimeout(resolve));
    expect((document.activeElement as HTMLElement).textContent?.trim()).toBe(
      'I no longer own this model',
    );

    click(rendered.fixture, 'I added it by mistake');
    await new Promise((resolve) => setTimeout(resolve));
    expect((document.activeElement as HTMLElement).textContent?.trim()).toBe(
      'Move to Recently Deleted',
    );
    click(rendered.fixture, 'Back');
    await new Promise((resolve) => setTimeout(resolve));
    expect((document.activeElement as HTMLElement).textContent?.trim()).toBe(
      'I added it by mistake',
    );

    click(rendered.fixture, 'I no longer own this model');
    await new Promise((resolve) => setTimeout(resolve));
    expect((document.activeElement as HTMLElement).textContent?.trim()).toBe('Sell');
    click(rendered.fixture, 'Back');
    await new Promise((resolve) => setTimeout(resolve));
    const dialog = rendered.fixture.nativeElement.querySelector('[role="dialog"]') as HTMLElement;
    const close = dialog.querySelector('.dialog-heading button') as HTMLButtonElement;
    const last = [...dialog.querySelectorAll('button')].at(-1) as HTMLButtonElement;
    close.focus();
    close.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Tab', shiftKey: true, bubbles: true }),
    );
    expect(document.activeElement).toBe(last);
    last.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }));
    expect(document.activeElement).toBe(close);

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    rendered.fixture.detectChanges();
    await new Promise((resolve) => setTimeout(resolve));
    expect(rendered.fixture.nativeElement.querySelector('[role="dialog"]')).toBeNull();
    expect(document.activeElement).toBe(trigger);
  });

  it('loads the authoritative timeline and links to the item owning collection', async () => {
    const { fixture, api } = await render();

    expect(api.getTimeline).toHaveBeenCalledWith('item-a');
    expect(api.listCollections).toHaveBeenCalledTimes(1);
    const collectionLink = [...fixture.nativeElement.querySelectorAll('a')].find(
      (link: HTMLAnchorElement) => link.textContent?.trim() === 'Main display cabinet',
    ) as HTMLAnchorElement;
    expect(collectionLink).not.toBeUndefined();
    expect(collectionLink.getAttribute('href')).toContain('collectionId=collection-a');
    expect(collectionLink.getAttribute('href')).toContain('section=collection');
  });

  it('renders all five authoritative source kinds in the exact returned order with rich details', async () => {
    const date = {
      start: '2026-01-01',
      end: null,
      precision: 'exact_day' as const,
      display_text: '1 January 2026',
    };
    const richAcquisition: AcquisitionRecord = {
      ...acquisitionRecord,
      date,
      notes: 'Private acquisition note',
    };
    const richPackaging: PackagingRecord = {
      ...packagingRecord,
      seller_name: 'Box seller',
      source: 'Collector fair',
      acquisition_price: '15.00',
      currency: 'EUR',
      notes: 'Packaging note',
      acquired_date: date,
    };
    const valuation: Valuation = {
      id: 'valuation-rich',
      collection_item_id: 'item-a',
      date,
      amount: '200.00',
      currency: 'USD',
      source: 'Specialist guide',
      notes: 'Valuation note',
      supersedes_valuation_id: 'valuation-old',
      voided_at: null,
      void_reason: null,
      created_at: '2026-01-02T00:00:00Z',
      is_current: true,
    };
    const disposition: Disposition = {
      id: 'disposition-rich',
      collection_item_id: 'item-a',
      kind: 'other',
      date,
      amount: null,
      currency: null,
      counterparty: 'Museum archive',
      channel: 'Private transfer',
      notes: 'Disposition note',
      prior_holding_role: 'collection',
      correction_of_id: 'disposition-old',
      voided_at: null,
      void_reason: null,
      created_at: '2026-01-02T00:00:00Z',
    };
    const customEvent: CustomEvent = {
      id: 'event-rich',
      collection_item_id: 'item-a',
      event_type: 'other',
      date,
      title: 'Collector-specific event',
      notes: 'Custom event note',
      created_at: '2026-01-02T00:00:00Z',
      updated_at: '2026-01-02T00:00:00Z',
    };
    const entries: TimelineEntry[] = [
      {
        kind: 'custom_event',
        source_id: customEvent.id,
        event_type: 'other',
        date,
        status: 'active',
        title: customEvent.title,
        notes: customEvent.notes,
        amount: null,
        currency: null,
        created_at: customEvent.created_at,
      },
      {
        kind: 'disposition',
        source_id: disposition.id,
        event_type: 'other',
        date,
        status: 'active',
        title: disposition.counterparty,
        notes: disposition.notes,
        amount: null,
        currency: null,
        created_at: disposition.created_at,
      },
      {
        kind: 'acquisition',
        source_id: richAcquisition.id,
        event_type: 'purchase',
        date,
        status: 'active',
        title: null,
        notes: richAcquisition.notes,
        amount: richAcquisition.price,
        currency: richAcquisition.currency,
        created_at: '2026-01-02T00:00:00Z',
      },
      {
        kind: 'valuation',
        source_id: valuation.id,
        event_type: 'valuation',
        date,
        status: 'active',
        title: valuation.source,
        notes: valuation.notes,
        amount: valuation.amount,
        currency: valuation.currency,
        created_at: valuation.created_at,
      },
      {
        kind: 'packaging',
        source_id: richPackaging.id,
        event_type: 'present',
        date,
        status: 'active',
        title: richPackaging.description,
        notes: richPackaging.notes,
        amount: richPackaging.acquisition_price,
        currency: richPackaging.currency,
        created_at: richPackaging.created_at,
      },
    ];
    const { fixture } = await render(baseItem, false, false, false, richAcquisition, {
      getTimeline: vi.fn(() => of(entries)),
      listPackaging: vi.fn(() => of([richPackaging])),
      listValuations: vi.fn(() => of([valuation])),
      listDispositions: vi.fn(() => of([disposition])),
      listCustomEvents: vi.fn(() => of([customEvent])),
    });

    const renderedKinds = [...fixture.nativeElement.querySelectorAll('.timeline-source')].map(
      (node: HTMLElement) => node.textContent?.trim(),
    );
    expect(renderedKinds).toEqual([
      'Collector event',
      'Disposition',
      'Acquisition',
      'Valuation',
      'Packaging',
    ]);
    const text = fixture.nativeElement.querySelector('.owner-timeline').textContent;
    expect(text).toContain('Other disposition');
    expect(text).toContain('Collector-specific event');
    expect(text).toContain('Private acquisition note');
    expect(text).toContain('Box seller');
    expect(text).toContain('15 EUR');
    expect(text).toContain('Specialist guide');
    expect(text).toContain('Corrects an earlier valuation');
    expect(text).toContain('Private transfer');
    expect(text).toContain('Corrects an earlier disposition');
  });

  it('keeps voided custom events read-only and distinguishes disposition other from event other', async () => {
    const date = {
      start: null,
      end: null,
      precision: 'unknown' as const,
      display_text: null,
    };
    const entries: TimelineEntry[] = [
      {
        kind: 'disposition',
        source_id: 'voided-disposition',
        event_type: 'other',
        date,
        status: 'voided',
        title: null,
        notes: null,
        amount: null,
        currency: null,
        created_at: '2026-01-01T00:00:00Z',
      },
      {
        kind: 'custom_event',
        source_id: 'voided-event',
        event_type: 'other',
        date,
        status: 'voided',
        title: 'Voided collector note',
        notes: 'Retained history',
        amount: null,
        currency: null,
        created_at: '2026-01-02T00:00:00Z',
      },
    ];
    const { fixture } = await render(baseItem, false, false, false, null, {
      getTimeline: vi.fn(() => of(entries)),
    });

    const rows = [...fixture.nativeElement.querySelectorAll('.owner-timeline li')] as HTMLElement[];
    expect(rows[0].textContent).toContain('Other disposition');
    expect(rows[1].textContent).toContain('Other');
    expect(rows[1].textContent).toContain('Voided collector note');
    expect(rows[1].textContent?.match(/Voided collector note/g)).toHaveLength(1);
    expect(rows[1].textContent).toContain('Voided');
    expect(rows[1].querySelectorAll('button')).toHaveLength(0);
  });

  it('renders all six disposition kinds while keeping other distinct from disposed lifecycle', async () => {
    const date = {
      start: '2026-01-01',
      end: null,
      precision: 'exact_day' as const,
      display_text: null,
    };
    const kinds = ['sale', 'exchange', 'gift', 'lost', 'disposed', 'other'] as const;
    const entries: TimelineEntry[] = kinds.map((kind, index) => ({
      kind: 'disposition',
      source_id: `disposition-${kind}`,
      event_type: kind,
      date,
      status: index === kinds.length - 1 ? 'active' : 'voided',
      title: null,
      notes: null,
      amount: null,
      currency: null,
      created_at: `2026-01-0${index + 1}T00:00:00Z`,
    }));
    const { fixture } = await render(
      { ...baseItem, lifecycle_status: 'disposed' },
      false,
      false,
      false,
      null,
      { getTimeline: vi.fn(() => of(entries)) },
    );

    const text = fixture.nativeElement.textContent;
    expect(text).toContain('Sale');
    expect(text).toContain('Exchange');
    expect(text).toContain('Gift');
    expect(text).toContain('Loss');
    expect(text).toContain('Disposed');
    expect(text).toContain('Other disposition');
    expect(fixture.nativeElement.querySelector('.state').textContent).toContain(
      'Other disposition',
    );
  });

  it('keeps currencies separate and shows the previous current Packaging after a void', async () => {
    const oldPackaging: PackagingRecord = {
      ...packagingRecord,
      id: 'packaging-old-current',
      description: 'Previous original box',
      is_current: true,
    };
    const voidedPackaging: PackagingRecord = {
      ...packagingRecord,
      id: 'packaging-voided',
      description: 'Incorrect replacement box',
      voided_at: '2026-08-28T13:00:00Z',
      void_reason: 'Entered for another item',
      is_current: false,
    };
    const valuations: Valuation[] = [
      {
        id: 'valuation-eur',
        collection_item_id: 'item-a',
        date: {
          start: '2026-01-01',
          end: null,
          precision: 'exact_day',
          display_text: null,
        },
        amount: '100.00',
        currency: 'EUR',
        source: null,
        notes: null,
        supersedes_valuation_id: null,
        voided_at: null,
        void_reason: null,
        created_at: '2026-01-01T00:00:00Z',
        is_current: true,
      },
      {
        id: 'valuation-usd',
        collection_item_id: 'item-a',
        date: {
          start: '2026-01-01',
          end: null,
          precision: 'exact_day',
          display_text: null,
        },
        amount: '120.00',
        currency: 'USD',
        source: null,
        notes: null,
        supersedes_valuation_id: null,
        voided_at: null,
        void_reason: null,
        created_at: '2026-01-01T00:00:00Z',
        is_current: true,
      },
    ];
    const entries: TimelineEntry[] = [
      ...[oldPackaging, voidedPackaging].map((record) => ({
        kind: 'packaging' as const,
        source_id: record.id,
        event_type: record.presence,
        date: record.acquired_date,
        status: record.voided_at ? ('voided' as const) : ('active' as const),
        title: record.description,
        notes: record.notes,
        amount: record.acquisition_price,
        currency: record.currency,
        created_at: record.created_at,
      })),
      ...valuations.map((record) => ({
        kind: 'valuation' as const,
        source_id: record.id,
        event_type: 'valuation',
        date: record.date,
        status: 'active' as const,
        title: record.source,
        notes: record.notes,
        amount: record.amount,
        currency: record.currency,
        created_at: record.created_at,
      })),
    ];
    const { fixture } = await render(baseItem, false, false, false, null, {
      listPackaging: vi.fn(() => of([voidedPackaging, oldPackaging])),
      listValuations: vi.fn(() => of(valuations)),
      getTimeline: vi.fn(() => of(entries)),
    });

    const currentPackagingCard = [...fixture.nativeElement.querySelectorAll('.info-card')].find(
      (card) => card.textContent?.includes('Packaging'),
    ) as HTMLElement;
    expect(currentPackagingCard.textContent).toContain('Previous original box');
    expect(fixture.nativeElement.textContent).toContain('Entered for another item');
    expect(fixture.nativeElement.textContent).toContain('100 EUR');
    expect(fixture.nativeElement.textContent).toContain('120 USD');
  });

  it('resets cancelled valuation correction, CustomEvent edit, and Disposition drafts', async () => {
    const { fixture } = await render(baseItem, true, true, true);
    const additional = fixture.nativeElement.querySelector(
      'details.item-additional',
    ) as HTMLDetailsElement;
    additional.open = true;
    fixture.detectChanges();

    const valuationEntry = [...additional.querySelectorAll('.owner-timeline li')].find((entry) =>
      entry.textContent?.includes('Valuation'),
    ) as HTMLElement;
    const valuationCorrect = [...valuationEntry.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Correct',
    ) as HTMLButtonElement;
    valuationCorrect.click();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('#dialog-title').textContent).toContain(
      'Correct valuation',
    );
    expect(history(fixture).valuationCorrectionId).toBe('valuation-a');
    history(fixture).closeDialog();
    fixture.detectChanges();

    click(fixture, '•••');
    click(fixture, 'Add valuation');
    expect(fixture.nativeElement.querySelector('#dialog-title').textContent).toContain(
      'Add valuation',
    );
    expect(history(fixture).valuationCorrectionId).toBe('');
    expect(history(fixture).valuationAmount).toBe('');
    history(fixture).closeDialog();
    fixture.detectChanges();

    const eventEdit = [...additional.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Edit',
    ) as HTMLButtonElement;
    eventEdit.click();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('#dialog-title').textContent).toContain(
      'Edit event',
    );
    expect(history(fixture).customEventEditId).toBe('event-a');
    history(fixture).closeDialog();
    fixture.detectChanges();

    click(fixture, '•••');
    click(fixture, 'Add event');
    expect(fixture.nativeElement.querySelector('#dialog-title').textContent).toContain('Add event');
    expect(history(fixture).customEventEditId).toBe('');
    expect(history(fixture).customEventTitle).toBe('');
    history(fixture).closeDialog();
    fixture.detectChanges();

    click(fixture, '•••');
    click(fixture, 'Remove model');
    click(fixture, 'I no longer own this model');
    click(fixture, 'Sell');
    history(fixture).dispositionAmount = '75.00';
    history(fixture).dispositionStart = '2026-08-28';
    history(fixture).closeDialog();
    fixture.detectChanges();

    click(fixture, '•••');
    click(fixture, 'Remove model');
    click(fixture, 'I no longer own this model');
    click(fixture, 'Exchange');
    expect(fixture.nativeElement.querySelector('#dialog-title').textContent).toContain('Exchange');
    expect(history(fixture).dispositionAmount).toBe('');
    expect(history(fixture).dispositionStart).toBe('');
  });

  it('keeps the item readable when timeline loading fails and retries authoritatively', async () => {
    const getTimeline = vi
      .fn()
      .mockReturnValueOnce(throwError(() => new Error('synthetic timeline failure')))
      .mockReturnValueOnce(of([]));
    const { fixture } = await render(baseItem, false, false, false, null, { getTimeline });

    expect(fixture.nativeElement.querySelector('.item-hero')).not.toBeNull();
    expect(fixture.nativeElement.textContent).toContain(
      'Chronological history could not be loaded.',
    );
    click(fixture, 'Retry');
    expect(getTimeline).toHaveBeenCalledTimes(2);
    expect(history(fixture).timelineError()).toBe(false);
    expect(fixture.nativeElement.textContent).toContain('No history has been recorded');
  });

  it('keeps authoritative events visible when one source-detail request fails', async () => {
    const { fixture } = await render(baseItem, false, false, true, null, {
      listValuations: vi.fn(() => throwError(() => new Error('valuation detail failure'))),
    });

    expect(fixture.nativeElement.querySelectorAll('.owner-timeline li')).toHaveLength(3);
    expect(fixture.nativeElement.textContent).toContain(
      'Some event details are temporarily unavailable.',
    );
    expect(fixture.nativeElement.textContent).toContain('125 EUR');
  });

  it('refreshes the authoritative timeline after a successful CustomEvent mutation', async () => {
    const created: CustomEvent = {
      id: 'event-created',
      collection_item_id: 'item-a',
      event_type: 'note',
      date: {
        start: '2026-08-28',
        end: null,
        precision: 'exact_day',
        display_text: null,
      },
      title: 'New note',
      notes: null,
      created_at: '2026-08-28T12:00:00Z',
      updated_at: '2026-08-28T12:00:00Z',
    };
    const getTimeline = vi.fn(() => of([]));
    const createCustomEvent = vi.fn(() => of(created));
    const { fixture } = await render(baseItem, false, false, false, null, {
      getTimeline,
      createCustomEvent,
    });
    const page = history(fixture);
    page.customEventStart = '2026-08-28';
    page.customEventTitle = 'New note';
    page.saveCustomEvent();

    expect(createCustomEvent).toHaveBeenCalledTimes(1);
    expect(getTimeline).toHaveBeenCalledTimes(2);
    expect(page.historyActionError()).toBe('');
  });
});

describe('ItemPage real router continuity', () => {
  afterEach(() => {
    sessionStorage.clear();
    TestBed.resetTestingModule();
  });

  it('clears the added notice after save and blocks a dirty departure until the collector decides', async () => {
    const api = makeApi(baseItem, false, false, false, null);
    const getItem = vi.fn((id: string, derivative?: string) =>
      of({
        ...baseItem,
        id,
        name: id === 'item-a' ? 'Route item A' : 'Route item B',
        ...(derivative ? { display_delivery_state: 'none' as const } : {}),
      }),
    );
    Object.assign(api, { getItem });
    await TestBed.configureTestingModule({
      providers: [
        provideRouter([
          {
            path: 'items/:itemId',
            component: ItemPage,
            canDeactivate: [pendingChangesGuard],
          },
          { path: 'collections', component: CollectionRouteTarget },
        ]),
        { provide: CollectionService, useValue: api },
        {
          provide: CatalogueService,
          useValue: {
            getItem: api.getCatalogueItem,
            getProvenance: api.getCatalogueItemProvenance,
            listItems: api.searchCatalogueItems,
          },
        },
        {
          provide: ExchangeService,
          useValue: {
            getOwnerState: vi.fn(() =>
              of({ offered: false, effectively_public: false, reason: 'no_offer', offer: null }),
            ),
            offer: vi.fn(),
            withdraw: vi.fn(),
            ownerErrorMessage: () => 'Exchange unavailable',
          },
        },
        {
          provide: RuntimeCapabilityService,
          useValue: { messagingExchangeEnabled: signal(false), load: () => of(false) },
        },
      ],
    }).compileComponents();
    const router = TestBed.inject(Router);
    const key = TestBed.inject(CollectionReturnContextService).createKey();
    const remainingUrl = `/items/item-a?returnContext=${key}&sample=available#collection`;
    const harness = await RouterTestingHarness.create(
      `/items/item-a?added=1&firstSuccess=1&returnContext=${key}&sample=available#collection`,
    );
    expect(harness.routeNativeElement?.querySelector('#item-title')?.textContent).toContain(
      'Route item A',
    );
    expect(harness.routeNativeElement?.querySelector('.first-success')?.textContent).toContain(
      'Model added to',
    );
    const addedPage = harness.routeDebugElement?.componentInstance as EditorHarness;
    const cleanupNavigation = firstValueFrom(
      router.events.pipe(
        filter((event) => event instanceof NavigationEnd),
        take(1),
      ),
    );
    addedPage.startEdit();
    addedPage.draft()!.name = 'Saved overview';
    addedPage.saveOverview();
    await cleanupNavigation;
    harness.detectChanges();
    expect(router.url).toBe(remainingUrl);
    expect(harness.routeNativeElement?.querySelector('.first-success')).toBeNull();
    expect(addedPage.editing()).toBe(true);
    addedPage.cancelEdit();
    harness.detectChanges();
    expect(harness.routeNativeElement?.querySelector('#item-action-trigger')).not.toBeNull();

    await harness.navigateByUrl('/items/item-b', ItemPage);
    expect(harness.routeNativeElement?.querySelector('#item-title')?.textContent).toContain(
      'Route item B',
    );
    const page = harness.routeDebugElement
      ?.componentInstance as ItemPage as unknown as EditorHarness;
    page.startEdit();
    page.draft()!.name = 'Dirty B';
    harness.detectChanges();

    const stayNavigation = TestBed.inject(Router).navigateByUrl('/collections');
    await new Promise((resolve) => setTimeout(resolve));
    harness.detectChanges();
    expect(harness.routeNativeElement?.querySelector('[role="alertdialog"]')).not.toBeNull();
    page.stayOnItem();
    expect(await stayNavigation).toBe(false);
    expect(TestBed.inject(Router).url).toBe('/items/item-b');

    const leaveNavigation = TestBed.inject(Router).navigateByUrl('/collections');
    await new Promise((resolve) => setTimeout(resolve));
    harness.detectChanges();
    page.discardUnsavedChanges();
    expect(await leaveNavigation).toBe(true);
    expect(harness.routeNativeElement?.textContent).toContain('Collection list');
  });

  it('opens the current Collection section explicitly while ordinary return restores its origin', async () => {
    let currentItem = { ...baseItem };
    const api = makeApi(currentItem, false, false, false, null);
    const listItems = vi.fn(
      (_collectionId: string, options: { role?: string; q?: string; page: number }) => {
        const matchesRole = options.role === currentItem.holding_role;
        return of({
          items: matchesRole ? [currentItem] : [],
          page: options.page,
          page_size: 24,
          total: matchesRole ? 1 : 0,
        });
      },
    );
    Object.assign(api, {
      getItem: vi.fn(() => of(currentItem)),
      listCollections: vi.fn(() => of([{ ...collectionSummary, is_default: true }])),
      listItems,
      setHoldingRole: vi.fn(() => {
        currentItem = { ...currentItem, holding_role: 'duplicate' };
        return of(currentItem);
      }),
    });
    await TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'items/:itemId', component: ItemPage },
          { path: 'collections', component: CollectionsPage },
        ]),
        { provide: CollectionService, useValue: api },
        {
          provide: CatalogueService,
          useValue: {
            getItem: api.getCatalogueItem,
            getProvenance: api.getCatalogueItemProvenance,
            listItems: api.searchCatalogueItems,
          },
        },
        {
          provide: ExchangeService,
          useValue: {
            getOwnerState: vi.fn(() =>
              of({ offered: false, effectively_public: false, reason: 'no_offer', offer: null }),
            ),
            offer: vi.fn(),
            withdraw: vi.fn(),
            ownerErrorMessage: () => 'Exchange unavailable',
          },
        },
        {
          provide: RuntimeCapabilityService,
          useValue: { messagingExchangeEnabled: signal(false), load: () => of(false) },
        },
        { provide: AuthService, useValue: { user: () => ({ id: 'collector-a' }) } },
        { provide: OnboardingService, useValue: { complete: vi.fn() } },
        { provide: NavigationScrollService, useValue: { restorePosition: vi.fn() } },
      ],
    }).compileComponents();

    const contexts = TestBed.inject(CollectionReturnContextService);
    const originKey = contexts.createKey();
    contexts.save(originKey, {
      version: 1,
      userId: 'collector-a',
      savedAt: Date.now(),
      collectionId: collectionSummary.id,
      section: 'collection',
      view: 'gallery',
      page: 1,
      pageSize: 24,
      search: 'Origin shelf',
      sortBy: 'created_at',
      sortDirection: 'desc',
      filters: {},
      tagIds: [],
      scrollY: 0,
      focusItemId: currentItem.id,
    });
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl(`/items/${currentItem.id}?returnContext=${originKey}`, ItemPage);
    const router = TestBed.inject(Router);

    (
      harness.routeNativeElement?.querySelector(
        'button[aria-label="More item actions"]',
      ) as HTMLButtonElement
    ).click();
    harness.detectChanges();
    const move = [...(harness.routeNativeElement?.querySelectorAll('button') ?? [])].find(
      (button) => button.textContent?.trim() === 'Move to duplicates',
    ) as HTMLButtonElement;
    move.click();
    harness.detectChanges();

    const collectionLink = [...(harness.routeNativeElement?.querySelectorAll('a') ?? [])].find(
      (link) => link.textContent?.trim() === collectionSummary.name,
    ) as HTMLAnchorElement;
    const explicitUrl = new URL(collectionLink.href);
    expect(explicitUrl.searchParams.get('collectionId')).toBe(collectionSummary.id);
    expect(explicitUrl.searchParams.get('section')).toBe('duplicate');
    expect(explicitUrl.searchParams.has('returnContext')).toBe(false);
    const explicitNavigation = firstValueFrom(
      router.events.pipe(
        filter((event): event is NavigationEnd => event instanceof NavigationEnd),
        take(1),
      ),
    );
    collectionLink.click();
    await explicitNavigation;
    harness.detectChanges();

    const explicitPage = harness.routeDebugElement
      ?.componentInstance as CollectionsPage as unknown as {
      section: () => string;
      appliedSearch: string;
    };
    expect(explicitPage.section()).toBe('duplicate');
    expect(explicitPage.appliedSearch).toBe('');
    expect(listItems).toHaveBeenLastCalledWith(
      collectionSummary.id,
      expect.objectContaining({ role: 'duplicate', q: '' }),
    );

    await harness.navigateByUrl(`/items/${currentItem.id}?returnContext=${originKey}`, ItemPage);
    const returnNavigation = firstValueFrom(
      router.events.pipe(
        filter((event): event is NavigationEnd => event instanceof NavigationEnd),
        take(1),
      ),
    );
    (harness.routeNativeElement?.querySelector('a.back') as HTMLAnchorElement).click();
    await returnNavigation;
    harness.detectChanges();

    const returnedPage = harness.routeDebugElement
      ?.componentInstance as CollectionsPage as unknown as {
      section: () => string;
      appliedSearch: string;
    };
    expect(returnedPage.section()).toBe('collection');
    expect(returnedPage.appliedSearch).toBe('Origin shelf');
    expect(listItems).toHaveBeenLastCalledWith(
      collectionSummary.id,
      expect.objectContaining({ role: 'collection', q: 'Origin shelf' }),
    );
  });
});
