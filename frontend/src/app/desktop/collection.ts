import { inject, Injectable, OnDestroy } from '@angular/core';
import { defer, startWith, switchMap } from 'rxjs';
import type {
  AcquisitionType,
  HistoricalDate,
  CatalogueChoice,
  CatalogueSelection,
  CollectionItem,
  CollectionService,
  CopyHistory,
  ItemMedia,
  ItemUpdateInput,
  OwnerDisplayImage,
  ShelfDeparture,
  ShelfFilters,
  ShelfSection,
  ShelfView,
} from '../core/collection.service';
import {
  localPurgeAfter,
  type LocalCollectionItem,
  type LocalPhoto,
} from '../core/local-collection.service';
import { dispositionStatus, localDeparture } from '../core/local-dispositions';
import { catalogueMakerLabel, saratovLabel } from '../core/catalogue.service';
import { recoverLayoutKeys, vehicleSearch } from '../core/marque-search';
import type { PhotoFramePosition } from '../core/photo-position';
import { DesktopCatalogue, normalize, pageOf, searchName } from './catalogue';
import { DesktopWorkspace, sectionOfLocal } from './workspace';

type Fields = Partial<ItemUpdateInput> & {
  copy_history?: CopyHistory;
  catalogue_item_id?: string;
  catalogue_selection?: CatalogueChoice;
  shelf_section?: ShelfSection;
};
interface Recovery {
  id: string;
  deleted_at: string;
  deletion_generation_id: string | null;
}
export const snapshotKey = 'oma.desktop.v2';
interface Snapshot {
  fields?: Partial<ItemUpdateInput>;
  history?: CopyHistory;
  selection?: CatalogueSelection;
  factory?: string | null;
  group?: string;
}
export function localHistory(r: LocalCollectionItem): CopyHistory {
  const date = r.acquisitionDate;
  const precision = date?.length === 4 ? 'year' : date?.length === 7 ? 'month' : 'exact_day';
  const start = date
    ? date.length === 4
      ? date + '-01-01'
      : date.length === 7
        ? date + '-01'
        : date
    : null;
  const end =
    precision === 'year'
      ? date + '-12-31'
      : precision === 'month' && date
        ? new Date(Date.UTC(+date.slice(0, 4), +date.slice(5, 7), 0)).toISOString().slice(0, 10)
        : start;
  return {
    acquisition:
      date || r.price !== null
        ? {
            date: date ? { start, end, precision, display_text: null } : null,
            price: r.price,
            currency: r.currency,
            acquisition_type: 'purchase',
            seller_name: null,
            source: null,
            notes: null,
          }
        : null,
  };
}
// Website ZIPs predate the local editor snapshot. Preserve the structured
// acquisition, date precision and variant when an imported model is edited or synced.
function importedSnapshot(r: LocalCollectionItem): Snapshot {
  const source = r.portableSource;
  if (!source) return {};
  const text = (value: unknown) => (typeof value === 'string' ? value : null);
  function date(row: Record<string, unknown>, key: string): HistoricalDate | null {
    const precision = text(row[key + '_precision']);
    if (!precision) return null;
    return {
      start: text(row[key + '_start']),
      end: text(row[key + '_end']),
      precision: precision as HistoricalDate['precision'],
      display_text: text(row[key + '_display_text']),
    };
  }
  const fields: Partial<ItemUpdateInput> = {};
  for (const key of [
    'vehicle_type',
    'prototype_brand',
    'prototype_model',
    'model_number',
    'article_number',
    'colour',
    'colour_hex',
    'description',
  ] as const) {
    if (key in source) fields[key] = text(source[key]);
  }
  if ('production_precision' in source) fields.production_date = date(source, 'production');
  const history = localHistory(r);
  const a = r.portableRecords?.Acquisitions?.[0];
  if (a) {
    history.acquisition = {
      acquisition_type: (text(a['acquisition_type']) ?? 'purchase') as AcquisitionType,
      date: date(a, 'date') ?? history.acquisition?.date ?? null,
      price: r.price,
      currency: r.currency,
      source: text(a['source']),
      seller_name: text(a['seller_name']),
      notes: text(a['notes']),
    };
  }
  const boxKey = (row: Record<string, unknown>) =>
    [row['acquired_end'] ?? row['acquired_start'], row['created_at'], row['id']].join('/');
  const box = r.portableRecords?.Packaging?.filter((row) => !row['voided_at']).sort((a, b) =>
    boxKey(b).localeCompare(boxKey(a)),
  )[0];
  if (box) history.packaging = text(box['description']);
  const selection = source['catalogue_selection'];
  return {
    fields,
    history,
    selection:
      selection && typeof selection === 'object' ? (selection as CatalogueSelection) : undefined,
  };
}

export function snapshot(r: LocalCollectionItem): Snapshot {
  const raw = r.characteristics?.[snapshotKey];
  let data: Snapshot = raw ? {} : importedSnapshot(r);
  if (raw) {
    try {
      data = JSON.parse(raw) ?? {};
    } catch {
      /* Preserve old, unstructured fields. */
    }
  }
  return {
    ...data,
    history: { ...(data.history ?? localHistory(r)), departure: localDeparture(r) },
  };
}
@Injectable()
export class DesktopCollection implements OnDestroy {
  private readonly workspace = inject(DesktopWorkspace);
  private readonly db = this.workspace.storage;
  private readonly catalogue = inject(DesktopCatalogue);
  private readonly urls = new Map<string, string>();
  private readonly photos = new Map<string, LocalPhoto>();
  ngOnDestroy() {
    for (const url of this.urls.values()) URL.revokeObjectURL(url);
  }
  private async url(photo: LocalPhoto) {
    const existing = this.urls.get(photo.id);
    if (existing) return existing;
    const blob = await this.db.photoBlob(photo);
    const loaded = this.urls.get(photo.id);
    if (loaded) return loaded;
    const url = URL.createObjectURL(blob);
    this.urls.set(photo.id, url);
    return url;
  }
  private async project(r: LocalCollectionItem): Promise<CollectionItem> {
    const data = snapshot(r),
      fields = data.fields ?? {},
      choice = data.selection;
    const pack = r.catalogueItemId ? await this.catalogue.pack().catch(() => null) : null;
    const item = r.catalogueItemId ? pack?.byId.get(r.catalogueItemId) : null;
    const variants = item ? (pack?.executions[item.id] ?? []) : [];
    const colours = variants.flatMap((e) => e.colours);
    const image = choice?.colour_id
      ? colours.find((c) => c.id === choice.colour_id)?.image
      : choice?.media_id
        ? (colours.find((c) => c.image?.media_id === choice.media_id)?.image ??
          (item?.primary_image?.media_id === choice.media_id ? item.primary_image : null))
        : choice?.execution_id || choice?.generation_key
          ? null
          : item?.primary_image;
    const photos = await this.db.listPhotos(r.id);
    const cover = photos.find((p) => p.isPrimary) ?? photos[0];
    const src = cover ? await this.url(cover).catch(() => null) : null;
    const display: OwnerDisplayImage | null = cover
      ? {
          media_id: cover.id,
          frame: cover.frame === null ? { x: 50, y: 50 } : cover.frame,
          source: 'personal',
          content_kind: 'personal_photo',
          url: src,
          url_expires_at: null,
          media_type: cover.mediaType,
          width: null,
          height: null,
          alt_text: r.name,
          public_attribution: null,
          attribution_required: false,
          is_primary: true,
        }
      : image
        ? { ...image, source: 'catalogue', url_expires_at: null, is_primary: true }
        : null;
    const deleted = r.characteristics?.['oma.deletedAt'] || null;
    const group = item?.catalogue_section?.key ?? data.group;
    return {
      id: r.id,
      collection_id: r.collectionId,
      catalogue_item_id: r.catalogueItemId,
      name: r.name,
      model_manufacturer: r.modelManufacturer || null,
      series: r.series || null,
      scale: r.scale || null,
      issue_number: r.issueNumber || null,
      private_notes: r.notes || null,
      lifecycle_status: r.lifecycleStatus as CollectionItem['lifecycle_status'],
      holding_role: r.holdingRole === 'duplicate' ? 'duplicate' : 'collection',
      catalogue_section_key: group,
      catalogue_selection: choice,
      catalogue_factory: data.factory,
      copy_history: data.history,
      colour: fields.colour ?? r.characteristics?.['colour'] ?? null,
      colour_hex: fields.colour_hex ?? null,
      model_number: fields.model_number ?? null,
      article_number: fields.article_number ?? null,
      prototype_brand: fields.prototype_brand ?? null,
      prototype_model: fields.prototype_model ?? null,
      vehicle_type: fields.vehicle_type ?? null,
      production_date: fields.production_date ?? null,
      category_id: fields.category_id ?? null,
      description: fields.description ?? null,
      condition: r.condition as CollectionItem['condition'],
      deleted_at: deleted,
      purge_after: deleted ? localPurgeAfter(deleted) : null,
      archived_at: r.archivedAt ?? (deleted && r.lifecycleStatus !== 'owned' ? r.updatedAt : null),
      deletion_generation_id: r.characteristics?.['oma.deletionId'] ?? null,
      updated_at: r.updatedAt,
      primary_media_id: cover?.id ?? null,
      primary_thumbnail_url: src,
      primary_thumbnail_expires_at: null,
      display_image: display,
      display_delivery_state: display?.url ? 'ready' : cover ? 'unavailable' : 'none',
      personal_media_state: cover ? 'ready' : 'none',
      personal_media_summary: { ready_count: photos.length, processing_count: 0, failed_count: 0 },
    };
  }
  getItem(id: string) {
    return defer(async () => this.project(await this.workspace.requireItem(id)));
  }
  private async save(input: Fields, previous?: LocalCollectionItem) {
    const {
      copy_history,
      catalogue_selection: choice,
      catalogue_item_id,
      shelf_section,
      ...changes
    } = input;
    const base: Snapshot = previous ? snapshot(previous) : {};
    const history = { ...base.history, ...copy_history };
    const itemId = previous?.catalogueItemId ?? catalogue_item_id;
    if (!previous && itemId) {
      const p = await this.catalogue.pack();
      const item = p.byId.get(itemId);
      if (!item) throw Error('DESKTOP_UNKNOWN_MODEL');
      base.group = item.catalogue_section?.key;
      if (choice) {
        const g = item.guide?.generations.find((x) => x.key === choice.generation_key);
        const e = p.executions[itemId]?.find((x) => x.id === choice.execution_id);
        const c = e?.colours.find((x) => x.id === choice.colour_id);
        if (
          (choice.generation_key && !g) ||
          (choice.execution_id && !e) ||
          (choice.colour_id && !c) ||
          (c && choice.media_id && c.image?.media_id !== choice.media_id)
        )
          throw Error('INVALID_CATALOGUE_SELECTION');
        base.selection = {
          ...choice,
          family_number: item.guide?.number,
          generation: g ? { ru: g.label, en: g.label } : null,
          period: g?.period ?? null,
          execution: e ? { ru: e.name_ru || e.name || '', en: e.name_en || e.name || '' } : null,
          colour: c ? { ru: c.name_ru, en: c.name_en || c.name } : null,
        };
        base.factory = g?.factory;
      }
    }
    const fields = { ...base.fields, ...changes };
    const next = { ...base, fields, history };
    const a = history.acquisition;
    const section = shelf_section ?? (previous ? sectionOfLocal(previous) : 'collection');
    if (section === 'trash') throw Error('LOCAL_TRASH_READ_ONLY');
    const changedSection = !!shelf_section || !previous || copy_history?.departure !== undefined;
    const r = await this.db.saveItem(
      this.workspace.active(),
      {
        ...previous,
        name: fields.name ?? previous?.name ?? '',
        modelManufacturer:
          fields.model_manufacturer === undefined
            ? previous?.modelManufacturer
            : (fields.model_manufacturer ?? ''),
        series: fields.series === undefined ? previous?.series : (fields.series ?? ''),
        scale: fields.scale === undefined ? previous?.scale : (fields.scale ?? ''),
        issueNumber:
          fields.issue_number === undefined ? previous?.issueNumber : (fields.issue_number ?? ''),
        notes: fields.private_notes === undefined ? previous?.notes : (fields.private_notes ?? ''),
        catalogueItemId: itemId,
        lifecycleStatus: changedSection
          ? section === 'archive'
            ? dispositionStatus[history.departure?.kind ?? 'other']
            : 'owned'
          : previous?.lifecycleStatus,
        archivedAt:
          section === 'archive' && (!previous || shelf_section === 'archive')
            ? (previous?.archivedAt ?? new Date().toISOString())
            : previous?.archivedAt,
        holdingRole:
          section === 'duplicates'
            ? 'duplicate'
            : section === 'archive' && previous
              ? previous.holdingRole
              : 'collection',
        characteristics: { ...previous?.characteristics, [snapshotKey]: JSON.stringify(next) },
        ...(copy_history?.acquisition !== undefined
          ? {
              price: a?.price ?? null,
              currency: a?.currency ?? null,
              acquisitionDate: a?.date?.start ?? null,
            }
          : {}),
      },
      copy_history?.departure,
    );
    return this.project(r);
  }
  createPersonalModel(collectionId: string, fields: Fields & { name: string }) {
    return defer(async () => {
      if (collectionId !== this.workspace.active()) throw Error('LOCAL_ITEM_SCOPE');
      return this.save(fields);
    });
  }
  private async current(id: string, updated: string) {
    const r = await this.workspace.requireItem(id);
    if (r.updatedAt !== updated || sectionOfLocal(r) === 'trash') throw Error('STALE_ITEM');
    return r;
  }
  updateItem(id: string, fields: Fields, updated: string) {
    return defer(async () => this.save(fields, await this.current(id, updated)));
  }
  transferShelfItem(row: CollectionItem, target: ShelfSection, departure?: ShelfDeparture | null) {
    return this.updateItem(
      row.id,
      {
        shelf_section: target,
        copy_history: { departure: target === 'archive' ? (departure ?? null) : null },
      },
      row.updated_at,
    );
  }
  softDeleteItem(row: CollectionItem) {
    return defer(async () => {
      const r = await this.current(row.id, row.updated_at);
      return this.db.saveItem(r.collectionId, {
        ...r,
        characteristics: {
          ...r.characteristics,
          'oma.deletedAt': new Date().toISOString(),
          'oma.deletionId': crypto.randomUUID(),
        },
      });
    });
  }
  private async recover(input: Recovery) {
    const r = await this.workspace.requireItem(input.id);
    if (
      !input.deletion_generation_id ||
      r.characteristics['oma.deletionId'] !== input.deletion_generation_id ||
      r.characteristics['oma.deletedAt'] !== input.deleted_at
    )
      throw Error('STALE_DELETION');
    return r;
  }
  restoreItem(input: Recovery) {
    return defer(async () => {
      const r = await this.recover(input);
      return this.project(await this.db.restoreFromTrash(r));
    });
  }
  purgeItem(input: Recovery) {
    return defer(async () => this.db.deleteItem((await this.recover(input)).id));
  }
  shelf(
    page = 1,
    size = 48,
    section: ShelfView = 'collection',
    filter: ShelfFilters = { q: '', manufacturer: '', sort: 'catalogue' },
    includeManufacturers = false,
  ) {
    const load = defer(async () => {
      const all = (await this.workspace.rows()).filter((r) => sectionOfLocal(r) === section);
      const pack = all.some((r) => r.catalogueItemId)
        ? await this.catalogue.pack().catch(() => null)
        : null;
      const catalogueItem = (r: LocalCollectionItem) =>
        r.catalogueItemId ? pack?.byId.get(r.catalogueItemId) : undefined;
      const saratov = new Set(
        all.filter(
          (r) =>
            (catalogueItem(r)?.catalogue_section?.key ?? snapshot(r).group) === 'saratov-lineage',
        ),
      );
      const maker = (r: LocalCollectionItem) =>
        saratov.has(r) ? saratovLabel() : r.modelManufacturer;
      const makers = [...new Set(all.map(maker).filter(Boolean))].sort();
      const matches = vehicleSearch(normalize(recoverLayoutKeys(filter.q)), true);
      const rows = all.filter((r) => {
        const f = snapshot(r).fields;
        const text = normalize(
          [
            searchName(r.name),
            r.modelManufacturer,
            maker(r),
            r.series,
            r.issueNumber,
            r.scale,
            f?.model_number,
            f?.article_number,
            f?.colour,
            f?.prototype_brand,
          ].join(' '),
        );
        return (
          (!filter.manufacturer || maker(r) === filter.manufacturer) &&
          (!filter.missingManufacturer || !maker(r)) &&
          matches(text)
        );
      });
      const sort = (r: LocalCollectionItem) =>
        filter.sort === 'title'
          ? r.name
          : filter.sort === 'article'
            ? (snapshot(r).fields?.article_number ?? '')
            : [maker(r), r.series, r.issueNumber, r.name].join(' ');
      const collator = new Intl.Collator(undefined, { numeric: true });
      rows.sort((a, b) => collator.compare(sort(a), sort(b)));
      const items = await Promise.all(
        pageOf(rows, page, size).items.map(async (r) => {
          const x = await this.project(r);
          return {
            ...x,
            manufacturer: maker(r) || null,
            manufacturer_id: saratov.has(r) ? null : (catalogueItem(r)?.manufacturer.id ?? null),
            recovery: x.deleted_at
              ? {
                  deleted_at: x.deleted_at,
                  purge_after: x.purge_after,
                  deletion_generation_id: x.deletion_generation_id,
                }
              : undefined,
          };
        }),
      );
      return {
        items,
        total: rows.length,
        manufacturers: makers,
        has_missing_manufacturer: all.some((r) => !maker(r)),
      };
    });
    // Keep an open shelf current. Report and backup callers need a single, completing snapshot.
    return includeManufacturers
      ? this.db.remoteChanges.pipe(
          startWith(undefined),
          switchMap(() => load),
        )
      : load;
  }
  shelfHistory() {
    return defer(async () =>
      (await this.workspace.rows())
        .filter((r) => sectionOfLocal(r) !== 'trash')
        .map((r) => {
          const h = snapshot(r).history;
          return {
            id: r.id,
            name: r.name,
            manufacturer: r.modelManufacturer,
            section: sectionOfLocal(r),
            acquisition_type: h?.acquisition?.acquisition_type ?? null,
            date: h?.acquisition?.date ?? null,
            price: r.price,
            currency: r.currency,
            departure: h?.departure ?? null,
          };
        }),
    );
  }
  private async media(p: LocalPhoto): Promise<ItemMedia> {
    this.photos.set(p.id, p);
    const url = await this.url(p);
    return {
      id: p.id,
      collection_item_id: p.itemId,
      frame: p.frame === null ? { x: 50, y: 50 } : p.frame,
      original_filename: p.filename,
      declared_media_type: p.mediaType,
      detected_media_type: p.mediaType,
      byte_size: p.byteSize,
      width: null,
      height: null,
      processing_status: 'ready',
      error_code: null,
      photo_type: 'general',
      sort_order: p.sortOrder,
      is_primary: p.isPrimary,
      upload_expires_at: '',
      derivatives: (['detail', 'thumbnail', 'gallery'] as const).map((kind) => ({
        kind,
        media_type: p.mediaType,
        byte_size: p.byteSize,
        width: 0,
        height: 0,
        url,
        url_expires_at: '',
      })),
    };
  }
  listMedia(id: string) {
    return defer(async () => {
      await this.workspace.requireItem(id);
      return Promise.all((await this.db.listPhotos(id)).map((p) => this.media(p)));
    });
  }
  async saveLocalPhoto(id: string, file: File, replacesId?: string) {
    await this.workspace.requireItem(id);
    if (replacesId) {
      const next = await this.db.replacePhoto(id, replacesId, file);
      const old = this.urls.get(replacesId);
      if (old) URL.revokeObjectURL(old);
      this.urls.delete(replacesId);
      return this.media(next);
    }
    if ((await this.db.listPhotos(id)).length >= 5) throw Error('LOCAL_PHOTO_LIMIT');
    return this.media(await this.db.addPhoto(id, file));
  }
  private async photo(id: string) {
    const p = this.photos.get(id);
    if (!p) throw Error('LOCAL_PHOTO_MISSING');
    await this.workspace.requireItem(p.itemId);
    return p;
  }
  deleteMedia(id: string) {
    return defer(async () => {
      await this.db.deletePhoto(await this.photo(id));
      const url = this.urls.get(id);
      if (url) URL.revokeObjectURL(url);
      this.urls.delete(id);
      this.photos.delete(id);
    });
  }
  setMediaFrame(id: string, frame: PhotoFramePosition) {
    return defer(async () => {
      const photo = await this.photo(id);
      const saved = await this.db.setPhotoFrame(photo.itemId, id, frame);
      return this.media(saved);
    });
  }
  setPrimaryMedia(id: string) {
    return defer(async () => this.db.setPrimaryPhoto((await this.photo(id)).itemId, id));
  }
  reorderMedia(id: string, ordered: string[]) {
    return defer(async () => {
      await this.workspace.requireItem(id);
      return Promise.all((await this.db.reorderPhotos(id, ordered)).map((p) => this.media(p)));
    });
  }
  addCatalogueWishlist(id: string) {
    return defer(async () => {
      if (!(await this.catalogue.pack()).byId.has(id)) throw Error('UNKNOWN_MODEL');
      this.workspace.favourite(id, true);
      return { id, state: 'active' };
    });
  }
  dismissWishlist(id: string) {
    return defer(async () => {
      this.workspace.favourite(id, false);
      return { id, state: 'dismissed' };
    });
  }
  listWishlist(q: Parameters<CollectionService['listWishlist']>[0]) {
    return defer(async () => {
      const p = await this.catalogue.pack();
      const matches = vehicleSearch(normalize(recoverLayoutKeys(q.q ?? '')));
      const items = this.workspace.favourites().flatMap((id) => {
        const item = p.byId.get(id);
        if (!item || !matches(p.terms.get(id) ?? '')) return [];
        return [
          {
            id,
            name: item.name,
            catalogue_item_id: id,
            catalogue_display_name: item.name,
            catalogue_manufacturer: catalogueMakerLabel(item),
            catalogue_series: item.series?.display_name,
            scale: item.scale?.display_name,
            catalogue_preview: {
              issue_number: item.issue_number,
              image: item.primary_image,
              series_name: item.series?.display_name,
            },
            state: 'active',
          },
        ];
      });
      return pageOf(items, q.page, q.page_size);
    });
  }
}
