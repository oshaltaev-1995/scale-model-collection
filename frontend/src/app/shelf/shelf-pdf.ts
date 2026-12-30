import { MOBILE_WORKSPACE } from '../mobile/mobile-mode';
import { NativeRuntimeService } from '../core/native-runtime.service';
import {
  Component,
  computed,
  DestroyRef,
  LOCALE_ID,
  OnChanges,
  inject,
  input,
  signal,
} from '@angular/core';
import { firstValueFrom, forkJoin, map, Subscription } from 'rxjs';
import { CollectionService, ShelfFilters, ShelfSection } from '../core/collection.service';
import { sections, sectionLabels, sectionTitles } from './shelf-sections';

// Rendering may outlive iOS transient user activation. Only a new tap can open
// the system share sheet. A dismissed sheet leaves the same file available.
export class MobilePdf {
  readonly enabled = inject(MOBILE_WORKSPACE);
  readonly ready = signal<{ file: Blob; name: string } | null>(null);
  readonly saving = signal(false);
  readonly failed = signal(false);
  private readonly native = inject(NativeRuntimeService);

  reset() {
    this.ready.set(null);
    this.saving.set(false);
    this.failed.set(false);
  }

  async save(panel: HTMLDialogElement) {
    const pdf = this.ready();
    if (!pdf || this.saving() || !panel.open) return;
    this.saving.set(true);
    this.failed.set(false);
    try {
      const saved = await this.native.saveBlob(pdf.file, pdf.name);
      if (saved && this.ready() === pdf) {
        this.reset();
        panel.close();
      }
    } catch {
      if (this.ready() === pdf) this.failed.set(true);
    } finally {
      if (this.ready() === pdf) this.saving.set(false);
    }
  }
}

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
    <dialog
      #panel
      class="shelf-dialog"
      aria-labelledby="pdf-heading"
      (cancel)="cancel()"
      (close)="!panel.open && cancel()"
    >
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
      @if (counts(); as totals) {
        <select
          #scope
          aria-label="Models to export"
          i18n-aria-label="@@shelfPdfScope"
          [disabled]="working() || mobile.saving()"
          [value]="selected()"
          (change)="chooseScope(scope.value)"
        >
          <option value="all">
            <ng-container i18n="@@shelfPdfAll">All sections</ng-container> ({{ allTotal() }})
          </option>
          @for (row of totals; track row.section) {
            <option [value]="row.section" [disabled]="!row.total">
              {{ labels[row.section] }} ({{ row.total }})
            </option>
          }
          @if (hasFilters()) {
            <option value="filtered" [disabled]="!total()">
              <ng-container i18n="@@shelfPdfFiltered">Current results</ng-container> ({{ total() }})
            </option>
          }
        </select>
        @if (!allTotal()) {
          <p role="status" i18n="@@shelfPdfEmpty">Add a model to export a PDF.</p>
        } @else if (selected() === 'all') {
          <p class="hint" i18n="@@shelfPdfHelp">
            Collection, duplicates and archive without filters · A4
          </p>
        } @else if (selected() === 'filtered') {
          <p class="hint">{{ labels[section()] }} · A4</p>
        } @else {
          <p class="hint" i18n="@@shelfPdfSingle">Selected section without filters · A4</p>
        }
      } @else if (countsFailed()) {
        <p role="alert" class="shelf-error" i18n="@@shelfLoadError">
          Could not load your collection.
        </p>
        <button
          type="button"
          class="shelf-button outline"
          (click)="loadCounts()"
          i18n="@@retryAction"
        >
          Retry
        </button>
      } @else {
        <p role="status" i18n="@@shelfLoading">Loading collection…</p>
      }
      <div class="formats" role="group" aria-label="Page layout" i18n-aria-label="@@shelfLayout">
        @for (mode of [false, true]; track mode) {
          <button
            type="button"
            [disabled]="working() || mobile.saving()"
            [attr.aria-pressed]="asList() === mode"
            (click)="chooseLayout(mode)"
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
          <span i18n="@@shelfPreparing">Preparing PDF…</span> {{ progress() }} / {{ exportTotal() }}
        </p>
      }
      @if (missing()) {
        <p role="status">
          <span i18n="@@shelfMissingImages">Photos unavailable in the PDF</span> ({{ missing() }})
        </p>
      }
      @if (mobile.failed()) {
        <p role="alert" class="shelf-error" i18n="@@mobilePdfSaveError">
          Could not save the PDF. Try again.
        </p>
      } @else if (mobile.ready()) {
        <p role="status" class="pdf-ready" i18n="@@mobilePdfReady">PDF is ready.</p>
      }
      <div class="shelf-actions">
        <button type="button" class="shelf-button outline" (click)="cancel(); panel.close()">
          @if (missing()) {
            <span i18n="@@shelfClose">Close</span>
          } @else {
            <span i18n="@@shelfCancel">Cancel</span>
          }
        </button>
        @if (mobile.ready()) {
          <button
            type="button"
            class="shelf-button accent save-pdf"
            [disabled]="mobile.saving()"
            (click)="mobile.save(panel)"
            i18n="@@mobileSavePdf"
          >
            Save PDF
          </button>
        } @else {
          <button
            type="button"
            class="shelf-button accent"
            [class.prepare-pdf]="mobile.enabled"
            (click)="download(panel)"
            [disabled]="working() || !exportTotal()"
          >
            @if (mobile.enabled) {
              <span i18n="@@mobilePreparePdf">Prepare PDF</span>
            } @else {
              <span i18n="@@shelfDownload">Download PDF</span>
            }
          </button>
        }
      </div>
    </dialog>
  `,
  styleUrl: './shelf-pdf.scss',
})
export class ShelfPdf implements OnChanges {
  protected readonly mobile = new MobilePdf();
  readonly section = input.required<ShelfSection>();
  readonly filters = input<ShelfFilters>();
  readonly total = input.required<number>();
  readonly list = input.required<boolean>();
  protected readonly labels = sectionLabels;
  protected readonly selected = signal<ShelfSection | 'all' | 'filtered'>('all');
  protected readonly counts = signal<{ section: ShelfSection; total: number }[] | null>(null);
  protected readonly countsFailed = signal(false);
  protected readonly allTotal = computed(
    () => this.counts()?.reduce((n, row) => n + row.total, 0) ?? 0,
  );
  protected readonly hasFilters = computed(() => {
    const filters = this.filters();
    return (
      filters &&
      (filters.q ||
        filters.manufacturer ||
        filters.missingManufacturer ||
        filters.sort !== 'catalogue')
    );
  });
  protected readonly selection = computed(() => {
    const scope = this.selected();
    if (scope === 'filtered') return [{ section: this.section(), total: this.total() }];
    return (this.counts() ?? []).filter(
      (row) => row.total && (scope === 'all' || scope === row.section),
    );
  });
  protected readonly exportTotal = computed(() =>
    this.selection().reduce((n, row) => n + row.total, 0),
  );
  private countRequest?: Subscription;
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
  ngOnChanges() {
    if (this.mobile.enabled) {
      this.job?.abort();
      this.mobile.reset();
      this.working.set(false);
      this.missing.set(0);
      this.failed.set(false);
    }
  }
  protected show(panel: HTMLDialogElement) {
    this.asList.set(this.list());
    this.failed.set(false);
    this.missing.set(0);
    this.loadCounts();
    panel.showModal();
  }
  protected loadCounts() {
    this.mobile.reset();
    this.countRequest?.unsubscribe();
    this.counts.set(null);
    this.selected.set('all');
    this.countsFailed.set(false);
    this.countRequest = forkJoin(
      sections.map((section) =>
        this.api.shelf(1, 1, section).pipe(map(({ total }) => ({ section, total }))),
      ),
    ).subscribe({
      next: (rows) => this.counts.set(rows),
      error: () => this.countsFailed.set(true),
    });
  }
  protected chooseLayout(list: boolean) {
    if (this.mobile.ready() && this.asList() === list) return;
    this.mobile.reset();
    this.asList.set(list);
    this.missing.set(0);
  }
  protected chooseScope(value: string) {
    this.mobile.reset();
    const scope = value === 'filtered' ? value : sections.find((key) => key === value);
    this.selected.set(scope ?? 'all');
    this.missing.set(0);
    this.failed.set(false);
  }
  protected cancel() {
    this.mobile.reset();
    this.countRequest?.unsubscribe();
    this.job?.abort();
    this.working.set(false);
  }
  protected async download(panel: HTMLDialogElement) {
    if (this.working() || !this.exportTotal()) return;
    const job = new AbortController();
    this.job = job;
    const scope = this.selected();
    const filters = scope === 'filtered' ? this.filters() : undefined;
    const shelves = this.selection().map(({ section, total }) => ({
      section,
      title: sectionTitles[section],
      total,
      fetchPage: (page: number, size: number) =>
        firstValueFrom(this.api.shelf(page, size, section, filters)),
    }));
    this.failed.set(false);
    this.working.set(true);
    this.progress.set(0);
    this.missing.set(0);
    try {
      const { renderShelfPdf, renderShelvesPdf } = await import('./shelf-print');
      const options = {
        language: this.language,
        list: this.asList(),
        signal: job.signal,
        onProgress: (count: number) => this.progress.set(count),
      } as const;
      const output =
        scope === 'all'
          ? await renderShelvesPdf({ ...options, shelves })
          : await renderShelfPdf({ ...options, ...shelves[0] });
      job.signal.throwIfAborted();
      if (this.mobile.enabled) {
        this.missing.set(output.missing);
        this.mobile.ready.set(output);
        return;
      }
      if (this.native.isNative) {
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
