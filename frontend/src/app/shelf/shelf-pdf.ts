import { NativeRuntimeService, desktopRuntimeAvailable } from '../core/native-runtime.service';
import { Component, DestroyRef, LOCALE_ID, inject, input, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { CollectionService, ShelfFilters, ShelfSection } from '../core/collection.service';
import { sectionTitles } from './shelf-sections';

@Component({
  selector: 'app-shelf-pdf',
  template: `
    <button
      class="pdf"
      type="button"
      aria-label="Export PDF"
      title="Export PDF"
      i18n-aria-label="@@shelfExport"
      i18n-title="@@shelfExport"
      aria-haspopup="dialog"
      (click)="show(panel)"
    >
      <svg viewBox="0 0 32 32" aria-hidden="true">
        <path
          d="M7 14V4a1 1 0 0 1 1-1h11l6 6v5M19 3v7h6M7 26v2a1 1 0 0 0 1 1h16a1 1 0 0 0 1-1v-2"
        />
        <path d="M5 23v-7h3a2 2 0 0 1 0 4H5m9-4v7h2a3.5 3.5 0 1 0 0-7zM23 23v-7h5m-5 3.5h4" />
      </svg>
    </button>
    <dialog #panel class="shelf-dialog" aria-labelledby="pdf-heading" (cancel)="cancel()">
      <button
        class="close-dialog"
        type="button"
        (click)="cancel(); panel.close()"
        aria-label="Close"
        i18n-aria-label="@@shelfClose"
      >
        ×
      </button>
      <h2 id="pdf-heading" i18n="@@shelfExport">Export PDF</h2>
      <p>{{ titles[section()] }} ({{ total() }}) · A4</p>
      <div class="formats" role="group" aria-label="Page layout" i18n-aria-label="@@shelfLayout">
        @for (mode of [false, true]; track mode) {
          <button
            type="button"
            [disabled]="working()"
            [attr.aria-pressed]="asList() === mode"
            (click)="asList.set(mode); missing.set(0)"
          >
            <span class="sheet" [class.rows]="mode" aria-hidden="true">
              @for (cell of mode ? rows : tiles; track cell) {
                <i></i>
              }
            </span>
            @if (mode) {
              <span i18n="@@shelfList">List</span>
            } @else {
              <span i18n="@@shelfGrid">Grid</span>
            }
          </button>
        }
      </div>
      @if (failed()) {
        <p role="alert" class="shelf-error" i18n="@@shelfExportError">
          Could not prepare the PDF. Refresh the page and try again.
        </p>
      }
      @if (working()) {
        <p role="status">
          <span i18n="@@shelfPreparing">Preparing PDF…</span> {{ progress() }} / {{ total() }}
        </p>
      }
      @if (missing()) {
        <p role="status">
          <span i18n="@@shelfMissingImages">Photos unavailable in the PDF</span> ({{ missing() }})
        </p>
      }
      <div class="shelf-actions">
        <button type="button" class="shelf-button outline" (click)="cancel(); panel.close()">
          @if (missing()) {
            <span i18n="@@shelfClose">Close</span>
          } @else {
            <span i18n="@@shelfCancel">Cancel</span>
          }
        </button>
        <button
          type="button"
          class="shelf-button accent"
          (click)="download(panel)"
          [disabled]="working()"
          i18n="@@shelfDownload"
        >
          Download PDF
        </button>
      </div>
    </dialog>
  `,
  styleUrl: './shelf-pdf.scss',
})
export class ShelfPdf {
  readonly section = input.required<ShelfSection>();
  readonly filters = input<ShelfFilters>();
  readonly total = input.required<number>();
  readonly list = input.required<boolean>();
  protected readonly titles = sectionTitles;
  protected readonly tiles = [1, 2, 3, 4, 5, 6, 7, 8, 9];
  protected readonly rows = [...this.tiles, 10, 11, 12];
  protected readonly asList = signal(false);
  protected readonly working = signal(false);
  protected readonly failed = signal(false);
  protected readonly progress = signal(0);
  protected readonly missing = signal(0);
  private readonly language = inject(LOCALE_ID).startsWith('ru') ? 'ru' : 'en';
  private readonly api = inject(CollectionService);
  private readonly native = inject(NativeRuntimeService);
  private job?: AbortController;
  constructor() {
    inject(DestroyRef).onDestroy(() => this.cancel());
  }
  protected show(panel: HTMLDialogElement) {
    this.asList.set(this.list());
    this.failed.set(false);
    this.missing.set(0);
    panel.showModal();
  }
  protected cancel() {
    this.job?.abort();
    this.working.set(false);
  }
  protected async download(panel: HTMLDialogElement) {
    if (this.working()) return;
    const job = new AbortController();
    this.job = job;
    const section = this.section(),
      filters = this.filters(),
      total = this.total(),
      list = this.asList();
    this.failed.set(false);
    this.working.set(true);
    this.progress.set(0);
    this.missing.set(0);
    try {
      const { renderShelfPdf } = await import('./shelf-print');
      const output = await renderShelfPdf({
        section,
        title: sectionTitles[section],
        language: this.language,
        list,
        total,
        signal: job.signal,
        fetchPage: (page, size) => firstValueFrom(this.api.shelf(page, size, section, filters)),
        onProgress: (count) => this.progress.set(count),
      });
      job.signal.throwIfAborted();
      if (desktopRuntimeAvailable()) {
        if (await this.native.saveBlob(output.file, output.name)) {
          this.missing.set(output.missing);
          if (!output.missing) panel.close();
        }
        return;
      }
      const url = URL.createObjectURL(output.file);
      const link = document.createElement('a');
      link.href = url;
      link.download = output.name;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
      this.missing.set(output.missing);
      if (!output.missing) panel.close();
    } catch {
      if (!job.signal.aborted) this.failed.set(true);
    } finally {
      if (job === this.job) this.working.set(false);
    }
  }
}
