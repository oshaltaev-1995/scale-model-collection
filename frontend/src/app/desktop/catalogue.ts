import { Injectable, LOCALE_ID, inject } from '@angular/core';
import { defer } from 'rxjs';
import {
  CatalogueItemQuery,
  CatalogueItemReference,
  CatalogueExecution,
  CatalogueManufacturer,
  CatalogueManufacturerGroup,
  CatalogueSeries,
  CatalogueOverview,
  CatalogueCollectionCounts,
  SARATOV_HISTORICAL_LINEAGE_GROUP,
  catalogueMakerLabel,
} from '../core/catalogue.service';
import { DesktopWorkspace, sectionOfLocal } from './workspace';

interface Pack {
  items: CatalogueItemReference[];
  executions: Record<string, CatalogueExecution[]>;
  manufacturers: CatalogueManufacturer[];
  factories: CatalogueManufacturer[];
  groups: CatalogueManufacturerGroup[];
  series: CatalogueSeries[];
  overview: CatalogueOverview;
}
export function normalize(value: string) {
  return value
    .toLocaleLowerCase()
    .replace(/ё/gu, 'е')
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim();
}
function index(row: CatalogueItemReference, executions: CatalogueExecution[]) {
  return normalize(
    [
      row.name,
      catalogueMakerLabel(row),
      row.manufacturer.name,
      row.brand?.name,
      row.brand?.display_name,
      row.prototype_model,
      row.series?.name,
      row.series?.display_name,
      row.article_number,
      row.issue_number,
      row.colour_name,
      ...row.aliases,
      row.guide?.number,
      ...(row.model_numbers ?? []).map((n) => n.code),
      ...executions.flatMap((e) => [
        e.name,
        e.designation,
        ...e.colours.map((c) => c.name),
        ...(e.model_numbers ?? []).map((n) => n.code),
      ]),
    ].join(' '),
  );
}
export function pageOf<T>(items: T[], page = 1, pageSize = 100) {
  const start = (page - 1) * pageSize;
  return {
    items: items.slice(start, start + pageSize),
    page,
    page_size: pageSize,
    total: items.length,
  };
}
export function belongs(p: Pack, r: CatalogueItemReference, key: string) {
  if (key === 'saratov-lineage' || key === SARATOV_HISTORICAL_LINEAGE_GROUP)
    return r.catalogue_section?.key === 'saratov-lineage';
  if (key === 'soviet-factory-models') return p.factories.some((f) => f.id === r.manufacturer.id);
  return p.groups.find((g) => g.key === key)?.landing_manufacturer_id === r.manufacturer.id;
}
async function loadPack(lang: string) {
  const base = new URL('../offline/', document.baseURI);
  const read = async (name: string) => {
    const response = await fetch(new URL(name, base), { credentials: 'omit' });
    if (!response.ok) throw Error('DESKTOP_CATALOGUE_MISSING');
    return response.arrayBuffer();
  };
  const parse = (b: ArrayBuffer) => JSON.parse(new TextDecoder().decode(b));
  const meta = parse(await read('manifest.json'));
  const bytes = await read(lang + '.json');
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  if (
    meta.version !== 1 ||
    Array.from(hash, (b) => b.toString(16).padStart(2, '0')).join('') !== meta.languages[lang]
  )
    throw Error('DESKTOP_CATALOGUE_INTEGRITY');
  const data: Pack = parse(bytes);
  const byId = new Map(data.items.map((r) => [r.id, r]));
  if (byId.size !== meta.items || data.items.length !== meta.items)
    throw Error('DESKTOP_CATALOGUE_COUNT');
  const terms = new Map(data.items.map((r) => [r.id, index(r, data.executions[r.id] ?? [])]));
  return { ...data, byId, terms };
}
@Injectable()
export class DesktopCatalogue {
  private readonly workspace = inject(DesktopWorkspace);
  private readonly language = inject(LOCALE_ID).startsWith('ru') ? 'ru' : 'en';
  private readonly compare = new Intl.Collator(this.language, {
    numeric: true,
    sensitivity: 'base',
  }).compare;
  private load?: ReturnType<typeof loadPack>;
  pack() {
    return (this.load ??= loadPack(this.language).catch((error) => {
      this.load = undefined;
      throw error;
    }));
  }
  private read<T>(fn: (p: Awaited<ReturnType<typeof loadPack>>) => T) {
    return defer(() => this.pack().then(fn));
  }
  getOverview() {
    return this.read((p) => p.overview);
  }
  listManufacturers() {
    return this.read((p) => pageOf(p.manufacturers));
  }
  listManufacturerGroups() {
    return this.read((p) => pageOf(p.groups));
  }
  listGroupManufacturers(key: string, page = 1, size = 12) {
    return this.read((p) => pageOf(key === 'soviet-factory-models' ? p.factories : [], page, size));
  }
  listSeries(maker?: string, group?: string) {
    return this.read((p) =>
      pageOf(
        p.series.filter(
          (s) =>
            (!maker || s.manufacturer_id === maker) &&
            (!group ||
              p.groups.find((g) => g.key === group)?.landing_manufacturer_id === s.manufacturer_id),
        ),
      ),
    );
  }
  listScales() {
    return this.read((p) =>
      pageOf(
        [
          ...new Map(
            p.items.flatMap((r) => (r.scale ? [[r.scale.id, r.scale] as const] : [])),
          ).values(),
        ].sort((a, b) => a.denominator - b.denominator),
      ),
    );
  }
  listBrands(page = 1, size = 100) {
    return this.read((p) =>
      pageOf(
        [
          ...new Map(
            p.items.flatMap((r) => (r.brand ? [[r.brand.id, r.brand] as const] : [])),
          ).values(),
        ].sort((a, b) => this.compare(a.display_name || a.name, b.display_name || b.name)),
        page,
        size,
      ),
    );
  }
  private maker(p: Pack, id: string) {
    const row = p.items.find((r) => r.manufacturer.id === id);
    if (!row) throw Error('DESKTOP_UNKNOWN_MAKER');
    const group = p.groups.find((g) => g.landing_manufacturer_id === id);
    const manufacturer = [...p.manufacturers, ...p.factories].find((m) => m.id === id) ?? {
      ...row.manufacturer,
      logo_url: group?.logo_url,
    };
    return {
      manufacturer,
      series: p.series.filter((s) => s.manufacturer_id === id),
      item_count: p.items.filter((r) => r.manufacturer.id === id).length,
      public_section_key: group?.key,
    };
  }
  getManufacturer(id: string) {
    return this.read((p) => this.maker(p, id));
  }
  getSeries(id: string) {
    return this.read((p) => {
      const series = p.series.find((s) => s.id === id);
      if (!series) throw Error('DESKTOP_UNKNOWN_SERIES');
      return {
        series,
        manufacturer: this.maker(p, series.manufacturer_id).manufacturer,
        item_count: series.item_count,
      };
    });
  }
  private async holdings() {
    const rows = await this.workspace.rows();
    return new Set(
      rows
        .filter((r) => sectionOfLocal(r) === 'collection')
        .map((r) => r.catalogueItemId)
        .filter((x): x is string => !!x),
    );
  }
  collectionCounts() {
    return defer(async () => {
      const [p, ids] = await Promise.all([this.pack(), this.holdings()]);
      const counts: CatalogueCollectionCounts = { groups: {}, manufacturers: {}, series: {} };
      const inc = (record: Record<string, number>, key: string) =>
        (record[key] = (record[key] ?? 0) + 1);
      for (const id of ids) {
        const item = p.byId.get(id);
        if (!item) continue;
        inc(counts.manufacturers, item.manufacturer.id);
        if (item.series) inc(counts.series, item.series.id);
        for (const g of p.groups) if (belongs(p, item, g.key)) inc(counts.groups, g.key);
      }
      return counts;
    });
  }
  getSeriesProgress(id: string) {
    return defer(async () => {
      const [p, ids] = await Promise.all([this.pack(), this.holdings()]);
      const series = p.series.find((s) => s.id === id);
      const all = p.items.filter((r) => r.series?.id === id);
      if (
        !series ||
        series.release_state !== 'completed' ||
        series.catalogue_completeness !== 'complete' ||
        series.expected_item_count !== all.length
      )
        throw Error('INCOMPLETE_SERIES');
      const missing = all.filter((r) => !ids.has(r.id)).map((r) => r.id);
      return {
        ...series,
        scope_kind: 'series',
        scope_key: id,
        total_positions: all.length,
        owned_positions: all.length - missing.length,
        missing_positions: missing.length,
        missing_catalogue_item_ids: missing,
      };
    });
  }
  listOwnedCopies(id: string, page = 1, activeOnly = false) {
    return defer(async () => {
      const name = this.workspace.libraries().find((r) => r.id === this.workspace.active())?.name;
      const rows = (await this.workspace.rows()).filter(
        (r) =>
          r.catalogueItemId === id &&
          sectionOfLocal(r) !== 'trash' &&
          (!activeOnly || r.lifecycleStatus === 'owned'),
      );
      return {
        items: pageOf(rows, page, 20).items.map((r) => ({
          id: r.id,
          name: r.name,
          created_at: r.createdAt,
          collection_name: name,
        })),
        has_more: page * 20 < rows.length,
      };
    });
  }
  private project(
    r: CatalogueItemReference,
    owned: Set<string>,
    stars: Set<string>,
  ): CatalogueItemReference {
    return {
      ...r,
      owned: owned.has(r.id),
      wishlist_item_id: stars.has(r.id) ? r.id : null,
      wishlist_state: stars.has(r.id) ? 'active' : null,
    };
  }
  getItem(id: string) {
    return defer(async () => {
      const r = (await this.pack()).byId.get(id);
      if (!r) throw Error('DESKTOP_UNKNOWN_MODEL');
      return this.project(r, await this.holdings(), new Set(this.workspace.favourites()));
    });
  }
  getExecutions(id: string, page = 1, size = 100) {
    return this.read((p) => {
      const rows = p.executions[id] ?? [];
      return {
        ...pageOf(rows, page, size),
        catalogue_item_id: id,
        has_more: page * size < rows.length,
      };
    });
  }
  listItems(q: CatalogueItemQuery = {}) {
    return defer(async () => {
      const [p, held] = await Promise.all([this.pack(), this.holdings()]);
      const favourite = new Set(this.workspace.favourites());
      const terms = normalize(q.q ?? '').split(' ');
      const rows = p.items.filter(
        (r) =>
          (!q.manufacturerId || q.manufacturerId === r.manufacturer.id) &&
          (!q.manufacturerGroup || belongs(p, r, q.manufacturerGroup)) &&
          (!q.presentationGroup || belongs(p, r, q.presentationGroup)) &&
          (!q.seriesId || r.series?.id === q.seriesId) &&
          (!q.scaleId || r.scale?.id === q.scaleId) &&
          (!q.brandId || r.brand?.id === q.brandId) &&
          (!q.ownership || q.ownership === 'all' || held.has(r.id) === (q.ownership === 'owned')) &&
          terms.every((t) => p.terms.get(r.id)?.includes(t)),
      );
      const sort = (r: CatalogueItemReference) =>
        q.sort === 'title'
          ? r.name
          : q.sort === 'article'
            ? (r.article_number ?? '')
            : [
                catalogueMakerLabel(r),
                r.series?.name,
                r.issue_number,
                r.guide?.number || r.model_numbers?.[0]?.code,
                r.name,
              ].join(' ');
      rows.sort((a, b) =>
        q.sort === 'newest'
          ? b.created_at.localeCompare(a.created_at)
          : this.compare(sort(a), sort(b)),
      );
      const page = pageOf(rows, q.page ?? 1, q.pageSize ?? 24);
      return { ...page, items: page.items.map((r) => this.project(r, held, favourite)) };
    });
  }
  isNotFound(e: unknown) {
    return e instanceof Error && e.message.startsWith('DESKTOP_UNKNOWN_');
  }
  errorMessage(error: unknown) {
    return this.isNotFound(error)
      ? $localize`:@@catalogueErrorNotFound:This Catalogue record is unavailable.`
      : $localize`:@@catalogueErrorUnavailable:We could not load the Catalogue. Try again.`;
  }
}
