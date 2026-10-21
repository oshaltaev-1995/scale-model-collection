import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize, forkJoin, Subscription } from 'rxjs';

import {
  AuthoringInput,
  AuthoringRecord,
  CatalogueAuthoringKind,
  CatalogueAuthoringService,
} from '../core/catalogue-authoring.service';
import { CatalogueBrand, CatalogueScale, CatalogueService } from '../core/catalogue.service';
import { SearchablePicker, SearchablePickerOption } from '../ui/searchable-picker';

@Component({
  imports: [FormsModule, RouterLink, SearchablePicker],
  selector: 'app-catalogue-manage-page',
  styleUrl: './catalogue-manage-page.scss',
  templateUrl: './catalogue-manage-page.html',
})
export class CatalogueManagePage implements OnInit, OnDestroy {
  private readonly api = inject(CatalogueAuthoringService);
  private readonly catalogue = inject(CatalogueService);
  private request?: Subscription;
  protected readonly kind = signal<CatalogueAuthoringKind>('items');
  protected readonly records = signal<AuthoringRecord[]>([]);
  protected readonly manufacturers = signal<AuthoringRecord[]>([]);
  protected readonly series = signal<AuthoringRecord[]>([]);
  protected readonly brands = signal<CatalogueBrand[]>([]);
  protected readonly scales = signal<CatalogueScale[]>([]);
  protected readonly selected = signal<AuthoringRecord | null>(null);
  protected readonly loading = signal(true);
  protected readonly saving = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly conflict = signal(false);
  protected readonly exportParts = signal<number[]>([]);
  protected query = '';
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
  protected brandId = '';
  protected scaleId = '';
  protected prototypeModel = '';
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
    this.loadOverview();
  }
  ngOnDestroy(): void {
    this.request?.unsubscribe();
  }

  protected switchKind(kind: CatalogueAuthoringKind): void {
    this.kind.set(kind);
    this.newRecord();
    this.loadList();
  }

  protected search(): void {
    this.loadList();
  }

  protected canSave(): boolean {
    return Boolean(
      this.name.trim() &&
      !this.saving() &&
      (this.kind() === 'manufacturers' || this.manufacturerId),
    );
  }

  protected edit(record: AuthoringRecord): void {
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
    this.brandId = record.brand_id ?? '';
    this.scaleId = record.scale_id ?? '';
    this.prototypeModel = record.prototype_model ?? '';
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
  }

  protected newRecord(): void {
    this.selected.set(null);
    this.name = '';
    this.displayNameEn = '';
    this.displayNameRu = '';
    this.descriptionEn = '';
    this.descriptionRu = '';
    this.seriesId = '';
    this.articleNumber = '';
    this.issueNumber = '';
    this.officialWebsiteUrl = '';
    this.displayOrder = 0;
    this.brandId = '';
    this.scaleId = '';
    this.prototypeModel = '';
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
        this.notice.set($localize`:@@catalogueAuthoringSaved:Catalogue record saved.`);
        if (addNext) {
          const manufacturerId = this.manufacturerId;
          const seriesId = this.seriesId;
          const scaleId = this.scaleId;
          this.newRecord();
          this.manufacturerId = manufacturerId;
          this.seriesId = seriesId;
          this.scaleId = scaleId;
        } else this.edit(record);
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
    this.api.list(this.kind()).subscribe({
      next: (records) => {
        const record = records.find((candidate) => candidate.id === current.id);
        if (record) this.edit(record);
      },
      error: (error) => this.error.set(this.api.errorMessage(error)),
    });
  }

  protected lifecycle(action: 'publish' | 'archive'): void {
    const current = this.selected();
    if (!current || this.saving()) return;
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
          this.edit(record);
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
      .map((row) => ({ value: row.id, label: row.name }));
  }
  protected seriesOptions(): SearchablePickerOption[] {
    return this.series()
      .filter(
        (row) =>
          row.editorial_state !== 'archived' &&
          (!this.manufacturerId || row.manufacturer_id === this.manufacturerId),
      )
      .map((row) => ({ value: row.id, label: row.name }));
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

  protected statusLabel(status: AuthoringRecord['editorial_state']): string {
    const labels = {
      archived: $localize`:@@catalogueStatusArchived:Archived`,
      draft: $localize`:@@catalogueStatusDraft:Draft`,
      published: $localize`:@@catalogueStatusPublished:Published`,
    };
    return labels[status];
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
      brand_id: this.brandId || null,
      scale_id: this.scaleId || null,
      prototype_model: this.prototypeModel.trim() || null,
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
      items: this.api.list('items'),
      brands: this.catalogue.listBrands(),
      scales: this.catalogue.listScales(),
    })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (result) => {
          this.manufacturers.set(result.manufacturers);
          this.series.set(result.series);
          this.brands.set(result.brands.items);
          this.scales.set(result.scales.items);
          this.records.set(result[this.kind()]);
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  private loadList(): void {
    this.loading.set(true);
    this.api
      .list(this.kind(), this.query)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (records) => this.records.set(records),
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }
}
