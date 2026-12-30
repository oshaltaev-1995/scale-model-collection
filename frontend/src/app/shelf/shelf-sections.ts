import { Component, input, model } from '@angular/core';
import { CollectionItem, ShelfSection, ShelfView } from '../core/collection.service';
import { GarageIcon } from '../ui/garage-icon';

export const sections: readonly ShelfSection[] = ['collection', 'duplicates', 'archive'];
export const shelfViews: readonly ShelfView[] = [...sections, 'trash'];
export const sectionLabels = {
  trash: $localize`:@@shelfTrashTitle:Trash`,
  collection: $localize`:@@shelfCollection:Collection`,
  duplicates: $localize`:@@shelfDuplicates:Duplicates`,
  archive: $localize`:@@shelfArchive:Archive`,
};
export const sectionTitles = {
  ...sectionLabels,
  collection: $localize`:@@shelfTitle:My collection`,
};

export function shelfSection(value: string | null | undefined): ShelfSection {
  return value === 'archive' || value === 'duplicates' ? value : 'collection';
}

export function sectionOf(row: CollectionItem): ShelfSection {
  if (row.archived_at || (row.lifecycle_status && row.lifecycle_status !== 'owned'))
    return 'archive';
  return row.holding_role === 'duplicate' ? 'duplicates' : 'collection';
}

@Component({
  selector: 'app-section-icon',
  imports: [GarageIcon],
  template: ` @switch (section()) {
    @case ('collection') {
      <app-garage-icon />
    }
    @case ('duplicates') {
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <rect x="8" y="8" width="13" height="13" rx="2.5" />
        <path d="M5 16a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2" />
      </svg>
    }
    @case ('trash') {
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path
          d="M3 6h18M9 6V3h6v3M5 6l1.2 13.2A2 2 0 0 0 8.2 21h7.6a2 2 0 0 0 2-1.8L19 6M10 10v7m4-7v7"
        />
      </svg>
    }
    @case ('archive') {
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <rect x="2" y="4" width="20" height="5" rx="1.5" />
        <path d="M4 9v9a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9M9 13h6" />
      </svg>
    }
  }`,
  styles: `
    :host {
      display: inline-grid;
      place-items: center;
      --garage-size: 1.55em;
    }
    svg {
      width: 1.35em;
      height: 1.35em;
      fill: none;
      stroke: currentColor;
      stroke-width: 1.8;
      stroke-linecap: round;
      stroke-linejoin: round;
    }
  `,
})
export class SectionIcon {
  readonly section = input.required<ShelfView>();
}

@Component({
  selector: 'app-shelf-picker',
  imports: [SectionIcon],
  template: ` <div role="group" aria-label="Destination" i18n-aria-label="@@shelfDestination">
    @for (key of sections; track key) {
      @if (key !== exclude()) {
        <button
          type="button"
          [disabled]="disabled()"
          [attr.aria-pressed]="value() === key"
          (click)="value.set(key)"
        >
          <app-section-icon [section]="key" />{{ labels[key] }}
        </button>
      }
    }
  </div>`,
  styles: `
    :host {
      display: block;
    }
    div {
      display: flex;
      gap: 6px;
      margin: var(--picker-margin, 18px 0);
    }
    button {
      display: flex;
      flex-direction: column;
      justify-content: center;
      align-items: center;
      gap: 4px;
      flex: 1 1 0;
      min-width: 0;
      padding: 10px 1px;
      border-radius: 14px;
      background: transparent;
      color: #243447;
      border: 1px solid #bdc3ca;
      box-shadow: none;
      font:
        600 clamp(13px, 3.8vw, 16px)/1.35 'IBM Plex Sans Variable',
        sans-serif;
    }
    button[aria-pressed='true'] {
      color: #f5efe8;
      background: #243447;
      border-color: #243447;
    }
    button:hover:not([aria-pressed='true']) {
      color: #a8393c;
      border-color: currentColor;
    }
    button:focus-visible {
      outline: 3px solid #a8393c;
      outline-offset: 2px;
    }
  `,
})
export class ShelfPicker {
  readonly value = model.required<ShelfSection>();
  readonly disabled = input(false);
  readonly exclude = input<ShelfSection>();
  protected readonly sections = sections;
  protected readonly labels = sectionLabels;
}
