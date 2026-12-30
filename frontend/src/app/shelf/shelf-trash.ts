import { CataloguePreview } from '../ui/catalogue-preview';
import { Component, LOCALE_ID, inject, input, output, signal } from '@angular/core';
import { ShelfCard } from '../core/collection.service';
import { ShelfCover } from './shelf-cover';
import { SectionIcon } from './shelf-sections';

@Component({
  selector: 'app-shelf-trash',
  imports: [CataloguePreview, SectionIcon, ShelfCover],
  template: `
    <ul>
      @for (row of rows(); track row.id) {
        @if (row.recovery; as recovery) {
          <li>
            <div class="art">
              @if (row.display_image?.url && !broken().has(row.id)) {
                <img
                  [appCataloguePreview]="row.display_image"
                  [appShelfCover]="row.display_image"
                  [src]="row.display_image?.url"
                  alt=""
                  (error)="hideImage(row.id)"
                  loading="lazy"
                />
              } @else {
                <app-section-icon section="collection" />
              }
            </div>
            <div class="copy">
              @if (row.manufacturer) {
                <span>{{ row.manufacturer }}</span>
              }
              <h3>{{ row.name }}</h3>
              @if (details(row); as text) {
                <span>{{ text }}</span>
              }
              @if (row.display_image?.attribution_required) {
                <small>{{ row.display_image?.public_attribution }}</small>
              }
              <div class="until">
                <span i18n="@@shelfRecoverUntil">Available until</span>
                <time [attr.datetime]="recovery.purge_after">{{
                  deadline(recovery.purge_after)
                }}</time>
              </div>
            </div>
            <div class="shelf-actions row-actions">
              <button
                type="button"
                class="shelf-button"
                [disabled]="!!busy()"
                (click)="restore.emit(row)"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M4 4v6h6M4 10a8.5 8.5 0 1 1 1 7" />
                </svg>
                <span i18n="@@shelfRestoreAction">Restore</span>
                <span class="sr-only">{{ row.name }}</span>
              </button>
              <button
                type="button"
                class="shelf-button accent"
                [disabled]="!!busy()"
                (click)="pending.set(row); confirmDialog.showModal()"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7" />
                </svg>
                <span i18n="@@trashDeleteNow">Delete now</span>
                <span class="sr-only">{{ row.name }}</span>
              </button>
            </div>
          </li>
        }
      }
    </ul>
    <dialog
      #confirmDialog
      class="shelf-dialog"
      aria-labelledby="purge-title"
      aria-describedby="purge-name purge-details"
      (close)="pending.set(null)"
    >
      <h2 id="purge-title" i18n="@@trashPurgeTitle">Delete permanently?</h2>
      <p id="purge-name">{{ pending()?.name }}</p>
      <p id="purge-details" i18n="@@trashPurgeHint">
        This copy and its photos will be deleted. You won’t be able to restore them from the trash.
      </p>
      <div class="shelf-actions">
        <button
          type="button"
          class="shelf-button outline"
          (click)="confirmDialog.close()"
          i18n="@@shelfCancel"
        >
          Cancel
        </button>
        <button
          type="button"
          class="shelf-button accent"
          [disabled]="!!busy() || !pending()"
          (click)="confirmDelete(confirmDialog)"
          i18n="@@trashPurgeConfirm"
        >
          Delete permanently
        </button>
      </div>
    </dialog>
  `,
  styleUrl: './shelf-trash.scss',
})
export class ShelfTrash {
  readonly rows = input.required<ShelfCard[]>();
  readonly busy = input.required<string>();
  readonly restore = output<ShelfCard>();
  readonly purge = output<ShelfCard>();
  protected readonly pending = signal<ShelfCard | null>(null);
  protected confirmDelete(dialog: HTMLDialogElement) {
    const row = this.pending();
    if (!row || this.busy() || !dialog.open) return;
    this.pending.set(null);
    dialog.close();
    this.purge.emit(row);
  }
  protected readonly broken = signal(new Set<string>());
  private readonly locale = inject(LOCALE_ID);
  private readonly format = new Intl.DateTimeFormat(this.locale, {
    dateStyle: 'medium',
    timeStyle: 'short',
  });
  protected deadline(value: string) {
    return this.format.format(new Date(value));
  }
  protected hideImage(id: string) {
    this.broken.update((previous) => new Set(previous).add(id));
  }
  protected details(row: ShelfCard) {
    const lang = this.locale.startsWith('ru') ? 'ru' : 'en';
    const selection = row.catalogue_selection;
    return [
      row.scale,
      row.model_number,
      row.issue_number ? '#' + row.issue_number : null,
      selection?.generation?.[lang],
      selection?.execution?.[lang],
      selection?.colour?.[lang] ?? row.colour,
    ]
      .filter(Boolean)
      .join(' · ');
  }
}
