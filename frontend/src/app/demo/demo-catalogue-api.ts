import type { CatalogueItemReference, CatalogueProgress } from '../core/catalogue.service';
import {
  demoError,
  demoUnsupported,
  matchesSearch,
  paginate,
  type DemoRequest,
} from './demo-collections';
import type { DemoState } from './demo-state';

const unique = <T extends { id: string }>(rows: T[]) => [
  ...new Map(rows.map((row) => [row.id, row])).values(),
];
const missing = () => demoError(404, 'CATALOGUE_ITEM_NOT_FOUND');
const seedTimestamp = '2026-11-15T00:00:00Z';

export function catalogueRequest(
  state: DemoState,
  catalogue: CatalogueItemReference[],
  { method, path, query }: DemoRequest,
): unknown {
  if (method !== 'GET') throw demoUnsupported();
  const owned = new Set(
    state.items
      .filter((row) => !row.deleted_at && row.lifecycle_status === 'owned')
      .map((row) => row.catalogue_item_id),
  );
  const wish = new Map<string, DemoState['wishlist'][number]>();
  for (const row of [...state.wishlist].sort(
    (a, b) => b.updated_at.localeCompare(a.updated_at) || a.id.localeCompare(b.id),
  )) {
    if (row.catalogue_item_id && !wish.has(row.catalogue_item_id))
      wish.set(row.catalogue_item_id, row);
  }
  const manufacturers = unique(catalogue.map((row) => row.manufacturer)).map((x) => ({
    ...x,
    item_count: catalogue.filter((y) => y.manufacturer.id === x.id).length,
    series_count: unique(
      catalogue.flatMap((y) => (y.manufacturer.id === x.id && y.series ? [y.series] : [])),
    ).length,
  }));
  const series = unique(catalogue.flatMap((row) => (row.series ? [row.series] : []))).map((s) => ({
    ...s,
    item_count: catalogue.filter((row) => row.series?.id === s.id).length,
    expected_item_count: null,
    catalogue_completeness: 'incomplete' as const,
  }));
  const brands = unique(catalogue.flatMap((row) => (row.brand ? [row.brand] : [])));
  const scales = unique(catalogue.flatMap((row) => (row.scale ? [row.scale] : [])));
  const project = (row: CatalogueItemReference): CatalogueItemReference => ({
    ...row,
    manufacturer: manufacturers.find((x) => x.id === row.manufacturer.id)!,
    series: series.find((x) => x.id === row.series?.id) ?? null,
    catalogue_section: null,
    owned: owned.has(row.id),
    wishlist_state: wish.get(row.id)?.state ?? null,
    wishlist_item_id: wish.get(row.id)?.id ?? null,
  });
  const progress = (id: string): CatalogueProgress => {
    const s = series.find((x) => x.id === id);
    if (!s) throw missing();
    const rows = catalogue.filter((row) => row.series?.id === id);
    const missingIds = rows.filter((row) => !owned.has(row.id)).map((row) => row.id);
    return {
      scope_kind: 'series',
      scope_key: id,
      label: s.display_name ?? s.name,
      route: '/catalogue/series/' + id,
      revision_id: id,
      revision_number: 1,
      revision_published_at: seedTimestamp,
      catalogue_completeness: 'incomplete',
      release_state: s.release_state ?? 'unknown',
      total_positions: rows.length,
      owned_positions: rows.length - missingIds.length,
      missing_positions: missingIds.length,
      missing_catalogue_item_ids: missingIds,
    };
  };
  const [, resource, key, sub] = path;
  if (resource === 'overview' && path.length === 2)
    return {
      manufacturer_count: manufacturers.length,
      series_count: series.length,
      item_count: catalogue.length,
      presentation_groups: [],
    };
  if (resource === 'manufacturer-groups' && path.length === 2) return { items: [], total: 0 };
  if (resource === 'progress' && path.length === 2)
    return { items: series.map((row) => progress(row.id)) };
  if (resource === 'brands' && path.length === 2)
    return paginate(
      brands.filter((row) => matchesSearch(query.get('q'), row.name)),
      query,
    );
  if (resource === 'scales' && path.length === 2) return paginate(scales, query);
  if (resource === 'manufacturers') {
    if (path.length === 2)
      return paginate(
        manufacturers.filter((row) => matchesSearch(query.get('q'), row.name, row.display_name)),
        query,
      );
    const row = manufacturers.find((x) => x.id === key);
    if (!row || path.length !== 3) throw missing();
    return {
      manufacturer: row,
      series: series.filter((x) => x.manufacturer_id === row.id),
      item_count: row.item_count,
    };
  }
  if (resource === 'series') {
    if (path.length === 2)
      return paginate(
        series.filter(
          (row) =>
            (!query.has('manufacturer_id') ||
              row.manufacturer_id === query.get('manufacturer_id')) &&
            matchesSearch(query.get('q'), row.name, row.display_name),
        ),
        query,
      );
    const row = series.find((x) => x.id === key);
    if (!row) throw missing();
    if (sub === 'progress' && path.length === 4) return progress(row.id);
    if (path.length !== 3) throw missing();
    return {
      series: row,
      manufacturer: manufacturers.find((x) => x.id === row.manufacturer_id),
      item_count: row.item_count,
    };
  }
  if (resource === 'items' && path.length === 2) {
    const rows = catalogue.filter((row) => {
      for (const [k, v] of [
        ['manufacturer_id', row.manufacturer.id],
        ['series_id', row.series?.id],
        ['brand_id', row.brand?.id],
        ['scale_id', row.scale?.id],
      ] as const) {
        if (query.has(k) && query.get(k) !== v) return false;
      }
      const ownership = query.get('ownership');
      return (
        (ownership !== 'owned' || owned.has(row.id)) &&
        (ownership !== 'missing' || !owned.has(row.id)) &&
        matchesSearch(
          query.get('q'),
          row.name,
          row.prototype_model,
          row.article_number,
          row.issue_number,
          row.manufacturer.name,
          row.brand?.name,
          ...row.aliases,
        )
      );
    });
    const sorter = new Intl.Collator(undefined, { numeric: true });
    const sort = query.get('sort');
    if (sort === 'title') rows.sort((a, b) => sorter.compare(a.name, b.name));
    if (sort === 'article')
      rows.sort((a, b) => sorter.compare(a.article_number ?? '', b.article_number ?? ''));
    if (sort === 'newest') rows.sort((a, b) => b.created_at.localeCompare(a.created_at));
    return paginate(rows.map(project), query);
  }
  if (resource === 'items') {
    const row = catalogue.find((x) => x.id === key);
    if (!row) throw missing();
    if (path.length === 3) return project(row);
    if (sub === 'owned-copies' && path.length === 4) {
      const copies = state.items
        .filter(
          (x) => x.catalogue_item_id === row.id && !x.deleted_at && x.lifecycle_status === 'owned',
        )
        .sort((a, b) => b.created_at.localeCompare(a.created_at) || a.id.localeCompare(b.id))
        .map(({ id, name, collection_id, created_at }) => ({
          id,
          name,
          created_at,
          collection_name: state.collections.find((x) => x.id === collection_id)!.name,
        }));
      const page = paginate(copies, query, 20);
      return { items: page.items, has_more: page.page * page.page_size < page.total };
    }
  }
  throw demoUnsupported();
}
