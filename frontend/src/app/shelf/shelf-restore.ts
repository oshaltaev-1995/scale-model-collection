import {
  Component,
  DestroyRef,
  LOCALE_ID,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  EMPTY,
  Observable,
  catchError,
  throwError,
  expand,
  of,
  switchMap,
  timer,
  timeout,
} from 'rxjs';
import { RestoreJob, TransferService } from '../core/transfer.service';
import { sectionLabels, shelfViews } from './shelf-sections';

function pending(job: RestoreJob) {
  return ['uploaded', 'inspecting', 'applying'].includes(job.status);
}

@Component({
  selector: 'app-shelf-restore',
  templateUrl: './shelf-restore.html',
  styleUrl: './shelf-restore.scss',
})
export class ShelfRestore {
  private readonly transfers = inject(TransferService);
  private readonly destroy = inject(DestroyRef);
  readonly hasItems = input<boolean | null>(false);
  readonly completed = output<void>();
  readonly dismiss = output<void>();
  protected readonly sections = shelfViews;
  protected readonly labels = sectionLabels;
  protected readonly job = signal<RestoreJob | null>(null);
  protected readonly confirmed = signal(false);
  protected readonly progress = signal('');
  protected readonly error = signal('');
  protected readonly filename = signal('');
  protected readonly checking = $localize`:@@shelfZipChecking:Checking the backup…`;
  protected readonly applying = $localize`:@@shelfZipApplying:Restoring models and photos…`;
  protected readonly invalid = $localize`:@@shelfZipInvalid:This file is not a valid OMA VERSTAS backup. Choose another ZIP.`;
  private readonly repeated = $localize`:@@shelfZipRepeated:This backup has already been used in this account. No extra copies were added.`;
  private readonly connection = $localize`:@@shelfZipNetwork:Could not check the status. Reopen Restore to check before trying again.`;
  protected readonly lastRestore = signal('');
  private readonly dateFormat = new Intl.DateTimeFormat(inject(LOCALE_ID), {
    dateStyle: 'medium',
    timeStyle: 'short',
  });
  protected readonly overlap = computed(() => this.job()?.preview.existing_items ?? 0);
  protected readonly warn = computed(() => this.hasItems() !== false || this.overlap() > 0);
  protected readonly noLinks = computed(() =>
    this.job()?.result.warnings?.some((w) => w.code.startsWith('RESTORE_CATALOGUE_IDENTITY_')),
  );
  protected readonly skippedWishes = computed(() =>
    this.job()?.result.warnings?.some((w) => w.code === 'RESTORE_WISHLIST_DUPLICATE_SKIPPED'),
  );

  constructor() {
    this.progress.set(this.checking);
    this.transfers
      .listRestores()
      .pipe(timeout(15000), takeUntilDestroyed(this.destroy))
      .subscribe({
        next: (jobs) => {
          const latest = jobs
            .filter((j) => j.status === 'completed' && j.applied_at)
            .map((j) => Date.parse(j.applied_at!))
            .filter(Number.isFinite);
          if (latest.length) this.lastRestore.set(this.dateFormat.format(Math.max(...latest)));
          // A closed window or a dropped response never triggers a second apply.
          const active = jobs.find((row) => row.status === 'applying') ?? jobs.find(pending);
          if (active) this.track(of(active));
          else this.progress.set('');
        },
        error: () => this.fail(this.connection),
      });
  }

  protected select(input: HTMLInputElement) {
    const file = input.files?.[0];
    input.value = '';
    if (!file || this.progress()) return;
    this.reset();
    if (!file.size || !/\.zip$/i.test(file.name)) return this.fail(this.invalid);
    this.filename.set(file.name);
    this.progress.set($localize`:@@shelfZipUploading:Uploading the backup…`);
    this.track(
      this.transfers.createRestore(file.name).pipe(
        switchMap((intent) => {
          if (file.size > intent.upload.maximum_bytes) {
            this.fail($localize`:@@shelfZipLarge:This file is too large to restore.`);
            return EMPTY;
          }
          return this.transfers
            .uploadRestore(intent, file)
            .pipe(switchMap(() => this.transfers.finalizeRestore(intent.job.id)));
        }),
      ),
    );
  }

  protected apply() {
    const job = this.job();
    if (
      this.progress() ||
      this.error() ||
      !this.confirmed() ||
      job?.status !== 'ready_to_apply' ||
      !job.source_sha256
    )
      return;
    this.progress.set(this.applying);
    this.track(
      this.transfers.applyRestore(job.id, job.source_sha256, null).pipe(
        // A transport failure can hide a committed apply. Read back the same job
        // before offering another action. Never replay a write automatically.
        catchError((err) =>
          err.status === 0 || err.status >= 500
            ? this.transfers
                .getRestore(job.id)
                .pipe(
                  switchMap((current) =>
                    current.status === 'ready_to_apply' ? throwError(() => err) : of(current),
                  ),
                )
            : throwError(() => err),
        ),
      ),
    );
  }

  protected reset() {
    this.error.set('');
    this.job.set(null);
    this.filename.set('');
    this.confirmed.set(false);
  }

  private fail(message: string) {
    this.progress.set('');
    this.error.set(message);
  }

  private track(start: Observable<RestoreJob>) {
    start
      .pipe(
        expand((row) =>
          pending(row)
            ? timer(1200).pipe(switchMap(() => this.transfers.getRestore(row.id)))
            : EMPTY,
        ),
        timeout({ first: 15 * 60 * 1000, each: 30000 }),
        takeUntilDestroyed(this.destroy),
      )
      .subscribe({
        next: (row) => {
          this.filename.set(row.filename);
          this.job.set(row);
          if (pending(row)) {
            this.progress.set(row.status === 'applying' ? this.applying : this.checking);
            return;
          }
          this.progress.set('');
          if (row.status === 'completed') {
            this.completed.emit();
          } else if (row.status === 'ready_to_apply' && row.source_sha256) {
            if (row.preview.already_restored) this.fail(this.repeated);
          } else if (row.status === 'expired') {
            this.fail(
              $localize`:@@shelfZipExpired:The verification has expired. Select the file again.`,
            );
          } else this.fail(this.invalid);
        },
        error: (err) =>
          this.fail(
            err.error?.detail?.code === 'RESTORE_ALREADY_APPLIED' ? this.repeated : this.connection,
          ),
      });
  }
}
