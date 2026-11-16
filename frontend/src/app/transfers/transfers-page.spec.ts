import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { CollectionService, CollectionSummary } from '../core/collection.service';
import { CatalogueService } from '../core/catalogue.service';
import { OnboardingService } from '../core/onboarding.service';
import {
  ExportJob,
  ImportJob,
  ImportPreviewFilter,
  ImportPreviewRow,
  ImportSourceCell,
  RestoreJob,
  TransferService,
} from '../core/transfer.service';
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

function restoreJob(id: string, status: RestoreJob['status']): RestoreJob {
  return {
    id,
    filename: `${id}.zip`,
    status,
    source_byte_size: 8192,
    source_sha256: status === 'ready_to_apply' || status === 'completed' ? 'b'.repeat(64) : null,
    preview: {
      scope: 'collection',
      collections: [{ source_id: 'source-collection', name: 'Original', items: 21 }],
      counts: { CollectionItems: 21, CatalogueReferences: 4 },
      photos: 3,
      warnings: [],
      publication_policy: 'new_private_collections',
    },
    result:
      status === 'completed'
        ? {
            collection_ids: ['restored-collection'],
            collections_created: 1,
            items_created: 21,
            photos_restored: 3,
            catalogue_links_restored: 4,
          }
        : {},
    requested_collection_name: null,
    error_code: null,
    source_expires_at: '2026-10-30T12:00:00Z',
    applied_at: status === 'completed' ? '2026-10-23T12:00:00Z' : null,
    created_at: '2026-10-23T10:00:00Z',
    updated_at: '2026-10-23T10:01:00Z',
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
  gettingStarted: { set(value: boolean): void };
  error: () => string;
  importsLoading: () => boolean;
  importsLoadError: () => boolean;
  columnMappings: {
    (): { column: number; header: string; target: string; samples: string[] }[];
    set(value: { column: number; header: string; target: string; samples: string[] }[]): void;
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
  previewFilter: { (): ImportPreviewFilter; set(value: ImportPreviewFilter): void };
  previewCounts: () => Record<ImportPreviewFilter, number>;
  expandedPreviewRow: () => number | null;
  rowOverrides: Record<number, Record<string, string | number | boolean | null>>;
  exports: () => ExportJob[];
  exportsLoading: () => boolean;
  exportsLoadError: () => boolean;
  restores: () => RestoreJob[];
  activeRestore: () => RestoreJob | null;
  restoreConfirmed: boolean;
  tab: { set(value: 'import' | 'export' | 'restore'): void };
  exportKind: 'portable_backup' | 'readable_xlsx' | 'account_data';
  exportScope: 'all' | 'collection';
  exportCollectionId: string;
  createExport(): void;
  openRestore(job: RestoreJob): void;
  applyRestore(): void;
  openImport(job: ImportJob): void;
  selectSheet(): void;
  mappingChanged(mapping: {
    column: number;
    header: string;
    target: string;
    samples: string[];
  }): void;
  catalogueChoiceChanged(): void;
  searchCatalogue(row: ImportPreviewRow): void;
  catalogueCandidates(row: ImportPreviewRow): { id: string }[];
  selectPreviewFilter(filter: ImportPreviewFilter): void;
  togglePreviewRow(sourceRow: number): void;
  updateRowOverrideDraft(row: ImportPreviewRow, cell: ImportSourceCell, value: string): void;
  saveRowOverride(row: ImportPreviewRow, cell: ImportSourceCell): void;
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
  let requestedCollection: string | undefined;
  let onboardingStub: { complete: ReturnType<typeof vi.fn> };
  let transfers: {
    listImports: ReturnType<typeof vi.fn>;
    listExports: ReturnType<typeof vi.fn>;
    listRestores: ReturnType<typeof vi.fn>;
    getImport: ReturnType<typeof vi.fn>;
    previewImport: ReturnType<typeof vi.fn>;
    getExport: ReturnType<typeof vi.fn>;
    createExport: ReturnType<typeof vi.fn>;
    getRestore: ReturnType<typeof vi.fn>;
    applyRestore: ReturnType<typeof vi.fn>;
    mapImport: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    vi.useFakeTimers();
    oldPoll = new Subject<ImportJob>();
    gettingStarted = false;
    requestedCollection = undefined;
    routeStub = {
      snapshot: {
        get queryParamMap() {
          return convertToParamMap({
            ...(gettingStarted ? { gettingStarted: 1 } : {}),
            ...(requestedCollection ? { collectionId: requestedCollection } : {}),
          });
        },
      },
    };
    onboardingStub = { complete: vi.fn() };
    transfers = {
      listImports: vi.fn(() => of([])),
      listExports: vi.fn(() => of([])),
      listRestores: vi.fn(() => of([])),
      getImport: vi.fn(() => oldPoll),
      previewImport: vi.fn(() =>
        of({
          rows: [],
          page: 1,
          page_size: 25,
          total: 0,
          counts: {
            all: 0,
            attention: 0,
            errors: 0,
            warnings: 0,
            ready: 0,
            unlinked: 0,
            excluded: 0,
          },
        }),
      ),
      getExport: vi.fn(() => of(exportJob('export-default', 'ready'))),
      createExport: vi.fn(() => of(exportJob('account-export', 'queued'))),
      getRestore: vi.fn(() => of(restoreJob('restore-default', 'completed'))),
      applyRestore: vi.fn(() => of(restoreJob('restore-ready', 'applying'))),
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

  it('suggests unambiguous standard fields and reuses a compatible extra definition', async () => {
    vi.spyOn(TestBed.inject(CollectionService), 'listDefinitions').mockReturnValue(
      of([
        {
          id: 'prices',
          collection_id: 'collection-a',
          name: 'Цена СССР',
          value_type: 'text',
          options: null,
          sort_order: 0,
          is_active: true,
        },
      ]),
    );
    const job = importJob('models', 'mapping_required');
    const headings = [
      'Модель',
      'Номер',
      'Номер выпуска',
      'Год выпуска',
      'Коробка',
      'Цена СССР',
      'Цена 2024',
      'Категория ценности',
    ];
    job.sheets[0].columns = headings.length;
    job.sheets[0].context = [
      headings,
      ['Sample', 'А2', '009', '1976', 'оригинал', '5', '24', 'Редкая'],
    ].map((row) => row.map((value) => ({ value, formula: false })));
    fixture.detectChanges();
    page.openImport(job);
    fixture.detectChanges();
    await vi.advanceTimersByTimeAsync(0);
    fixture.detectChanges();
    expect(page.columnMappings().map((row) => row.target)).toEqual([
      'item.name',
      'item.model_number',
      'item.issue_number',
      'item.production_date',
      'packaging.combined',
      'unresolved',
      'unresolved',
      'unresolved',
    ]);
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.mapping-samples')?.textContent?.trim()).toBe('Sample');
    const preserve = [...root.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === 'Keep extra columns',
    );
    expect(preserve).toBeTruthy();
    preserve!.click();
    fixture.detectChanges();
    page.submitMapping();
    expect(transfers.mapImport).toHaveBeenCalledWith(
      'models',
      expect.objectContaining({
        default_currency: null,
        columns: expect.arrayContaining([{ column: 6, target: 'custom:prices' }]),
        new_characteristics: [
          expect.objectContaining({ name: 'Цена 2024', value_type: 'text' }),
          expect.objectContaining({ name: 'Категория ценности', value_type: 'text' }),
        ],
      }),
    );
  });

  it.each([
    ['requested', 'requested', false],
    ['archived', '', true],
    ['missing', '', true],
  ])(
    'honours the explicitly selected collection import target %s',
    async (requested, expected, invalid) => {
      requestedCollection = requested;
      const collection: CollectionSummary = {
        id: 'default',
        name: 'Default collection',
        description: null,
        slug: 'default',
        created_at: '2026-11-12T00:00:00Z',
        updated_at: '2026-11-12T00:00:00Z',
        archived_at: null,
        is_default: true,
        item_count: 0,
        duplicate_count: 0,
      };
      vi.spyOn(TestBed.inject(CollectionService), 'listCollections').mockReturnValue(
        of([
          collection,
          { ...collection, id: 'requested', name: 'Requested collection', is_default: false },
          {
            ...collection,
            id: 'archived',
            name: 'Archived collection',
            archived_at: '2026-11-12',
            is_default: false,
          },
        ]),
      );
      fixture.detectChanges();
      await vi.advanceTimersByTimeAsync(0);
      fixture.detectChanges();
      const select = fixture.nativeElement.querySelector(
        '[name="importCollection"]',
      ) as HTMLSelectElement;
      expect(select.value).toBe(expected);
      expect(
        fixture.nativeElement.textContent.includes('This collection cannot receive imports'),
      ).toBe(invalid);
    },
  );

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
    const completion = fixture.nativeElement.querySelector('.completion-card');
    expect(completion.textContent).toContain('Added 3 models');
    const openCollection = completion.querySelector('a');
    expect(openCollection.textContent.trim()).toBe('Open collection');
    expect(openCollection.getAttribute('href')).toBe('/collections?collectionId=collection-a');
    expect(fixture.nativeElement.querySelector('.import-details').open).toBe(false);
  });

  it('keeps the current transfer action before the secondary job history', () => {
    const olderImport = { ...importJob('older-import', 'completed'), summary: { applied: 2 } };
    transfers.listImports.mockReturnValue(
      of([
        importJob('recent-import-a', 'completed'),
        importJob('recent-import-b', 'completed'),
        importJob('recent-import-c', 'completed'),
        olderImport,
      ]),
    );
    fixture.detectChanges();
    const currentTask = fixture.nativeElement.querySelector(
      '.two-column .start-panel',
    ) as HTMLElement;
    const history = fixture.nativeElement.querySelector('.two-column .jobs-panel') as HTMLElement;

    expect(currentTask).not.toBeNull();
    expect(history).not.toBeNull();
    expect(
      currentTask.compareDocumentPosition(history) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(history.textContent).toContain('Recent imports');
    const earlier = history.querySelector('details') as HTMLDetailsElement;
    expect(earlier.open).toBe(false);
    earlier.open = true;
    const olderButton = earlier.querySelector('button') as HTMLButtonElement;
    olderButton.click();
    fixture.detectChanges();

    const result = fixture.nativeElement.querySelector('.completion-card') as HTMLElement;
    expect(result.textContent).toContain('Added 2 models');
    expect(olderButton.getAttribute('aria-current')).toBe('true');
    expect(result.compareDocumentPosition(history) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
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

  it('shows verified restore contents and requires explicit confirmation before apply', () => {
    const ready = restoreJob('restore-ready', 'ready_to_apply');
    page.tab.set('restore');
    page.openRestore(ready);
    fixture.detectChanges();

    expect(fixture.nativeElement.textContent).toContain('Review verified contents');
    expect(fixture.nativeElement.textContent).toContain('21');
    expect(fixture.nativeElement.textContent).toContain('Original photos');

    page.applyRestore();
    expect(transfers.applyRestore).not.toHaveBeenCalled();
    page.restoreConfirmed = true;
    page.applyRestore();
    expect(transfers.applyRestore).toHaveBeenCalledWith('restore-ready', 'b'.repeat(64), null);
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
        page_size: 25,
        total: 1,
        counts: {
          all: 1,
          attention: 0,
          errors: 0,
          warnings: 0,
          ready: 1,
          unlinked: 0,
          excluded: 0,
        },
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
    expect(text).toContain('Will reuse');
  });

  it('keeps mixed-language source headings separate from destination labels and errors', () => {
    const job = importJob('mixed-columns', 'ready_to_apply');
    job.summary = { source_rows: 1, preview_hash: 'ab'.repeat(32) };
    const cells = [
      { header: 'Модель', target: 'item.name', value: 'Москвич-408' },
      { header: 'Как досталась', target: 'acquisition.type', value: 'gift' },
      { header: 'Валюта сделки', target: 'acquisition.currency', value: 'RUB' },
      { header: 'Price from notes', target: 'acquisition.price', value: '???' },
      {
        header: 'Описание из журнала',
        target: 'custom-new:source-example',
        value: 'Учебный текст',
      },
    ].map((cell, index) => ({ ...cell, column: index + 1, formula: false }));
    job.sheets[0].columns = cells.length;
    job.sheets[0].context = [cells.map((cell) => ({ value: cell.header, formula: false }))];
    job.mapping_revision = 1;
    job.mapping = {
      columns: cells.map(({ column, target }) => ({ column, target })),
      new_characteristics: [
        { key: 'source-example', name: 'Историческая заметка', value_type: 'text', options: null },
      ],
    };
    transfers.previewImport.mockReturnValue(
      of({
        rows: [
          {
            source_row_number: 2,
            status: 'error',
            source: { cells },
            normalized: {
              item: { name: 'Москвич-408' },
              acquisition: { type: 'gift', currency: 'RUB' },
              custom: { 'custom-new:source-example': 'Учебный текст' },
            },
            issues: [{ code: 'MONEY_INVALID', field: 'acquisition.price', blocking: true }],
          },
        ],
        page: 1,
        page_size: 25,
        total: 1,
      }),
    );
    page.openImport(job);
    page.togglePreviewRow(2);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const text = (selector: string) =>
      Array.from(root.querySelectorAll(selector), (element) => element.textContent?.trim() ?? '');
    expect(text('.preview-columns > div:first-child dt')).toContain('Как досталась');
    expect(text('.preview-columns > div:first-child dt')).toContain('Price from notes');
    expect(text('.preview-columns > div:nth-child(2) dt')).toEqual([
      'Item · Item name',
      'Acquisition · Acquisition type',
      'Acquisition · Acquisition currency',
      'Историческая заметка',
    ]);
    expect(text('.issues li > strong')).toEqual(['Acquisition price:']);
    expect(text('.issues li bdi')).toEqual(['Price from notes']);
    expect(root.querySelector('.context-table')?.getAttribute('tabindex')).toBe('0');
  });

  it('renders compact paged rows, whole-preview counters, and filter requests', () => {
    const job = importJob('compact-preview', 'ready_to_apply');
    job.summary = { source_rows: 31, preview_hash: 'ab'.repeat(32) };
    transfers.previewImport.mockReturnValue(
      of({
        rows: [
          {
            source_row_number: 6,
            status: 'warning',
            source: {
              cells: [
                {
                  column: 1,
                  header: 'Модель',
                  value: 'Москвич-408',
                  formula: false,
                  target: 'item.name',
                },
              ],
            },
            normalized: {
              item: { name: 'Москвич-408', model_manufacturer: 'ПО «Тантал»', series: 'A1' },
              catalogue_match: {
                state: 'review_required',
                candidates: [],
                selection: 'automatic_none',
              },
            },
            issues: [
              { code: 'CATALOGUE_MATCH_REVIEW_REQUIRED', field: 'catalogue.id', blocking: true },
            ],
          },
        ],
        page: 1,
        page_size: 25,
        total: 31,
        counts: {
          all: 31,
          attention: 12,
          errors: 7,
          warnings: 5,
          ready: 18,
          unlinked: 4,
          excluded: 1,
        },
      }),
    );

    page.openImport(job);
    fixture.detectChanges();

    const table = fixture.nativeElement.querySelector('.preview-table') as HTMLElement;
    expect(table.textContent).toContain('Москвич-408');
    expect(table.textContent).toContain('ПО «Тантал» · A1');
    expect(table.textContent).toContain('Needs a decision');
    expect(page.previewCounts().all).toBe(31);
    expect(page.expandedPreviewRow()).toBeNull();

    page.selectPreviewFilter('errors');
    expect(transfers.previewImport).toHaveBeenLastCalledWith('compact-preview', 1, 25, 'errors');
  });

  it('preserves the completed import summary when retained row details have expired', () => {
    const job = importJob('completed-expired-preview', 'completed');
    job.summary = {
      source_rows: 166,
      ready: 7,
      warning: 54,
      error: 0,
      skipped: 105,
      catalogue_unlinked: 22,
      applied: 61,
      source_retained: false,
    };
    transfers.previewImport.mockReturnValue(
      of({
        rows: [],
        page: 1,
        page_size: 25,
        total: 0,
        counts: {
          all: 0,
          attention: 0,
          errors: 0,
          warnings: 0,
          ready: 0,
          unlinked: 0,
          excluded: 0,
        },
        details_retained: false,
      }),
    );

    page.openImport(job);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.textContent).toContain('Source rows');
    expect(root.textContent).toContain('166');
    expect(root.textContent).toContain('row-level preview details expired');
    expect(root.querySelector('.preview-table')).toBeNull();
    expect(page.previewCounts().all).toBe(166);
    expect(page.previewCounts().warnings).toBe(54);
  });

  it('submits an explicit row correction as a versioned mapping decision', () => {
    const job = importJob('row-correction', 'ready_to_apply');
    job.summary = { source_rows: 1, preview_hash: 'ab'.repeat(32) };
    const cell: ImportSourceCell = {
      column: 2,
      header: 'Цена',
      value: '1 250 руб.',
      formula: false,
      target: 'acquisition.price',
    };
    const row: ImportPreviewRow = {
      source_row_number: 2,
      status: 'error',
      source: { cells: [cell] },
      normalized: { item: { name: 'Test model' } },
      issues: [{ code: 'PRICE_INVALID', field: 'acquisition.price', blocking: true }],
    };
    page.openImport(job);
    page.updateRowOverrideDraft(row, cell, '1250.00');

    page.saveRowOverride(row, cell);

    expect(page.rowOverrides[2]['acquisition.price']).toBe('1250.00');
    expect(transfers.mapImport).toHaveBeenCalledWith(
      'row-correction',
      expect.objectContaining({
        row_overrides: [{ source_row_number: 2, target: 'acquisition.price', value: '1250.00' }],
      }),
    );
  });

  it('preserves explicit local mapping when the matching preview generation settles', async () => {
    const previewing = importJob('same-job', 'previewing');
    previewing.mapping_revision = 2;
    previewing.sheets[0].columns = 2;
    previewing.sheets[0].context[0].push({ value: 'Collector heading', formula: false });
    page.openImport(previewing);
    page.columnMappings.set([
      { column: 1, header: 'Name', target: 'item.name', samples: [] },
      { column: 2, header: 'Collector heading', target: 'category', samples: [] },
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

  it('keeps the current preview visible while several Catalogue decisions are collected', () => {
    const job = importJob('catalogue-batch', 'ready_to_apply');
    job.summary = { preview_hash: 'ab'.repeat(32), source_rows: 2 };
    page.openImport(job);
    const rows = [
      {
        source_row_number: 2,
        status: 'error' as const,
        source: { cells: [] },
        normalized: {
          catalogue_match: {
            state: 'review_required',
            candidates: [],
            selection: 'automatic_none',
          },
        },
        issues: [{ code: 'CATALOGUE_MATCH_REVIEW_REQUIRED', blocking: true }],
      },
      {
        source_row_number: 3,
        status: 'error' as const,
        source: { cells: [] },
        normalized: {
          catalogue_match: {
            state: 'review_required',
            candidates: [],
            selection: 'automatic_none',
          },
        },
        issues: [{ code: 'CATALOGUE_MATCH_REVIEW_REQUIRED', blocking: true }],
      },
    ];
    page.previewRows.set(rows);
    page.previewFilter.set('errors');
    page.togglePreviewRow(2);
    page.reviewed = true;

    page.catalogueChoices[2] = 'unlinked';
    page.catalogueChoiceChanged();
    page.catalogueChoices[3] = 'unlinked';
    page.catalogueChoiceChanged();

    expect(page.previewRows()).toEqual(rows);
    expect(page.previewFilter()).toBe('errors');
    expect(page.expandedPreviewRow()).toBe(2);
    expect(page.catalogueChoices).toMatchObject({ 2: 'unlinked', 3: 'unlinked' });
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
    expect(fixture.nativeElement.textContent).not.toContain('No imports yet.');

    pending.error(new Error('offline'));
    fixture.detectChanges();
    expect(page.importsLoadError()).toBe(true);
    expect(fixture.nativeElement.textContent).toContain('Could not load import history.');

    page.reloadImports();
    fixture.detectChanges();
    expect(page.importsLoading()).toBe(false);
    expect(page.importsLoadError()).toBe(false);
    expect(fixture.nativeElement.textContent).toContain('No imports yet.');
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
