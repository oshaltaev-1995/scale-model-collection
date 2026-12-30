import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { map, Observable } from 'rxjs';

import { API_BASE_URL } from './api-base-url';
export type CatalogueAuthoringKind = 'manufacturers' | 'series' | 'items';
export type CatalogueRecordStatus = 'draft' | 'published' | 'archived' | 'deleted';

export interface AuthoringRecord {
  id: string;
  name: string;
  display_name?: string | null;
  display_name_en?: string | null;
  display_name_ru?: string | null;
  description_en?: string | null;
  description_ru?: string | null;
  official_website_url?: string | null;
  display_order?: number;
  is_catalogue_placeholder?: boolean;
  deleted_at?: string | null;
  manufacturer_id?: string | null;
  series_id?: string | null;
  brand_id?: string | null;
  scale_id?: string | null;
  article_number?: string | null;
  issue_number?: string | null;
  prototype_model?: string | null;
  prototype_production_years?: string | null;
  prototype_production_years_source?: string | null;
  colour_name?: string | null;
  release_date?: string | null;
  release_state?: 'ongoing' | 'completed' | 'unknown';
  catalogue_completeness?: 'complete' | 'incomplete' | 'unknown';
  expected_item_count?: number | null;
  composition_source_url?: string | null;
  composition_source_note?: string | null;
  release_start?: string | null;
  release_end?: string | null;
  release_date_precision?: 'exact_day' | 'year' | 'unknown';
  aliases?: string[];
  editorial_state: CatalogueRecordStatus;
  lock_version: number;
}

export function authoringDisplayName(record: AuthoringRecord, locale: string): string {
  const persisted = locale.toLowerCase().startsWith('ru')
    ? record.display_name_ru
    : record.display_name_en;
  return persisted?.trim() || record.display_name || record.name;
}

export interface AuthoringOverview {
  manufacturers: Partial<Record<CatalogueRecordStatus, number>>;
  series: Partial<Record<CatalogueRecordStatus, number>>;
  items: Partial<Record<CatalogueRecordStatus, number>>;
}

export interface AuthoringItemPage {
  items: AuthoringRecord[];
  page: number;
  page_size: number;
  total: number;
}

export interface AuthoringItemQuery {
  editorialState?: CatalogueRecordStatus;
  q?: string;
  manufacturerId?: string;
  manufacturerGroup?: string;
  seriesId?: string;
  page?: number;
  pageSize?: number;
}

export interface CatalogueMaterialExportPlan {
  scope_item_count: number;
  part_count: number;
  part_size: number;
}

export interface AuthoringInput {
  name: string;
  display_name_en?: string | null;
  display_name_ru?: string | null;
  description_en?: string | null;
  description_ru?: string | null;
  official_website_url?: string | null;
  display_order?: number;
  is_catalogue_placeholder?: boolean;
  presentation_group_key?: string | null;
  manufacturer_id?: string | null;
  series_id?: string | null;
  brand_id?: string | null;
  scale_id?: string | null;
  article_number?: string | null;
  issue_number?: string | null;
  prototype_model?: string | null;
  prototype_production_years?: string | null;
  prototype_production_years_source?: string | null;
  colour_name?: string | null;
  release_date?: string | null;
  release_state?: 'ongoing' | 'completed' | 'unknown';
  catalogue_completeness?: 'complete' | 'incomplete' | 'unknown';
  expected_item_count?: number | null;
  composition_source_url?: string | null;
  composition_source_note?: string | null;
  release_start?: string | null;
  release_end?: string | null;
  release_date_precision?: 'exact_day' | 'year' | 'unknown';
  aliases?: string[];
}

export interface CatalogueGroupingDetails {
  display_name_en: string;
  display_name_ru: string;
  description_en?: string | null;
  description_ru?: string | null;
}

export interface CatalogueGroupingMember {
  id: string;
  name: string;
  editorial_state: CatalogueRecordStatus;
  position: number;
}

export interface CatalogueGroupingPage {
  group: CataloguePresentationGroup;
  items: CatalogueGroupingMember[];
  total: number;
  page: number;
  page_size: number;
}

export type GroupingAction = 'archive' | 'restore' | 'delete';

export interface CataloguePresentationGroup extends CatalogueGroupingDetails {
  editorial_state?: 'published' | 'draft' | 'archived';
  key: string;
  lock_version: number;
  item_count: number;
  member_position: number | null;
}

@Injectable({ providedIn: 'root' })
export class CatalogueAuthoringService {
  private readonly apiBase = inject(API_BASE_URL);
  private readonly http = inject(HttpClient);
  private readonly root = `${this.apiBase}/catalogue/authoring`;

  overview(): Observable<AuthoringOverview> {
    return this.http.get<AuthoringOverview>(`${this.root}/overview`);
  }

  list(kind: CatalogueAuthoringKind, query = ''): Observable<AuthoringRecord[]> {
    const needle = query.trim().toLocaleLowerCase();
    return this.http
      .get<AuthoringRecord[]>(`${this.root}/${kind}`)
      .pipe(
        map((records) =>
          needle
            ? records.filter((record) =>
                `${record.name} ${record.display_name_en ?? ''} ${record.display_name_ru ?? ''}`
                  .toLocaleLowerCase()
                  .includes(needle),
              )
            : records,
        ),
      );
  }

  listItemsPage(query: AuthoringItemQuery = {}): Observable<AuthoringItemPage> {
    let params = new HttpParams()
      .set('page', query.page ?? 1)
      .set('page_size', query.pageSize ?? 24);
    for (const [key, value] of [
      ['q', query.q?.trim()],
      ['editorial_state', query.editorialState],
      ['manufacturer_id', query.manufacturerId],
      ['manufacturer_group', query.manufacturerGroup],
      ['series_id', query.seriesId],
    ] as const) {
      if (value) params = params.set(key, value);
    }
    return this.http.get<AuthoringItemPage>(`${this.root}/items/page`, { params });
  }

  get(kind: CatalogueAuthoringKind, id: string): Observable<AuthoringRecord> {
    return this.http.get<AuthoringRecord>(`${this.root}/${kind}/${encodeURIComponent(id)}`);
  }

  create(kind: CatalogueAuthoringKind, input: AuthoringInput): Observable<AuthoringRecord> {
    return this.http.post<AuthoringRecord>(`${this.root}/${kind}`, this.createPayload(kind, input));
  }

  update(
    kind: CatalogueAuthoringKind,
    record: AuthoringRecord,
    input: AuthoringInput,
  ): Observable<AuthoringRecord> {
    return this.http.patch<AuthoringRecord>(
      `${this.root}/${kind}/${encodeURIComponent(record.id)}`,
      { ...this.updatePayload(kind, record, input), expected_lock_version: record.lock_version },
    );
  }

  action(
    kind: CatalogueAuthoringKind,
    record: AuthoringRecord,
    action: 'publish' | 'archive' | 'delete',
  ): Observable<AuthoringRecord> {
    return this.http.post<AuthoringRecord>(
      `${this.root}/${kind}/${encodeURIComponent(record.id)}/${action}`,
      { expected_lock_version: record.lock_version },
    );
  }

  presentationGroups(
    itemId?: string,
    includeArchived = false,
  ): Observable<CataloguePresentationGroup[]> {
    let params = new HttpParams();
    if (itemId) params = params.set('item_id', itemId);
    if (includeArchived) params = params.set('include_archived', 'true');
    return this.http.get<CataloguePresentationGroup[]>(`${this.root}/presentation-groups`, {
      params,
    });
  }

  saveGrouping(
    details: CatalogueGroupingDetails & { client_request_id?: string },
    group: CataloguePresentationGroup | null,
  ) {
    const url = this.root + '/presentation-groups';
    return group
      ? this.http.put<CataloguePresentationGroup>(url + '/' + encodeURIComponent(group.key), {
          ...details,
          expected_lock_version: group.lock_version,
        })
      : this.http.post<CataloguePresentationGroup>(url, details);
  }

  changeGroupingState(group: CataloguePresentationGroup, action: GroupingAction) {
    return this.http.post<void>(
      this.root + '/presentation-groups/' + encodeURIComponent(group.key) + '/lifecycle',
      { action, expected_lock_version: group.lock_version },
    );
  }

  groupingMembers(key: string, page: number) {
    return this.http.get<CatalogueGroupingPage>(
      this.root + '/presentation-groups/' + encodeURIComponent(key) + '/items',
      { params: { page, page_size: 100 } },
    );
  }

  updatePresentationMembership(
    group: CataloguePresentationGroup,
    itemId: string,
    position?: number,
  ): Observable<CataloguePresentationGroup> {
    return this.http.put<CataloguePresentationGroup>(this.membershipUrl(group.key, itemId), {
      expected_lock_version: group.lock_version,
      ...(position === undefined ? {} : { position }),
    });
  }

  removePresentationMembership(
    group: CataloguePresentationGroup,
    itemId: string,
  ): Observable<CataloguePresentationGroup> {
    return this.http.delete<CataloguePresentationGroup>(this.membershipUrl(group.key, itemId), {
      body: {},
      params: { expected_lock_version: group.lock_version },
    });
  }

  private membershipUrl(key: string, itemId: string): string {
    return `${this.root}/presentation-groups/${encodeURIComponent(key)}/items/${encodeURIComponent(itemId)}`;
  }

  isConflict(error: unknown): boolean {
    return (
      error instanceof HttpErrorResponse &&
      (error.status === 412 || error.error?.detail?.code === 'CATALOGUE_AUTHORING_VERSION_CONFLICT')
    );
  }

  errorMessage(error: unknown): string {
    if (this.isConflict(error)) {
      return $localize`:@@catalogueAuthoringConflict:This record changed in another session. Reload it before saving again.`;
    }
    const detail = error instanceof HttpErrorResponse ? error.error?.detail : null;
    if (detail?.code === 'CATALOGUE_PUBLISHED_CHILDREN_EXIST') {
      if (typeof detail.published_direct_item_count !== 'number') {
        return $localize`:@@catalogueArchivePublishedModels:Archive the published models in this series first.`;
      }
      const series = detail.published_series_count;
      const models = detail.published_direct_item_count;
      return $localize`:@@catalogueArchiveManufacturerDependencies:This manufacturer has ${series}:SERIES_COUNT: published series and ${models}:MODEL_COUNT: published models without a series. Open its Catalogue page to find those records and archive them first.`;
    }
    if (detail?.code === 'CATALOGUE_ITEM_DELETED') {
      return $localize`:@@catalogueDeletedReadOnly:This Catalogue record was deleted. Its history is available here.`;
    }
    if (detail?.code === 'CATALOGUE_AUTHORING_MEDIA_WORK_ACTIVE') {
      return $localize`:@@catalogueTitleMediaWorkActive:Finish the active image upload or preparation before changing this title.`;
    }
    if (detail?.code === 'CATALOGUE_AUTHORING_PUBLICATION_CHANGED') {
      return $localize`:@@catalogueTitlePublicationChanged:The current image publication could not be preserved. Reload the record and check the published image.`;
    }
    if (detail?.code === 'CATALOGUE_PROTOTYPE_YEARS_INVALID') {
      return $localize`:@@cataloguePrototypeYearsInvalid:Enter a year or a valid range, for example 1976 or 1976–1984. Enter a source only when years are filled in.`;
    }
    if (detail?.code === 'CATALOGUE_PARENT_NOT_PUBLISHED') {
      return $localize`:@@cataloguePublishParentRequired:Publish the selected manufacturer and, if applicable, its series before publishing this model.`;
    }
    return $localize`:@@catalogueAuthoringUnavailable:Could not save the Catalogue record. Try again.`;
  }

  materialsExportPlan(
    kind: 'manufacturer' | 'series',
    key: string,
  ): Observable<CatalogueMaterialExportPlan> {
    const params = new URLSearchParams({ scope_kind: kind, scope_key: key });
    return this.http.get<CatalogueMaterialExportPlan>(
      `${this.apiBase}/catalogue/exports/materials/plan?${params.toString()}`,
    );
  }

  materialsExportUrl(kind: 'manufacturer' | 'series', key: string, part = 1): string {
    const params = new URLSearchParams({
      scope_kind: kind,
      scope_key: key,
      derivative_kind: 'detail',
      part: String(part),
    });
    return `${this.apiBase}/catalogue/exports/materials?${params.toString()}`;
  }

  private localized(input: AuthoringInput): Record<string, unknown> {
    return {
      display_name_en: input.display_name_en ?? null,
      display_name_ru: input.display_name_ru ?? null,
      description_en: input.description_en ?? null,
      description_ru: input.description_ru ?? null,
    };
  }

  private createPayload(
    kind: CatalogueAuthoringKind,
    input: AuthoringInput,
  ): Record<string, unknown> {
    const localized = this.localized(input);
    if (kind === 'manufacturers') {
      return {
        name: input.name,
        ...localized,
        official_website_url: input.official_website_url ?? null,
        display_order: input.display_order ?? 0,
        is_catalogue_placeholder: input.is_catalogue_placeholder ?? false,
      };
    }
    if (kind === 'series') {
      return {
        manufacturer_id: input.manufacturer_id,
        name: input.name,
        ...localized,
        release_state: input.release_state ?? 'unknown',
        catalogue_completeness: input.catalogue_completeness ?? 'unknown',
        expected_item_count: input.expected_item_count ?? null,
        composition_source_url: input.composition_source_url ?? null,
        composition_source_note: input.composition_source_note ?? null,
        release_start: input.release_start ?? null,
        release_end: input.release_end ?? null,
        release_date_precision: input.release_date_precision ?? 'unknown',
        display_order: input.display_order ?? 0,
      };
    }
    return {
      manufacturer_id: input.manufacturer_id,
      series_id: input.series_id ?? null,
      brand_id: input.brand_id ?? null,
      scale_id: input.scale_id ?? null,
      name: input.name,
      ...localized,
      article_number: input.article_number ?? null,
      issue_number: input.issue_number ?? null,
      prototype_model: input.prototype_model ?? null,
      prototype_production_years: input.prototype_production_years ?? null,
      prototype_production_years_source: input.prototype_production_years_source ?? null,
      colour_name: input.colour_name ?? null,
      release_date: input.release_date ?? null,
      display_order: input.display_order ?? 0,
      aliases: input.aliases ?? [],
      ...(input.presentation_group_key
        ? { presentation_group_key: input.presentation_group_key }
        : {}),
    };
  }

  private updatePayload(
    kind: CatalogueAuthoringKind,
    record: AuthoringRecord,
    input: AuthoringInput,
  ): Record<string, unknown> {
    const fields: (keyof AuthoringInput & keyof AuthoringRecord)[] = [
      'display_name_en',
      'display_name_ru',
      'description_en',
      'description_ru',
      'display_order',
    ];
    if (kind === 'manufacturers') {
      fields.push('official_website_url', 'is_catalogue_placeholder');
    } else if (kind === 'series') {
      fields.push(
        'release_state',
        'catalogue_completeness',
        'expected_item_count',
        'composition_source_url',
        'composition_source_note',
        'release_start',
        'release_end',
        'release_date_precision',
      );
    } else {
      fields.push(
        'manufacturer_id',
        'series_id',
        'brand_id',
        'scale_id',
        'article_number',
        'issue_number',
        'prototype_model',
        'prototype_production_years',
        'prototype_production_years_source',
        'colour_name',
        'release_date',
      );
    }
    const patch: Record<string, unknown> = {};
    for (const field of fields) {
      const value = input[field];
      const previous = record[field];
      const before = typeof previous === 'string' ? previous.trim() || null : (previous ?? null);
      if (value !== undefined && value !== before) patch[field] = value;
    }
    if (kind === 'items' && input.aliases?.length) patch['aliases_to_add'] = input.aliases;
    return patch;
  }
}
