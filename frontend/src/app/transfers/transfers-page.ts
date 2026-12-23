import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize, Subscription, switchMap, takeWhile, timer } from 'rxjs';
import {
  CollectionService,
  CollectionSummary,
  activeCollectionChoices,
  actualDefaultCollection,
} from '../core/collection.service';
import { AuthService } from '../core/auth.service';
import { DisplayFormatService } from '../core/display-format.service';
import { ExportJob, RestoreJob, TransferService } from '../core/transfer.service';
import { InfoDisclosure } from '../ui/info-disclosure';
@Component({
  imports: [FormsModule, InfoDisclosure, RouterLink],
  selector: 'app-transfers-page',
  templateUrl: './transfers-page.html',
})
export class TransfersPage implements OnInit, OnDestroy {
  private readonly transfers = inject(TransferService);
  private readonly collectionsApi = inject(CollectionService);
  private readonly auth = inject(AuthService);
  private readonly display = inject(DisplayFormatService);
  protected readonly collections = signal<CollectionSummary[]>([]);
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
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly tab = signal<'export' | 'restore'>('export');
  protected exportScope: 'all' | 'collection' = 'all';
  protected exportKind: 'portable_backup' | 'readable_xlsx' | 'account_data' = 'readable_xlsx';
  protected exportCollectionId = '';
  private exportListGeneration = 0;
  private readonly exportPolls = new Map<string, Subscription>();
  private restoreListGeneration = 0;
  private readonly restorePolls = new Map<string, Subscription>();

  ngOnInit(): void {
    this.collectionsApi.listCollections().subscribe({
      next: (rows) => {
        this.collections.set(rows);
        const preferred = actualDefaultCollection(rows);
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

  ngOnDestroy(): void {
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

  protected reloadJobs(): void {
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
            this.restoreErrorMessage(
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
            this.restoreErrorMessage(
              reason,
              $localize`:@@restoreApplyError:This verified backup could not be restored.`,
            ),
          ),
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

  protected errorLabel(code: string | null): string {
    if (!code) return '';
    const labels: Record<string, string> = {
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
      EXPORT_ORIGINAL_MISSING: $localize`:@@errorOriginalMissing:An expected original photo is missing; no incomplete export was published.`,
      EXPORT_ORIGINAL_INTEGRITY: $localize`:@@errorOriginalIntegrity:An original photo changed while the backup was being prepared. No incomplete export was published; try again.`,
      EXPORT_ORIGINAL_SIZE_LIMIT: $localize`:@@errorOriginalSizeLimit:This backup exceeds the current 5 GiB original-photo limit for one archive. Try exporting one smaller Collection.`,
      EXPORT_GENERATION_FAILED: $localize`:@@errorExportGenerationFailed:Export generation could not finish after safe retries. Start a new export.`,
    };
    return (
      labels[code] ?? $localize`:@@unknownTransferError:Export or restore could not be completed.`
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

  private restoreErrorMessage(reason: unknown, fallback: string): string {
    const code =
      reason instanceof HttpErrorResponse && typeof reason.error?.detail?.code === 'string'
        ? reason.error.detail.code
        : null;
    return code ? this.errorLabel(code) : fallback;
  }
}
