import { ShelfReports } from './shelf-reports';
import { Component, computed, inject, signal, DestroyRef, LOCALE_ID } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import { CollectionService, ShelfCard, ShelfFilters, ShelfView } from '../core/collection.service';
import { CataloguePagination } from '../catalogue/catalogue-pagination';
import {
  SectionIcon,
  sectionLabels,
  shelfViews,
  sectionOf,
  shelfSection,
  sectionTitles,
} from './shelf-sections';
import { CatalogueFilterToolbar } from '../catalogue/catalogue-filter-toolbar';
import { CataloguePreview } from '../ui/catalogue-preview';
import { SearchablePicker } from '../ui/searchable-picker';
import { ShelfCover } from './shelf-cover';
import { ShelfTrash } from './shelf-trash';
import { ShelfPdf } from './shelf-pdf';

const PAGE_SIZE = 48;

export function groupShelf(items: ShelfCard[]) {
  const groups = new Map<
    string,
    { name: string; id: string | null; sectionKey?: string; items: ShelfCard[] }
  >();
  for (const item of items) {
    const name = item.manufacturer?.trim() || '';
    const key = name.toLocaleLowerCase().replace(/\s+/gu, ' ');
    let group = groups.get(key);
    if (!group) {
      group = { name, id: null, items: [] };
      groups.set(key, group);
    }
    if (item.catalogue_section_key === 'saratov-lineage') {
      group.sectionKey = item.catalogue_section_key;
    }
    group.id ??= item.manufacturer_id;
    group.items.push(item);
  }
  return [...groups.values()].sort((a, b) =>
    a.name && b.name ? a.name.localeCompare(b.name) : Number(!a.name) - Number(!b.name),
  );
}

@Component({
  selector: 'app-shelf-page',
  imports: [
    CataloguePreview,
    RouterLink,
    SectionIcon,
    CataloguePagination,
    ShelfPdf,
    ShelfReports,
    CatalogueFilterToolbar,
    SearchablePicker,
    ShelfTrash,
    ShelfCover,
  ],
  templateUrl: './shelf-page.html',
  styleUrl: './shelf-page.scss',
})
export class ShelfPage {
  private readonly api = inject(CollectionService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroy = inject(DestroyRef);
  private readonly params = toSignal(this.route.queryParamMap, {
    initialValue: this.route.snapshot.queryParamMap,
  });
  private request?: Subscription;
  protected readonly sections = shelfViews;
  protected readonly labels = sectionLabels;
  protected readonly titles = sectionTitles;
  protected readonly section = signal<ShelfView>('collection');
  protected readonly target = computed(() =>
    this.section() === 'collection' ? null : this.section(),
  );
  protected readonly location = computed(() => ({
    section: this.target(),
    view: this.list() ? 'list' : null,
  }));
  protected readonly list = computed(() => this.params().get('view') === 'list');
  protected readonly loading = signal(true);
  protected readonly failed = signal(false);
  private readonly retriedImages = new Set<string>();
  protected readonly rows = signal<ShelfCard[]>([]);
  protected readonly shelves = computed(() => groupShelf(this.rows()));
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly pageCount = computed(() => Math.ceil(this.total() / PAGE_SIZE));
  protected readonly filters = signal<ShelfFilters>({ q: '', manufacturer: '', sort: 'catalogue' });
  protected readonly filtered = computed(() => {
    const { q, manufacturer, missingManufacturer, sort } = this.filters();
    return !!(q || manufacturer || missingManufacturer || sort !== 'catalogue');
  });
  protected readonly manufacturers = signal<string[]>([]);
  private readonly hasMissing = signal(false);
  protected readonly manufacturerOptions = computed(() => {
    const choices = this.manufacturers().map((label) => ({ value: 'name:' + label, label }));
    if (this.hasMissing() || this.filters().missingManufacturer)
      choices.push({
        value: 'missing',
        label: $localize`:@@shelfUnknown:Manufacturer not specified`,
      });
    return choices;
  });
  protected readonly modelParams = computed(() => ({
    ...this.location(),
    page: this.page() > 1 ? this.page() : null,
    q: this.filters().q || null,
    manufacturer: this.filters().manufacturer || null,
    missing_manufacturer: this.filters().missingManufacturer ? 1 : null,
    sort: this.filters().sort === 'catalogue' ? null : this.filters().sort,
  }));
  protected search = '';
  protected manufacturer = '';
  protected sort: ShelfFilters['sort'] = 'catalogue';
  protected expanded = false;
  protected readonly restoring = signal('');
  protected readonly restored = signal<{ id: string; name: string; section: string } | null>(null);
  protected readonly restoreFailed = signal(false);
  protected readonly purgeStatus = signal<'done' | 'failed' | null>(null);
  constructor() {
    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((params) => {
      const n = Number(params.get('page'));
      const page = Number.isSafeInteger(n) && n > 0 ? n : 1;
      const key = params.get('section');
      const section = key === 'trash' ? key : shelfSection(key);
      const order = params.get('sort');
      const filters: ShelfFilters = {
        q: params.get('q')?.trim().slice(0, 200) ?? '',
        manufacturer: params.get('manufacturer')?.trim().slice(0, 240) ?? '',
        ...(params.get('missing_manufacturer') === '1'
          ? { missingManufacturer: true, manufacturer: '' }
          : {}),
        sort: order === 'title' || order === 'article' ? order : 'catalogue',
      };
      const previous = this.filters();
      const changed = section !== this.section() || !this.request;
      if (
        changed ||
        previous.q !== filters.q ||
        previous.manufacturer !== filters.manufacturer ||
        previous.missingManufacturer !== filters.missingManufacturer ||
        previous.sort !== filters.sort
      ) {
        this.filters.set(filters);
        this.search = filters.q;
        this.manufacturer = filters.missingManufacturer
          ? 'missing'
          : filters.manufacturer
            ? 'name:' + filters.manufacturer
            : '';
        this.sort = filters.sort;
        if (changed) {
          this.manufacturers.set([]);
          this.hasMissing.set(false);
          this.restored.set(null);
          this.restoreFailed.set(false);
          this.purgeStatus.set(null);
        }
        this.expanded = this.filtered() || (!changed && this.expanded);
      } else if (page === this.page()) return;
      this.section.set(section);
      this.page.set(page);
      this.load();
    });
  }
  protected applyFilters() {
    this.search = this.search.trim();
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        ...this.location(),
        q: this.search || null,
        manufacturer: this.manufacturer.startsWith('name:') ? this.manufacturer.slice(5) : null,
        missing_manufacturer: this.manufacturer === 'missing' ? 1 : null,
        sort: this.sort === 'catalogue' ? null : this.sort,
      },
    });
  }
  protected clearFilters() {
    this.search = this.manufacturer = '';
    this.sort = 'catalogue';
    this.applyFilters();
  }
  protected purge(row: ShelfCard) {
    if (!row.recovery || this.restoring() || this.section() !== 'trash') return;
    this.restoring.set(row.id);
    this.restored.set(null);
    this.restoreFailed.set(false);
    this.purgeStatus.set(null);
    const complete = (result: 'done' | 'failed') => {
      this.restoring.set('');
      if (this.section() === 'trash') {
        this.purgeStatus.set(result);
        this.load();
      }
    };
    this.api
      .purgeItem({ id: row.id, ...row.recovery })
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: () => complete('done'),
        error: () => complete('failed'),
      });
  }
  protected restore(row: ShelfCard) {
    if (!row.recovery || this.restoring() || this.section() !== 'trash') return;
    this.restoring.set(row.id);
    this.restored.set(null);
    this.restoreFailed.set(false);
    this.purgeStatus.set(null);
    this.api
      .restoreItem({ id: row.id, ...row.recovery })
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: (item) => {
          this.restoring.set('');
          if (this.section() === 'trash')
            this.restored.set({ id: item.id, name: item.name, section: sectionOf(item) });
          this.load();
        },
        error: () => {
          this.restoring.set('');
          if (this.section() === 'trash') {
            this.restoreFailed.set(true);
            this.load();
          }
        },
      });
  }
  protected load() {
    this.request?.unsubscribe();
    this.loading.set(true);
    this.failed.set(false);
    this.request = this.api
      .shelf(this.page(), PAGE_SIZE, this.section(), this.filters(), true)
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: (result) => {
          this.total.set(result.total);
          this.manufacturers.set(result.manufacturers ?? []);
          this.hasMissing.set(!!result.has_missing_manufacturer);
          if (this.page() > Math.max(this.pageCount(), 1)) {
            this.go(Math.max(1, this.pageCount()));
            return;
          }
          this.retriedImages.clear();
          this.rows.set(result.items);
          this.loading.set(false);
        },
        error: () => {
          this.failed.set(true);
          this.loading.set(false);
        },
      });
  }
  protected go(page: number) {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { page: page === 1 ? null : page },
      queryParamsHandling: 'merge',
      fragment: 'models',
    });
  }
  protected choose(list: boolean) {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { view: list ? 'list' : null },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }
  private readonly language = inject(LOCALE_ID).startsWith('ru') ? 'ru' : 'en';
  protected variant(row: ShelfCard) {
    const choice = row.catalogue_selection;
    return [choice?.generation?.[this.language], choice?.execution?.[this.language]]
      .filter(Boolean)
      .join(' · ');
  }
  protected metadata(row: ShelfCard) {
    return [
      row.scale,
      row.model_number,
      row.issue_number ? '#' + row.issue_number : null,
      row.catalogue_selection?.colour?.[this.language] ?? row.colour,
    ]
      .filter(Boolean)
      .join(' · ');
  }
  protected imageFailed(row: ShelfCard) {
    const replace = (display_image: ShelfCard['display_image']) => {
      this.rows.update((rows) => rows.map((it) => (it === row ? { ...it, display_image } : it)));
    };
    if (this.retriedImages.has(row.id)) {
      replace(null);
      return;
    }
    this.retriedImages.add(row.id);
    this.api
      .getItem(row.id)
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: (r) =>
          replace(
            r.display_image?.url && r.display_image.url !== row.display_image?.url
              ? r.display_image
              : null,
          ),
        error: () => replace(null),
      });
  }
}
