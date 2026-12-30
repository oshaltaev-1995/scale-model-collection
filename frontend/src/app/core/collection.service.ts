import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

import type { PhotoFramePosition } from './photo-position';
import { API_BASE_URL } from './api-base-url';
import type { CataloguePrimaryImage } from './catalogue.service';
import { EMPTY_JSON_REQUEST_OPTIONS } from './json-request-options';
import type { ShareLinkCreated, ShareLinkState, ShareTarget } from './share-link.service';
import type { OwnerPublicProfile } from './public-profile.service';

export type {
  CatalogueItemPage,
  CatalogueItemProvenance,
  CatalogueItemReference,
  CataloguePrimaryImage,
} from './catalogue.service';

export type Visibility = 'private' | 'public';

export interface VisibilityState {
  visibility: Visibility;
  effectively_public: boolean;
  reason:
    | 'resource_private'
    | 'profile_missing'
    | 'profile_inactive'
    | 'account_inactive'
    | 'resource_archived'
    | 'resource_deleted'
    | 'public_eligible';
  updated_at: string;
}

export type ShowcaseImageMode = 'catalogue_only' | 'selected_photos';

export interface CollectionShowcaseState extends VisibilityState {
  image_mode: ShowcaseImageMode;
  slug: string;
  profile_handle: string | null;
  public_item_count: number;
  private_item_count: number;
  selected_photo_item_count: number;
  active_share_link_count: number;
}

export interface ItemPublicPhotosState {
  collection_id: string;
  image_mode: ShowcaseImageMode;
  effectively_public: boolean;
  selected_media_ids: string[];
  cover_media_id: string | null;
  updated_at: string;
}

export interface CollectionSummary {
  id: string;
  name: string;
  description: string | null;
  is_default: boolean;
  slug: string;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
  visibility?: 'private' | 'public';
  item_count: number;
  duplicate_count: number;
}

export function activeCollectionChoices(rows: CollectionSummary[]): CollectionSummary[] {
  return rows.filter((row) => !row.archived_at);
}

export function actualDefaultCollection(rows: CollectionSummary[]): CollectionSummary | undefined {
  return rows.find((row) => row.is_default && !row.archived_at);
}

export interface HistoricalDate {
  start: string | null;
  end: string | null;
  precision: 'exact_day' | 'month' | 'year' | 'range' | 'approximate' | 'unknown';
  display_text: string | null;
}

export type LifecycleStatus = 'owned' | 'sold' | 'exchanged' | 'gifted' | 'lost' | 'disposed';
export type HoldingRole = 'collection' | 'duplicate';
export type ItemView = 'current' | 'former' | 'archive' | 'deleted';
export type PersonalSearchView = 'all' | 'current' | 'former' | 'archive';
export type FormerLifecycle = Exclude<LifecycleStatus, 'owned'>;
export type DispositionType = 'sale' | 'exchange' | 'gift' | 'lost' | 'disposed' | 'other';
export type DeletionPurpose = 'mistaken_entry' | 'terminal_archive';
export type ItemSortKey =
  | 'name'
  | 'created_at'
  | 'manufacturer'
  | 'model_number'
  | 'production_date'
  | 'acquisition_date'
  | 'acquisition_price'
  | 'seller';
export type SortDirection = 'asc' | 'desc';
export type ConditionValue =
  'mint' | 'excellent' | 'good' | 'fair' | 'poor' | 'damaged' | 'unknown' | 'other';

export type OwnerDisplayImageContentKind =
  'personal_photo' | 'photograph' | 'prototype_illustration';

export interface OwnerDisplayImage {
  frame?: PhotoFramePosition | null;
  source: 'personal' | 'catalogue';
  media_id: string;
  content_kind: OwnerDisplayImageContentKind;
  url: string | null;
  zoom_url?: string | null;
  url_expires_at: string | null;
  media_type: string | null;
  width: number | null;
  height: number | null;
  alt_text: string;
  public_attribution: string | null;
  attribution_required: boolean;
  is_primary: boolean | null;
}

export interface OwnerPersonalMediaSummary {
  ready_count: number;
  processing_count: number;
  failed_count: number;
}

export interface OwnerImageProjection {
  display_image: OwnerDisplayImage | null;
  display_delivery_state: 'ready' | 'unavailable' | 'none';
  personal_media_state: 'ready' | 'processing' | 'failed' | 'none';
  personal_media_summary: OwnerPersonalMediaSummary;
}

export interface CatalogueChoice {
  generation_key?: string | null;
  execution_id?: string | null;
  colour_id?: string | null;
  media_id?: string | null;
}

interface ChoiceLabel {
  ru: string;
  en: string;
}

export interface CatalogueSelection extends CatalogueChoice {
  family_number?: string | null;
  generation: ChoiceLabel | null;
  period: string | null;
  execution: ChoiceLabel | null;
  colour: ChoiceLabel | null;
}

export interface ShelfDeparture {
  kind: DispositionType;
  date: HistoricalDate;
  amount: string | null;
  currency: string | null;
}
export interface CopyHistory {
  acquisition?: AcquisitionInput | null;
  packaging?: string | null;
  departure?: ShelfDeparture | null;
}
export interface LedgerEntry {
  pending_photos?: boolean;
  id: string;
  name: string;
  manufacturer: string | null;
  section: ShelfSection;
  acquisition_type: AcquisitionType | null;
  date: HistoricalDate | null;
  price: string | null;
  currency: string | null;
  departure: ShelfDeparture | null;
}
export interface CollectionItem extends OwnerImageProjection {
  copy_history?: CopyHistory;
  catalogue_factory?: string | null;
  catalogue_section_key?: string | null;
  catalogue_selection?: CatalogueSelection | null;
  id: string;
  collection_id: string;
  catalogue_item_id: string | null;
  catalogue_link_state?: 'deleted' | null;
  name: string;
  lifecycle_status: LifecycleStatus;
  holding_role: HoldingRole;
  visibility?: 'private' | 'public';
  vehicle_type: string | null;
  prototype_brand: string | null;
  prototype_model: string | null;
  model_manufacturer: string | null;
  model_number: string | null;
  issue_number: string | null;
  article_number: string | null;
  series: string | null;
  scale: string | null;
  colour: string | null;
  colour_hex: string | null;
  production_date: HistoricalDate | null;
  condition: ConditionValue | null;
  category_id: string | null;
  description: string | null;
  private_notes: string | null;
  archived_at: string | null;
  deleted_at: string | null;
  purge_after: string | null;
  deletion_generation_id: string | null;
  updated_at: string;
  primary_media_id: string | null;
  primary_thumbnail_url: string | null;
  primary_thumbnail_expires_at: string | null;
  collection_name?: string | null;
}

export type CatalogueMatchStrength = 'strong' | 'possible' | 'weak';
export type CatalogueMatchReason =
  | 'exact_saratov_number'
  | 'manufacturer_match'
  | 'manufacturer_history_match'
  | 'exact_model_name'
  | 'prototype_model_match'
  | 'alias_match'
  | 'scale_match'
  | 'series_match'
  | 'brand_match'
  | 'issue_number_match'
  | 'exact_series_issue'
  | 'article_match'
  | 'article_reused';

export interface CatalogueMatchItem {
  id: string;
  manufacturer: string;
  brand: string | null;
  series: string | null;
  scale: string | null;
  name: string;
  article_number: string | null;
  issue_number: string | null;
  prototype_model: string | null;
  colour_name: string | null;
  release_date: string | null;
  primary_image?: CataloguePrimaryImage | null;
}

export interface CatalogueMatchSuggestion {
  catalogue_item: CatalogueMatchItem;
  strength: CatalogueMatchStrength;
  ambiguous: boolean;
  reasons: CatalogueMatchReason[];
}

export interface CatalogueMatchResponse {
  state: 'unlinked' | 'linked' | 'archived';
  suggestions: CatalogueMatchSuggestion[];
}

export type PhotoType =
  | 'general'
  | 'front'
  | 'rear'
  | 'side'
  | 'bottom'
  | 'interior'
  | 'packaging'
  | 'marking'
  | 'defect'
  | 'other';

export interface MediaDerivative {
  kind: 'thumbnail' | 'gallery' | 'detail';
  media_type: string;
  byte_size: number;
  width: number;
  height: number;
  url: string;
  url_expires_at: string;
}

export interface ItemMedia {
  frame?: PhotoFramePosition | null;
  id: string;
  collection_item_id: string;
  original_filename: string;
  declared_media_type: string;
  detected_media_type: string | null;
  byte_size: number | null;
  width: number | null;
  height: number | null;
  processing_status: 'awaiting_upload' | 'quarantined' | 'processing' | 'ready' | 'failed';
  error_code: string | null;
  photo_type: PhotoType | null;
  sort_order: number;
  is_primary: boolean;
  upload_expires_at: string;
  derivatives: MediaDerivative[];
}

export interface UploadIntent {
  media: ItemMedia;
  upload: {
    url: string;
    fields: Record<string, string>;
    expires_at: string;
    maximum_bytes: number;
  };
}

export type ShelfSection = 'collection' | 'duplicates' | 'archive';

export type ShelfView = ShelfSection | 'trash';
export interface ShelfFilters {
  missingManufacturer?: boolean;
  q: string;
  manufacturer: string;
  sort: 'catalogue' | 'title' | 'article';
}
export interface ShelfPageResult {
  has_missing_manufacturer?: boolean;
  items: ShelfCard[];
  total: number;
  manufacturers?: string[];
  /** Counts after text search, before filtering by maker or paging. Empty key = no maker. */
  manufacturer_counts?: Record<string, number>;
}
export interface ShelfCard {
  recovery?: { deleted_at: string; purge_after: string; deletion_generation_id: string | null };
  catalogue_section_key?: string | null;
  catalogue_selection?: CatalogueSelection | null;
  id: string;
  catalogue_item_id: string | null;
  name: string;
  manufacturer: string | null;
  manufacturer_id: string | null;
  scale: string | null;
  issue_number: string | null;
  model_number: string | null;
  colour: string | null;
  display_image: OwnerDisplayImage | null;
}

export interface ItemPage {
  items: CollectionItem[];
  page: number;
  page_size: number;
  total: number;
  collection_count?: number;
  duplicate_count?: number;
}

export interface TagSummary {
  id: string;
  name: string;
}

export interface TagResponse extends TagSummary {
  created_at: string;
  updated_at: string;
  usage_count: number;
}

export interface ItemTagSetWrite {
  tag_ids: string[];
}

export interface Category {
  id: string;
  collection_id: string;
  name: string;
  sort_order: number;
  is_active: boolean;
  collection_name?: string;
}

export interface ItemNavigatorInput {
  role?: HoldingRole;
  view?: ItemView;
  lifecycle?: LifecycleStatus;
  disposition_type?: DispositionType;
  has_valuation?: boolean;
  q?: string;
  sort_by?: ItemSortKey;
  sort_direction?: SortDirection;
  condition?: string;
  manufacturer?: string;
  brand?: string;
  series?: string;
  scale?: string;
  vehicle_type?: string;
  category_id?: string;
  tag_ids?: string[];
  acquired_from?: string;
  acquired_to?: string;
  produced_from?: string;
  produced_to?: string;
  acquisition_date_state?: 'known' | 'unknown' | 'missing';
  production_date_state?: 'known' | 'unknown' | 'missing';
  model_number_exact?: string;
  issue_number_exact?: string;
  seller?: string;
  seller_state?: 'present' | 'missing';
  price_min?: string;
  price_max?: string;
  price_currency?: string;
  price_state?: 'present' | 'missing';
  acquisition_state?: 'present' | 'missing';
  page?: number;
  page_size?: number;
}

export interface CharacteristicDefinition {
  id: string;
  collection_id: string;
  name: string;
  value_type: 'text' | 'number' | 'boolean' | 'date' | 'select' | 'multi_select';
  options: string[] | null;
  sort_order: number;
  is_active: boolean;
}

export interface CharacteristicValue {
  definition_id: string;
  value: unknown;
}

export interface AcquisitionRecord {
  id: string;
  collection_item_id: string;
  acquisition_type: 'purchase' | 'gift' | 'exchange' | 'inheritance' | 'other';
  date: HistoricalDate | null;
  seller_name: string | null;
  source: string | null;
  price: string | null;
  currency: string | null;
  notes: string | null;
}

export type AcquisitionType = AcquisitionRecord['acquisition_type'];

export interface AcquisitionInput {
  acquisition_type: AcquisitionType;
  date: HistoricalDate | null;
  seller_name: string | null;
  source: string | null;
  price: string | null;
  currency: string | null;
  notes: string | null;
}

export interface PackagingRecord {
  id: string;
  collection_item_id: string;
  presence: 'present' | 'none' | 'unknown';
  kind: 'original' | 'replacement' | 'unknown';
  condition: 'normal' | 'damaged' | 'unknown';
  description: string | null;
  acquired_date: HistoricalDate | null;
  seller_name: string | null;
  source: string | null;
  acquisition_price: string | null;
  currency: string | null;
  notes: string | null;
  voided_at: string | null;
  void_reason: string | null;
  created_at: string;
  updated_at: string;
  is_current: boolean;
}

export interface PackagingInput {
  presence: PackagingRecord['presence'];
  kind: PackagingRecord['kind'];
  condition: PackagingRecord['condition'];
  description: string | null;
  acquired_date: HistoricalDate | null;
  seller_name: string | null;
  source: string | null;
  acquisition_price: string | null;
  currency: string | null;
  notes: string | null;
}

export type ItemUpdateInput = Pick<
  CollectionItem,
  | 'name'
  | 'vehicle_type'
  | 'prototype_brand'
  | 'prototype_model'
  | 'model_manufacturer'
  | 'model_number'
  | 'issue_number'
  | 'article_number'
  | 'series'
  | 'scale'
  | 'colour'
  | 'colour_hex'
  | 'production_date'
  | 'condition'
  | 'category_id'
  | 'description'
  | 'private_notes'
>;

export interface Valuation {
  id: string;
  collection_item_id: string;
  date: HistoricalDate;
  amount: string;
  currency: string;
  source: string | null;
  notes: string | null;
  supersedes_valuation_id: string | null;
  voided_at: string | null;
  void_reason: string | null;
  created_at: string;
  is_current: boolean;
}

export interface Disposition {
  id: string;
  collection_item_id: string;
  kind: 'sale' | 'exchange' | 'gift' | 'lost' | 'disposed' | 'other';
  date: HistoricalDate;
  amount: string | null;
  currency: string | null;
  counterparty: string | null;
  channel: string | null;
  notes: string | null;
  prior_holding_role: 'collection' | 'duplicate';
  correction_of_id: string | null;
  voided_at: string | null;
  void_reason: string | null;
  created_at: string;
}

export interface CustomEvent {
  id: string;
  collection_item_id: string;
  event_type:
    'restoration' | 'repair' | 'defect' | 'replaced_part' | 'provenance' | 'note' | 'other';
  date: HistoricalDate;
  title: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface TimelineEntry {
  kind: 'acquisition' | 'packaging' | 'valuation' | 'disposition' | 'custom_event';
  source_id: string;
  event_type: string;
  date: HistoricalDate | null;
  status: 'active' | 'voided' | 'superseded';
  title: string | null;
  notes: string | null;
  amount: string | null;
  currency: string | null;
  created_at: string;
}

export type WishlistPriority = 'low' | 'normal' | 'high';
export type WishlistState = 'active' | 'fulfilled' | 'dismissed';

export interface WishlistItem {
  id: string;
  name: string;
  manufacturer: string | null;
  model_number: string | null;
  article_number: string | null;
  series: string | null;
  scale: string | null;
  desired_variant: string | null;
  desired_condition: string | null;
  maximum_price: string | null;
  currency: string | null;
  priority: WishlistPriority;
  notes: string | null;
  target_collection_id: string | null;
  catalogue_item_id: string | null;
  catalogue_display_name?: string | null;
  catalogue_manufacturer?: string | null;
  catalogue_series?: string | null;
  catalogue_preview?: {
    issue_number: string | null;
    image: CataloguePrimaryImage | null;
    series_name?: string | null;
  } | null;
  state: WishlistState;
  fulfilled_at: string | null;
  fulfilled_collection_item_id: string | null;
  dismissed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface WishlistPageResult {
  items: WishlistItem[];
  page: number;
  page_size: number;
  total: number;
}

export interface WishlistConversion {
  wishlist: WishlistItem;
  collection_item: CollectionItem;
  already_fulfilled: boolean;
}

export interface PersonalSearchResult extends OwnerImageProjection {
  id: string;
  collection_id: string;
  catalogue_item_id: string | null;
  collection_name: string;
  name: string;
  model_manufacturer: string | null;
  model_number: string | null;
  article_number: string | null;
  scale: string | null;
  holding_role: 'collection' | 'duplicate';
  lifecycle_status: LifecycleStatus;
  archived_at: string | null;
  primary_thumbnail_url: string | null;
  primary_thumbnail_expires_at: string | null;
}

export interface PersonalSearchPage {
  items: PersonalSearchResult[];
  page: number;
  page_size: number;
  total: number;
}

@Injectable({ providedIn: 'root' })
export class CollectionService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);

  listCollections(): Observable<CollectionSummary[]> {
    return this.http.get<CollectionSummary[]>(`${this.apiBase}/collections`);
  }

  getOwnPublicProfile(): Observable<OwnerPublicProfile> {
    return this.http.get<OwnerPublicProfile>(`${this.apiBase}/public-profile`);
  }

  getShareLinkState(target: ShareTarget, id: string): Observable<ShareLinkState> {
    return this.http.get<ShareLinkState>(`${this.apiBase}/share-links/${target}/${id}`);
  }

  createShareLink(target: ShareTarget, id: string): Observable<ShareLinkCreated> {
    return this.http.post<ShareLinkCreated>(`${this.apiBase}/share-links/${target}/${id}`, {});
  }

  revokeShareLink(
    target: ShareTarget,
    id: string,
    expectedUpdatedAt: string,
  ): Observable<ShareLinkState> {
    return this.http.post<ShareLinkState>(`${this.apiBase}/share-links/${target}/${id}/revoke`, {
      expected_updated_at: expectedUpdatedAt,
    });
  }

  regenerateShareLink(
    target: ShareTarget,
    id: string,
    expectedUpdatedAt: string,
  ): Observable<ShareLinkCreated> {
    return this.http.post<ShareLinkCreated>(
      `${this.apiBase}/share-links/${target}/${id}/regenerate`,
      { expected_updated_at: expectedUpdatedAt },
    );
  }

  getCollectionVisibility(collectionId: string): Observable<VisibilityState> {
    return this.http.get<VisibilityState>(`${this.apiBase}/privacy/collections/${collectionId}`);
  }

  setCollectionVisibility(
    collectionId: string,
    visibility: Visibility,
    expectedUpdatedAt: string,
  ): Observable<VisibilityState> {
    return this.http.put<VisibilityState>(`${this.apiBase}/privacy/collections/${collectionId}`, {
      visibility,
      expected_updated_at: expectedUpdatedAt,
    });
  }

  getCollectionShowcase(collectionId: string): Observable<CollectionShowcaseState> {
    return this.http.get<CollectionShowcaseState>(
      `${this.apiBase}/privacy/collections/${collectionId}/showcase`,
    );
  }

  setCollectionShowcase(
    collectionId: string,
    visibility: Visibility,
    imageMode: ShowcaseImageMode,
    expectedUpdatedAt: string,
  ): Observable<VisibilityState> {
    return this.http.put<VisibilityState>(`${this.apiBase}/privacy/collections/${collectionId}`, {
      visibility,
      image_mode: imageMode,
      expected_updated_at: expectedUpdatedAt,
    });
  }

  getItemPublicPhotos(itemId: string): Observable<ItemPublicPhotosState> {
    return this.http.get<ItemPublicPhotosState>(
      `${this.apiBase}/privacy/items/${itemId}/public-photos`,
    );
  }

  setItemPublicPhotos(
    itemId: string,
    state: ItemPublicPhotosState,
    selectedMediaIds: string[],
    coverMediaId: string | null,
  ): Observable<ItemPublicPhotosState> {
    return this.http.put<ItemPublicPhotosState>(
      `${this.apiBase}/privacy/items/${itemId}/public-photos`,
      {
        collection_id: state.collection_id,
        selected_media_ids: selectedMediaIds,
        cover_media_id: coverMediaId,
        expected_updated_at: state.updated_at,
      },
    );
  }

  getItemVisibility(itemId: string): Observable<VisibilityState> {
    return this.http.get<VisibilityState>(`${this.apiBase}/privacy/items/${itemId}`);
  }

  setItemVisibility(
    itemId: string,
    visibility: Visibility,
    expectedUpdatedAt: string,
  ): Observable<VisibilityState> {
    return this.http.put<VisibilityState>(`${this.apiBase}/privacy/items/${itemId}`, {
      visibility,
      expected_updated_at: expectedUpdatedAt,
    });
  }

  createCollection(name: string, description?: string): Observable<CollectionSummary> {
    return this.http.post<CollectionSummary>(`${this.apiBase}/collections`, {
      name,
      description: description || null,
    });
  }

  updateCollection(
    id: string,
    input: { name?: string; description?: string | null },
  ): Observable<CollectionSummary> {
    return this.http.patch<CollectionSummary>(`${this.apiBase}/collections/${id}`, input);
  }

  setDefault(id: string): Observable<CollectionSummary> {
    return this.http.post<CollectionSummary>(`${this.apiBase}/collections/${id}/default`, {});
  }

  archiveCollection(id: string): Observable<CollectionSummary> {
    return this.http.post<CollectionSummary>(`${this.apiBase}/collections/${id}/archive`, {});
  }

  restoreCollection(id: string): Observable<CollectionSummary> {
    return this.http.post<CollectionSummary>(`${this.apiBase}/collections/${id}/restore`, {});
  }

  deleteCollection(id: string): Observable<void> {
    return this.http.delete<void>(`${this.apiBase}/collections/${id}`, EMPTY_JSON_REQUEST_OPTIONS);
  }

  listItems(collectionId: string, input: ItemNavigatorInput): Observable<ItemPage> {
    let params = new HttpParams();
    for (const [key, value] of Object.entries(input)) {
      if (key === 'tag_ids' && Array.isArray(value)) {
        for (const tagId of value) params = params.append('tag_ids', tagId);
        continue;
      }
      if (value !== undefined && value !== '') {
        params = params.set(key, String(value));
      }
    }
    return this.http.get<ItemPage>(`${this.apiBase}/collections/${collectionId}/items`, {
      params,
    });
  }

  listScopedItems(
    scope: 'selected' | 'all',
    collectionIds: string[],
    input: ItemNavigatorInput,
  ): Observable<ItemPage> {
    let params = new HttpParams().set('scope', scope);
    for (const collectionId of [...new Set(collectionIds)].sort()) {
      params = params.append('collection_id', collectionId);
    }
    for (const [key, value] of Object.entries(input)) {
      if (key === 'tag_ids' && Array.isArray(value)) {
        for (const tagId of value) params = params.append('tag_ids', tagId);
        continue;
      }
      if (value !== undefined && value !== '') params = params.set(key, String(value));
    }
    return this.http.get<ItemPage>(`${this.apiBase}/search/items`, { params });
  }

  shelf(
    page: number,
    pageSize: number,
    section: ShelfView = 'collection',
    filters?: ShelfFilters,
    includeManufacturers = false,
  ): Observable<ShelfPageResult> {
    let params = new HttpParams()
      .set('page', page)
      .set('page_size', pageSize)
      .set('section', section);
    if (filters?.q) params = params.set('q', filters.q);
    if (filters?.missingManufacturer) params = params.set('missing_manufacturer', true);
    else if (filters?.manufacturer) params = params.set('manufacturer', filters.manufacturer);
    if (filters && filters.sort !== 'catalogue') params = params.set('sort', filters.sort);
    if (includeManufacturers) params = params.set('include_manufacturers', true);
    return this.http.get<ShelfPageResult>(`${this.apiBase}/search/shelf`, { params });
  }

  shelfHistory() {
    return this.http.get<LedgerEntry[]>(this.apiBase + '/search/shelf/history');
  }

  transferShelfItem(
    row: CollectionItem,
    target: ShelfSection,
    departure?: ShelfDeparture | null,
  ): Observable<CollectionItem> {
    return this.http.post<CollectionItem>(`${this.apiBase}/items/${row.id}/shelf`, {
      target,
      expected_updated_at: row.updated_at,
      departure,
      undo_disposition: row.lifecycle_status !== 'owned',
    });
  }

  createPersonalModel(
    collectionId: string,
    fields: Partial<ItemUpdateInput> & {
      name: string;
      catalogue_item_id?: string;
      catalogue_selection?: CatalogueChoice;
      shelf_section?: ShelfSection;
      copy_history?: CopyHistory;
    },
    clientRequestId?: string,
  ): Observable<CollectionItem> {
    return this.http.post<CollectionItem>(
      `${this.apiBase}/collections/${collectionId}/items`,
      clientRequestId ? { ...fields, client_request_id: clientRequestId } : fields,
    );
  }

  createItem(
    collectionId: string,
    name: string,
    catalogueItemId?: string,
  ): Observable<CollectionItem> {
    return this.http.post<CollectionItem>(`${this.apiBase}/collections/${collectionId}/items`, {
      name,
      ...(catalogueItemId ? { catalogue_item_id: catalogueItemId } : {}),
    });
  }

  getItem(id: string, imageKind: 'thumbnail' | 'detail' = 'detail'): Observable<CollectionItem> {
    return this.http.get<CollectionItem>(`${this.apiBase}/items/${id}`, {
      params: { image_kind: imageKind },
    });
  }

  setCatalogueLink(id: string, catalogueItemId: string | null): Observable<CollectionItem> {
    return this.http.put<CollectionItem>(`${this.apiBase}/items/${id}/catalogue-link`, {
      catalogue_item_id: catalogueItemId,
    });
  }

  getCatalogueSuggestions(id: string): Observable<CatalogueMatchResponse> {
    return this.http.get<CatalogueMatchResponse>(
      `${this.apiBase}/items/${id}/catalogue-suggestions`,
    );
  }

  dismissCatalogueSuggestion(id: string, catalogueItemId: string): Observable<void> {
    return this.http.put<void>(
      `${this.apiBase}/items/${id}/catalogue-suggestions/${catalogueItemId}/dismiss`,
      {},
    );
  }

  listTags(): Observable<TagResponse[]> {
    return this.http.get<TagResponse[]>(`${this.apiBase}/tags`);
  }

  createTag(name: string): Observable<TagResponse> {
    return this.http.post<TagResponse>(`${this.apiBase}/tags`, { name });
  }

  renameTag(id: string, name: string): Observable<TagResponse> {
    return this.http.patch<TagResponse>(`${this.apiBase}/tags/${id}`, { name });
  }

  deleteTag(id: string): Observable<void> {
    return this.http.delete<void>(`${this.apiBase}/tags/${id}`, EMPTY_JSON_REQUEST_OPTIONS);
  }

  listItemTags(itemId: string): Observable<TagSummary[]> {
    return this.http.get<TagSummary[]>(`${this.apiBase}/items/${itemId}/tags`);
  }

  replaceItemTags(itemId: string, input: ItemTagSetWrite): Observable<TagSummary[]> {
    return this.http.put<TagSummary[]>(`${this.apiBase}/items/${itemId}/tags`, input);
  }

  updateItem(
    id: string,
    input: Partial<CollectionItem>,
    expectedUpdatedAt?: string,
  ): Observable<CollectionItem> {
    const allowed = [
      'name',
      'vehicle_type',
      'prototype_brand',
      'prototype_model',
      'model_manufacturer',
      'model_number',
      'issue_number',
      'article_number',
      'series',
      'scale',
      'colour',
      'colour_hex',
      'production_date',
      'condition',
      'category_id',
      'description',
      'private_notes',
    ] as const;
    const safe: Partial<ItemUpdateInput> & {
      copy_history?: CopyHistory;
      expected_updated_at?: string;
    } = {};
    if (expectedUpdatedAt) safe.expected_updated_at = expectedUpdatedAt;
    if (input.copy_history) safe.copy_history = input.copy_history;
    for (const key of allowed) {
      if (key in input) safe[key] = input[key] as never;
    }
    return this.http.patch<CollectionItem>(`${this.apiBase}/items/${id}`, safe);
  }

  setHoldingRole(id: string, role: 'collection' | 'duplicate'): Observable<CollectionItem> {
    return this.http.post<CollectionItem>(`${this.apiBase}/items/${id}/holding-role`, {
      holding_role: role,
    });
  }

  listCategories(collectionId: string): Observable<Category[]> {
    return this.http.get<Category[]>(`${this.apiBase}/collections/${collectionId}/categories`);
  }

  listScopeCategories(scope: 'selected' | 'all', collectionIds: string[]): Observable<Category[]> {
    let params = new HttpParams().set('scope', scope);
    for (const collectionId of [...new Set(collectionIds)].sort()) {
      params = params.append('collection_id', collectionId);
    }
    return this.http.get<Category[]>(`${this.apiBase}/collection-categories`, { params });
  }

  createCategory(collectionId: string, name: string): Observable<Category> {
    return this.http.post<Category>(`${this.apiBase}/collections/${collectionId}/categories`, {
      name,
      sort_order: 0,
    });
  }

  updateCategory(
    collectionId: string,
    categoryId: string,
    input: Partial<Pick<Category, 'name' | 'sort_order' | 'is_active'>>,
  ): Observable<Category> {
    return this.http.patch<Category>(
      `${this.apiBase}/collections/${collectionId}/categories/${categoryId}`,
      input,
    );
  }

  listDefinitions(collectionId: string): Observable<CharacteristicDefinition[]> {
    return this.http.get<CharacteristicDefinition[]>(
      `${this.apiBase}/collections/${collectionId}/characteristics`,
    );
  }

  createDefinition(
    collectionId: string,
    input: {
      name: string;
      value_type: CharacteristicDefinition['value_type'];
      options: string[] | null;
    },
  ): Observable<CharacteristicDefinition> {
    return this.http.post<CharacteristicDefinition>(
      `${this.apiBase}/collections/${collectionId}/characteristics`,
      { ...input, sort_order: 0 },
    );
  }

  updateDefinition(
    collectionId: string,
    definitionId: string,
    input: Partial<Pick<CharacteristicDefinition, 'name' | 'options' | 'sort_order' | 'is_active'>>,
  ): Observable<CharacteristicDefinition> {
    return this.http.patch<CharacteristicDefinition>(
      `${this.apiBase}/collections/${collectionId}/characteristics/${definitionId}`,
      input,
    );
  }

  getValues(itemId: string): Observable<CharacteristicValue[]> {
    return this.http.get<CharacteristicValue[]>(`${this.apiBase}/items/${itemId}/characteristics`);
  }

  putValues(itemId: string, values: CharacteristicValue[]): Observable<CharacteristicValue[]> {
    return this.http.put<CharacteristicValue[]>(`${this.apiBase}/items/${itemId}/characteristics`, {
      values,
    });
  }

  putAcquisition(itemId: string, input: AcquisitionInput): Observable<AcquisitionRecord> {
    return this.http.put<AcquisitionRecord>(`${this.apiBase}/items/${itemId}/acquisition`, input);
  }

  getAcquisition(itemId: string): Observable<AcquisitionRecord | null> {
    return this.http.get<AcquisitionRecord | null>(`${this.apiBase}/items/${itemId}/acquisition`);
  }

  createPackaging(itemId: string, input: PackagingInput): Observable<PackagingRecord> {
    return this.http.post<PackagingRecord>(`${this.apiBase}/items/${itemId}/packaging`, input);
  }

  listPackaging(itemId: string): Observable<PackagingRecord[]> {
    return this.http.get<PackagingRecord[]>(`${this.apiBase}/items/${itemId}/packaging`);
  }

  getCurrentPackaging(itemId: string): Observable<PackagingRecord | null> {
    return this.http.get<PackagingRecord | null>(
      `${this.apiBase}/items/${itemId}/packaging/current`,
    );
  }

  correctPackaging(
    itemId: string,
    packagingId: string,
    input: PackagingInput,
  ): Observable<PackagingRecord> {
    return this.http.patch<PackagingRecord>(
      `${this.apiBase}/items/${itemId}/packaging/${packagingId}`,
      input,
    );
  }

  voidPackaging(itemId: string, packagingId: string, reason: string): Observable<PackagingRecord> {
    return this.http.post<PackagingRecord>(
      `${this.apiBase}/items/${itemId}/packaging/${packagingId}/void`,
      { reason, confirmed: true },
    );
  }

  listValuations(itemId: string): Observable<Valuation[]> {
    return this.http.get<Valuation[]>(`${this.apiBase}/items/${itemId}/valuations`);
  }

  addValuation(itemId: string, input: Record<string, unknown>): Observable<Valuation> {
    return this.http.post<Valuation>(`${this.apiBase}/items/${itemId}/valuations`, input);
  }

  correctValuation(
    itemId: string,
    valuationId: string,
    input: Record<string, unknown>,
  ): Observable<Valuation> {
    return this.http.post<Valuation>(
      `${this.apiBase}/items/${itemId}/valuations/${valuationId}/correct`,
      input,
    );
  }

  voidValuation(itemId: string, valuationId: string, reason: string): Observable<Valuation> {
    return this.http.post<Valuation>(
      `${this.apiBase}/items/${itemId}/valuations/${valuationId}/void`,
      { reason, confirmed: true },
    );
  }

  listDispositions(itemId: string): Observable<Disposition[]> {
    return this.http.get<Disposition[]>(`${this.apiBase}/items/${itemId}/dispositions`);
  }

  disposeItem(itemId: string, input: Record<string, unknown>): Observable<Disposition> {
    return this.http.post<Disposition>(`${this.apiBase}/items/${itemId}/disposition`, {
      ...input,
      confirmed: true,
    });
  }

  voidDisposition(itemId: string, dispositionId: string, reason: string): Observable<Disposition> {
    return this.http.post<Disposition>(
      `${this.apiBase}/items/${itemId}/dispositions/${dispositionId}/void`,
      { reason, confirmed: true },
    );
  }

  archiveItem(itemId: string): Observable<CollectionItem> {
    return this.http.post<CollectionItem>(`${this.apiBase}/items/${itemId}/archive`, {
      confirmed: true,
    });
  }

  unarchiveItem(itemId: string): Observable<CollectionItem> {
    return this.http.post<CollectionItem>(`${this.apiBase}/items/${itemId}/unarchive`, {});
  }

  softDeleteItem(item: CollectionItem, purpose: DeletionPurpose): Observable<CollectionItem> {
    return this.http.post<CollectionItem>(`${this.apiBase}/items/${item.id}/soft-delete`, {
      confirmed: true,
      purpose,
      deletion_generation_id: globalThis.crypto.randomUUID(),
      expected_previous_deletion_generation_id: item.deletion_generation_id,
      expected_item_updated_at: item.updated_at,
    });
  }

  purgeItem(
    item: Pick<CollectionItem, 'id' | 'deleted_at' | 'deletion_generation_id'>,
  ): Observable<void> {
    return this.http.post<void>(`${this.apiBase}/items/${item.id}/purge`, {
      confirmed: true,
      deletion_generation_id: item.deletion_generation_id,
      expected_deleted_at: item.deleted_at,
    });
  }

  restoreItem(
    item: Pick<CollectionItem, 'id' | 'deleted_at' | 'deletion_generation_id'>,
  ): Observable<CollectionItem> {
    return this.http.post<CollectionItem>(`${this.apiBase}/items/${item.id}/restore`, {
      confirmed: true,
      deletion_generation_id: item.deletion_generation_id,
      expected_deleted_at: item.deleted_at,
    });
  }

  listCustomEvents(itemId: string): Observable<CustomEvent[]> {
    return this.http.get<CustomEvent[]>(`${this.apiBase}/items/${itemId}/custom-events`);
  }

  createCustomEvent(itemId: string, input: Record<string, unknown>): Observable<CustomEvent> {
    return this.http.post<CustomEvent>(`${this.apiBase}/items/${itemId}/custom-events`, input);
  }

  updateCustomEvent(
    itemId: string,
    eventId: string,
    input: Record<string, unknown>,
  ): Observable<CustomEvent> {
    return this.http.patch<CustomEvent>(
      `${this.apiBase}/items/${itemId}/custom-events/${eventId}`,
      input,
    );
  }

  deleteCustomEvent(itemId: string, eventId: string): Observable<void> {
    return this.http.delete<void>(
      `${this.apiBase}/items/${itemId}/custom-events/${eventId}`,
      EMPTY_JSON_REQUEST_OPTIONS,
    );
  }

  getTimeline(itemId: string): Observable<TimelineEntry[]> {
    return this.http.get<TimelineEntry[]>(`${this.apiBase}/items/${itemId}/timeline`);
  }

  listMedia(itemId: string): Observable<ItemMedia[]> {
    return this.http.get<ItemMedia[]>(`${this.apiBase}/items/${itemId}/media`);
  }

  createUploadIntent(
    itemId: string,
    filename: string,
    mediaType: string,
    photoType: PhotoType | null = null,
    replacesMediaId?: string,
    clientRequestId?: string,
  ): Observable<UploadIntent> {
    return this.http.post<UploadIntent>(`${this.apiBase}/items/${itemId}/media/upload-intent`, {
      filename,
      media_type: mediaType,
      photo_type: photoType,
      ...(replacesMediaId ? { replaces_media_id: replacesMediaId } : {}),
      ...(clientRequestId ? { client_request_id: clientRequestId } : {}),
    });
  }

  finalizeUpload(mediaId: string): Observable<ItemMedia> {
    return this.http.post<ItemMedia>(`${this.apiBase}/media/${mediaId}/finalize`, {});
  }

  getMediaReadGrant(
    mediaId: string,
    kind: 'thumbnail' | 'gallery' | 'detail' = 'detail',
  ): Observable<{ media_id: string; kind: string; url: string; expires_at: string }> {
    return this.http.get<{ media_id: string; kind: string; url: string; expires_at: string }>(
      `${this.apiBase}/media/${mediaId}/read-grant`,
      { params: { kind } },
    );
  }

  setMediaFrame(mediaId: string, frame: PhotoFramePosition): Observable<ItemMedia> {
    return this.http.patch<ItemMedia>(`${this.apiBase}/media/${mediaId}/frame`, frame);
  }

  setPrimaryMedia(mediaId: string): Observable<ItemMedia> {
    return this.http.post<ItemMedia>(`${this.apiBase}/media/${mediaId}/primary`, {});
  }

  reorderMedia(itemId: string, mediaIds: string[]): Observable<ItemMedia[]> {
    return this.http.post<ItemMedia[]>(`${this.apiBase}/items/${itemId}/media/reorder`, {
      media_ids: mediaIds,
    });
  }

  updateMediaType(mediaId: string, photoType: PhotoType | null): Observable<ItemMedia> {
    return this.http.patch<ItemMedia>(`${this.apiBase}/media/${mediaId}/type`, {
      photo_type: photoType,
    });
  }

  deleteMedia(mediaId: string): Observable<void> {
    return this.http.delete<void>(`${this.apiBase}/media/${mediaId}`, {
      body: {},
      headers: { 'Content-Type': 'application/json' },
    });
  }

  listWishlist(input: {
    state: WishlistState;
    catalogue_only?: boolean;
    q?: string;
    priority?: WishlistPriority;
    target_collection_id?: string;
    scale?: string;
    page?: number;
    page_size?: number;
  }): Observable<WishlistPageResult> {
    let params = new HttpParams();
    for (const [key, value] of Object.entries(input)) {
      if (value !== undefined && value !== '') params = params.set(key, String(value));
    }
    return this.http.get<WishlistPageResult>(`${this.apiBase}/wishlist`, { params });
  }

  createWishlist(input: Record<string, unknown>): Observable<WishlistItem> {
    return this.http.post<WishlistItem>(`${this.apiBase}/wishlist`, input);
  }

  addCatalogueWishlist(
    catalogueItemId: string,
    input: Record<string, unknown> = {},
  ): Observable<WishlistItem> {
    return this.http.put<WishlistItem>(
      `${this.apiBase}/wishlist/catalogue/${encodeURIComponent(catalogueItemId)}`,
      input,
    );
  }

  updateWishlist(id: string, input: Record<string, unknown>): Observable<WishlistItem> {
    return this.http.patch<WishlistItem>(`${this.apiBase}/wishlist/${id}`, input);
  }

  dismissWishlist(id: string): Observable<WishlistItem> {
    return this.http.post<WishlistItem>(`${this.apiBase}/wishlist/${id}/dismiss`, {});
  }

  reactivateWishlist(id: string): Observable<WishlistItem> {
    return this.http.post<WishlistItem>(`${this.apiBase}/wishlist/${id}/reactivate`, {});
  }

  deleteWishlist(id: string): Observable<void> {
    return this.http.delete<void>(`${this.apiBase}/wishlist/${id}`, EMPTY_JSON_REQUEST_OPTIONS);
  }

  convertWishlist(id: string, input: Record<string, unknown>): Observable<WishlistConversion> {
    return this.http.post<WishlistConversion>(`${this.apiBase}/wishlist/${id}/convert`, input);
  }

  personalSearch(input: {
    q?: string;
    view?: PersonalSearchView;
    role?: HoldingRole;
    tag_ids?: string[];
    page?: number;
    page_size?: number;
    sort?: 'updated' | 'created';
  }): Observable<PersonalSearchPage> {
    let params = new HttpParams();
    for (const [key, value] of Object.entries(input)) {
      if (key === 'tag_ids' && Array.isArray(value)) {
        for (const tagId of value) params = params.append('tag_ids', tagId);
        continue;
      }
      if (value !== undefined && value !== '') params = params.set(key, String(value));
    }
    return this.http.get<PersonalSearchPage>(`${this.apiBase}/search/items`, { params });
  }
}
