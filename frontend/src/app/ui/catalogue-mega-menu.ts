import {
  afterRenderEffect,
  Component,
  computed,
  ElementRef,
  inject,
  LOCALE_ID,
  OnDestroy,
  output,
  signal,
  viewChild,
  viewChildren,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';

import { catalogueSectionKey, CatalogueSeries } from '../core/catalogue.service';
import {
  CatalogueNavigationData,
  CatalogueNavigationScope,
  CatalogueNavigationService,
  NavigationGroup,
  NavigationManufacturer,
} from './catalogue-navigation.service';

interface NavigationEntry {
  key: string;
  label: string;
  link: string[];
  query: { maker?: string };
  scope: CatalogueNavigationScope;
  expandable: boolean;
  childrenKind?: 'manufacturers';
  placeholder?: boolean;
}

@Component({
  selector: 'app-catalogue-mega-menu',
  imports: [RouterLink],
  templateUrl: './catalogue-mega-menu.html',
  styleUrl: './catalogue-mega-menu.scss',
})
export class CatalogueMegaMenu implements OnDestroy {
  private readonly navigation = inject(CatalogueNavigationService);
  private readonly locale = inject(LOCALE_ID);
  private readonly collator = new Intl.Collator(this.locale, {
    sensitivity: 'base',
    numeric: true,
  });
  private readonly toggles = viewChildren<ElementRef<HTMLButtonElement>>('sectionToggle');
  private readonly backButton = viewChild<ElementRef<HTMLButtonElement>>('backToManufacturers');
  private readonly returnFocusKey = signal<string | null>(null);
  private menuRequest?: Subscription;
  private seriesRequest?: Subscription;
  private menuGeneration = 0;
  private seriesGeneration = 0;

  readonly dismissed = output<void>();
  protected readonly data = signal<CatalogueNavigationData | null>(null);
  protected readonly loading = signal(true);
  protected readonly error = signal(false);
  protected readonly selected = signal<NavigationEntry | null>(null);
  protected readonly parent = signal<NavigationEntry | null>(null);
  protected readonly manufacturers = signal<NavigationEntry[]>([]);
  protected readonly series = signal<CatalogueSeries[]>([]);
  protected readonly seriesLoading = signal(false);
  protected readonly seriesError = signal(false);
  protected readonly entries = computed(() => this.sections(this.data()));
  protected readonly activeRootKey = computed(() => this.parent()?.key || this.selected()?.key);

  constructor() {
    afterRenderEffect(() => {
      if (this.selected() && window.matchMedia?.('(max-width: 600px)').matches) {
        const back = this.backButton()?.nativeElement;
        back?.focus({ preventScroll: true });
        back?.scrollIntoView?.({ block: 'nearest' });
      }
    });
    afterRenderEffect(() => {
      const key = this.returnFocusKey();
      if (!key) return;
      const nested = !!this.selected();
      const toggle = this.toggles().find(
        (row) =>
          row.nativeElement.dataset['sectionKey'] === key &&
          !!row.nativeElement.closest('.child-manufacturer-list') === nested,
      );
      if (!toggle) return;
      this.returnFocusKey.set(null);
      toggle.nativeElement.focus({ preventScroll: true });
      toggle.nativeElement.scrollIntoView?.({ block: 'nearest' });
    });
    this.load();
  }

  ngOnDestroy(): void {
    ++this.menuGeneration;
    ++this.seriesGeneration;
    this.menuRequest?.unsubscribe();
    this.seriesRequest?.unsubscribe();
  }

  protected load(): void {
    const generation = ++this.menuGeneration;
    this.menuRequest?.unsubscribe();
    this.loading.set(true);
    this.error.set(false);
    this.menuRequest = this.navigation.menu().subscribe({
      next: (data) => {
        if (generation !== this.menuGeneration) return;
        this.data.set(data);
        this.loading.set(false);
      },
      error: () => {
        if (generation !== this.menuGeneration) return;
        this.error.set(true);
        this.loading.set(false);
      },
    });
  }

  protected select(entry: NavigationEntry): void {
    if (this.selected()?.key === entry.key) {
      this.back();
      return;
    }
    this.returnFocusKey.set(null);
    this.parent.set(null);
    this.selected.set(entry);
    this.loadSelection();
  }

  protected selectManufacturer(entry: NavigationEntry): void {
    if (!entry.expandable) return;
    this.returnFocusKey.set(null);
    this.parent.set(this.selected());
    this.selected.set(entry);
    this.loadSelection();
  }

  protected loadSelection(): void {
    const entry = this.selected();
    if (!entry) return;
    const generation = ++this.seriesGeneration;
    this.seriesRequest?.unsubscribe();
    this.manufacturers.set([]);
    this.series.set([]);
    this.seriesError.set(false);
    this.seriesLoading.set(true);
    if (entry.childrenKind === 'manufacturers' && entry.scope.kind === 'group') {
      this.seriesRequest = this.navigation.manufacturers(entry.scope.key).subscribe({
        next: (rows) => {
          if (generation !== this.seriesGeneration || this.selected()?.key !== entry.key) return;
          this.manufacturers.set(
            rows
              .filter((row) => (row.item_count ?? 0) > 0)
              .map((row) => this.manufacturerEntry(row)),
          );
          this.seriesLoading.set(false);
        },
        error: () => {
          if (generation !== this.seriesGeneration || this.selected()?.key !== entry.key) return;
          this.seriesError.set(true);
          this.seriesLoading.set(false);
        },
      });
      return;
    }
    this.seriesRequest = this.navigation.series(entry.scope).subscribe({
      next: (rows) => {
        if (generation !== this.seriesGeneration || this.selected()?.key !== entry.key) return;
        this.series.set(
          [...rows].sort((a, b) => this.collator.compare(this.seriesName(a), this.seriesName(b))),
        );
        this.seriesLoading.set(false);
      },
      error: () => {
        if (generation !== this.seriesGeneration || this.selected()?.key !== entry.key) return;
        this.seriesError.set(true);
        this.seriesLoading.set(false);
      },
    });
  }

  protected back(): void {
    const key = this.selected()?.key;
    const parent = this.parent();
    this.parent.set(null);
    ++this.seriesGeneration;
    this.seriesRequest?.unsubscribe();
    this.selected.set(parent);
    this.manufacturers.set([]);
    this.series.set([]);
    this.seriesLoading.set(false);
    this.seriesError.set(false);
    if (key) this.returnFocusKey.set(key);
    if (parent) this.loadSelection();
  }

  protected backLabel(): string {
    const parent = this.parent();
    return parent
      ? $localize`:@@catalogueBackToSection:Back to ${parent.label}:SECTION_NAME:`
      : $localize`:@@catalogueBackToManufacturers:Back to manufacturers`;
  }

  protected seriesName(series: CatalogueSeries): string {
    return series.display_name || series.name;
  }

  protected seriesLink(series: CatalogueSeries): string[] {
    return ['/catalogue/series', series.public_slug || series.id];
  }

  protected allModelsLink(entry: NavigationEntry): string[] {
    return entry.childrenKind === 'manufacturers' ? ['/catalogue/search'] : entry.link;
  }

  protected allModelsQuery(entry: NavigationEntry): { maker?: string } {
    return entry.childrenKind === 'manufacturers' && entry.scope.kind === 'group'
      ? { maker: entry.scope.key }
      : entry.query;
  }

  protected expandLabel(entry: NavigationEntry): string {
    return $localize`:@@catalogueBrowseSection:Browse section: ${entry.label}:SECTION_NAME:`;
  }

  private groupName(group: NavigationGroup): string {
    if (group.key === 'nash-avtoprom')
      return $localize`:@@cataloguePublicMakerNap:Nash Avtoprom (NAP)`;
    if (group.key === 'saratov-lineage')
      return $localize`:@@cataloguePublicMakerSaratov:Saratov line`;
    return (
      group.display_name || group.name || (group.key === 'deagostini' ? 'DeAgostini' : group.key)
    );
  }

  private sections(data: CatalogueNavigationData | null): NavigationEntry[] {
    if (!data) return [];
    const groups = data.groups.filter((group) => group.item_count > 0);
    const groupedManufacturers = new Set(
      groups.map((group) => group.landing_manufacturer_id).filter(Boolean),
    );
    const entries: NavigationEntry[] = groups.map((group) => ({
      key: `group:${group.key}`,
      label: this.groupName(group),
      link: catalogueSectionKey(group.key)
        ? ['/catalogue/sections', group.key]
        : group.landing_manufacturer_id
          ? ['/catalogue/manufacturers', group.landing_manufacturer_id]
          : ['/catalogue'],
      query:
        catalogueSectionKey(group.key) || group.landing_manufacturer_id ? {} : { maker: group.key },
      scope: {
        kind: 'group',
        key: group.key,
        landingManufacturerId: group.landing_manufacturer_id,
      },
      expandable:
        group.navigation_kind === 'manufacturer_children'
          ? (group.manufacturer_count ?? 0) > 0
          : (group.series_count ??
              (!catalogueSectionKey(group.key) && group.landing_manufacturer_id
                ? data.manufacturers.find((row) => row.id === group.landing_manufacturer_id)
                    ?.series_count
                : 0) ??
              0) > 0,
      childrenKind: group.navigation_kind === 'manufacturer_children' ? 'manufacturers' : undefined,
    }));
    for (const manufacturer of data.manufacturers) {
      if (
        groupedManufacturers.has(manufacturer.id) ||
        (!(manufacturer.item_count ?? 0) && !manufacturer.is_catalogue_placeholder)
      )
        continue;
      entries.push(this.manufacturerEntry(manufacturer));
    }
    return [...new Map(entries.map((entry) => [entry.key, entry])).values()].sort(
      (a, b) => this.collator.compare(a.label, b.label) || a.key.localeCompare(b.key),
    );
  }

  private manufacturerEntry(manufacturer: NavigationManufacturer): NavigationEntry {
    return {
      key: `manufacturer:${manufacturer.id}`,
      label: manufacturer.navigation_label || manufacturer.display_name || manufacturer.name,
      link: ['/catalogue/manufacturers', manufacturer.public_slug || manufacturer.id],
      query: {},
      scope: { kind: 'manufacturer', id: manufacturer.id },
      expandable: (manufacturer.series_count ?? 0) > 0,
      placeholder: manufacturer.is_catalogue_placeholder && !(manufacturer.item_count ?? 0),
    };
  }
}
