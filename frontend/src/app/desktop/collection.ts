import { inject, Injectable, OnDestroy } from '@angular/core';
import { defer } from 'rxjs';
import type {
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
import type { LocalCollectionItem, LocalPhoto } from '../core/local-collection.service';
import { catalogueMakerLabel } from '../core/catalogue.service';
import { DesktopCatalogue, normalize, pageOf } from './catalogue';
import { DesktopWorkspace, sectionOfLocal } from './workspace';

type Fields = Partial<ItemUpdateInput> & {
  copy_history?: CopyHistory;
  catalogue_item_id?: string;
  catalogue_selection?: CatalogueChoice;
  shelf_section?: ShelfSection;
};
type Recovery = { id: string; deleted_at: string; deletion_generation_id: string | null };
const snapshotKey = 'oma.desktop.v2';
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
function snapshot(r: LocalCollectionItem): Snapshot {
  const raw = r.characteristics?.[snapshotKey];
  let data: Snapshot = {};
  if (raw) {
    try {
      data = JSON.parse(raw) ?? {};
    } catch {
      /* Preserve old, unstructured fields. */
    }
  }
  return { ...data, history: data.history ?? localHistory(r) };
}
function status(target: ShelfSection, departure?: ShelfDeparture | null) {
  if (target !== 'archive') return 'owned';
  return (
    {
      sale: 'sold',
      exchange: 'exchanged',
      gift: 'gifted',
      lost: 'lost',
      disposed: 'disposed',
      other: 'disposed',
    } as const
  )[departure?.kind ?? 'other'];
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
      model_manufacturer:
        group === 'saratov-lineage' && item
          ? catalogueMakerLabel(item)
          : r.modelManufacturer || null,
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
      purge_after: deleted ? new Date(Date.parse(deleted) + 30 * 86400000).toISOString() : null,
      archived_at: r.lifecycleStatus === 'owned' ? null : r.updatedAt,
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
    const r = await this.db.saveItem(this.workspace.active(), {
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
        ? status(section, history.departure)
        : previous?.lifecycleStatus,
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
    });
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
      delete r.characteristics['oma.deletedAt'];
      delete r.characteristics['oma.deletionId'];
      return this.project(await this.db.saveItem(r.collectionId, r));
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
  ) {
    return defer(async () => {
      const all = (await this.workspace.rows()).filter((r) => sectionOfLocal(r) === section);
      const makers = [...new Set(all.map((r) => r.modelManufacturer).filter(Boolean))].sort();
      const terms = normalize(filter.q).split(' ');
      const rows = all.filter((r) => {
        const f = snapshot(r).fields;
        const text = normalize(
          [
            r.name,
            r.modelManufacturer,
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
          (!filter.manufacturer || r.modelManufacturer === filter.manufacturer) &&
          (!filter.missingManufacturer || !r.modelManufacturer) &&
          terms.every((t) => text.includes(t))
        );
      });
      const sort = (r: LocalCollectionItem) =>
        filter.sort === 'title'
          ? r.name
          : filter.sort === 'article'
            ? (snapshot(r).fields?.article_number ?? '')
            : [r.modelManufacturer, r.series, r.issueNumber, r.name].join(' ');
      const collator = new Intl.Collator(undefined, { numeric: true });
      rows.sort((a, b) => collator.compare(sort(a), sort(b)));
      const items = await Promise.all(
        pageOf(rows, page, size).items.map(async (r) => {
          const x = await this.project(r);
          const item = r.catalogueItemId
            ? (await this.catalogue.pack().catch(() => null))?.byId.get(r.catalogueItemId)
            : null;
          return {
            ...x,
            manufacturer: x.model_manufacturer,
            manufacturer_id: item?.manufacturer.id ?? null,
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
        has_missing_manufacturer: all.some((r) => !r.modelManufacturer),
      };
    });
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
  async saveLocalPhoto(id: string, file: File) {
    await this.workspace.requireItem(id);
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
      const items = this.workspace.favourites().flatMap((id) => {
        const item = p.byId.get(id);
        if (!item || !p.terms.get(id)?.includes(normalize(q.q ?? ''))) return [];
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
