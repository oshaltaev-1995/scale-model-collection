import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { CollectionService } from '../core/collection.service';
import { CatalogueService } from '../core/catalogue.service';
import { OnboardingService } from '../core/onboarding.service';
import { ExportJob, ImportJob, ImportPreviewRow, TransferService } from '../core/transfer.service';
import { TransfersPage } from './transfers-page';

function importJob(id: string, status: string): ImportJob {
  return {
    id,
    target_collection_id: 'collection-a',
    filename: `${id}.csv`,
    status,
    source_byte_size: 100,
    source_format: 'csv',
    encoding: 'utf-8',
    delimiter_mode: 'auto',
    delimiter: 'comma',
    sheets: [
      {
        source_format: 'csv',
        encoding: 'utf-8',
        delimiter_mode: 'auto',
        delimiter: 'comma',
        name: 'CSV',
        visibility: 'visible',
        type: 'csv',
        rows: 2,
        columns: 1,
        formula_cells: 0,
        suggested_header_row: 1,
        context: [[{ value: 'Name', formula: false }]],
      },
    ],
    selected_sheet: status === 'mapping_required' ? null : 'CSV',
    header_row: status === 'mapping_required' ? null : 1,
    mapping: {},
    mapping_revision: 0,
    approved_at: null,
    applied_at: null,
    summary: {},
    error_code: null,
    source_expires_at: '2026-09-05T12:00:00Z',
    created_at: '2026-08-29T12:00:00Z',
    updated_at: '2026-08-29T12:00:00Z',
  };
}

function exportJob(id: string, status: ExportJob['status']): ExportJob {
  return {
    id,
    scope: 'all',
    output_kind: 'portable_backup',
    locale: 'en',
    collection_id: null,
    status,
    snapshot_at: status === 'ready' ? '2026-08-29T12:00:00Z' : null,
    byte_size: status === 'ready' ? 4096 : null,
    sha256: status === 'ready' ? 'a'.repeat(64) : null,
    manifest: {},
    warnings: [],
    error_code: status === 'failed' ? 'EXPORT_GENERATION_FAILED' : null,
    expires_at: status === 'ready' ? '2026-08-30T12:00:00Z' : null,
    created_at: '2026-08-29T10:00:00Z',
    updated_at: status === 'running' ? '2026-08-29T10:01:00Z' : '2026-08-29T10:02:00Z',
  };
}

interface TransfersHarness {
  activeImport: () => ImportJob | null;
  firstImportSuccess: () => boolean;
  gettingStarted: { set(value: boolean): void };
  error: () => string;
  importsLoading: () => boolean;
  importsLoadError: () => boolean;
  columnMappings: {
    (): { column: number; header: string; target: string }[];
    set(value: { column: number; header: string; target: string }[]): void;
  };
  categoryValues: () => string[];
  previewRows: { (): unknown[]; set(value: unknown[]): void };
  currentSheet: () => { name: string } | null;
  sheetName: { (): string; set(value: string): void };
  headerRow: number;
  reviewed: boolean;
  catalogueChoices: Record<number, string>;
  catalogueSearchQueries: Record<number, string>;
  catalogueSearchResults: () => Record<number, { id: string }[]>;
  exports: () => ExportJob[];
  exportsLoading: () => boolean;
  exportsLoadError: () => boolean;
  tab: { set(value: 'import' | 'export'): void };
  exportKind: 'portable_backup' | 'readable_xlsx' | 'account_data';
  exportScope: 'all' | 'collection';
  exportCollectionId: string;
  createExport(): void;
  openImport(job: ImportJob): void;
  selectSheet(): void;
  mappingChanged(mapping: { column: number; header: string; target: string }): void;
  catalogueChoiceChanged(): void;
  searchCatalogue(row: ImportPreviewRow): void;
  catalogueCandidates(row: ImportPreviewRow): { id: string }[];
  submitMapping(): void;
  closeImport(): void;
  reloadExports(): void;
  reloadImports(): void;
  importStepState(
    job: ImportJob,
    step: 'uploaded' | 'mapped' | 'previewed' | 'applied',
  ): 'completed' | 'current' | 'pending';
  importStepStateLabel(
    job: ImportJob,
    step: 'uploaded' | 'mapped' | 'previewed' | 'applied',
  ): string;
  issueLabel(code: string): string;
  errorLabel(code: string): string;
  formatDateTime(value: string | null): string;
}

describe('TransfersPage import state', () => {
  let fixture: ComponentFixture<TransfersPage>;
  let page: TransfersHarness;
  let oldPoll: Subject<ImportJob>;
  let routeStub: { snapshot: { queryParamMap: ReturnType<typeof convertToParamMap> } };
  let gettingStarted: boolean;
  let onboardingStub: { complete: ReturnType<typeof vi.fn> };
  let transfers: {
    listImports: ReturnType<typeof vi.fn>;
    listExports: ReturnType<typeof vi.fn>;
    getImport: ReturnType<typeof vi.fn>;
    previewImport: ReturnType<typeof vi.fn>;
    getExport: ReturnType<typeof vi.fn>;
    createExport: ReturnType<typeof vi.fn>;
    mapImport: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    vi.useFakeTimers();
    oldPoll = new Subject<ImportJob>();
    gettingStarted = false;
    routeStub = {
      snapshot: {
        get queryParamMap() {
          return convertToParamMap(gettingStarted ? { gettingStarted: 1 } : {});
        },
      },
    };
    onboardingStub = { complete: vi.fn() };
    transfers = {
      listImports: vi.fn(() => of([])),
      listExports: vi.fn(() => of([])),
      getImport: vi.fn(() => oldPoll),
      previewImport: vi.fn(() => of({ rows: [], page: 1, page_size: 50, total: 0 })),
      getExport: vi.fn(() => of(exportJob('export-default', 'ready'))),
      createExport: vi.fn(() => of(exportJob('account-export', 'queued'))),
      mapImport: vi.fn((id: string) => of(importJob(id, 'previewing'))),
    };
    await TestBed.configureTestingModule({
      imports: [TransfersPage],
      providers: [
        { provide: TransferService, useValue: transfers },
        {
          provide: CatalogueService,
          useValue: {
            listItems: vi.fn(() =>
              of({
                items: [
                  {
                    id: 'b5cab3c2-412e-460e-accf-e8378aa629f2',
                    name: 'Москвич-408',
                    manufacturer: { id: 'radon', name: 'Радон' },
                    series: { id: 'saratov', manufacturer_id: 'radon', name: 'Саратов' },
                    article_number: 'С-СО-51Д',
                    issue_number: null,
                  },
                ],
                page: 1,
                page_size: 20,
                total: 1,
              }),
            ),
          },
        },
        {
          provide: CollectionService,
          useValue: {
            listCollections: vi.fn(() => of([])),
            listCategories: vi.fn(() => of([])),
            listDefinitions: vi.fn(() => of([])),
          },
        },
        {
          provide: AuthService,
          useValue: {
            user: vi.fn(() => ({
              id: 'collector-a',
              preferred_currency: 'EUR',
              preferred_locale: 'en',
            })),
          },
        },
        {
          provide: ActivatedRoute,
          useValue: routeStub,
        },
        { provide: OnboardingService, useValue: onboardingStub },
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(TransfersPage);
    page = fixture.componentInstance as unknown as TransfersHarness;
  });

  afterEach(() => {
    fixture.destroy();
    vi.useRealTimers();
  });

  it('cancels an older poll when another job is opened or the wizard is closed', async () => {
    const oldJob = importJob('old-job', 'parsing');
    const newJob = importJob('new-job', 'mapping_required');

    page.openImport(oldJob);
    await vi.advanceTimersByTimeAsync(0);
    expect(transfers.getImport).toHaveBeenCalledWith('old-job');

    page.openImport(newJob);
    oldPoll.next(importJob('old-job', 'failed'));
    expect(page.activeImport()?.id).toBe('new-job');

    page.closeImport();
    oldPoll.next(importJob('old-job', 'completed'));
    expect(page.activeImport()).toBeNull();
  });

  it('recognizes onboarding success only for a completed import with applied rows', () => {
    gettingStarted = true;
    page.gettingStarted.set(true);
    const completed = {
      ...importJob('completed-first-import', 'completed'),
      summary: { applied: 3 },
    };

    page.openImport(completed);
    fixture.detectChanges();

    expect(onboardingStub.complete).toHaveBeenCalledWith('collector-a', 'import');
    expect(page.firstImportSuccess()).toBe(true);
    expect(fixture.nativeElement.textContent).toContain('Your collection has started.');
  });

  it('renders stable issue and terminal worker codes without raw backend detail', () => {
    expect(page.issueLabel('DUPLICATE_NORMALIZED_ROW')).toContain('same normalized payload');
    expect(page.errorLabel('IMPORT_CSV_ENCODING')).toContain('UTF-8');
    expect(page.errorLabel('IMPORT_APPLY_WORKER_FAILED')).toContain('No partial import');
    expect(page.issueLabel('TAG_NORMALIZED_DUPLICATE')).toContain('equivalent Tag');
    expect(page.issueLabel('TAG_LIMIT_EXCEEDED')).toContain('at most 50');
    expect(page.errorLabel('IMPORT_TAG_PREVIEW_STALE')).toContain('reviewed existing Tag');
    expect(page.errorLabel('EXPORT_ORIGINAL_SIZE_LIMIT')).toContain('5 GiB');
    expect(page.errorLabel('EXPORT_ORIGINAL_INTEGRITY')).toContain('changed');
    expect(page.errorLabel('EXPORT_GENERATION_FAILED')).toContain('safe retries');
    expect(page.errorLabel('FUTURE_UNKNOWN_CODE')).toBe('Import or export could not be completed.');
  });

  it('creates account data only with all-data scope through the existing export flow', () => {
    page.exportKind = 'account_data';
    page.exportScope = 'collection';
    page.exportCollectionId = 'collection-a';

    page.createExport();

    expect(transfers.createExport).toHaveBeenCalledWith('all', null, 'account_data', 'en');
    expect(page.exports().map((job) => job.id)).toContain('account-export');
  });

  it('offers the Tags target and renders complete existing/new Tag decisions', () => {
    const ready = importJob('tag-job', 'ready_to_apply');
    ready.sheets[0].columns = 2;
    ready.sheets[0].context[0].push({ value: 'Tags', formula: false });
    ready.summary = {
      source_rows: 1,
      ready: 1,
      warning: 0,
      error: 0,
      skipped: 0,
      preview_hash: 'ab'.repeat(32),
      tag_decisions: {
        existing: [
          {
            display_name: 'СССР',
            normalized_name: 'ссср',
            tag_id: 'tag-existing',
            source_rows: [2],
          },
        ],
        planned_new: [
          { display_name: 'Restoration', normalized_name: 'restoration', source_rows: [2] },
        ],
        invalid: [{ display_name: 'bad control', source_rows: [3] }],
        normalized_duplicates: [
          { display_name: 'ссср', normalized_name: 'ссср', source_rows: [2] },
        ],
        existing_count: 1,
        planned_new_count: 1,
        invalid_count: 1,
        normalized_duplicate_count: 1,
      },
    };
    transfers.previewImport.mockReturnValue(
      of({
        rows: [
          {
            source_row_number: 2,
            status: 'ready',
            source: { cells: [] },
            normalized: {
              item: { name: 'Tagged model' },
              tags: [
                {
                  state: 'existing',
                  display_name: 'СССР',
                  normalized_name: 'ссср',
                  tag_id: 'tag-existing',
                },
              ],
            },
            issues: [],
          },
        ],
        page: 1,
        page_size: 50,
        total: 1,
      }),
    );

    page.openImport(ready);
    fixture.detectChanges();

    const text = fixture.nativeElement.textContent as string;
    const tagsTarget = fixture.nativeElement.querySelector('option[value="tags"]');
    expect(tagsTarget?.textContent).toContain('Tags');
    expect(text).toContain('Tag decisions for this complete preview');
    expect(text).toContain('СССР');
    expect(text).toContain('Restoration');
    expect(text).toContain('Invalid — blocks apply');
    expect(text).toContain('bad control');
    expect(text).toContain('Collapsed equivalent entries');
    expect(text).toContain('Existing Tag — will reuse');
  });

  it('preserves explicit local mapping when the matching preview generation settles', async () => {
    const previewing = importJob('same-job', 'previewing');
    previewing.mapping_revision = 2;
    previewing.sheets[0].columns = 2;
    previewing.sheets[0].context[0].push({ value: 'Collector heading', formula: false });
    page.openImport(previewing);
    page.columnMappings.set([
      { column: 1, header: 'Name', target: 'item.name' },
      { column: 2, header: 'Collector heading', target: 'category' },
    ]);
    await vi.advanceTimersByTimeAsync(0);

    const settled = importJob('same-job', 'mapping_required');
    settled.mapping_revision = 2;
    settled.summary = { category_values: ['Late category'], source_rows: 1 };
    oldPoll.next(settled);

    expect(page.columnMappings()[1].target).toBe('category');
    expect(page.categoryValues()).toEqual(['Late category']);
  });

  it('switches workbook sheet context and mapping reactively in both directions', () => {
    const job = importJob('workbook', 'mapping_required');
    job.source_format = 'xlsx';
    job.sheets = [
      {
        ...job.sheets[0],
        source_format: 'xlsx',
        name: 'Коллекция',
        context: [[{ value: 'Модель', formula: false }]],
      },
      {
        ...job.sheets[0],
        source_format: 'xlsx',
        name: 'Бывшие',
        context: [[{ value: 'Бывшая модель', formula: false }]],
      },
    ];
    page.openImport(job);

    page.sheetName.set('Бывшие');
    page.selectSheet();
    expect(page.currentSheet()?.name).toBe('Бывшие');
    expect(page.columnMappings()[0].header).toBe('Бывшая модель');

    page.sheetName.set('Коллекция');
    page.selectSheet();
    expect(page.currentSheet()?.name).toBe('Коллекция');
    expect(page.columnMappings()[0].header).toBe('Модель');
  });

  it('restores persisted mappings, explicit ignores, defaults and catalogue decisions exactly', () => {
    const job = importJob('persisted', 'ready_to_apply');
    job.mapping_revision = 3;
    job.mapping = {
      columns: [
        { column: 1, target: 'item.name' },
        { column: 2, target: 'ignore' },
      ],
      category_values: { Historic: { new_name: 'Historical' } },
      new_characteristics: [],
      default_currency: 'RUB',
      default_acquisition_type: 'gift',
      default_packaging_status: 'present',
      skip_invalid_rows: true,
      catalogue_decisions: [
        {
          source_row_number: 2,
          action: 'link',
          catalogue_item_id: 'b5cab3c2-412e-460e-accf-e8378aa629f2',
        },
      ],
    };
    job.sheets[0].columns = 2;
    job.sheets[0].context[0].push({ value: 'Do not import', formula: false });

    page.openImport(job);

    expect(page.columnMappings().map((row) => row.target)).toEqual(['item.name', 'ignore']);
    expect(page.catalogueChoices[2]).toBe('link:b5cab3c2-412e-460e-accf-e8378aa629f2');
  });

  it('invalidates the old preview when a mapping or catalogue decision changes', () => {
    const job = importJob('stale', 'ready_to_apply');
    job.summary = { preview_hash: 'ab'.repeat(32), source_rows: 1 };
    page.openImport(job);
    page.previewRows.set([{}]);
    page.reviewed = true;

    page.mappingChanged(page.columnMappings()[0]);

    expect(page.previewRows()).toEqual([]);
    expect(page.activeImport()?.summary['preview_hash']).toBeUndefined();
    expect(page.reviewed).toBe(false);
  });

  it('finds and submits an exact manual Catalogue choice outside the shortlist', () => {
    const job = importJob('manual-search', 'ready_to_apply');
    job.summary = { preview_hash: 'ab'.repeat(32), source_rows: 1 };
    page.openImport(job);
    const row = {
      source_row_number: 2,
      status: 'warning' as const,
      source: { cells: [] },
      normalized: {
        catalogue_match: { state: 'review_required', candidates: [], selection: 'automatic_none' },
      },
      issues: [],
    };
    page.catalogueSearchQueries[2] = 'Москвич-408 A1 С-СО-51Д';

    page.searchCatalogue(row);
    const result = page.catalogueSearchResults()[2][0];
    expect(result.id).toBe('b5cab3c2-412e-460e-accf-e8378aa629f2');
    expect(page.catalogueCandidates(row).map((candidate) => candidate.id)).toContain(result.id);

    page.catalogueChoices[2] = `link:${result.id}`;
    page.catalogueChoiceChanged();
    page.submitMapping();

    expect(transfers.mapImport).toHaveBeenCalledWith(
      'manual-search',
      expect.objectContaining({
        catalogue_decisions: [
          {
            source_row_number: 2,
            action: 'link',
            catalogue_item_id: result.id,
          },
        ],
      }),
    );
  });

  it('distinguishes an export-list failure from an empty history and supports retry', () => {
    transfers.listExports
      .mockReturnValueOnce(throwError(() => new Error('offline')))
      .mockReturnValueOnce(of([]));

    fixture.detectChanges();
    page.tab.set('export');
    fixture.detectChanges();
    expect(page.exportsLoadError()).toBe(true);
    expect(fixture.nativeElement.textContent).toContain('Export history could not be loaded.');
    expect(fixture.nativeElement.textContent).not.toContain('No export jobs yet.');

    page.reloadExports();
    expect(page.exportsLoadError()).toBe(false);
    expect(page.exportsLoading()).toBe(false);
    expect(transfers.listExports).toHaveBeenCalledTimes(2);
  });

  it('distinguishes import loading, failure, retry, and genuine empty history', () => {
    const pending = new Subject<ImportJob[]>();
    transfers.listImports.mockReturnValueOnce(pending.asObservable()).mockReturnValueOnce(of([]));

    fixture.detectChanges();
    expect(page.importsLoading()).toBe(true);
    expect(fixture.nativeElement.textContent).toContain('Loading import history…');
    expect(fixture.nativeElement.textContent).not.toContain('No import jobs yet.');

    pending.error(new Error('offline'));
    fixture.detectChanges();
    expect(page.importsLoadError()).toBe(true);
    expect(fixture.nativeElement.textContent).toContain('Could not load import history.');

    page.reloadImports();
    fixture.detectChanges();
    expect(page.importsLoading()).toBe(false);
    expect(page.importsLoadError()).toBe(false);
    expect(fixture.nativeElement.textContent).toContain('No import jobs yet.');
  });

  it('exposes explicit completed, current, and pending import step states', () => {
    const job = importJob('mapped-job', 'mapping_required');
    job.mapping_revision = 1;

    expect(page.importStepState(job, 'uploaded')).toBe('completed');
    expect(page.importStepState(job, 'mapped')).toBe('completed');
    expect(page.importStepState(job, 'previewed')).toBe('current');
    expect(page.importStepState(job, 'applied')).toBe('pending');
    expect(page.importStepStateLabel(job, 'previewed')).toBe('current step');
  });

  it('resumes polling for a reopened active export and settles authoritatively', async () => {
    const exportPoll = new Subject<ExportJob>();
    transfers.listExports.mockReturnValue(of([exportJob('active-export', 'running')]));
    transfers.getExport.mockReturnValue(exportPoll);

    fixture.detectChanges();
    await vi.advanceTimersByTimeAsync(0);
    expect(transfers.getExport).toHaveBeenCalledWith('active-export');

    exportPoll.next(exportJob('active-export', 'ready'));
    expect(page.exports()[0].status).toBe('ready');
    expect(page.formatDateTime(page.exports()[0].created_at)).not.toBe(
      page.exports()[0].created_at,
    );
  });

  it('does not let a stale active-list response regress a terminal export', () => {
    const ready = exportJob('settled-export', 'ready');
    const staleRunning = exportJob('settled-export', 'running');
    staleRunning.updated_at = '2026-08-29T10:03:00Z';
    transfers.listExports.mockReturnValueOnce(of([ready])).mockReturnValueOnce(of([staleRunning]));

    fixture.detectChanges();
    expect(page.exports()[0].status).toBe('ready');
    page.reloadExports();

    expect(page.exports()[0].status).toBe('ready');
  });
});
