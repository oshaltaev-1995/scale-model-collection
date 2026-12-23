import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';
import { vi } from 'vitest';

import { AuthService } from '../core/auth.service';
import { CollectionService } from '../core/collection.service';
import { ExportJob, RestoreJob, TransferService } from '../core/transfer.service';
import { TransfersPage } from './transfers-page';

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
  exports: () => ExportJob[];
  exportsLoading: () => boolean;
  exportsLoadError: () => boolean;
  restores: () => RestoreJob[];
  activeRestore: () => RestoreJob | null;
  restoreConfirmed: boolean;
  tab: { set(value: 'export' | 'restore'): void };
  exportKind: 'portable_backup' | 'readable_xlsx' | 'account_data';
  exportScope: 'all' | 'collection';
  exportCollectionId: string;
  createExport(): void;
  openRestore(job: RestoreJob): void;
  applyRestore(): void;
  reloadExports(): void;
  errorLabel(code: string): string;
  formatDateTime(value: string | null): string;
}

describe('TransfersPage exports and backups', () => {
  let fixture: ComponentFixture<TransfersPage>;
  let page: TransfersHarness;
  let transfers: {
    listExports: ReturnType<typeof vi.fn>;
    listRestores: ReturnType<typeof vi.fn>;
    getExport: ReturnType<typeof vi.fn>;
    createExport: ReturnType<typeof vi.fn>;
    getRestore: ReturnType<typeof vi.fn>;
    applyRestore: ReturnType<typeof vi.fn>;
  };

  beforeEach(async () => {
    vi.useFakeTimers();
    transfers = {
      listExports: vi.fn(() => of([])),
      listRestores: vi.fn(() => of([])),
      getExport: vi.fn(() => of(exportJob('export-default', 'ready'))),
      createExport: vi.fn(() => of(exportJob('account-export', 'queued'))),
      getRestore: vi.fn(() => of(restoreJob('restore-default', 'completed'))),
      applyRestore: vi.fn(() => of(restoreJob('restore-ready', 'applying'))),
    };
    await TestBed.configureTestingModule({
      imports: [TransfersPage],
      providers: [
        { provide: TransferService, useValue: transfers },
        provideRouter([]),
        {
          provide: CollectionService,
          useValue: {
            listCollections: vi.fn(() => of([])),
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
      ],
    }).compileComponents();
    fixture = TestBed.createComponent(TransfersPage);
    page = fixture.componentInstance as unknown as TransfersHarness;
  });

  afterEach(() => {
    fixture.destroy();
    vi.useRealTimers();
  });

  it('only offers export and backup recovery', () => {
    fixture.detectChanges();
    const tabs = fixture.nativeElement.querySelectorAll('nav button');
    expect([...tabs].map((button) => button.textContent.trim())).toEqual([
      'Export data',
      'Restore backup',
    ]);
  });
  it('renders stable issue and terminal worker codes without raw backend detail', () => {
    expect(page.errorLabel('EXPORT_ORIGINAL_SIZE_LIMIT')).toContain('5 GiB');
    expect(page.errorLabel('EXPORT_ORIGINAL_INTEGRITY')).toContain('changed');
    expect(page.errorLabel('EXPORT_GENERATION_FAILED')).toContain('safe retries');
    expect(page.errorLabel('FUTURE_UNKNOWN_CODE')).toBe(
      'Export or restore could not be completed.',
    );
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
