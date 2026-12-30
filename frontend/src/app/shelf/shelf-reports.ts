import { NativeRuntimeService } from '../core/native-runtime.service';
import { Router } from '@angular/router';
import { Component, computed, inject, signal, output, DestroyRef, LOCALE_ID } from '@angular/core';
import { RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { CollectionService, LedgerEntry } from '../core/collection.service';
import { TransferService } from '../core/transfer.service';
import { DisplayFormatService } from '../core/display-format.service';
import { localDay } from './copy-history';
import { buildLedger, Period } from './shelf-ledger';
import { reportView, reportTitle, allTime } from './report-view';

import { MobilePdf } from './shelf-pdf';
import { BackupSwitch } from './backup-switch';
import { ShelfRestore } from './shelf-restore';
import { ReportPreview } from './report-preview';

@Component({
  selector: 'app-shelf-reports',
  imports: [FormsModule, ReportPreview, RouterLink, BackupSwitch, ShelfRestore],
  templateUrl: './shelf-reports.html',
  styleUrl: './shelf-reports.scss',
})
export class ShelfReports {
  protected readonly mobile = new MobilePdf();
  private readonly api = inject(CollectionService);
  private readonly native = inject(NativeRuntimeService);
  private readonly router = inject(Router);
  private readonly transfers = inject(TransferService);
  private readonly display = inject(DisplayFormatService);
  private readonly language = inject(LOCALE_ID).startsWith('ru') ? 'ru' : 'en';
  protected readonly title = reportTitle;
  protected readonly backupTitle = $localize`:@@ledgerBackup:ZIP backup`;
  protected readonly backup = signal(false);
  protected readonly restoring = signal(false);
  protected readonly restored = signal(false);
  readonly collectionChanged = output<void>();

  protected closed() {
    this.close();
    if (this.restored()) this.collectionChanged.emit();
    this.restored.set(false);
  }
  protected readonly rows = signal<LedgerEntry[] | null>(null);
  protected readonly pendingPhotos = computed(
    () => this.rows()?.filter((row) => row.pending_photos) ?? [],
  );
  protected readonly failed = signal(false);
  protected readonly working = signal('');
  protected readonly presets = [
    allTime,
    $localize`:@@ledgerThis:This year`,
    $localize`:@@ledgerLast:Last year`,
    $localize`:@@ledgerCustom:Custom dates`,
  ];
  protected readonly selected = signal(0);
  protected readonly from = signal('');
  protected readonly to = signal('');
  protected readonly invalid = computed(
    () =>
      this.selected() !== 0 &&
      (!this.from() ||
        !this.to() ||
        this.from() > this.to() ||
        this.from() < '1950-01-01' ||
        this.to() > '9999-12-31'),
  );
  private readonly period = computed<Period | null>(() =>
    this.selected() === 0 ? null : { from: this.from(), to: this.to() },
  );
  protected readonly view = computed(() => {
    const rows = this.rows();
    if (!rows || this.invalid()) return null;
    return reportView(buildLedger(rows, this.period()), this.display, this.language);
  });
  private job?: AbortController;
  constructor() {
    inject(DestroyRef).onDestroy(() => this.close());
  }
  protected choose(key: number) {
    if (this.selected() !== key) this.mobile.reset();
    const year = new Date().getFullYear() - (key === 2 ? 1 : 0);
    if (key !== 3 || !this.from() || !this.to()) {
      this.from.set(year + '-01-01');
      this.to.set(key === 2 ? year + '-12-31' : localDay());
    }
    this.selected.set(key);
  }
  protected close() {
    this.mobile.reset();
    this.job?.abort();
    this.restoring.set(false);
    this.working.set('');
    this.rows.set(null);
  }
  protected async open(panel: HTMLDialogElement, backup: boolean) {
    if (backup && this.native.isNative) {
      await this.router.navigateByUrl('/library');
      return;
    }
    this.close();
    this.backup.set(backup);
    this.choose(0);
    this.failed.set(false);
    const job = (this.job = new AbortController());
    panel.showModal();
    panel.scrollTop = 0;
    try {
      const rows = await firstValueFrom(this.api.shelfHistory());
      if (!job.signal.aborted) this.rows.set(rows);
    } catch {
      if (!job.signal.aborted) this.failed.set(true);
    }
  }
  protected async download(panel: HTMLDialogElement) {
    const view = this.view(),
      rows = this.rows(),
      signal = this.job?.signal;
    if (!rows || !view || !signal || this.working()) return;
    this.failed.set(false);
    this.working.set($localize`:@@shelfPreparing:Preparing PDF…`);
    try {
      const { printReport } = await import('./report-print');
      let file = await printReport(view, signal);
      let filename =
        'Oma-Verstas-report-' + (this.selected() ? this.from() + '_' + this.to() : 'all') + '.pdf';
      if (this.backup()) {
        const { makeBackup } = await import('./shelf-backup');
        file = await makeBackup(
          this.api,
          this.transfers,
          this.language,
          rows,
          file,
          signal,
          (s) => {
            if (!signal.aborted) this.working.set(s);
          },
        );
        filename = 'Oma-Verstas-' + localDay() + '.zip';
      }
      signal.throwIfAborted();
      if (this.mobile.enabled && !this.backup()) {
        this.mobile.ready.set({ file, name: filename });
        return;
      }
      if (this.native.isNative) {
        if (await this.native.saveBlob(file, filename)) panel.close();
        return;
      }
      const link = document.createElement('a');
      const url = URL.createObjectURL(file);
      link.href = url;
      link.download = filename;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
      panel.close();
    } catch {
      if (!signal.aborted) this.failed.set(true);
    } finally {
      if (!signal.aborted) this.working.set('');
    }
  }
}
