import { JsonPipe } from '@angular/common';
import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { finalize, switchMap, takeWhile, timer } from 'rxjs';

import {
  Category,
  CharacteristicDefinition,
  CollectionService,
  CollectionSummary,
  activeCollectionChoices,
  actualDefaultCollection,
} from '../core/collection.service';
import { AuthService } from '../core/auth.service';
import {
  ExportJob,
  ImportJob,
  ImportPreviewRow,
  ImportSheet,
  TransferService,
} from '../core/transfer.service';

interface ColumnMapping {
  column: number;
  header: string;
  target: string;
}

@Component({
  imports: [FormsModule, JsonPipe],
  selector: 'app-transfers-page',
  templateUrl: './transfers-page.html',
})
export class TransfersPage implements OnInit {
  private readonly transfers = inject(TransferService);
  private readonly collectionsApi = inject(CollectionService);
  private readonly auth = inject(AuthService);
  protected readonly collections = signal<CollectionSummary[]>([]);
  protected readonly categories = signal<Category[]>([]);
  protected readonly definitions = signal<CharacteristicDefinition[]>([]);
  protected readonly imports = signal<ImportJob[]>([]);
  protected readonly exports = signal<ExportJob[]>([]);
  protected readonly activeImport = signal<ImportJob | null>(null);
  protected readonly previewRows = signal<ImportPreviewRow[]>([]);
  protected readonly columnMappings = signal<ColumnMapping[]>([]);
  protected readonly categoryValues = signal<string[]>([]);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly tab = signal<'import' | 'export'>('import');
  protected readonly currentSheet = computed<ImportSheet | null>(() => {
    const job = this.activeImport();
    return job?.sheets.find((sheet) => sheet.name === this.sheetName) ?? null;
  });
  protected targetCollectionId = '';
  protected workbookFile: File | null = null;
  protected sheetName = '';
  protected headerRow = 1;
  protected defaultCurrency = '';
  protected defaultAcquisitionType = 'purchase';
  protected defaultPackagingStatus = '';
  protected skipInvalidRows = false;
  protected reviewed = false;
  protected readonly customNames: Record<string, string> = {};
  protected readonly customTypes: Record<string, string> = {};
  protected readonly customOptions: Record<string, string> = {};
  protected readonly categoryChoices: Record<string, string> = {};
  protected readonly categoryNewNames: Record<string, string> = {};
  protected exportScope: 'all' | 'collection' = 'all';
  protected exportKind: 'portable_backup' | 'readable_xlsx' = 'readable_xlsx';
  protected exportCollectionId = '';

  ngOnInit(): void {
    this.defaultCurrency = this.auth.user()?.preferred_currency ?? '';
    this.collectionsApi.listCollections().subscribe({
      next: (rows) => {
        this.collections.set(rows);
        const preferred = actualDefaultCollection(rows);
        this.targetCollectionId ||= preferred?.id ?? '';
        this.exportCollectionId ||= preferred?.id ?? '';
        if (!preferred) {
          this.error.set(
            $localize`:@@defaultCollectionInvariantError:No valid default collection is configured. Collection targets are unavailable until this is corrected.`,
          );
        }
      },
      error: () =>
        this.error.set($localize`:@@transferCollectionsError:Could not load collections.`),
    });
    this.reloadJobs();
  }

  protected activeCollections(): CollectionSummary[] {
    return activeCollectionChoices(this.collections());
  }

  protected reloadJobs(): void {
    this.transfers.listImports().subscribe({ next: (rows) => this.imports.set(rows) });
    this.transfers.listExports().subscribe({ next: (rows) => this.exports.set(rows) });
  }

  protected chooseFile(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.workbookFile = input.files?.[0] ?? null;
  }

  protected startImport(): void {
    const file = this.workbookFile;
    if (!file || !this.targetCollectionId) return;
    if (!file.name.toLowerCase().endsWith('.xlsx')) {
      this.error.set($localize`:@@xlsxOnlyError:Choose an Excel .xlsx workbook.`);
      return;
    }
    this.busy.set(true);
    this.error.set('');
    this.notice.set($localize`:@@importUploading:Uploading workbook to private quarantine…`);
    this.transfers
      .createImport(this.targetCollectionId, file.name)
      .pipe(
        switchMap((intent) =>
          this.transfers
            .uploadWorkbook(intent, file)
            .pipe(switchMap(() => this.transfers.finalizeImport(intent.job.id))),
        ),
        finalize(() => this.busy.set(false)),
      )
      .subscribe({
        next: (job) => {
          this.activeImport.set(job);
          this.notice.set($localize`:@@importQueued:Workbook queued for safe background parsing.`);
          this.watchImport(job.id);
        },
        error: () =>
          this.error.set($localize`:@@importUploadError:Workbook upload could not be completed.`),
      });
  }

  protected openImport(job: ImportJob): void {
    this.activeImport.set(job);
    this.reviewed = false;
    this.previewRows.set([]);
    this.prepareMapping(job);
    if (job.summary['source_rows']) this.loadPreview(job.id);
    if (this.processingImport(job.status)) this.watchImport(job.id);
  }

  protected closeImport(): void {
    this.activeImport.set(null);
    this.previewRows.set([]);
    this.columnMappings.set([]);
    this.reloadJobs();
  }

  protected selectSheet(): void {
    this.headerRow = this.currentSheet()?.suggested_header_row ?? 1;
    this.prepareColumns();
  }

  protected prepareColumns(): void {
    const sheet = this.currentSheet();
    if (!sheet || this.headerRow < 1 || this.headerRow > sheet.context.length) {
      this.columnMappings.set([]);
      return;
    }
    const row = sheet.context[this.headerRow - 1] ?? [];
    this.columnMappings.set(
      row.map((cell, index) => {
        const header = String(cell.value ?? '').trim();
        return { column: index + 1, header, target: this.suggestTarget(header) };
      }),
    );
  }

  protected mappingChanged(mapping: ColumnMapping): void {
    if (mapping.target === `custom-new:column-${mapping.column}`) {
      this.customNames[mapping.target] ||= mapping.header || $localize`:@@customField:Custom field`;
      this.customTypes[mapping.target] ||= 'text';
    }
    this.reviewed = false;
  }

  protected submitMapping(): void {
    const job = this.activeImport();
    if (
      !job ||
      !this.sheetName ||
      !this.columnMappings().some((row) => row.target === 'item.name')
    ) {
      this.error.set($localize`:@@nameMappingRequired:Map one column to Item name.`);
      return;
    }
    const invalidCustom = this.columnMappings().some((row) => {
      if (!row.target.startsWith('custom-new:')) return false;
      const type = this.customTypes[row.target] || 'text';
      const options = this.customOptions[row.target]
        ?.split(/[;\n]/u)
        .filter((value) => value.trim());
      return (
        !this.customNames[row.target]?.trim() ||
        (['select', 'multi_select'].includes(type) && !options?.length)
      );
    });
    if (invalidCustom) {
      this.error.set(
        $localize`:@@customDefinitionRequired:Name and configure every new custom characteristic.`,
      );
      return;
    }
    const categoryValues: Record<string, Record<string, string>> = {};
    for (const source of this.categoryValues()) {
      const choice = this.categoryChoices[source];
      if (choice?.startsWith('existing:')) {
        categoryValues[source] = { category_id: choice.slice('existing:'.length) };
      } else if (choice === 'new') {
        categoryValues[source] = { new_name: this.categoryNewNames[source] || source };
      }
    }
    const newCharacteristics = this.columnMappings()
      .filter((row) => row.target.startsWith('custom-new:'))
      .map((row) => ({
        key: row.target.split(':', 2)[1],
        name: this.customNames[row.target] || row.header,
        value_type: this.customTypes[row.target] || 'text',
        options: ['select', 'multi_select'].includes(this.customTypes[row.target])
          ? (this.customOptions[row.target] ?? '')
              .split(/[;\n]/u)
              .map((option) => option.trim())
              .filter(Boolean)
          : null,
      }));
    this.busy.set(true);
    this.error.set('');
    this.previewRows.set([]);
    this.reviewed = false;
    this.transfers
      .mapImport(job.id, {
        sheet_name: this.sheetName,
        header_row: this.headerRow,
        columns: this.columnMappings().map(({ column, target }) => ({ column, target })),
        category_values: categoryValues,
        new_characteristics: newCharacteristics,
        default_currency: this.defaultCurrency || null,
        default_acquisition_type: this.defaultAcquisitionType,
        default_packaging_status: this.defaultPackagingStatus || null,
        skip_invalid_rows: this.skipInvalidRows,
      })
      .pipe(finalize(() => this.busy.set(false)))
      .subscribe({
        next: (updated) => {
          this.activeImport.set(updated);
          this.notice.set(
            $localize`:@@previewQueued:Preview queued. No items have been created yet.`,
          );
          this.watchImport(updated.id);
        },
        error: () => this.error.set($localize`:@@mappingSaveError:Could not save this mapping.`),
      });
  }

  protected approveAndApply(): void {
    const job = this.activeImport();
    const previewHash = job?.summary['preview_hash'];
    if (!job || !this.reviewed || typeof previewHash !== 'string') return;
    this.busy.set(true);
    this.error.set('');
    this.transfers
      .approveImport(job.id, previewHash)
      .pipe(
        switchMap(() => this.transfers.applyImport(job.id, previewHash)),
        finalize(() => this.busy.set(false)),
      )
      .subscribe({
        next: (updated) => {
          this.activeImport.set(updated);
          this.notice.set($localize`:@@importApplying:Approved snapshot is applying atomically.`);
          this.watchImport(updated.id);
        },
        error: () =>
          this.error.set(
            $localize`:@@applyImportError:This preview could not be approved or applied.`,
          ),
      });
  }

  protected createExport(): void {
    const collectionId = this.exportScope === 'collection' ? this.exportCollectionId : null;
    if (this.exportScope === 'collection' && !collectionId) return;
    this.busy.set(true);
    this.error.set('');
    this.transfers
      .createExport(
        this.exportScope,
        collectionId,
        this.exportKind,
        this.auth.user()?.preferred_locale ?? 'en',
      )
      .pipe(finalize(() => this.busy.set(false)))
      .subscribe({
        next: (job) => {
          this.exports.update((rows) => [job, ...rows]);
          this.notice.set($localize`:@@exportQueued:Export queued in the background.`);
          this.watchExport(job.id);
        },
        error: () => this.error.set($localize`:@@exportCreateError:Could not start the export.`),
      });
  }

  protected download(job: ExportJob): void {
    this.transfers.downloadGrant(job.id).subscribe({
      next: (grant) => globalThis.location.assign(grant.url),
      error: () =>
        this.error.set($localize`:@@exportDownloadError:Export download is not available.`),
    });
  }

  protected statusLabel(value: string): string {
    const labels: Record<string, string> = {
      awaiting_upload: $localize`:@@statusAwaitingUpload:Awaiting upload`,
      uploaded: $localize`:@@statusUploaded:Uploaded`,
      parsing: $localize`:@@statusParsing:Parsing safely`,
      mapping_required: $localize`:@@statusMappingRequired:Mapping required`,
      previewing: $localize`:@@statusPreviewing:Building preview`,
      ready_to_apply: $localize`:@@statusReadyApply:Ready for review`,
      applying: $localize`:@@statusApplying:Applying`,
      completed: $localize`:@@statusCompleted:Completed`,
      queued: $localize`:@@statusQueued:Queued`,
      running: $localize`:@@statusRunning:Preparing`,
      ready: $localize`:@@statusReady:Ready to download`,
      failed: $localize`:@@statusFailed:Failed`,
      expired: $localize`:@@statusExpired:Expired`,
    };
    return labels[value] ?? $localize`:@@unknownStatus:Unknown status`;
  }

  protected issueLabel(code: string): string {
    const labels: Record<string, string> = {
      FORMULA_CELL_NOT_IMPORTED: $localize`:@@issueFormula:Formula cell was not executed or imported.`,
      ITEM_NAME_REQUIRED: $localize`:@@issueNameRequired:Item name is required.`,
      DATE_UNRECOGNISED: $localize`:@@issueDate:Date needs a different mapping or source value.`,
      CATEGORY_VALUE_UNMAPPED: $localize`:@@issueCategory:Category value needs an explicit choice.`,
      CURRENCY_REQUIRED: $localize`:@@issueCurrency:Currency is required with a price.`,
      BLANK_ROW_SKIPPED: $localize`:@@issueBlank:Blank row was skipped.`,
      DEFAULT_CURRENCY_APPLIED: $localize`:@@issueDefaultCurrency:Default currency was applied.`,
      DEFAULT_PACKAGING_STATUS_APPLIED: $localize`:@@issuePackagingDefault:Default packaging status was applied.`,
      APPROXIMATE_DATE_PRESERVED: $localize`:@@issueApproximateDate:Approximate date text was preserved.`,
    };
    return labels[code] ?? $localize`:@@unknownImportIssue:Unrecognised import issue`;
  }

  protected rowStatusLabel(value: ImportPreviewRow['status']): string {
    return {
      ready: $localize`:@@rowReady:Ready`,
      warning: $localize`:@@rowWarning:Warning`,
      error: $localize`:@@rowError:Error`,
      skipped: $localize`:@@rowSkipped:Skipped`,
    }[value];
  }

  protected errorLabel(code: string | null): string {
    if (!code) return '';
    const labels: Record<string, string> = {
      IMPORT_NOT_XLSX: $localize`:@@errorNotXlsx:The file is not a valid .xlsx workbook.`,
      IMPORT_ACTIVE_OR_EXTERNAL_CONTENT: $localize`:@@errorActiveContent:Macros or external workbook links are not accepted.`,
      IMPORT_FILE_SIZE: $localize`:@@errorImportSize:The workbook exceeds the upload limit.`,
      IMPORT_ROW_LIMIT: $localize`:@@errorImportRows:The workbook has too many rows.`,
      IMPORT_COLUMN_LIMIT: $localize`:@@errorImportColumns:The workbook has too many columns.`,
      IMPORT_UNSAFE_COMPRESSION_RATIO: $localize`:@@errorImportCompression:The workbook archive has an unsafe compression ratio.`,
      IMPORT_UNCOMPRESSED_LIMIT: $localize`:@@errorImportExpanded:The workbook expands beyond the safe processing limit.`,
      IMPORT_EXPANDED_TEXT_LIMIT: $localize`:@@errorImportExpandedText:The workbook repeats too much expanded cell text.`,
      IMPORT_ARCHIVE_MEMBER_LIMIT: $localize`:@@errorImportMembers:The workbook contains too many internal files.`,
      IMPORT_SHEET_LIMIT: $localize`:@@errorImportSheets:The workbook contains too many worksheets.`,
      IMPORT_CELL_LIMIT: $localize`:@@errorImportCells:The workbook contains too many cells.`,
      IMPORT_CELL_TEXT_LIMIT: $localize`:@@errorImportCellText:A workbook cell exceeds the safe text limit.`,
      IMPORT_MALFORMED_XLSX: $localize`:@@errorImportMalformed:The workbook is malformed or unsupported.`,
      IMPORT_UNSAFE_ARCHIVE: $localize`:@@errorImportUnsafeArchive:The workbook archive structure is unsafe.`,
      EXPORT_ORIGINAL_MISSING: $localize`:@@errorOriginalMissing:An expected original photo is missing; no incomplete export was published.`,
    };
    return (
      labels[code] ?? $localize`:@@unknownTransferError:Import or export could not be completed.`
    );
  }

  protected formatBytes(value: number | null): string {
    if (value === null) return '—';
    if (value < 1024 * 1024) return `${Math.ceil(value / 1024)} KiB`;
    return `${(value / (1024 * 1024)).toFixed(1)} MiB`;
  }

  protected collectionName(id: string | null): string {
    return this.collections().find((row) => row.id === id)?.name ?? '—';
  }

  protected sourceCells(
    row: ImportPreviewRow,
  ): { header: string; value: unknown; formula: boolean }[] {
    return (row.source.cells ?? []).filter((cell) => cell.value !== null && cell.value !== '');
  }

  private prepareMapping(job: ImportJob): void {
    this.sheetName = job.selected_sheet ?? job.sheets[0]?.name ?? '';
    const sheet = job.sheets.find((candidate) => candidate.name === this.sheetName);
    this.headerRow = job.header_row ?? sheet?.suggested_header_row ?? 1;
    this.prepareColumns();
    this.loadCollectionMetadata(job.target_collection_id);
  }

  private loadCollectionMetadata(collectionId: string): void {
    this.collectionsApi
      .listCategories(collectionId)
      .subscribe({ next: (rows) => this.categories.set(rows) });
    this.collectionsApi
      .listDefinitions(collectionId)
      .subscribe({ next: (rows) => this.definitions.set(rows) });
  }

  private watchImport(id: string): void {
    timer(0, 750)
      .pipe(
        switchMap(() => this.transfers.getImport(id)),
        takeWhile((job) => this.processingImport(job.status), true),
      )
      .subscribe({
        next: (job) => {
          this.activeImport.set(job);
          if (!this.processingImport(job.status)) {
            this.prepareMapping(job);
            if (job.summary['source_rows']) this.loadPreview(job.id);
            this.reloadJobs();
          }
        },
        error: () =>
          this.error.set($localize`:@@importStatusError:Could not refresh import status.`),
      });
  }

  private loadPreview(id: string): void {
    this.transfers.previewImport(id).subscribe({
      next: (page) => {
        this.previewRows.set(page.rows);
        const values = new Set<string>();
        for (const row of page.rows) {
          for (const cell of row.source.cells ?? []) {
            if (cell.target === 'category' && cell.value !== null && String(cell.value).trim()) {
              values.add(String(cell.value).trim());
            }
          }
        }
        this.categoryValues.set([...values].sort());
      },
    });
  }

  private watchExport(id: string): void {
    timer(0, 750)
      .pipe(
        switchMap(() => this.transfers.getExport(id)),
        takeWhile((job) => ['queued', 'running'].includes(job.status), true),
      )
      .subscribe({
        next: (job) => {
          this.exports.update((rows) => [job, ...rows.filter((row) => row.id !== job.id)]);
        },
        error: () =>
          this.error.set($localize`:@@exportStatusError:Could not refresh export status.`),
      });
  }

  private processingImport(status: string): boolean {
    return ['awaiting_upload', 'uploaded', 'parsing', 'previewing', 'applying'].includes(status);
  }

  private suggestTarget(header: string): string {
    const value = header.trim().toLocaleLowerCase();
    const suggestions: [RegExp, string][] = [
      [/^(name|item|model|модель|название)$/u, 'item.name'],
      [/(manufacturer|maker|производитель)/u, 'item.model_manufacturer'],
      [/(scale|масштаб)/u, 'item.scale'],
      [/(colour|color|цвет)/u, 'item.colour'],
      [/(article|артикул)/u, 'item.article_number'],
      [/(production|год выпуска)/u, 'item.production_date'],
      [/(purchase|acquisition|покупка модели)/u, 'acquisition.date'],
      [/(seller|продавец модели)/u, 'acquisition.seller_name'],
      [/(category|категория)/u, 'category'],
      [/(notes|особые отметки|заметки)/u, 'item.private_notes'],
      [/(box|packaging|коробка)$/u, 'packaging.description'],
    ];
    return suggestions.find(([pattern]) => pattern.test(value))?.[1] ?? 'ignore';
  }
}
