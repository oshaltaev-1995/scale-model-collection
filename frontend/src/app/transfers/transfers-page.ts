import { JsonPipe, NgTemplateOutlet } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import {
  Component,
  DestroyRef,
  ElementRef,
  Injector,
  OnDestroy,
  OnInit,
  afterNextRender,
  computed,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { defer, EMPTY, finalize, of, Subscription, switchMap, takeWhile, timer } from 'rxjs';

import {
  Category,
  CharacteristicDefinition,
  CollectionService,
  CollectionSummary,
  activeCollectionChoices,
  actualDefaultCollection,
} from '../core/collection.service';
import { AuthService } from '../core/auth.service';
import { DisplayFormatService } from '../core/display-format.service';
import { CatalogueItemReference, CatalogueService } from '../core/catalogue.service';
import { OnboardingService } from '../core/onboarding.service';
import {
  CsvDelimiterMode,
  ExportJob,
  ImportJob,
  ImportCatalogueCandidate,
  ImportCatalogueMatch,
  ImportMappingRequest,
  ImportPreviewFilter,
  ImportPreviewRow,
  ImportSourceCell,
  ImportRowTagDecision,
  ImportSheet,
  ImportTagDecisionSummary,
  RestoreJob,
  TransferService,
} from '../core/transfer.service';
import { InfoDisclosure } from '../ui/info-disclosure';
import {
  makeTextImport,
  readTextImport,
  TEXT_IMPORT_FILENAME,
  TEXT_IMPORT_ORIGINAL_HEADER,
  TextImportError,
} from './text-import';

interface ColumnMapping {
  column: number;
  header: string;
  target: string;
  samples: string[];
}

@Component({
  imports: [FormsModule, InfoDisclosure, JsonPipe, NgTemplateOutlet, RouterLink],
  selector: 'app-transfers-page',
  templateUrl: './transfers-page.html',
})
export class TransfersPage implements OnInit, OnDestroy {
  private readonly transfers = inject(TransferService);
  private readonly collectionsApi = inject(CollectionService);
  private readonly catalogueApi = inject(CatalogueService);
  private readonly auth = inject(AuthService);
  private readonly onboarding = inject(OnboardingService);
  private readonly route = inject(ActivatedRoute);
  private readonly display = inject(DisplayFormatService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly injector = inject(Injector);
  private readonly destroyRef = inject(DestroyRef);
  protected readonly collections = signal<CollectionSummary[]>([]);
  protected readonly categories = signal<Category[]>([]);
  protected readonly definitions = signal<CharacteristicDefinition[]>([]);
  protected readonly imports = signal<ImportJob[]>([]);
  protected readonly recentImportLimit = 3;
  protected readonly importsLoading = signal(true);
  protected readonly importsLoadError = signal(false);
  protected readonly exports = signal<ExportJob[]>([]);
  protected readonly exportsLoading = signal(true);
  protected readonly exportsLoadError = signal(false);
  protected readonly restores = signal<RestoreJob[]>([]);
  protected readonly restoresLoading = signal(true);
  protected readonly restoresLoadError = signal(false);
  protected readonly activeRestore = signal<RestoreJob | null>(null);
  protected readonly restoreFile = signal<File | null>(null);
  protected restoreCollectionName = '';
  protected restoreConfirmed = false;
  protected readonly exportStatusAnnouncement = signal('');
  protected readonly activeImport = signal<ImportJob | null>(null);
  protected readonly previewRows = signal<ImportPreviewRow[]>([]);
  protected readonly previewPage = signal(1);
  protected readonly previewPageSize = 25;
  protected readonly previewTotal = signal(0);
  protected readonly previewFilter = signal<ImportPreviewFilter>('all');
  protected readonly previewCounts = signal<Record<ImportPreviewFilter, number>>(
    this.emptyPreviewCounts(),
  );
  protected readonly previewDetailsRetained = signal(true);
  protected readonly expandedPreviewRow = signal<number | null>(null);
  protected readonly previewPageCount = computed(() =>
    Math.max(1, Math.ceil(this.previewTotal() / this.previewPageSize)),
  );
  protected readonly columnMappings = signal<ColumnMapping[]>([]);
  protected readonly categoryValues = signal<string[]>([]);
  protected readonly tagDecisions = computed<ImportTagDecisionSummary | null>(
    () => this.activeImport()?.summary.tag_decisions ?? null,
  );
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly importNotice = signal('');
  protected readonly gettingStarted = signal(
    this.route.snapshot.queryParamMap.get('gettingStarted') === '1',
  );
  protected readonly tab = signal<'import' | 'export' | 'restore'>('import');
  protected readonly currentSheet = computed<ImportSheet | null>(() => {
    const job = this.activeImport();
    return job?.sheets.find((sheet) => sheet.name === this.sheetName()) ?? null;
  });
  protected targetCollectionId = '';
  protected readonly targetUnavailable = signal(false);
  protected readonly sourceFile = signal<File | null>(null);
  protected pastedText = '';
  protected delimiterMode: CsvDelimiterMode = 'auto';
  protected readonly sheetName = signal('');
  protected headerRow = 1;
  protected defaultCurrency = '';
  protected defaultAcquisitionType: ImportMappingRequest['default_acquisition_type'] = 'purchase';
  protected defaultPackagingStatus: '' | 'present' | 'none' | 'unknown' = '';
  protected skipInvalidRows = false;
  protected catalogueMode: 'auto' | 'unlinked' = 'auto';
  protected reviewed = false;
  protected readonly customNames: Record<string, string> = {};
  protected readonly customTypes: Record<string, string> = {};
  protected readonly customOptions: Record<string, string> = {};
  protected readonly categoryChoices: Record<string, string> = {};
  protected readonly categoryNewNames: Record<string, string> = {};
  protected readonly catalogueChoices: Record<number, string> = {};
  protected readonly catalogueSearchQueries: Record<number, string> = {};
  protected readonly catalogueSearchResults = signal<Record<number, ImportCatalogueCandidate[]>>(
    {},
  );
  protected readonly catalogueSearchBusy = signal(new Set<number>());
  protected readonly catalogueSearchErrors = signal<Record<number, string>>({});
  protected readonly rowOverrides: Record<
    number,
    Record<string, string | number | boolean | null>
  > = {};
  protected readonly rowOverrideDrafts: Record<string, string> = {};
  protected exportScope: 'all' | 'collection' = 'all';
  protected exportKind: 'portable_backup' | 'readable_xlsx' | 'account_data' = 'readable_xlsx';
  protected exportCollectionId = '';
  private importGeneration = 0;
  private importListGeneration = 0;
  private importListRequest: Subscription | null = null;
  private importPoll: Subscription | null = null;
  private previewGeneration = 0;
  private previewLoad: Subscription | null = null;
  private exportListGeneration = 0;
  private readonly exportPolls = new Map<string, Subscription>();
  private restoreListGeneration = 0;
  private readonly restorePolls = new Map<string, Subscription>();

  ngOnInit(): void {
    this.collectionsApi.listCollections().subscribe({
      next: (rows) => {
        this.collections.set(rows);
        const preferred = actualDefaultCollection(rows);
        const requestedTarget = this.route.snapshot.queryParamMap.get('collectionId');
        const activeTarget = activeCollectionChoices(rows).find(
          (row) => row.id === requestedTarget,
        );
        this.targetCollectionId = requestedTarget
          ? (activeTarget?.id ?? '')
          : (preferred?.id ?? '');
        this.exportCollectionId ||= preferred?.id ?? '';
        this.targetUnavailable.set(!!requestedTarget && !activeTarget);
        if (!preferred && !this.targetUnavailable()) {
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

  ngOnDestroy(): void {
    this.invalidateImportWork();
    this.importListGeneration += 1;
    this.importListRequest?.unsubscribe();
    this.exportListGeneration += 1;
    for (const poll of this.exportPolls.values()) poll.unsubscribe();
    this.exportPolls.clear();
    this.restoreListGeneration += 1;
    for (const poll of this.restorePolls.values()) poll.unsubscribe();
    this.restorePolls.clear();
  }

  protected activeCollections(): CollectionSummary[] {
    return activeCollectionChoices(this.collections());
  }

  protected selectImportCollection(id: string): void {
    this.targetCollectionId = id;
    this.targetUnavailable.set(false);
  }

  protected reloadJobs(): void {
    this.reloadImports();
    this.reloadExports();
    this.reloadRestores();
  }

  protected reloadRestores(): void {
    const generation = ++this.restoreListGeneration;
    this.restoresLoading.set(true);
    this.restoresLoadError.set(false);
    this.transfers
      .listRestores()
      .pipe(
        finalize(() => {
          if (generation === this.restoreListGeneration) this.restoresLoading.set(false);
        }),
      )
      .subscribe({
        next: (rows) => {
          if (generation !== this.restoreListGeneration) return;
          this.restores.set(rows);
          for (const job of rows) if (this.processingRestore(job.status)) this.watchRestore(job.id);
        },
        error: () => {
          if (generation === this.restoreListGeneration) this.restoresLoadError.set(true);
        },
      });
  }

  protected reloadImports(): void {
    const generation = ++this.importListGeneration;
    this.importListRequest?.unsubscribe();
    this.importsLoading.set(true);
    this.importsLoadError.set(false);
    this.importListRequest = this.transfers
      .listImports()
      .pipe(
        finalize(() => {
          if (generation === this.importListGeneration) this.importsLoading.set(false);
        }),
      )
      .subscribe({
        next: (rows) => {
          if (generation === this.importListGeneration) this.imports.set(rows);
        },
        error: () => {
          if (generation === this.importListGeneration) this.importsLoadError.set(true);
        },
      });
  }

  protected importStepState(
    job: ImportJob,
    step: 'uploaded' | 'mapped' | 'previewed' | 'applied',
  ): 'completed' | 'current' | 'pending' {
    if (step === 'uploaded') return 'completed';
    if (step === 'mapped') return job.mapping_revision > 0 ? 'completed' : 'current';
    if (step === 'previewed') {
      if (job.summary['preview_hash']) return 'completed';
      return job.mapping_revision > 0 ? 'current' : 'pending';
    }
    if (job.status === 'completed') return 'completed';
    return job.summary['preview_hash'] ? 'current' : 'pending';
  }

  protected importStepStateLabel(
    job: ImportJob,
    step: 'uploaded' | 'mapped' | 'previewed' | 'applied',
  ): string {
    const state = this.importStepState(job, step);
    return {
      completed: $localize`:@@stepCompleted:completed`,
      current: $localize`:@@stepCurrent:current step`,
      pending: $localize`:@@stepPending:pending`,
    }[state];
  }

  protected reloadExports(): void {
    const generation = ++this.exportListGeneration;
    this.exportsLoading.set(true);
    this.exportsLoadError.set(false);
    this.transfers
      .listExports()
      .pipe(
        finalize(() => {
          if (generation === this.exportListGeneration) this.exportsLoading.set(false);
        }),
      )
      .subscribe({
        next: (rows) => {
          if (generation !== this.exportListGeneration) return;
          this.mergeExports(rows);
          for (const job of rows) {
            const current = this.exports().find((candidate) => candidate.id === job.id);
            if (current && this.processingExport(current.status)) this.watchExport(job.id);
          }
        },
        error: () => {
          if (generation === this.exportListGeneration) this.exportsLoadError.set(true);
        },
      });
  }

  protected chooseFile(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.sourceFile.set(input.files?.[0] ?? null);
    if (!this.isCsvFile()) this.delimiterMode = 'auto';
    this.error.set('');
  }

  protected chooseRestoreFile(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.restoreFile.set(input.files?.[0] ?? null);
    this.error.set('');
  }

  protected startRestore(): void {
    const file = this.restoreFile();
    if (!file) return;
    if (!file.name.toLocaleLowerCase().endsWith('.zip')) {
      this.error.set($localize`:@@portableZipOnlyError:Choose a Portable ZIP backup.`);
      return;
    }
    this.busy.set(true);
    this.error.set('');
    this.restoreConfirmed = false;
    this.notice.set($localize`:@@restoreUploading:Uploading backup to private quarantine…`);
    this.transfers
      .createRestore(file.name)
      .pipe(
        switchMap((intent) =>
          this.transfers
            .uploadRestore(intent, file)
            .pipe(switchMap(() => this.transfers.finalizeRestore(intent.job.id))),
        ),
        finalize(() => this.busy.set(false)),
      )
      .subscribe({
        next: (job) => {
          this.activeRestore.set(job);
          this.mergeRestores([job]);
          this.notice.set($localize`:@@restoreInspecting:Backup queued for strict verification.`);
          this.watchRestore(job.id);
        },
        error: (reason: unknown) =>
          this.error.set(
            this.importErrorMessage(
              reason,
              $localize`:@@restoreUploadError:Backup upload could not be completed.`,
            ),
          ),
      });
  }

  protected openRestore(job: RestoreJob): void {
    this.activeRestore.set(job);
    this.restoreConfirmed = false;
    this.restoreCollectionName = job.requested_collection_name ?? '';
    this.error.set('');
    if (this.processingRestore(job.status)) this.watchRestore(job.id);
  }

  protected closeRestore(): void {
    this.activeRestore.set(null);
    this.restoreConfirmed = false;
    this.restoreCollectionName = '';
  }

  protected applyRestore(): void {
    const job = this.activeRestore();
    if (!job || !job.source_sha256 || !this.restoreConfirmed) return;
    const collections = job.preview.collections ?? [];
    const collectionName =
      collections.length === 1 ? this.restoreCollectionName.trim() || null : null;
    this.busy.set(true);
    this.error.set('');
    this.transfers
      .applyRestore(job.id, job.source_sha256, collectionName)
      .pipe(finalize(() => this.busy.set(false)))
      .subscribe({
        next: (updated) => {
          this.activeRestore.set(updated);
          this.mergeRestores([updated]);
          this.notice.set($localize`:@@restoreApplying:Verified backup is restoring atomically.`);
          this.watchRestore(updated.id);
        },
        error: (reason: unknown) =>
          this.error.set(
            this.importErrorMessage(
              reason,
              $localize`:@@restoreApplyError:This verified backup could not be restored.`,
            ),
          ),
      });
  }

  protected isCsvFile(): boolean {
    return this.sourceFile()?.name.toLocaleLowerCase().endsWith('.csv') ?? false;
  }

  protected isTextFile(): boolean {
    return this.sourceFile()?.name.toLowerCase().endsWith('.txt') ?? false;
  }

  protected downloadImportTemplate(): void {
    const header = $localize`:@@itemTransferTemplateHeaders:Name,Model manufacturer,Series,Scale,Colour,Model number,Issue number,Article number,Production date,Condition,Acquisition type,Acquisition date,Acquisition price,Acquisition currency,Packaging,Packaging description`;
    const example = $localize`:@@itemTransferTemplateExample:Example car,Example manufacturer,,1:43,Blue,A2,009,,1976,Good,Gift,,,,Present,Original box`;
    const url = URL.createObjectURL(
      new Blob(['\ufeff', header, '\r\n', example, '\r\n'], { type: 'text/csv;charset=utf-8' }),
    );
    const link = document.createElement('a');
    link.href = url;
    link.download = 'oma-verstas-import-template.csv';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 0);
  }

  protected startImport(): void {
    const file = this.sourceFile();
    const pasted = file ? '' : this.pastedText;
    const collectionId = this.targetCollectionId;
    if (
      (!file && !pasted.trim()) ||
      this.busy() ||
      !this.activeCollections().some((row) => row.id === collectionId)
    )
      return;
    const lowered = file?.name.toLowerCase() ?? '';
    const isText = lowered.endsWith('.txt') || !file;
    if (
      !isText &&
      !lowered.endsWith('.xlsx') &&
      !lowered.endsWith('.csv') &&
      !lowered.endsWith('.docx')
    ) {
      this.error.set(
        $localize`:@@transferSupportedSourceError:Choose an XLSX, CSV, DOCX, or UTF-8 TXT file.`,
      );
      return;
    }
    const generation = this.beginImportWork();
    this.busy.set(true);
    this.error.set('');
    this.importNotice.set($localize`:@@importUploading:Uploading source to private quarantine…`);
    const delimiter = isText ? 'tab' : this.delimiterMode;
    const source = defer(() =>
      file ? (isText ? readTextImport(file) : of(file)) : of(makeTextImport(pasted)),
    );
    source
      .pipe(
        switchMap((preparedFile) =>
          generation !== this.importGeneration
            ? EMPTY
            : this.transfers
                .createImport(collectionId, preparedFile.name, delimiter)
                .pipe(
                  switchMap((intent) =>
                    this.transfers
                      .uploadWorkbook(intent, preparedFile)
                      .pipe(switchMap(() => this.transfers.finalizeImport(intent.job.id))),
                  ),
                ),
        ),
        takeUntilDestroyed(this.destroyRef),
        finalize(() => {
          if (generation === this.importGeneration) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (job) => {
          if (generation !== this.importGeneration) return;
          this.activeImport.set(job);
          this.importNotice.set(
            $localize`:@@importQueued:Source queued for safe background parsing.`,
          );
          this.focusCurrentImport(generation);
          this.watchImport(job.id, generation);
        },
        error: (reason: unknown) => {
          if (generation === this.importGeneration) {
            const message =
              reason instanceof TextImportError
                ? {
                    empty: $localize`:@@textImportEmpty:Add at least one model on a line.`,
                    invalid: $localize`:@@textImportInvalid:Use plain UTF-8 text.`,
                    'too-large': $localize`:@@textImportTooLarge:The text exceeds the size or line limit. Split the list into smaller parts.`,
                  }[reason.code]
                : this.importErrorMessage(
                    reason,
                    $localize`:@@importUploadError:Source upload could not be completed.`,
                  );
            this.error.set(message);
            this.importNotice.set('');
          }
        },
      });
  }

  protected openImport(job: ImportJob): void {
    const generation = this.beginImportWork();
    this.busy.set(false);
    this.error.set('');
    this.importNotice.set('');
    this.activeImport.set(job);
    this.recognizeImportSuccess(job);
    this.reviewed = false;
    this.previewRows.set([]);
    this.previewFilter.set('all');
    this.previewCounts.set(this.emptyPreviewCounts());
    this.previewDetailsRetained.set(true);
    this.expandedPreviewRow.set(null);
    this.clearCatalogueChoices();
    this.prepareMapping(job);
    this.focusCurrentImport(generation);
    if (job.summary['source_rows']) this.loadPreview(job.id, 1, generation);
    if (this.processingImport(job.status)) this.watchImport(job.id, generation);
  }

  protected closeImport(): void {
    this.invalidateImportWork();
    this.busy.set(false);
    this.importNotice.set('');
    this.activeImport.set(null);
    this.previewRows.set([]);
    this.previewPage.set(1);
    this.previewTotal.set(0);
    this.previewFilter.set('all');
    this.previewCounts.set(this.emptyPreviewCounts());
    this.previewDetailsRetained.set(true);
    this.expandedPreviewRow.set(null);
    this.columnMappings.set([]);
    this.reloadJobs();
  }

  protected selectSheet(): void {
    this.clearRowOverrides();
    this.invalidatePreviewReview();
    this.headerRow = this.currentSheet()?.suggested_header_row ?? 1;
    this.prepareColumns();
  }

  protected headerRowChanged(): void {
    this.clearRowOverrides();
    this.invalidatePreviewReview();
    this.prepareColumns();
  }

  protected prepareColumns(): void {
    this.clearCatalogueChoices();
    const sheet = this.currentSheet();
    if (!sheet || this.headerRow < 1 || this.headerRow > sheet.context.length) {
      this.columnMappings.set([]);
      return;
    }
    const row = sheet.context[this.headerRow - 1] ?? [];
    const textSource =
      this.activeImport()?.filename === TEXT_IMPORT_FILENAME && this.headerRow === 1;
    this.columnMappings.set(
      Array.from({ length: sheet.columns }, (_, index) => {
        const header = String(row[index]?.value ?? '').trim();
        const samples = this.columnSamples(sheet, index);
        const target =
          textSource && header === TEXT_IMPORT_ORIGINAL_HEADER
            ? 'ignore'
            : this.suggestTarget(header, samples);
        return { column: index + 1, header, samples, target };
      }),
    );
  }

  protected mappingChanged(mapping: ColumnMapping): void {
    this.clearCatalogueChoices();
    this.clearRowOverrides();
    if (mapping.target === `custom-new:column-${mapping.column}`) {
      this.setCustomMapping(mapping);
    }
    this.invalidatePreviewReview();
  }

  protected preserveExtraColumns(): void {
    const used = new Set(this.columnMappings().map((mapping) => mapping.target));
    const columns = this.columnMappings().map((mapping) => {
      if (mapping.target !== 'unresolved') return mapping;
      const { name, type } = this.extraColumnDefinition(mapping);
      const existing = this.definitions().find(
        (definition) =>
          definition.is_active &&
          definition.name.normalize('NFKC').toLowerCase() ===
            name.normalize('NFKC').toLowerCase() &&
          (definition.value_type === type ||
            (type === 'text' && this.samplesFit(definition, mapping.samples))) &&
          !used.has(`custom:${definition.id}`),
      );
      const target = existing ? `custom:${existing.id}` : `custom-new:column-${mapping.column}`;
      used.add(target);
      const updated = { ...mapping, target };
      if (!existing) this.setCustomMapping(updated);
      return updated;
    });
    this.columnMappings.set(columns);
    this.clearCatalogueChoices();
    this.clearRowOverrides();
    this.invalidatePreviewReview();
  }

  protected hasExtraColumns(): boolean {
    return this.columnMappings().some((mapping) => mapping.target === 'unresolved');
  }

  protected changeCatalogueMode(mode: 'auto' | 'unlinked'): void {
    if (this.busy()) return;
    this.catalogueMode = mode;
    for (const [row, choice] of Object.entries(this.catalogueChoices)) {
      if (choice !== 'exclude') delete this.catalogueChoices[Number(row)];
    }
    this.submitMapping();
  }

  private setCustomMapping(mapping: ColumnMapping): void {
    const { name, type } = this.extraColumnDefinition(mapping);
    this.customNames[mapping.target] ||= name;
    this.customTypes[mapping.target] ||= type;
    if (type === 'select' || type === 'multi_select') {
      const options = this.extraColumnOptions(mapping.header);
      this.customOptions[mapping.target] ||= options.join('\n');
    }
  }

  private extraColumnDefinition(mapping: ColumnMapping): {
    name: string;
    type: ImportMappingRequest['new_characteristics'][number]['value_type'];
  } {
    const header = mapping.header.replace(/^(?:Characteristic|Характеристика)\s+—\s+/iu, '');
    const match = /^(.*?) \[OMA:(number|boolean|date|select|multi_select)(?::[^\]]*)?\]$/u.exec(
      header,
    );
    return {
      name: (
        match?.[1] ||
        header ||
        `${$localize`:@@customField:Custom field`} ${mapping.column}`
      ).slice(0, 100),
      type: (match?.[2] ??
        'text') as ImportMappingRequest['new_characteristics'][number]['value_type'],
    };
  }

  private extraColumnOptions(header: string): string[] {
    const match = / \[OMA:(?:select|multi_select):([^\]]+)\]$/u.exec(header);
    if (!match) return [];
    try {
      const options: unknown = JSON.parse(decodeURIComponent(match[1]));
      return Array.isArray(options)
        ? options.filter((value): value is string => typeof value === 'string')
        : [];
    } catch {
      return [];
    }
  }

  private samplesFit(definition: CharacteristicDefinition, samples: string[]): boolean {
    switch (definition.value_type) {
      case 'text':
        return true;
      case 'boolean':
        return samples.every((sample) =>
          /^(1(?:\.0)?|0(?:\.0)?|true|false|yes|no|да|нет)$/iu.test(sample),
        );
      case 'number':
        return samples.every((sample) => /^[-+]?\d+(?:[.,]\d+)?$/u.test(sample));
      case 'select':
        return samples.every((sample) => definition.options?.includes(sample));
      default:
        return false;
    }
  }

  protected submitMapping(): void {
    const job = this.activeImport();
    if (
      !job ||
      !this.sheetName() ||
      !this.columnMappings().some((row) => row.target === 'item.name')
    ) {
      this.error.set($localize`:@@nameMappingRequired:Map one column to Item name.`);
      return;
    }
    if (this.columnMappings().some((row) => row.target === 'unresolved')) {
      this.error.set(
        $localize`:@@columnDecisionRequired:Choose a target or explicitly Ignore every source column.`,
      );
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
    const newCharacteristics: ImportMappingRequest['new_characteristics'] = this.columnMappings()
      .filter((row) => row.target.startsWith('custom-new:'))
      .map((row) => ({
        key: row.target.split(':', 2)[1],
        name: this.customNames[row.target] || row.header,
        value_type: (this.customTypes[row.target] ||
          'text') as ImportMappingRequest['new_characteristics'][number]['value_type'],
        options: ['select', 'multi_select'].includes(this.customTypes[row.target])
          ? (this.customOptions[row.target] ?? '')
              .split(/[;\n]/u)
              .map((option) => option.trim())
              .filter(Boolean)
          : null,
      }));
    const generation = this.beginImportWork();
    this.busy.set(true);
    this.error.set('');
    this.previewRows.set([]);
    this.reviewed = false;
    const request: ImportMappingRequest = {
      sheet_name: this.sheetName(),
      header_row: this.headerRow,
      columns: this.columnMappings().map(({ column, target }) => ({ column, target })),
      category_values: categoryValues,
      new_characteristics: newCharacteristics,
      default_currency: this.defaultCurrency || null,
      default_acquisition_type: this.defaultAcquisitionType,
      default_packaging_status: this.defaultPackagingStatus || null,
      skip_invalid_rows: this.skipInvalidRows,
      catalogue_mode: this.catalogueMode,
      catalogue_decisions: Object.entries(this.catalogueChoices).map(([sourceRow, choice]) => ({
        source_row_number: Number(sourceRow),
        action: choice.startsWith('link:')
          ? ('link' as const)
          : (choice as 'auto' | 'unlinked' | 'exclude'),
        ...(choice.startsWith('link:') ? { catalogue_item_id: choice.slice(5) } : {}),
      })),
      row_overrides: Object.entries(this.rowOverrides).flatMap(([sourceRow, overrides]) =>
        Object.entries(overrides).map(([target, value]) => ({
          source_row_number: Number(sourceRow),
          target,
          value,
        })),
      ),
    };
    this.transfers
      .mapImport(job.id, request)
      .pipe(
        finalize(() => {
          if (generation === this.importGeneration) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (generation !== this.importGeneration) return;
          this.activeImport.set(updated);
          this.importNotice.set(
            $localize`:@@previewQueued:Preview queued. No items have been created yet.`,
          );
          this.watchImport(updated.id, generation);
        },
        error: (reason: unknown) => {
          if (generation === this.importGeneration) {
            this.error.set(
              this.importErrorMessage(
                reason,
                $localize`:@@mappingSaveError:Could not save this mapping.`,
              ),
            );
          }
        },
      });
  }

  protected approveAndApply(): void {
    const job = this.activeImport();
    const previewHash = job?.summary['preview_hash'];
    if (!job || !this.reviewed || typeof previewHash !== 'string') return;
    const generation = this.beginImportWork();
    this.busy.set(true);
    this.error.set('');
    this.transfers
      .approveImport(job.id, previewHash)
      .pipe(
        switchMap(() => this.transfers.applyImport(job.id, previewHash)),
        finalize(() => {
          if (generation === this.importGeneration) this.busy.set(false);
        }),
      )
      .subscribe({
        next: (updated) => {
          if (generation !== this.importGeneration) return;
          this.activeImport.set(updated);
          this.importNotice.set(
            this.processingImport(updated.status)
              ? $localize`:@@importApplying:Approved snapshot is applying atomically.`
              : '',
          );
          if (updated.status === 'completed') this.focusCurrentImport(generation);
          this.watchImport(updated.id, generation);
        },
        error: (reason: unknown) => {
          if (generation === this.importGeneration) {
            this.error.set(
              this.importErrorMessage(
                reason,
                $localize`:@@applyImportError:This preview could not be approved or applied.`,
              ),
            );
          }
        },
      });
  }

  protected createExport(): void {
    const scope = this.exportKind === 'account_data' ? 'all' : this.exportScope;
    const collectionId = scope === 'collection' ? this.exportCollectionId : null;
    if (scope === 'collection' && !collectionId) return;
    this.busy.set(true);
    this.error.set('');
    this.transfers
      .createExport(
        scope,
        collectionId,
        this.exportKind,
        this.auth.user()?.preferred_locale ?? 'en',
      )
      .pipe(finalize(() => this.busy.set(false)))
      .subscribe({
        next: (job) => {
          this.mergeExports([job]);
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

  protected importStatusLabel(value: string): string {
    const labels: Record<string, string> = {
      parsing: $localize`:@@importReadingFile:Reading the file…`,
      mapping_required: $localize`:@@importCheckColumnsAndRows:Review columns and rows`,
      previewing: $localize`:@@importGettingRowsReady:Getting the rows ready…`,
      ready_to_apply: $localize`:@@importReadyToAdd:Ready to add`,
      applying: $localize`:@@importAddingModels:Adding models…`,
    };
    return labels[value] ?? this.statusLabel(value);
  }

  protected statusLabel(value: string): string {
    const labels: Record<string, string> = {
      awaiting_upload: $localize`:@@statusAwaitingUpload:Awaiting upload`,
      uploaded: $localize`:@@statusUploaded:Uploaded`,
      parsing: $localize`:@@statusParsing:Parsing safely`,
      inspecting: $localize`:@@statusInspecting:Verifying backup`,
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
      PRICE_REQUIRED: $localize`:@@transferIssuePriceRequired:Enter an amount with a currency.`,
      PACKAGING_PRESENCE_INFERRED: $localize`:@@transferIssuePackagingInferred:Packaging presence was read from the source text.`,
      PACKAGING_PRESENCE_UNCERTAIN: $localize`:@@transferIssuePackagingUncertain:Packaging presence is unknown. Review the source description or choose a default.`,
      PACKAGING_DETAILS_REQUIRE_PRESENCE: $localize`:@@transferIssuePackagingDetails:Choose Present to enter the packaging kind or condition.`,
      PACKAGING_KIND_INVALID: $localize`:@@transferIssuePackagingKind:Choose a supported packaging kind.`,
      PACKAGING_CONDITION_INVALID: $localize`:@@transferIssuePackagingCondition:Choose a supported packaging condition.`,
      CURRENCY_REQUIRED: $localize`:@@issueCurrency:Currency is required with a price.`,
      BLANK_ROW_SKIPPED: $localize`:@@issueBlank:Blank row was skipped.`,
      DEFAULT_CURRENCY_APPLIED: $localize`:@@issueDefaultCurrency:Default currency was applied.`,
      DEFAULT_PACKAGING_STATUS_APPLIED: $localize`:@@issuePackagingDefault:Default packaging status was applied.`,
      APPROXIMATE_DATE_PRESERVED: $localize`:@@issueApproximateDate:Approximate date text was preserved.`,
      VALUE_TOO_LONG: $localize`:@@issueValueTooLong:The source value exceeds this field's length limit.`,
      MONEY_INVALID: $localize`:@@issueMoneyInvalid:Enter a non-negative decimal amount without mixed separators.`,
      MONEY_FORMAT_NORMALIZED: $localize`:@@issueMoneyNormalized:Money formatting was normalized; review the canonical amount.`,
      CONDITION_INVALID: $localize`:@@issueConditionInvalid:The condition value is not supported.`,
      HOLDING_ROLE_INVALID: $localize`:@@issueHoldingRoleInvalid:The holding role must be Collection or Duplicate.`,
      CURRENCY_INVALID: $localize`:@@issueCurrencyInvalid:Currency must be a three-letter code.`,
      ACQUISITION_TYPE_INVALID: $localize`:@@issueAcquisitionTypeInvalid:The acquisition type is not supported.`,
      PACKAGING_STATUS_REQUIRED: $localize`:@@issuePackagingRequired:Packaging data requires present, absent, or unknown status.`,
      PACKAGING_STATUS_INVALID: $localize`:@@issuePackagingInvalid:The packaging status is not supported.`,
      CUSTOM_DEFINITION_UNRESOLVED: $localize`:@@issueCustomUnresolved:The characteristic definition is unavailable.`,
      CUSTOM_NUMBER_INVALID: $localize`:@@issueCustomNumber:The characteristic needs a valid decimal number.`,
      CUSTOM_BOOLEAN_INVALID: $localize`:@@issueCustomBoolean:The characteristic needs a supported yes/no value.`,
      CUSTOM_OPTIONS_INVALID: $localize`:@@issueCustomOptions:The characteristic options are invalid.`,
      CUSTOM_OPTION_UNMAPPED: $localize`:@@issueCustomOptionUnmapped:The source value is not one of the approved characteristic options.`,
      CUSTOM_TYPE_UNSUPPORTED: $localize`:@@issueCustomType:The characteristic type is not supported.`,
      DUPLICATE_NORMALIZED_ROW: $localize`:@@issueDuplicateRow:Another source row has the same normalized payload; both physical Items will still be created.`,
      CSV_EXTRA_COLUMNS: $localize`:@@issueCsvExtraColumns:This CSV record contains populated fields beyond the selected header width.`,
      TAG_INVALID: $localize`:@@issueTagInvalid:This Tag name is invalid. Use the same naming rules as personal Tags.`,
      TAG_LIMIT_EXCEEDED: $localize`:@@issueTagLimit:An Item may have at most 50 unique Tags.`,
      TAG_NORMALIZED_DUPLICATE: $localize`:@@issueTagNormalizedDuplicate:An equivalent Tag in this row was collapsed after Unicode and case normalization.`,
      CATALOGUE_ID_INVALID: $localize`:@@issueCatalogueIdInvalid:The Catalogue ID is not a valid UUID.`,
      CATALOGUE_ID_UNAVAILABLE: $localize`:@@issueCatalogueIdUnavailable:The selected Catalogue record is unavailable or unpublished.`,
      CATALOGUE_MATCH_REVIEW_REQUIRED: $localize`:@@issueCatalogueReviewRequired:Choose an unambiguous Catalogue record, explicitly leave this item unlinked, or exclude the row.`,
      USER_EXCLUDED_ROW: $localize`:@@issueUserExcludedRow:You explicitly excluded this source row.`,
      USER_VALUE_OVERRIDE_APPLIED: $localize`:@@issueUserValueOverride:Your explicit corrected value was applied to this preview.`,
    };
    return labels[code] ?? $localize`:@@unknownImportIssue:Unrecognised import issue`;
  }

  protected packagingStatus(row: ImportPreviewRow): string {
    const section = row.normalized['packaging'];
    return section &&
      typeof section === 'object' &&
      'status' in section &&
      typeof section.status === 'string'
      ? section.status
      : '';
  }

  protected choosePackagingPresence(row: ImportPreviewRow, status: string): void {
    if (this.busy() || !['present', 'none', 'unknown'].includes(status)) return;
    const overrides = (this.rowOverrides[row.source_row_number] ??= {});
    overrides['packaging.status'] = status;
    this.submitMapping();
  }

  protected excludeSourceRow(row: ImportPreviewRow): void {
    if (this.busy()) return;
    this.catalogueChoices[row.source_row_number] = 'exclude';
    this.submitMapping();
  }

  protected rowStatusLabel(row: ImportPreviewRow): string {
    const match = this.catalogueMatch(row);
    if (row.status === 'skipped') return $localize`:@@rowExcluded:Excluded`;
    if (row.status === 'error') return $localize`:@@rowError:Error`;
    if (match?.state === 'review_required') {
      return $localize`:@@rowNeedsDecision:Needs a decision`;
    }
    if (row.status === 'warning') return $localize`:@@rowWarning:Warning`;
    if (match?.state === 'unlinked') {
      return $localize`:@@rowUnlinked:No Catalogue link`;
    }
    return {
      ready: $localize`:@@rowReady:Ready`,
      warning: $localize`:@@rowWarning:Warning`,
      error: $localize`:@@rowError:Error`,
      skipped: $localize`:@@rowExcluded:Excluded`,
    }[row.status];
  }

  protected rowStatusKind(row: ImportPreviewRow): string {
    const match = this.catalogueMatch(row);
    if (row.status === 'skipped') return 'excluded';
    if (row.status === 'error') return 'error';
    if (match?.state === 'review_required') return 'decision';
    if (row.status === 'warning') return 'warning';
    if (match?.state === 'unlinked') return 'unlinked';
    return row.status;
  }

  protected previewFilterLabel(filter: ImportPreviewFilter): string {
    return {
      all: $localize`:@@previewFilterAll:All rows`,
      attention: $localize`:@@previewFilterAttention:Needs attention`,
      errors: $localize`:@@previewFilterErrors:Errors`,
      warnings: $localize`:@@previewFilterWarnings:Warnings`,
      ready: $localize`:@@previewFilterReady:Ready`,
      unlinked: $localize`:@@previewFilterUnlinked:No Catalogue link`,
      excluded: $localize`:@@previewFilterExcluded:Excluded`,
    }[filter];
  }

  protected readonly previewFilterOptions: ImportPreviewFilter[] = [
    'all',
    'attention',
    'errors',
    'warnings',
    'ready',
    'unlinked',
    'excluded',
  ];

  protected selectPreviewFilter(filter: ImportPreviewFilter): void {
    const job = this.activeImport();
    if (!job || this.previewFilter() === filter) return;
    this.previewFilter.set(filter);
    this.expandedPreviewRow.set(null);
    this.loadPreview(job.id, 1, this.importGeneration);
  }

  protected togglePreviewRow(sourceRow: number): void {
    this.expandedPreviewRow.update((current) => (current === sourceRow ? null : sourceRow));
  }

  protected itemValue(row: ImportPreviewRow, key: string): string {
    const item = row.normalized['item'];
    if (typeof item !== 'object' || item === null) return '—';
    const value = (item as Record<string, unknown>)[key];
    return value === null || value === undefined || value === '' ? '—' : String(value);
  }

  protected manufacturerSeries(row: ImportPreviewRow): string {
    const values = [
      this.itemValue(row, 'model_manufacturer'),
      this.itemValue(row, 'series'),
    ].filter((value) => value !== '—');
    return values.join(' · ') || '—';
  }

  protected catalogueSummary(row: ImportPreviewRow): string {
    const match = this.catalogueMatch(row);
    if (match?.selected) return match.selected.name;
    if (match?.state === 'review_required') {
      return $localize`:@@catalogueDecisionPending:Choose a match`;
    }
    if (match?.state === 'unlinked') return $localize`:@@catalogueNoLink:No link`;
    if (match?.state === 'excluded') return $localize`:@@rowExcluded:Excluded`;
    return '—';
  }

  protected normalizedEntries(row: ImportPreviewRow): { label: string; value: string }[] {
    const entries: { label: string; value: string }[] = [];
    for (const section of ['item', 'acquisition', 'packaging'] as const) {
      const value = row.normalized[section];
      if (typeof value !== 'object' || value === null) continue;
      for (const [field, fieldValue] of Object.entries(value as Record<string, unknown>)) {
        entries.push({
          label: `${this.normalizedSectionLabel(section)} · ${this.destinationFieldLabel(`${section}.${field}`)}`,
          value: this.normalizedFieldValue(`${section}.${field}`, fieldValue),
        });
      }
    }
    const custom = row.normalized['custom'];
    if (custom && typeof custom === 'object') {
      for (const [target, fieldValue] of Object.entries(custom)) {
        const name = this.characteristicName(target);
        if (name) entries.push({ label: name, value: this.normalizedValue(fieldValue) });
      }
    }
    return entries;
  }

  protected normalizedSectionLabel(section: 'item' | 'acquisition' | 'packaging'): string {
    return {
      item: $localize`:@@normalizedItemSection:Item`,
      acquisition: $localize`:@@normalizedAcquisitionSection:Acquisition`,
      packaging: $localize`:@@normalizedPackagingSection:Packaging`,
    }[section];
  }

  private normalizedFieldValue(field: string, value: unknown): string {
    const labels: Record<string, string> = {
      'item.holding_role:collection': $localize`:@@collectionLabel:Collection`,
      'item.holding_role:duplicate': $localize`:@@holdingDuplicate:Duplicate`,
      'item.condition:mint': $localize`:@@conditionMint:Mint`,
      'item.condition:excellent': $localize`:@@conditionExcellent:Excellent`,
      'item.condition:good': $localize`:@@conditionGood:Good`,
      'item.condition:fair': $localize`:@@conditionFair:Fair`,
      'item.condition:poor': $localize`:@@conditionPoor:Poor`,
      'item.condition:damaged': $localize`:@@conditionDamaged:Damaged`,
      'item.condition:unknown': $localize`:@@conditionUnknown:Unknown`,
      'item.condition:other': $localize`:@@conditionOther:Other`,
      'packaging.status:present': $localize`:@@packagingPresent:Present`,
      'packaging.status:none': $localize`:@@importPackagingNone:Absent`,
      'packaging.status:unknown': $localize`:@@packagingUnknown:Unknown`,
      'packaging.kind:original': $localize`:@@packagingKindOriginal:Original`,
      'packaging.kind:replacement': $localize`:@@packagingKindReplacement:Replacement`,
      'packaging.kind:unknown': $localize`:@@packagingUnknown:Unknown`,
      'packaging.condition:normal': $localize`:@@packagingConditionNormal:Normal`,
      'packaging.condition:damaged': $localize`:@@packagingConditionDamaged:Damaged`,
      'packaging.condition:unknown': $localize`:@@packagingUnknown:Unknown`,
      'acquisition.type:purchase': $localize`:@@purchaseType:Purchase`,
      'acquisition.type:gift': $localize`:@@giftType:Gift`,
      'acquisition.type:exchange': $localize`:@@exchangeType:Exchange`,
      'acquisition.type:inheritance': $localize`:@@inheritanceType:Inheritance`,
      'acquisition.type:other': $localize`:@@otherType:Other`,
    };
    return labels[`${field}:${String(value)}`] ?? this.normalizedValue(value);
  }

  protected normalizedValue(value: unknown): string {
    if (value === null || value === undefined || value === '') return '—';
    if (typeof value !== 'object') return String(value);
    const date = value as { display_text?: unknown };
    if (typeof date.display_text === 'string') return date.display_text;
    return JSON.stringify(value);
  }

  protected errorLabel(code: string | null): string {
    if (!code) return '';
    const labels: Record<string, string> = {
      IMPORT_NOT_XLSX: $localize`:@@errorNotXlsx:The file is not a valid .xlsx workbook.`,
      IMPORT_NOT_DOCX: $localize`:@@errorNotDocx:The file is not a valid .docx document.`,
      IMPORT_MALFORMED_DOCX: $localize`:@@errorMalformedDocx:The Word document is malformed or unsupported.`,
      IMPORT_DOCX_NO_TABLES: $localize`:@@errorDocxNoTables:The Word document contains no importable tables. Text outside tables is not imported.`,
      IMPORT_DOCX_COMPLEX_TABLE: $localize`:@@errorDocxComplexTable:The selected Word document uses merged or nested table cells. Use a simple rectangular table.`,
      IMPORT_CSV_ENCODING: $localize`:@@errorCsvEncoding:CSV must use UTF-8 or UTF-8 with BOM. Export it as UTF-8 and upload again.`,
      IMPORT_CSV_DELIMITER_AMBIGUOUS: $localize`:@@errorCsvDelimiterAmbiguous:CSV delimiter could not be selected safely. Choose Comma, Semicolon, or Tab and upload again.`,
      IMPORT_CSV_DELIMITER_INVALID: $localize`:@@errorCsvDelimiterInvalid:The selected CSV delimiter is not supported.`,
      IMPORT_CSV_MALFORMED: $localize`:@@errorCsvMalformed:The CSV quoting or record structure is malformed.`,
      IMPORT_CSV_EMPTY: $localize`:@@errorCsvEmpty:The CSV file contains no records.`,
      IMPORT_SOURCE_FORMAT_INVALID: $localize`:@@errorSourceFormat:The import source format is not supported.`,
      IMPORT_ACTIVE_OR_EXTERNAL_CONTENT: $localize`:@@errorActiveContent:Macros or external workbook links are not accepted.`,
      IMPORT_FILE_SIZE: $localize`:@@errorImportSize:The tabular source exceeds the upload limit.`,
      IMPORT_ROW_LIMIT: $localize`:@@errorImportRows:The tabular source has too many logical records.`,
      IMPORT_COLUMN_LIMIT: $localize`:@@errorImportColumns:The tabular source has too many columns.`,
      IMPORT_UNSAFE_COMPRESSION_RATIO: $localize`:@@errorImportCompression:The workbook archive has an unsafe compression ratio.`,
      IMPORT_UNCOMPRESSED_LIMIT: $localize`:@@errorImportExpanded:The workbook expands beyond the safe processing limit.`,
      IMPORT_EXPANDED_TEXT_LIMIT: $localize`:@@errorImportExpandedText:The workbook repeats too much expanded cell text.`,
      IMPORT_ARCHIVE_MEMBER_LIMIT: $localize`:@@errorImportMembers:The workbook contains too many internal files.`,
      IMPORT_SHEET_LIMIT: $localize`:@@errorImportSheets:The workbook contains too many worksheets.`,
      IMPORT_CELL_LIMIT: $localize`:@@errorImportCells:The tabular source contains too many cells.`,
      IMPORT_CELL_TEXT_LIMIT: $localize`:@@errorImportCellText:A source field exceeds the safe text limit.`,
      IMPORT_MALFORMED_XLSX: $localize`:@@errorImportMalformed:The workbook is malformed or unsupported.`,
      IMPORT_UNSAFE_ARCHIVE: $localize`:@@errorImportUnsafeArchive:The workbook archive structure is unsafe.`,
      IMPORT_UNSUPPORTED_COMPRESSION: $localize`:@@errorImportUnsupportedCompression:The workbook uses an unsupported internal compression method.`,
      IMPORT_SHEET_SELECTION_INVALID: $localize`:@@errorImportSheetSelection:The selected sheet or header row is no longer valid. Choose them again.`,
      IMPORT_MAPPING_INVALID: $localize`:@@errorImportMapping:The column mapping is invalid. Review every source column.`,
      IMPORT_MAPPING_INCOMPLETE: $localize`:@@errorImportMappingIncomplete:Every source column must be mapped or explicitly ignored.`,
      IMPORT_NAME_MAPPING_REQUIRED: $localize`:@@errorNameMappingRequired:One source column must map to Item name.`,
      IMPORT_SOURCE_CHANGED: $localize`:@@errorImportSourceChanged:The uploaded source no longer matches the reviewed import. Start a new import.`,
      IMPORT_APPROVED_SNAPSHOT_MISMATCH: $localize`:@@errorApprovedSnapshotMismatch:The persisted preview no longer matches the approved snapshot. Build and review it again.`,
      IMPORT_PREVIEW_MISMATCH: $localize`:@@errorPreviewMismatch:The preview has changed or is not ready. Review the latest preview before applying.`,
      IMPORT_BLOCKING_ROWS: $localize`:@@errorBlockingRows:Blocking rows remain. Correct the mapping or enable the existing skip-invalid option and rebuild the preview.`,
      IMPORT_CATEGORY_INVALID: $localize`:@@errorCategoryInvalid:A Category decision is invalid or no longer available. Review Category choices.`,
      IMPORT_CUSTOM_DEFINITION_INVALID: $localize`:@@errorCustomDefinitionInvalid:A characteristic decision is invalid or no longer available. Review characteristic choices.`,
      IMPORT_SNAPSHOT_INVALID: $localize`:@@errorSnapshotInvalid:The persisted preview snapshot is incomplete or invalid. Build and review it again.`,
      IMPORT_TARGET_COLLECTION_INVALID: $localize`:@@errorTargetCollectionInvalid:The target Collection is unavailable. Choose an active Collection that you own.`,
      IMPORT_UPLOAD_MISSING: $localize`:@@errorImportUploadMissing:The private upload is missing. Upload the source again.`,
      IMPORT_STORAGE_UNAVAILABLE: $localize`:@@errorImportStorageUnavailable:Private import storage is temporarily unavailable. Try again later.`,
      IMPORT_STATE_CONFLICT: $localize`:@@errorImportStateConflict:The import changed in another request. Refresh and use the latest state.`,
      IMPORT_NOT_FOUND: $localize`:@@errorImportNotFound:This import is unavailable or has expired.`,
      IMPORT_PARSE_WORKER_FAILED: $localize`:@@errorImportParseWorker:Source inspection could not finish after safe retries. Upload the source again.`,
      IMPORT_PREVIEW_WORKER_FAILED: $localize`:@@errorImportPreviewWorker:Preview creation could not finish after safe retries. Review the mapping and build it again.`,
      RESTORE_MANIFEST_MISSING: $localize`:@@errorRestoreManifestMissing:This ZIP is not a Portable ZIP backup because its manifest is missing.`,
      RESTORE_ACCOUNT_DATA_UNSUPPORTED: $localize`:@@errorRestoreAccountData:Account-data ZIP is a separate privacy export and cannot be restored as a collection.`,
      RESTORE_VERSION_UNSUPPORTED: $localize`:@@errorRestoreVersion:This Portable ZIP version is not supported.`,
      RESTORE_CHECKSUM_MISMATCH: $localize`:@@errorRestoreChecksum:A file does not match the backup manifest. The archive may be damaged or changed.`,
      RESTORE_ARCHIVE_PATH_INVALID: $localize`:@@errorRestorePath:The ZIP contains an unsafe file path.`,
      RESTORE_ARCHIVE_COMPRESSION_LIMIT: $localize`:@@errorRestoreCompression:The ZIP has an unsafe compression ratio.`,
      RESTORE_ARCHIVE_SIZE_LIMIT: $localize`:@@errorRestoreExpanded:The ZIP expands beyond the safe processing limit.`,
      RESTORE_UNKNOWN_OR_MISSING_FILE: $localize`:@@errorRestoreUnknownFile:The ZIP has unknown files or is missing a declared file.`,
      RESTORE_RELATIONSHIP_INVALID: $localize`:@@errorRestoreRelationship:The portable data contains a broken relationship.`,
      RESTORE_MEDIA_MANIFEST_INVALID: $localize`:@@errorRestoreMediaManifest:The photo manifest does not match the portable data.`,
      RESTORE_PRIVACY_SETTINGS_NOT_APPLIED: $localize`:@@restorePrivacyNotApplied:Existing account privacy settings are preserved and are not overwritten by collection restore.`,
      RESTORE_CATALOGUE_IDENTITY_CHANGED: $localize`:@@restoreCatalogueChanged:A Catalogue identity changed, so its restored item is safely left unlinked.`,
      RESTORE_CATALOGUE_IDENTITY_MISSING: $localize`:@@restoreCatalogueMissing:A Catalogue identity is unavailable, so its restored item is safely left unlinked.`,
      RESTORE_WISHLIST_DUPLICATE_SKIPPED: $localize`:@@restoreWishlistDuplicate:An already active Favourites identity was not duplicated.`,
      IMPORT_APPLY_WORKER_FAILED: $localize`:@@errorImportApplyWorker:Atomic apply could not finish after safe retries. No partial import was committed; build and approve a new preview.`,
      IMPORT_TAG_PREVIEW_STALE: $localize`:@@errorImportTagPreviewStale:A reviewed existing Tag changed or was deleted. No partial import was committed; build and review a new preview.`,
      IMPORT_TAG_CONFLICT: $localize`:@@errorImportTagConflict:Tag definitions changed during apply and could not be resolved safely. No partial import was committed; build a new preview.`,
      IMPORT_CATALOGUE_PREVIEW_STALE: $localize`:@@errorImportCatalogueStale:A reviewed Catalogue record changed or became unavailable. Build and review a new preview.`,
      IMPORT_TAG_DISTINCT_LIMIT: $localize`:@@errorImportTagDistinctLimit:This import contains more than 10,000 distinct Tags. Reduce the Tag set and upload again.`,
      EXPORT_ORIGINAL_MISSING: $localize`:@@errorOriginalMissing:An expected original photo is missing; no incomplete export was published.`,
      EXPORT_ORIGINAL_INTEGRITY: $localize`:@@errorOriginalIntegrity:An original photo changed while the backup was being prepared. No incomplete export was published; try again.`,
      EXPORT_ORIGINAL_SIZE_LIMIT: $localize`:@@errorOriginalSizeLimit:This backup exceeds the current 5 GiB original-photo limit for one archive. Try exporting one smaller Collection.`,
      EXPORT_GENERATION_FAILED: $localize`:@@errorExportGenerationFailed:Export generation could not finish after safe retries. Start a new export.`,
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

  protected formatDateTime(value: string | null): string {
    return this.display.dateTime(value);
  }

  protected collectionName(id: string | null): string {
    return this.collections().find((row) => row.id === id)?.name ?? '—';
  }

  protected formatLabel(job: ImportJob): string {
    return job.source_format.toUpperCase();
  }

  protected delimiterLabel(value: ImportJob['delimiter'] | CsvDelimiterMode): string {
    const labels: Record<CsvDelimiterMode, string> = {
      auto: $localize`:@@csvDelimiterAuto:Auto`,
      comma: $localize`:@@csvDelimiterComma:Comma`,
      semicolon: $localize`:@@csvDelimiterSemicolon:Semicolon`,
      tab: $localize`:@@csvDelimiterTab:Tab`,
    };
    return labels[value ?? 'auto'];
  }

  private characteristicName(target: string): string | undefined {
    return (
      this.customNames[target] ??
      this.definitions().find((definition) => target === `custom:${definition.id}`)?.name ??
      this.columnMappings().find((mapping) => mapping.target === target)?.header
    );
  }

  protected destinationFieldLabel(field: string): string {
    const labels: Record<string, string> = {
      'item.name': $localize`:@@issueFieldItemName:Item name`,
      'item.model_manufacturer': $localize`:@@importManufacturer:Model manufacturer`,
      'item.prototype_brand': $localize`:@@prototypeBrandLabel:Prototype brand`,
      'item.prototype_model': $localize`:@@prototypeModelLabel:Prototype model`,
      'item.model_number': $localize`:@@importModelNumber:Model number`,
      'item.issue_number': $localize`:@@importIssueNumber:Issue number`,
      'item.article_number': $localize`:@@importArticleNumber:Article number`,
      'item.series': $localize`:@@seriesLabel:Series`,
      'item.scale': $localize`:@@scaleLabel:Scale`,
      'item.colour': $localize`:@@colourLabel:Colour`,
      'item.vehicle_type': $localize`:@@vehicleTypeLabel:Vehicle type`,
      'item.production_date': $localize`:@@importProductionDate:Production date`,
      'item.description': $localize`:@@descriptionLabel:Description`,
      'item.private_notes': $localize`:@@importPrivateNotes:Private notes`,
      'item.condition': $localize`:@@issueFieldCondition:Condition`,
      'item.holding_role': $localize`:@@issueFieldHoldingRole:Holding role`,
      'acquisition.type': $localize`:@@issueFieldAcquisitionType:Acquisition type`,
      'acquisition.price': $localize`:@@issueFieldAcquisitionPrice:Acquisition price`,
      'acquisition.currency': $localize`:@@issueFieldAcquisitionCurrency:Acquisition currency`,
      'acquisition.date': $localize`:@@issueFieldAcquisitionDate:Acquisition date`,
      'acquisition.seller_name': $localize`:@@importSellerName:Seller`,
      'acquisition.source': $localize`:@@sourceLabel:Source`,
      'acquisition.notes': $localize`:@@acquisitionNotes:Acquisition notes`,
      'packaging.kind': $localize`:@@packagingKind:Packaging kind`,
      'packaging.condition': $localize`:@@packagingCondition:Packaging condition`,
      'packaging.description': $localize`:@@packagingDescription:Packaging description`,
      'packaging.status': $localize`:@@issueFieldPackagingStatus:Packaging status`,
      'packaging.combined': $localize`:@@transferCombinedPackaging:Packaging presence and description`,
      'packaging.price': $localize`:@@issueFieldPackagingPrice:Packaging price`,
      'packaging.currency': $localize`:@@issueFieldPackagingCurrency:Packaging currency`,
      'packaging.date': $localize`:@@issueFieldPackagingDate:Packaging date`,
      'packaging.seller_name': $localize`:@@packagingSeller:Packaging seller`,
      'packaging.source': $localize`:@@packagingSource:Packaging source`,
      'packaging.notes': $localize`:@@packagingNotes:Packaging notes`,
      category: $localize`:@@issueFieldCategory:Category`,
      tags: $localize`:@@issueFieldTags:Tags`,
      'catalogue.id': $localize`:@@issueFieldCatalogueId:Catalogue ID`,
    };
    if (labels[field]) return labels[field];
    if (field.startsWith('custom:') || field.startsWith('custom-new:')) {
      return (
        this.characteristicName(field) ??
        $localize`:@@issueFieldCharacteristic:Characteristic value`
      );
    }
    return $localize`:@@issueFieldSource:Source value`;
  }

  protected issueSourceColumn(row: ImportPreviewRow, field: string): string {
    const source = row.source.cells?.find((cell) => cell.target === field)?.header;
    return source && source !== this.destinationFieldLabel(field) ? source : '';
  }

  protected sourceCells(row: ImportPreviewRow): ImportSourceCell[] {
    return (row.source.cells ?? []).filter((cell) => cell.value !== null && cell.value !== '');
  }

  protected editableSourceCells(row: ImportPreviewRow): ImportSourceCell[] {
    return (row.source.cells ?? []).filter(
      (cell) =>
        cell.target !== 'ignore' &&
        cell.target !== 'category' &&
        cell.target !== 'tags' &&
        cell.target !== 'catalogue.id',
    );
  }

  protected rowOverrideKey(row: ImportPreviewRow, cell: ImportSourceCell): string {
    return `${row.source_row_number}:${cell.target}`;
  }

  protected rowOverrideDraft(row: ImportPreviewRow, cell: ImportSourceCell): string {
    const key = this.rowOverrideKey(row, cell);
    if (!(key in this.rowOverrideDrafts)) {
      const current = cell.override_value ?? cell.value ?? '';
      this.rowOverrideDrafts[key] = String(current);
    }
    return this.rowOverrideDrafts[key];
  }

  protected updateRowOverrideDraft(
    row: ImportPreviewRow,
    cell: ImportSourceCell,
    value: string,
  ): void {
    this.rowOverrideDrafts[this.rowOverrideKey(row, cell)] = value;
  }

  protected hasRowOverride(row: ImportPreviewRow, cell: ImportSourceCell): boolean {
    return this.rowOverrides[row.source_row_number]?.[cell.target] !== undefined;
  }

  protected saveRowOverride(row: ImportPreviewRow, cell: ImportSourceCell): void {
    const draft = this.rowOverrideDrafts[this.rowOverrideKey(row, cell)] ?? '';
    this.rowOverrides[row.source_row_number] ??= {};
    this.rowOverrides[row.source_row_number][cell.target] = draft;
    this.submitMapping();
  }

  protected clearRowOverride(row: ImportPreviewRow, cell: ImportSourceCell): void {
    delete this.rowOverrides[row.source_row_number]?.[cell.target];
    if (
      this.rowOverrides[row.source_row_number] &&
      !Object.keys(this.rowOverrides[row.source_row_number]).length
    ) {
      delete this.rowOverrides[row.source_row_number];
    }
    delete this.rowOverrideDrafts[this.rowOverrideKey(row, cell)];
    this.submitMapping();
  }

  protected rowTagDecisions(row: ImportPreviewRow): ImportRowTagDecision[] {
    const tags = row.normalized['tags'];
    if (!Array.isArray(tags)) return [];
    return tags.filter((value): value is ImportRowTagDecision => {
      if (typeof value !== 'object' || value === null) return false;
      const decision = value as Partial<ImportRowTagDecision>;
      return (
        ['existing', 'planned_new'].includes(decision.state ?? '') &&
        typeof decision.display_name === 'string' &&
        typeof decision.normalized_name === 'string'
      );
    });
  }

  protected tagDecisionLabel(state: ImportRowTagDecision['state']): string {
    return state === 'existing'
      ? $localize`:@@tagDecisionExisting:Existing Tag — will reuse`
      : $localize`:@@tagDecisionPlanned:New Tag — will create`;
  }

  protected catalogueMatch(row: ImportPreviewRow): ImportCatalogueMatch | null {
    const value = row.normalized['catalogue_match'];
    return typeof value === 'object' && value !== null ? (value as ImportCatalogueMatch) : null;
  }

  protected catalogueCandidates(row: ImportPreviewRow): ImportCatalogueCandidate[] {
    const match = this.catalogueMatch(row);
    const candidates = [...(match?.candidates ?? [])];
    if (match?.selected && !candidates.some((row) => row.id === match.selected?.id)) {
      candidates.unshift(match.selected);
    }
    for (const candidate of this.catalogueSearchResults()[row.source_row_number] ?? []) {
      if (!candidates.some((row) => row.id === candidate.id)) candidates.push(candidate);
    }
    return candidates;
  }

  protected catalogueCandidateLabel(candidate: ImportCatalogueCandidate): string {
    const context = [
      candidate.manufacturer,
      candidate.series,
      candidate.issue_number,
      candidate.article_number,
    ]
      .filter(Boolean)
      .join(' · ');
    return `${candidate.name}${context ? ` — ${context}` : ''}`;
  }

  protected catalogueChoiceChanged(): void {
    this.reviewed = false;
    this.activeImport.update((job) => {
      if (!job || !job.summary['preview_hash']) return job;
      const summary = { ...job.summary };
      delete summary['preview_hash'];
      return { ...job, summary };
    });
    this.importNotice.set(
      $localize`:@@importPreviewStale:Settings changed. Save the mapping to build and review a new preview.`,
    );
  }

  protected searchCatalogue(row: ImportPreviewRow): void {
    const sourceRow = row.source_row_number;
    const query = (this.catalogueSearchQueries[sourceRow] ?? '').trim();
    if (!query) return;
    this.catalogueSearchBusy.update((value) => new Set(value).add(sourceRow));
    this.catalogueSearchErrors.update((value) => ({ ...value, [sourceRow]: '' }));
    this.catalogueApi
      .listItems({ q: query, pageSize: 20 })
      .pipe(
        finalize(() => {
          this.catalogueSearchBusy.update((value) => {
            const next = new Set(value);
            next.delete(sourceRow);
            return next;
          });
        }),
      )
      .subscribe({
        next: (page) => {
          this.catalogueSearchResults.update((value) => ({
            ...value,
            [sourceRow]: page.items.map((item) => this.catalogueItemCandidate(item)),
          }));
        },
        error: () => {
          this.catalogueSearchErrors.update((value) => ({
            ...value,
            [sourceRow]: $localize`:@@importCatalogueSearchError:Catalogue search is unavailable. Try again.`,
          }));
        },
      });
  }

  private clearCatalogueChoices(): void {
    for (const key of Object.keys(this.catalogueChoices)) {
      delete this.catalogueChoices[Number(key)];
    }
    this.catalogueSearchResults.set({});
    this.catalogueSearchErrors.set({});
  }

  private clearRowOverrides(): void {
    for (const key of Object.keys(this.rowOverrides)) delete this.rowOverrides[Number(key)];
    for (const key of Object.keys(this.rowOverrideDrafts)) delete this.rowOverrideDrafts[key];
  }

  private prepareMapping(job: ImportJob): void {
    this.sheetName.set(job.selected_sheet ?? job.sheets[0]?.name ?? '');
    const sheet = job.sheets.find((candidate) => candidate.name === this.sheetName());
    this.headerRow = job.header_row ?? sheet?.suggested_header_row ?? 1;
    if (job.mapping_revision > 0 && job.mapping) {
      this.restorePersistedMapping(job, sheet);
    } else {
      this.defaultCurrency = '';
      this.defaultAcquisitionType = 'purchase';
      this.defaultPackagingStatus = '';
      this.skipInvalidRows = false;
      this.catalogueMode = 'auto';
      this.prepareColumns();
    }
    this.loadCollectionMetadata(job.target_collection_id);
    this.prepareDecisionSummary(job);
  }

  private restorePersistedMapping(job: ImportJob, sheet: ImportSheet | undefined): void {
    const persisted = job.mapping;
    if (!persisted || !sheet) {
      this.prepareColumns();
      return;
    }
    const row = sheet.context[this.headerRow - 1] ?? [];
    const targets = new Map((persisted.columns ?? []).map((entry) => [entry.column, entry.target]));
    this.columnMappings.set(
      Array.from({ length: sheet.columns }, (_, index) => ({
        column: index + 1,
        header: String(row[index]?.value ?? '').trim(),
        samples: this.columnSamples(sheet, index),
        target: targets.get(index + 1) ?? 'unresolved',
      })),
    );
    this.defaultCurrency = persisted.default_currency ?? '';
    this.defaultAcquisitionType = persisted.default_acquisition_type ?? 'purchase';
    this.defaultPackagingStatus = persisted.default_packaging_status ?? '';
    this.skipInvalidRows = persisted.skip_invalid_rows ?? false;
    this.catalogueMode = persisted.catalogue_mode ?? 'auto';
    for (const key of Object.keys(this.categoryChoices)) delete this.categoryChoices[key];
    for (const key of Object.keys(this.categoryNewNames)) delete this.categoryNewNames[key];
    for (const [source, choice] of Object.entries(persisted.category_values ?? {})) {
      if (choice.category_id) this.categoryChoices[source] = `existing:${choice.category_id}`;
      if (choice.new_name) {
        this.categoryChoices[source] = 'new';
        this.categoryNewNames[source] = choice.new_name;
      }
    }
    for (const key of Object.keys(this.customNames)) delete this.customNames[key];
    for (const key of Object.keys(this.customTypes)) delete this.customTypes[key];
    for (const key of Object.keys(this.customOptions)) delete this.customOptions[key];
    for (const definition of persisted.new_characteristics ?? []) {
      const target = `custom-new:${definition.key}`;
      this.customNames[target] = definition.name;
      this.customTypes[target] = definition.value_type;
      this.customOptions[target] = definition.options?.join('; ') ?? '';
    }
    this.clearCatalogueChoices();
    for (const decision of persisted.catalogue_decisions ?? []) {
      this.catalogueChoices[decision.source_row_number] =
        decision.action === 'link' && decision.catalogue_item_id
          ? `link:${decision.catalogue_item_id}`
          : decision.action;
    }
    this.clearRowOverrides();
    for (const override of persisted.row_overrides ?? []) {
      this.rowOverrides[override.source_row_number] ??= {};
      this.rowOverrides[override.source_row_number][override.target] = override.value;
    }
  }

  private invalidatePreviewReview(): void {
    this.previewGeneration += 1;
    this.previewLoad?.unsubscribe();
    this.previewRows.set([]);
    this.previewPage.set(1);
    this.previewTotal.set(0);
    this.previewCounts.set(this.emptyPreviewCounts());
    this.expandedPreviewRow.set(null);
    this.reviewed = false;
    this.activeImport.update((job) => {
      if (!job || !job.summary['preview_hash']) return job;
      const summary = { ...job.summary };
      delete summary['preview_hash'];
      return { ...job, summary };
    });
    this.importNotice.set(
      $localize`:@@importPreviewStale:Settings changed. Save the mapping to build and review a new preview.`,
    );
  }

  private catalogueItemCandidate(item: CatalogueItemReference): ImportCatalogueCandidate {
    return {
      id: item.id,
      name: item.name,
      manufacturer: item.manufacturer.display_name ?? item.manufacturer.name,
      series: item.series?.display_name ?? item.series?.name ?? null,
      article_number: item.article_number,
      issue_number: item.issue_number,
      score: 0,
      reasons: ['manual_search'],
    };
  }

  private prepareDecisionSummary(job: ImportJob): void {
    this.categoryValues.set([]);
    const categoryValues = job.summary['category_values'];
    if (Array.isArray(categoryValues)) {
      this.categoryValues.set(
        categoryValues.filter((value): value is string => typeof value === 'string'),
      );
    }
  }

  private loadCollectionMetadata(collectionId: string): void {
    const jobId = this.activeImport()?.id;
    if (!jobId) return;
    this.categories.set([]);
    this.definitions.set([]);
    const reportError = () => {
      if (this.activeImport()?.id === jobId) {
        this.error.set(
          $localize`:@@transferMetadataError:Could not load categories or characteristics for this collection.`,
        );
      }
    };
    this.collectionsApi
      .listCategories(collectionId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (rows) => {
          if (this.activeImport()?.id === jobId) this.categories.set(rows);
        },
        error: reportError,
      });
    this.collectionsApi
      .listDefinitions(collectionId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (rows) => {
          if (this.activeImport()?.id === jobId) this.definitions.set(rows);
        },
        error: reportError,
      });
  }

  private watchImport(id: string, generation: number): void {
    this.importPoll?.unsubscribe();
    this.importPoll = timer(0, 750)
      .pipe(
        switchMap(() => this.transfers.getImport(id)),
        takeWhile((job) => this.processingImport(job.status), true),
      )
      .subscribe({
        next: (job) => {
          if (generation !== this.importGeneration || this.activeImport()?.id !== id) {
            return;
          }
          const previous = this.activeImport();
          this.activeImport.set(job);
          this.recognizeImportSuccess(job);
          if (job.status === 'completed' && previous?.status !== 'completed') {
            const element = this.host.nativeElement;
            const document = element.ownerDocument;
            if (
              document.activeElement === document.body ||
              element.querySelector('.import-current')?.contains(document.activeElement)
            ) {
              this.focusCurrentImport(generation);
            }
          }
          if (!this.processingImport(job.status)) {
            this.importNotice.set('');
            const preservesCurrentMapping =
              previous?.id === job.id &&
              previous.mapping_revision === job.mapping_revision &&
              this.columnMappings().length > 0;
            if (preservesCurrentMapping) {
              this.prepareDecisionSummary(job);
            } else {
              this.prepareMapping(job);
            }
            if (job.summary['source_rows']) this.loadPreview(job.id, 1, generation);
            this.reloadJobs();
          }
        },
        error: () => {
          if (generation === this.importGeneration && this.activeImport()?.id === id) {
            this.importNotice.set('');
            this.error.set($localize`:@@importStatusError:Could not refresh import status.`);
          }
        },
      });
  }

  private focusCurrentImport(generation: number): void {
    afterNextRender(
      () => {
        if (generation !== this.importGeneration || this.tab() !== 'import') return;
        const title =
          this.activeImport()?.status === 'completed'
            ? '#import-completion-title'
            : '#import-wizard-title';
        this.host.nativeElement.querySelector<HTMLElement>(title)?.focus();
      },
      { injector: this.injector },
    );
  }

  protected loadPreviewPage(page: number): void {
    const job = this.activeImport();
    if (!job || page < 1 || page > this.previewPageCount()) return;
    this.loadPreview(job.id, page, this.importGeneration);
  }

  private loadPreview(id: string, page: number, generation: number): void {
    this.previewGeneration += 1;
    const previewGeneration = this.previewGeneration;
    this.previewLoad?.unsubscribe();
    this.previewLoad = this.transfers
      .previewImport(id, page, this.previewPageSize, this.previewFilter())
      .subscribe({
        next: (result) => {
          if (
            generation !== this.importGeneration ||
            previewGeneration !== this.previewGeneration ||
            this.activeImport()?.id !== id
          ) {
            return;
          }
          this.previewRows.set(result.rows);
          for (const row of result.rows) {
            if (this.catalogueChoices[row.source_row_number]) continue;
            const match = this.catalogueMatch(row);
            this.catalogueChoices[row.source_row_number] =
              match?.selection === 'explicit' && match.selected
                ? `link:${match.selected.id}`
                : match?.selection === 'explicit' && match.state === 'unlinked'
                  ? 'unlinked'
                  : match?.selection === 'explicit' && match.state === 'excluded'
                    ? 'exclude'
                    : 'auto';
          }
          this.previewPage.set(result.page);
          this.previewTotal.set(result.total);
          const detailsRetained = result.details_retained !== false;
          this.previewDetailsRetained.set(detailsRetained);
          this.previewCounts.set(
            detailsRetained
              ? (result.counts ?? this.previewCountsFromSummary(this.activeImport()))
              : this.previewCountsFromSummary(this.activeImport()),
          );
        },
        error: () => {
          if (generation === this.importGeneration && this.activeImport()?.id === id) {
            this.error.set($localize`:@@previewLoadError:Could not load this preview page.`);
          }
        },
      });
  }

  private emptyPreviewCounts(): Record<ImportPreviewFilter, number> {
    return {
      all: 0,
      attention: 0,
      errors: 0,
      warnings: 0,
      ready: 0,
      unlinked: 0,
      excluded: 0,
    };
  }

  private previewCountsFromSummary(job: ImportJob | null): Record<ImportPreviewFilter, number> {
    const summary = job?.summary ?? {};
    const ready = Number(summary['ready'] ?? 0);
    const warnings = Number(summary['warning'] ?? 0);
    const errors = Number(summary['error'] ?? 0);
    const excluded = Number(summary['skipped'] ?? 0);
    return {
      all: ready + warnings + errors + excluded,
      attention: warnings + errors,
      errors,
      warnings,
      ready,
      unlinked: Number(summary['catalogue_unlinked'] ?? 0),
      excluded,
    };
  }

  private watchExport(id: string): void {
    this.exportPolls.get(id)?.unsubscribe();
    const poll = timer(0, 750)
      .pipe(
        switchMap(() => this.transfers.getExport(id)),
        takeWhile((job) => this.processingExport(job.status), true),
      )
      .subscribe({
        next: (job) => {
          this.mergeExports([job]);
          if (!this.processingExport(job.status)) {
            this.exportStatusAnnouncement.set(
              $localize`:@@exportSettledAnnouncement:Export status: ${this.statusLabel(job.status)}`,
            );
          }
        },
        error: () => {
          this.error.set($localize`:@@exportStatusError:Could not refresh export status.`);
        },
      });
    this.exportPolls.set(id, poll);
    poll.add(() => {
      if (this.exportPolls.get(id) === poll) this.exportPolls.delete(id);
    });
  }

  private recognizeImportSuccess(job: ImportJob): void {
    if (
      !this.gettingStarted() ||
      job.status !== 'completed' ||
      Number(job.summary['applied'] ?? 0) < 1
    ) {
      return;
    }
    const userId = this.auth.user()?.id;
    if (userId) this.onboarding.complete(userId, 'import');
  }

  private mergeExports(incoming: ExportJob[]): void {
    this.exports.update((current) => {
      const merged = new Map(current.map((job) => [job.id, job]));
      for (const job of incoming) {
        const existing = merged.get(job.id);
        const wouldRegressTerminal =
          existing !== undefined &&
          !this.processingExport(existing.status) &&
          this.processingExport(job.status);
        if (
          !existing ||
          (!wouldRegressTerminal && Date.parse(job.updated_at) >= Date.parse(existing.updated_at))
        ) {
          merged.set(job.id, job);
        }
      }
      return [...merged.values()].sort(
        (left, right) =>
          Date.parse(right.created_at) - Date.parse(left.created_at) ||
          right.id.localeCompare(left.id),
      );
    });
  }

  private mergeRestores(incoming: RestoreJob[]): void {
    this.restores.update((current) => {
      const merged = new Map(current.map((job) => [job.id, job]));
      for (const job of incoming) {
        const existing = merged.get(job.id);
        const wouldRegressTerminal =
          existing !== undefined &&
          !this.processingRestore(existing.status) &&
          this.processingRestore(job.status);
        if (
          !existing ||
          (!wouldRegressTerminal && Date.parse(job.updated_at) >= Date.parse(existing.updated_at))
        ) {
          merged.set(job.id, job);
        }
      }
      return [...merged.values()].sort(
        (left, right) =>
          Date.parse(right.created_at) - Date.parse(left.created_at) ||
          right.id.localeCompare(left.id),
      );
    });
  }

  private watchRestore(id: string): void {
    this.restorePolls.get(id)?.unsubscribe();
    const poll = timer(0, 750)
      .pipe(
        switchMap(() => this.transfers.getRestore(id)),
        takeWhile((job) => this.processingRestore(job.status), true),
      )
      .subscribe({
        next: (job) => {
          this.mergeRestores([job]);
          if (this.activeRestore()?.id === job.id) this.activeRestore.set(job);
          if (job.status === 'completed') {
            this.notice.set(
              $localize`:@@restoreCompletedNotice:Portable backup restored into a new private collection.`,
            );
            this.collectionsApi.listCollections().subscribe({
              next: (rows) => this.collections.set(rows),
            });
          }
        },
        error: () =>
          this.error.set($localize`:@@restoreStatusError:Could not refresh restore status.`),
      });
    this.restorePolls.set(id, poll);
    poll.add(() => {
      if (this.restorePolls.get(id) === poll) this.restorePolls.delete(id);
    });
  }

  private processingExport(status: ExportJob['status']): boolean {
    return status === 'queued' || status === 'running';
  }

  private processingRestore(status: RestoreJob['status']): boolean {
    return ['awaiting_upload', 'uploaded', 'inspecting', 'applying'].includes(status);
  }

  private processingImport(status: string): boolean {
    return ['awaiting_upload', 'uploaded', 'parsing', 'previewing', 'applying'].includes(status);
  }

  private columnSamples(sheet: ImportSheet, index: number): string[] {
    return sheet.context
      .slice(this.headerRow)
      .map((row) => row[index])
      .filter((cell) => cell && !cell.formula)
      .map((cell) => String(cell.value ?? '').trim())
      .filter(Boolean)
      .slice(0, 3);
  }

  private suggestTarget(header: string, samples: string[]): string {
    const value = header.trim().toLocaleLowerCase();
    if (
      /^(номер|number)$/u.test(value) &&
      samples.some((sample) => /^[\p{L}]{1,4}[- ]?\d{1,8}[\p{L}]?$/u.test(sample)) &&
      samples.every((sample) => /^(?:[\p{L}]{1,4}[- ]?)?\d{1,8}[\p{L}]?$/u.test(sample))
    ) {
      return 'item.model_number';
    }
    const suggestions: [RegExp, string][] = [
      [/^(name|item|model|модель|название)$/u, 'item.name'],
      [
        /^(model manufacturer|manufacturer|maker|производитель( модели)?)$/u,
        'item.model_manufacturer',
      ],
      [/^(model number|номер модели)$/u, 'item.model_number'],
      [/^(vehicle type|тип транспорта)$/u, 'item.vehicle_type'],
      [/^(prototype brand|марка прототипа)$/u, 'item.prototype_brand'],
      [/^(prototype model|модель прототипа)$/u, 'item.prototype_model'],
      [/^(series|серия)$/u, 'item.series'],
      [/^(scale|масштаб)$/u, 'item.scale'],
      [/^(colour|color|цвет)$/u, 'item.colour'],
      [/^(article( number)?|артикул)$/u, 'item.article_number'],
      [
        /^(issue( number)?|номер (журнального )?выпуска|выпуск серии|№ выпуска)$/u,
        'item.issue_number',
      ],
      [
        /^(production( date( \/ period)?)?|год выпуска|период производства|дата производства миниатюры)$/u,
        'item.production_date',
      ],
      [/^(condition|состояние)$/u, 'item.condition'],
      [/^(holding role|роль экземпляра)$/u, 'item.holding_role'],
      [/^(description|описание)$/u, 'item.description'],
      [/^(notes|private notes|особые отметки|личные заметки|заметки)$/u, 'item.private_notes'],
      [
        /^(purchase date|acquisition date|покупка модели|дата приобретения|дата покупки)$/u,
        'acquisition.date',
      ],
      [
        /^(acquisition type|purchase type|тип приобретения|способ приобретения)$/u,
        'acquisition.type',
      ],
      [/^(seller|продавец( модели)?)$/u, 'acquisition.seller_name'],
      [/^(source|источник)$/u, 'acquisition.source'],
      [/^(acquisition price|purchase price|цена приобретения|цена покупки)$/u, 'acquisition.price'],
      [
        /^(acquisition currency|purchase currency|валюта( приобретения| покупки)?)$/u,
        'acquisition.currency',
      ],
      [/^(acquisition notes|заметки о приобретении)$/u, 'acquisition.notes'],
      [/^(category|collector category|категория)$/u, 'category'],
      [/^(tags?|теги)$/u, 'tags'],
      [/^(box|коробка)$/u, 'packaging.combined'],
      [/^(packaging|packaging status|упаковка|наличие упаковки)$/u, 'packaging.status'],
      [/^(packaging kind|тип упаковки)$/u, 'packaging.kind'],
      [/^(packaging condition|состояние упаковки)$/u, 'packaging.condition'],
      [/^(packaging description|описание упаковки)$/u, 'packaging.description'],
      [
        /^(packaging acquired( date)?|приобретение упаковки|дата приобретения упаковки)$/u,
        'packaging.date',
      ],
      [/^(packaging price|цена упаковки)$/u, 'packaging.price'],
      [/^(packaging currency|валюта упаковки)$/u, 'packaging.currency'],
      [/^(packaging seller|продавец упаковки)$/u, 'packaging.seller_name'],
      [/^(packaging source|источник упаковки)$/u, 'packaging.source'],
      [/^(packaging notes|заметки об упаковке)$/u, 'packaging.notes'],
    ];
    return suggestions.find(([pattern]) => pattern.test(value))?.[1] ?? 'unresolved';
  }

  private beginImportWork(): number {
    this.importGeneration += 1;
    this.importPoll?.unsubscribe();
    this.importPoll = null;
    this.previewGeneration += 1;
    this.previewLoad?.unsubscribe();
    this.previewLoad = null;
    return this.importGeneration;
  }

  private invalidateImportWork(): void {
    this.importGeneration += 1;
    this.importPoll?.unsubscribe();
    this.importPoll = null;
    this.previewGeneration += 1;
    this.previewLoad?.unsubscribe();
    this.previewLoad = null;
  }

  private importErrorMessage(reason: unknown, fallback: string): string {
    const code =
      reason instanceof HttpErrorResponse && typeof reason.error?.detail?.code === 'string'
        ? reason.error.detail.code
        : null;
    return code ? this.errorLabel(code) : fallback;
  }
}
