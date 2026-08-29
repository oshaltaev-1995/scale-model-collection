import { ComponentFixture, TestBed } from '@angular/core/testing';
import { of, Subject } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { CollectionService } from '../core/collection.service';
import { ImportJob, TransferService } from '../core/transfer.service';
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

interface TransfersHarness {
  activeImport: () => ImportJob | null;
  error: () => string;
  columnMappings: {
    (): { column: number; header: string; target: string }[];
    set(value: { column: number; header: string; target: string }[]): void;
  };
  categoryValues: () => string[];
  openImport(job: ImportJob): void;
  closeImport(): void;
  issueLabel(code: string): string;
  errorLabel(code: string): string;
}

describe('TransfersPage import state', () => {
  let fixture: ComponentFixture<TransfersPage>;
  let page: TransfersHarness;
  let oldPoll: Subject<ImportJob>;
  let transfers: {
    listImports: ReturnType<typeof vi.fn>;
    listExports: ReturnType<typeof vi.fn>;
    getImport: ReturnType<typeof vi.fn>;
    previewImport: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    vi.useFakeTimers();
    oldPoll = new Subject<ImportJob>();
    transfers = {
      listImports: vi.fn(() => of([])),
      listExports: vi.fn(() => of([])),
      getImport: vi.fn(() => oldPoll),
      previewImport: vi.fn(() => of({ rows: [], page: 1, page_size: 50, total: 0 })),
    };
    await TestBed.configureTestingModule({
      imports: [TransfersPage],
      providers: [
        { provide: TransferService, useValue: transfers },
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
            user: vi.fn(() => ({ preferred_currency: 'EUR', preferred_locale: 'en' })),
          },
        },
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

  it('renders stable issue and terminal worker codes without raw backend detail', () => {
    expect(page.issueLabel('DUPLICATE_NORMALIZED_ROW')).toContain('same normalized payload');
    expect(page.errorLabel('IMPORT_CSV_ENCODING')).toContain('UTF-8');
    expect(page.errorLabel('IMPORT_APPLY_WORKER_FAILED')).toContain('No partial import');
    expect(page.issueLabel('TAG_NORMALIZED_DUPLICATE')).toContain('equivalent Tag');
    expect(page.issueLabel('TAG_LIMIT_EXCEEDED')).toContain('at most 50');
    expect(page.errorLabel('IMPORT_TAG_PREVIEW_STALE')).toContain('reviewed existing Tag');
    expect(page.errorLabel('FUTURE_UNKNOWN_CODE')).toBe('Import or export could not be completed.');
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
});
