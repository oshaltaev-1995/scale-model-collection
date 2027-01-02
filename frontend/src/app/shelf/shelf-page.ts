import { NgTemplateOutlet } from '@angular/common';
import { MOBILE_WORKSPACE } from '../mobile/mobile-mode';
import { ShelfReports } from './shelf-reports';
import {
  Component,
  computed,
  effect,
  untracked,
  inject,
  signal,
  DestroyRef,
  LOCALE_ID,
  viewChild,
} from '@angular/core';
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
import { injectPhoneLayout, pageForSize, PHONE_PAGE_SIZE } from '../ui/phone-layout';
import { CataloguePreview } from '../ui/catalogue-preview';
import { SearchablePicker } from '../ui/searchable-picker';
import { ShelfCatalogue } from './shelf-catalogue';
import { ShelfCover } from './shelf-cover';
import { ShelfManufacturer } from './shelf-manufacturer';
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
    NgTemplateOutlet,
    CataloguePreview,
    RouterLink,
    SectionIcon,
    CataloguePagination,
    ShelfPdf,
    ShelfReports,
    CatalogueFilterToolbar,
    SearchablePicker,
    ShelfManufacturer,
    ShelfTrash,
    ShelfCover,
    ShelfCatalogue,
  ],
  templateUrl: './shelf-page.html',
  styleUrls: ['./shelf-page.scss', './shelf-phone.scss'],
})
export class ShelfPage {
  private readonly mobile = inject(MOBILE_WORKSPACE);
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
  protected readonly scopeLabels = {
    collection: $localize`:@@shelfSearchSection:In my collection`,
    duplicates: $localize`:@@shelfSearchDuplicates:In duplicates`,
    archive: $localize`:@@shelfSearchArchive:In the archive`,
    trash: '',
  };
  protected readonly formatCount = new Intl.NumberFormat(inject(LOCALE_ID)).format;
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
  private readonly phone = injectPhoneLayout();
  protected readonly phoneGrid = computed(
    () => this.phone() && !this.list() && this.section() !== 'trash',
  );
  // One grid avoids a half-empty row for every maker with an odd number of models.
  protected readonly shelves = computed<ReturnType<typeof groupShelf>>(() =>
    this.phoneGrid() ? [{ name: '', id: null, items: this.rows() }] : groupShelf(this.rows()),
  );
  private readonly pageSize = computed(() => (this.phoneGrid() ? PHONE_PAGE_SIZE : PAGE_SIZE));
  private requestedSize = this.pageSize();
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly pageCount = computed(() => Math.ceil(this.total() / this.pageSize()));
  protected readonly filters = signal<ShelfFilters>({ q: '', manufacturer: '', sort: 'catalogue' });
  protected readonly filtered = computed(() => {
    const { q, manufacturer, missingManufacturer, sort } = this.filters();
    return !!(q || manufacturer || missingManufacturer || sort !== 'catalogue');
  });
  protected readonly manufacturers = signal<string[]>([]);
  private readonly hasMissing = signal(false);
  protected readonly manufacturerCounts = signal<Record<string, number> | undefined>(undefined);
  protected groupCount(name: string, onPage: number) {
    const counts = this.manufacturerCounts();
    if (counts && Object.hasOwn(counts, name)) return counts[name];
    return this.pageCount() === 1 ? onPage : undefined;
  }
  protected readonly manufacturerOptions = computed(() => {
    const choices = this.manufacturers().map((label) => ({ value: 'name:' + label, label }));
    // Editing the last copy by a maker can remove that maker from the options.
    // Keep the active filter visible until it is explicitly cleared.
    const selected = this.filters().manufacturer;
    if (selected && !this.manufacturers().includes(selected))
      choices.push({ value: 'name:' + selected, label: selected });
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
  private readonly toolbar = viewChild.required(CatalogueFilterToolbar);
  protected inCatalogue = false;
  protected catalogueSearch = '';
  protected catalogueQuery: Pick<ShelfFilters, 'q' | 'sort'> = { q: '', sort: 'catalogue' };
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
          this.inCatalogue = false;
          this.manufacturers.set([]);
          this.manufacturerCounts.set(undefined);
          this.hasMissing.set(false);
          this.restored.set(null);
          this.restoreFailed.set(false);
          this.purgeStatus.set(null);
        }
        // The quick maker filter is independent of the collapsible search controls.
        if (changed || previous.q !== filters.q || previous.sort !== filters.sort)
          this.expanded =
            (!this.mobile &&
              (!!filters.q ||
                filters.sort !== 'catalogue' ||
                (section === 'trash' && this.filtered()))) ||
            (!changed && this.expanded);
      } else if (page === this.page() && this.requestedSize === this.pageSize()) return;
      this.section.set(section);
      this.page.set(page);
      this.load();
    });
    effect(() => {
      const size = this.pageSize();
      untracked(() => {
        if (this.requestedSize === size) return;
        const page = pageForSize(this.page(), this.requestedSize, size);
        if (page === this.page()) this.load();
        else this.go(page, true);
      });
    });
  }
  protected selectSection(event: MouseEvent, key: ShelfView) {
    // The catalogue is inline. Re-selecting this section does not change the route.
    if (key !== this.section() || event.button !== 0) return;
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    this.inCatalogue = false;
  }
  protected findInCatalogue() {
    this.inCatalogue = true;
    this.toolbar().focusSearch();
  }
  protected updateSearch(value: string) {
    if (this.inCatalogue) this.catalogueSearch = value;
    else this.search = value;
  }
  protected applyFilters(sort?: ShelfFilters['sort']) {
    if (this.inCatalogue) {
      this.catalogueSearch = this.catalogueSearch.trim();
      this.catalogueQuery = { q: this.catalogueSearch, sort: sort ?? this.catalogueQuery.sort };
      return;
    }
    if (sort) this.sort = sort;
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
    this.updateSearch('');
    if (!this.inCatalogue) this.manufacturer = '';
    this.applyFilters('catalogue');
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
    this.requestedSize = this.pageSize();
    this.request = this.api
      .shelf(this.page(), this.requestedSize, this.section(), this.filters(), true)
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: (result) => {
          this.total.set(result.total);
          this.manufacturers.set(result.manufacturers ?? []);
          this.manufacturerCounts.set(result.manufacturer_counts);
          this.hasMissing.set(!!result.has_missing_manufacturer);
          if (this.page() > Math.max(this.pageCount(), 1)) {
            // Do not trap Back on a page that ceased to exist after a restore or deletion.
            this.go(Math.max(1, this.pageCount()), true);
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
  protected go(page: number, replaceUrl = false) {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { page: page === 1 ? null : page },
      queryParamsHandling: 'merge',
      fragment: 'models',
      replaceUrl,
    });
  }
  protected choose(list: boolean) {
    const size = this.phone() && !list ? PHONE_PAGE_SIZE : PAGE_SIZE;
    const page = pageForSize(this.page(), this.requestedSize, size);
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { view: list ? 'list' : null, page: page === 1 ? null : page },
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
