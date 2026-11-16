import {
  AfterViewInit,
  Component,
  ElementRef,
  inject,
  LOCALE_ID,
  OnDestroy,
  OnInit,
  signal,
  ViewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize, forkJoin, Subscription } from 'rxjs';

import {
  authoringDisplayName,
  AuthoringInput,
  AuthoringRecord,
  CatalogueAuthoringKind,
  CatalogueAuthoringService,
} from '../core/catalogue-authoring.service';
import {
  CatalogueBrand,
  CatalogueManufacturerGroup,
  CatalogueScale,
  CatalogueService,
} from '../core/catalogue.service';
import { SearchablePicker, SearchablePickerOption } from '../ui/searchable-picker';

@Component({
  imports: [FormsModule, RouterLink, SearchablePicker],
  selector: 'app-catalogue-manage-page',
  styleUrl: './catalogue-manage-page.scss',
  templateUrl: './catalogue-manage-page.html',
})
export class CatalogueManagePage implements OnInit, AfterViewInit, OnDestroy {
  @ViewChild('editorHeading') private editorHeading?: ElementRef<HTMLElement>;
  @ViewChild('newRecordButton') private newRecordButton?: ElementRef<HTMLButtonElement>;
  private readonly api = inject(CatalogueAuthoringService);
  private readonly catalogue = inject(CatalogueService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly locale = inject(LOCALE_ID);
  private request?: Subscription;
  private initialRecordRequest?: Subscription;
  private creationManufacturer = '';
  private focusTimer?: ReturnType<typeof setTimeout>;
  private returnScroll = 0;
  private returnRecordId: string | null = null;
  protected readonly kindTabs: CatalogueAuthoringKind[] = ['items', 'series', 'manufacturers'];
  protected readonly editorOpen = signal(false);
  protected readonly kind = signal<CatalogueAuthoringKind>('items');
  protected readonly records = signal<AuthoringRecord[]>([]);
  protected readonly manufacturers = signal<AuthoringRecord[]>([]);
  protected readonly series = signal<AuthoringRecord[]>([]);
  protected readonly brands = signal<CatalogueBrand[]>([]);
  protected readonly scales = signal<CatalogueScale[]>([]);
  protected readonly manufacturerGroups = signal<CatalogueManufacturerGroup[]>([]);
  protected readonly selected = signal<AuthoringRecord | null>(null);
  protected readonly loading = signal(true);
  protected readonly saving = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly conflict = signal(false);
  protected readonly exportParts = signal<number[]>([]);
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly pageSize = 24;
  protected query = '';
  protected listManufacturer = '';
  protected listSeries = '';
  protected name = '';
  protected displayNameEn = '';
  protected displayNameRu = '';
  protected descriptionEn = '';
  protected descriptionRu = '';
  protected manufacturerId = '';
  protected seriesId = '';
  protected articleNumber = '';
  protected issueNumber = '';
  protected officialWebsiteUrl = '';
  protected displayOrder = 0;
  protected showEmptyManufacturer = false;
  protected brandId = '';
  protected scaleId = '';
  protected prototypeModel = '';
  protected prototypeProductionYears = '';
  protected prototypeProductionYearsSource = '';
  protected colourName = '';
  protected releaseDate = '';
  protected releaseState: 'ongoing' | 'completed' | 'unknown' = 'unknown';
  protected catalogueCompleteness: 'complete' | 'incomplete' | 'unknown' = 'unknown';
  protected expectedItemCount: number | null = null;
  protected compositionSourceUrl = '';
  protected compositionSourceNote = '';
  protected releaseStart = '';
  protected releaseEnd = '';
  protected releaseDatePrecision: 'exact_day' | 'year' | 'unknown' = 'unknown';
  protected aliasesToAdd = '';

  ngOnInit(): void {
    const params = this.route.snapshot.queryParamMap;
    const requestedKind = params.get('kind');
    if (
      requestedKind === 'manufacturers' ||
      requestedKind === 'series' ||
      requestedKind === 'items'
    ) {
      this.kind.set(requestedKind);
    }
    this.query = params.get('q') ?? '';
    this.listManufacturer = params.get('maker') ?? '';
    this.listSeries = params.get('series') ?? '';
    if (this.kind() === 'series' && params.get('create') === '1') {
      this.creationManufacturer = params.get('manufacturer') ?? '';
      this.manufacturerId = this.creationManufacturer;
    }
    const requestedPage = Number(params.get('page'));
    if (Number.isInteger(requestedPage) && requestedPage > 0) this.page.set(requestedPage);
    this.loadOverview();
    const editId = params.get('edit');
    this.editorOpen.set(params.get('create') === '1' || Boolean(editId));
    if (editId) {
      this.initialRecordRequest = this.api.get(this.kind(), editId).subscribe({
        next: (record) => this.edit(record),
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
    }
  }
  ngAfterViewInit(): void {
    const params = this.route.snapshot.queryParamMap;
    if (params.get('create') === '1' || params.has('edit')) this.revealEditor();
  }
  ngOnDestroy(): void {
    this.request?.unsubscribe();
    this.initialRecordRequest?.unsubscribe();
    if (this.focusTimer) clearTimeout(this.focusTimer);
  }

  protected switchKind(kind: CatalogueAuthoringKind): void {
    this.initialRecordRequest?.unsubscribe();
    this.creationManufacturer = '';
    this.kind.set(kind);
    this.page.set(1);
    this.query = '';
    this.listManufacturer = '';
    this.listSeries = '';
    this.editorOpen.set(false);
    this.newRecord();
    this.loadList();
  }

  protected creationLabel(): string {
    switch (this.kind()) {
      case 'items':
        return $localize`:@@catalogueWorkspaceCreateModel:Create model`;
      case 'series':
        return $localize`:@@catalogueCreateSeriesAction:Create series`;
      case 'manufacturers':
        return $localize`:@@catalogueContextCreateManufacturer:Create manufacturer`;
    }
  }

  protected createRecord(): void {
    this.returnRecordId = null;
    this.returnScroll = window.scrollY;
    this.newRecord(true);
  }

  protected search(): void {
    this.page.set(1);
    this.newRecord();
    this.loadList();
  }

  protected listManufacturerChanged(value: string): void {
    this.listManufacturer = value;
    this.listSeries = '';
    this.search();
  }

  protected goToPage(nextPage: number): void {
    if (nextPage < 1 || nextPage > this.pageCount() || nextPage === this.page()) return;
    this.page.set(nextPage);
    this.newRecord();
    this.loadList();
  }

  protected pageCount(): number {
    return Math.max(1, Math.ceil(this.total() / this.pageSize));
  }

  protected resultSummary(): string {
    return $localize`:@@catalogueManageResultCount:${this.total()}:RECORD_COUNT: records`;
  }

  protected canSave(): boolean {
    return Boolean(
      this.name.trim() &&
      !this.saving() &&
      this.selected()?.editorial_state !== 'deleted' &&
      (this.kind() === 'manufacturers' || this.manufacturerId),
    );
  }

  protected saveDisabledReason(): string {
    if (this.saving()) return $localize`:@@catalogueSaveInProgress:Saving changes…`;
    const nameMissing = !this.name.trim();
    const manufacturerMissing = this.kind() !== 'manufacturers' && !this.manufacturerId;
    if (nameMissing && manufacturerMissing) {
      return $localize`:@@catalogueSaveNameAndManufacturerRequired:Enter a canonical name and choose a manufacturer / publisher to enable saving.`;
    }
    if (nameMissing) {
      return $localize`:@@catalogueSaveNameRequired:Enter a canonical name to enable saving.`;
    }
    if (manufacturerMissing) {
      return $localize`:@@catalogueSaveManufacturerRequired:Choose a manufacturer / publisher to enable saving.`;
    }
    return '';
  }

  protected editorTitle(): string {
    const selected = this.selected();
    const recordName = selected && this.displayLabel(selected);
    if (this.kind() === 'manufacturers') {
      return recordName
        ? $localize`:@@catalogueEditManufacturerTitle:Edit manufacturer: ${recordName}:RECORD_NAME:`
        : $localize`:@@catalogueNewManufacturerTitle:New manufacturer`;
    }
    if (this.kind() === 'series') {
      return recordName
        ? $localize`:@@catalogueEditSeriesTitle:Edit series: ${recordName}:RECORD_NAME:`
        : $localize`:@@catalogueNewSeriesTitle:New series`;
    }
    return recordName
      ? $localize`:@@catalogueEditModelTitle:Edit model: ${recordName}:RECORD_NAME:`
      : $localize`:@@catalogueNewModelTitle:New model`;
  }

  protected activeKindTabId(): string {
    return `catalogue-kind-${this.kind()}`;
  }

  protected navigateKindTabs(event: KeyboardEvent): void {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    const currentIndex = this.kindTabs.indexOf(this.kind());
    let nextIndex: number;
    if (event.key === 'Home') nextIndex = 0;
    else if (event.key === 'End') nextIndex = this.kindTabs.length - 1;
    else if (event.key === 'ArrowRight') nextIndex = (currentIndex + 1) % this.kindTabs.length;
    else nextIndex = (currentIndex - 1 + this.kindTabs.length) % this.kindTabs.length;
    this.switchKind(this.kindTabs[nextIndex]);
    const tablist = event.currentTarget as HTMLElement;
    setTimeout(() => {
      const selected = tablist.querySelector<HTMLElement>('[role="tab"][aria-selected="true"]');
      selected?.focus();
      selected?.scrollIntoView?.({ block: 'nearest', inline: 'center' });
    });
  }

  protected edit(record: AuthoringRecord, reveal = true): void {
    this.initialRecordRequest?.unsubscribe();
    if (record.editorial_state === 'deleted') {
      void this.router.navigate(['/catalogue/manage/items', record.id], {
        queryParams: { history: '1', return: this.workspaceReturnUrl() },
      });
      return;
    }
    if (reveal && !this.editorOpen()) {
      this.returnScroll = window.scrollY;
      this.returnRecordId = record.id;
    }
    this.selected.set(record);
    this.name = record.name;
    this.displayNameEn = record.display_name_en ?? '';
    this.displayNameRu = record.display_name_ru ?? '';
    this.descriptionEn = record.description_en ?? '';
    this.descriptionRu = record.description_ru ?? '';
    this.manufacturerId = record.manufacturer_id ?? '';
    this.seriesId = record.series_id ?? '';
    this.articleNumber = record.article_number ?? '';
    this.issueNumber = record.issue_number ?? '';
    this.officialWebsiteUrl = record.official_website_url ?? '';
    this.displayOrder = record.display_order ?? 0;
    this.showEmptyManufacturer = record.is_catalogue_placeholder ?? false;
    this.brandId = record.brand_id ?? '';
    this.scaleId = record.scale_id ?? '';
    this.prototypeModel = record.prototype_model ?? '';
    this.prototypeProductionYears = record.prototype_production_years ?? '';
    this.prototypeProductionYearsSource = record.prototype_production_years_source ?? '';
    this.colourName = record.colour_name ?? '';
    this.releaseDate = record.release_date ?? '';
    this.releaseState = record.release_state ?? 'unknown';
    this.catalogueCompleteness = record.catalogue_completeness ?? 'unknown';
    this.expectedItemCount = record.expected_item_count ?? null;
    this.compositionSourceUrl = record.composition_source_url ?? '';
    this.compositionSourceNote = record.composition_source_note ?? '';
    this.releaseStart = record.release_start ?? '';
    this.releaseEnd = record.release_end ?? '';
    this.releaseDatePrecision = record.release_date_precision ?? 'unknown';
    this.aliasesToAdd = '';
    this.error.set('');
    this.notice.set('');
    this.conflict.set(false);
    this.loadExportPlan(record);
    if (reveal) this.revealEditor();
  }

  protected newRecord(reveal = false): void {
    this.initialRecordRequest?.unsubscribe();
    this.selected.set(null);
    this.name = '';
    this.displayNameEn = '';
    this.displayNameRu = '';
    this.descriptionEn = '';
    this.descriptionRu = '';
    this.manufacturerId = this.creationManufacturer;
    this.seriesId = '';
    this.articleNumber = '';
    this.issueNumber = '';
    this.officialWebsiteUrl = '';
    this.displayOrder = 0;
    this.showEmptyManufacturer = false;
    this.brandId = '';
    this.scaleId = '';
    this.prototypeModel = '';
    this.prototypeProductionYears = '';
    this.prototypeProductionYearsSource = '';
    this.colourName = '';
    this.releaseDate = '';
    this.releaseState = 'unknown';
    this.catalogueCompleteness = 'unknown';
    this.expectedItemCount = null;
    this.compositionSourceUrl = '';
    this.compositionSourceNote = '';
    this.releaseStart = '';
    this.releaseEnd = '';
    this.releaseDatePrecision = 'unknown';
    this.aliasesToAdd = '';
    this.error.set('');
    this.notice.set('');
    this.conflict.set(false);
    this.exportParts.set([]);
    if (reveal) this.revealEditor();
  }

  protected returnToRecords(): void {
    if (this.saving()) return;
    this.editorOpen.set(false);
    this.initialRecordRequest?.unsubscribe();
    const item = this.returnRecordId;
    const scroll = this.returnScroll;
    if (this.focusTimer) clearTimeout(this.focusTimer);
    this.focusTimer = setTimeout(() => {
      this.focusTimer = undefined;
      const row = item && document.getElementById('catalogue-record-' + item);
      const target = row || this.newRecordButton?.nativeElement;
      target?.focus({ preventScroll: true });
      window.scrollTo({ top: scroll });
    });
  }

  protected save(addNext = false): void {
    if (!this.canSave()) return;
    const input = this.input();
    const selected = this.selected();
    this.saving.set(true);
    this.error.set('');
    this.notice.set('');
    this.conflict.set(false);
    const operation = selected
      ? this.api.update(this.kind(), selected, input)
      : this.api.create(this.kind(), input);
    operation.pipe(finalize(() => this.saving.set(false))).subscribe({
      next: (record) => {
        if (addNext) {
          const manufacturerId = this.manufacturerId;
          const seriesId = this.seriesId;
          const scaleId = this.scaleId;
          this.newRecord();
          this.manufacturerId = manufacturerId;
          this.seriesId = seriesId;
          this.scaleId = scaleId;
        } else this.edit(record, false);
        this.notice.set($localize`:@@catalogueAuthoringSaved:Catalogue record saved.`);
        this.loadOverview(false);
      },
      error: (error) => {
        this.conflict.set(this.api.isConflict(error));
        this.error.set(this.api.errorMessage(error));
      },
    });
  }

  protected reloadConflict(): void {
    const current = this.selected();
    if (!current) return;
    this.api.get(this.kind(), current.id).subscribe({
      next: (record) => this.edit(record, false),
      error: (error) => this.error.set(this.api.errorMessage(error)),
    });
  }

  protected lifecycle(action: 'publish' | 'archive'): void {
    const current = this.selected();
    if (!current || current.editorial_state === 'deleted' || this.saving()) return;
    if (
      action === 'archive' &&
      !globalThis.confirm(
        $localize`:@@catalogueArchiveConfirm:Archive ${current.name}:RECORD_NAME:?`,
      )
    )
      return;
    this.saving.set(true);
    this.api
      .action(this.kind(), current, action)
      .pipe(finalize(() => this.saving.set(false)))
      .subscribe({
        next: (record) => {
          this.edit(record, false);
          this.notice.set(
            action === 'publish'
              ? $localize`:@@cataloguePublishedNotice:Record published.`
              : $localize`:@@catalogueArchivedNotice:Record archived.`,
          );
          this.loadOverview(false);
        },
        error: (error) => {
          this.conflict.set(this.api.isConflict(error));
          this.error.set(this.api.errorMessage(error));
        },
      });
  }

  protected manufacturerOptions(): SearchablePickerOption[] {
    return this.manufacturers()
      .filter((row) => row.editorial_state !== 'archived')
      .map((row) => ({ value: row.id, label: this.displayLabel(row) }));
  }
  protected seriesOptions(): SearchablePickerOption[] {
    return this.series()
      .filter(
        (row) => row.editorial_state !== 'archived' && row.manufacturer_id === this.manufacturerId,
      )
      .map((row) => ({ value: row.id, label: this.displayLabel(row) }));
  }
  protected brandOptions(): SearchablePickerOption[] {
    return this.brands().map((row) => ({ value: row.id, label: row.name }));
  }
  protected scaleOptions(): SearchablePickerOption[] {
    return this.scales().map((row) => ({ value: row.id, label: row.display_name }));
  }
  protected manufacturerChanged(value: string): void {
    this.manufacturerId = value;
    if (!this.seriesOptions().some((row) => row.value === this.seriesId)) this.seriesId = '';
  }

  protected publicRecordPath(record: AuthoringRecord): string[] {
    return ['/catalogue', this.kind(), record.id];
  }

  protected displayLabel(record: AuthoringRecord): string {
    return authoringDisplayName(record, this.locale);
  }

  protected listManufacturerOptions(): SearchablePickerOption[] {
    const groups = this.manufacturerGroups().map((row) => ({
      value: `group:${row.key}`,
      label: row.display_name || row.name || row.key,
    }));
    const manufacturers = this.manufacturers()
      .filter((row) => row.editorial_state !== 'archived')
      .map((row) => ({ value: `manufacturer:${row.id}`, label: this.displayLabel(row) }));
    return [...groups, ...manufacturers];
  }

  protected listSeriesOptions(): SearchablePickerOption[] {
    const manufacturerId = this.listManufacturer.startsWith('manufacturer:')
      ? this.listManufacturer.slice(13)
      : '';
    return this.series()
      .filter(
        (row) =>
          row.editorial_state !== 'archived' &&
          (!manufacturerId || row.manufacturer_id === manufacturerId),
      )
      .map((row) => ({ value: row.id, label: this.displayLabel(row) }));
  }

  protected recordMeta(record: AuthoringRecord): string {
    if (this.kind() !== 'items') return '';
    const series = this.series().find((row) => row.id === record.series_id);
    const maker = this.manufacturers().find((row) => row.id === record.manufacturer_id);
    const reference = record.issue_number ? `№${record.issue_number}` : record.article_number || '';
    const parent = series ?? maker;
    return [parent ? this.displayLabel(parent) : '', reference].filter(Boolean).join(' · ');
  }

  protected statusLabel(status: AuthoringRecord['editorial_state']): string {
    const labels = {
      archived: $localize`:@@catalogueStatusArchived:Archived`,
      deleted: $localize`:@@catalogueStatusDeleted:Deleted`,
      draft: $localize`:@@catalogueStatusDraft:Draft`,
      published: $localize`:@@catalogueStatusPublished:Published`,
    };
    return labels[status];
  }

  protected workspaceReturnUrl(): string {
    return this.router
      .createUrlTree(['/catalogue/manage'], {
        queryParams: {
          kind: this.kind() === 'items' ? null : this.kind(),
          q: this.query.trim() || null,
          maker: this.listManufacturer || null,
          series: this.listSeries || null,
          page: this.page() === 1 ? null : this.page(),
        },
      })
      .toString();
  }

  protected exportUrl(record: AuthoringRecord, part = 1): string {
    return this.api.materialsExportUrl(
      this.kind() === 'series' ? 'series' : 'manufacturer',
      record.id,
      part,
    );
  }

  private loadExportPlan(record: AuthoringRecord): void {
    if (this.kind() === 'items') {
      this.exportParts.set([]);
      return;
    }
    this.api
      .materialsExportPlan(this.kind() === 'series' ? 'series' : 'manufacturer', record.id)
      .subscribe({
        next: (plan) =>
          this.exportParts.set(Array.from({ length: plan.part_count }, (_, index) => index + 1)),
        error: () => this.exportParts.set([]),
      });
  }

  private input(): AuthoringInput {
    return {
      name: this.name.trim(),
      display_name_en: this.displayNameEn.trim() || null,
      display_name_ru: this.displayNameRu.trim() || null,
      description_en: this.descriptionEn.trim() || null,
      description_ru: this.descriptionRu.trim() || null,
      manufacturer_id: this.manufacturerId || null,
      series_id: this.seriesId || null,
      article_number: this.articleNumber.trim() || null,
      issue_number: this.issueNumber.trim() || null,
      official_website_url: this.officialWebsiteUrl.trim() || null,
      display_order: this.displayOrder,
      is_catalogue_placeholder: this.showEmptyManufacturer,
      brand_id: this.brandId || null,
      scale_id: this.scaleId || null,
      prototype_model: this.prototypeModel.trim() || null,
      prototype_production_years: this.prototypeProductionYears.trim() || null,
      prototype_production_years_source: this.prototypeProductionYears.trim()
        ? this.prototypeProductionYearsSource.trim() || null
        : null,
      colour_name: this.colourName.trim() || null,
      release_date: this.releaseDate || null,
      release_state: this.releaseState,
      catalogue_completeness: this.catalogueCompleteness,
      expected_item_count: this.expectedItemCount,
      composition_source_url: this.compositionSourceUrl.trim() || null,
      composition_source_note: this.compositionSourceNote.trim() || null,
      release_start: this.releaseStart || null,
      release_end: this.releaseEnd || null,
      release_date_precision: this.releaseDatePrecision,
      aliases: this.aliasesToAdd
        .split(/[\n,]/)
        .map((value) => value.trim())
        .filter(Boolean),
    };
  }

  private loadOverview(showLoading = true): void {
    if (showLoading) this.loading.set(true);
    forkJoin({
      overview: this.api.overview(),
      manufacturers: this.api.list('manufacturers'),
      series: this.api.list('series'),
      brands: this.catalogue.listBrands(),
      scales: this.catalogue.listScales(),
      manufacturerGroups: this.catalogue.listManufacturerGroups(),
    })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (result) => {
          this.manufacturers.set(result.manufacturers);
          this.series.set(result.series);
          this.brands.set(result.brands.items);
          this.scales.set(result.scales.items);
          this.manufacturerGroups.set(result.manufacturerGroups.items);
          this.loadList();
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  private loadList(): void {
    this.request?.unsubscribe();
    this.loading.set(true);
    if (this.kind() === 'items') {
      this.request = this.api
        .listItemsPage({
          q: this.query,
          manufacturerId: this.listManufacturer.startsWith('manufacturer:')
            ? this.listManufacturer.slice(13)
            : undefined,
          manufacturerGroup: this.listManufacturer.startsWith('group:')
            ? this.listManufacturer.slice(6)
            : undefined,
          seriesId: this.listSeries || undefined,
          page: this.page(),
          pageSize: this.pageSize,
        })
        .pipe(finalize(() => this.loading.set(false)))
        .subscribe({
          next: (result) => {
            this.records.set(result.items);
            this.total.set(result.total);
            if (!result.items.length && result.total > 0 && this.page() > 1) {
              this.page.set(this.page() - 1);
              this.loadList();
            }
          },
          error: (error) => this.error.set(this.api.errorMessage(error)),
        });
      return;
    }
    this.request = this.api
      .list(this.kind(), this.query)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (records) => {
          this.records.set(records);
          this.total.set(records.length);
          this.page.set(1);
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  private revealEditor(): void {
    this.editorOpen.set(true);
    this.scheduleFocus(this.editorHeading?.nativeElement);
  }

  private scheduleFocus(target: HTMLElement | undefined): void {
    if (!target) return;
    if (this.focusTimer) clearTimeout(this.focusTimer);
    this.focusTimer = setTimeout(() => {
      this.focusTimer = undefined;
      target.focus({ preventScroll: true });
      target.scrollIntoView?.({ block: 'start' });
    });
  }
}
