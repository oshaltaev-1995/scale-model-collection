import { Component, input, output, signal } from '@angular/core';
import { ConfirmAction } from '../ui/confirm-action';
import { GroupingAction } from '../core/catalogue-authoring.service';

@Component({
  selector: 'app-grouping-actions',
  imports: [ConfirmAction],
  template: `
    @if (archived()) {
      <button
        class="restore"
        type="button"
        [disabled]="disabled()"
        (click)="changeState.emit('restore')"
        i18n="@@restoreAction"
      >
        Restore
      </button>
    } @else {
      <button
        class="archive"
        type="button"
        [disabled]="disabled()"
        (click)="pending.set('archive')"
        i18n="@@archiveAction"
      >
        Archive
      </button>
    }
    <button
      class="delete"
      type="button"
      [disabled]="disabled()"
      (click)="pending.set('delete')"
      i18n="@@deleteAction"
    >
      Delete
    </button>
    @if (pending(); as action) {
      <app-confirm-action
        [heading]="action === 'delete' ? deleteHeading : archiveHeading"
        [confirmLabel]="action === 'delete' ? deleteLabel : archiveLabel"
        [subject]="title()"
        [busy]="disabled()"
        (cancelled)="pending.set(null)"
        (confirmed)="pending.set(null); changeState.emit(action)"
      >
        @if (action === 'delete') {
          <span i18n="@@setExplainDelete"
            >The grouping and its order will be permanently deleted. All models will stay in the
            catalogue and in other groupings.</span
          >
        } @else {
          <span i18n="@@setExplainArchive"
            >The grouping will be hidden. You can restore it with its models in the same order. All
            models will stay in the catalogue.</span
          >
        }
      </app-confirm-action>
    }
  `,
  styles: `
    :host {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }
    button {
      min-height: 48px;
      padding: 8px 20px;
      font: 600 16px/1.35 var(--ov-font-ui);
      color: var(--ov-forest-900);
      background: transparent;
      border-radius: 999px;
      border: 1px solid currentColor;
      box-shadow: 0 2px 4px #19243115;
    }
    button:disabled {
      opacity: 0.5;
      cursor: default;
    }
    .archive,
    .delete {
      color: var(--ov-rust-700);
    }
    button:enabled:hover,
    .restore {
      background: var(--ov-forest-900);
      color: white;
    }
    .archive:enabled:hover,
    .delete:enabled:hover {
      background: var(--ov-rust-700);
      color: white;
    }
    @media (width<=540px) {
      :host {
        width: 100%;
      }
      button {
        flex: auto;
        padding-inline: 12px;
      }
    }
  `,
})
export class GroupingActions {
  readonly title = input.required<string>();
  readonly archived = input(false);
  readonly disabled = input(false);
  readonly changeState = output<GroupingAction>();
  protected readonly pending = signal<'archive' | 'delete' | null>(null);
  protected readonly deleteHeading = $localize`:@@setConfirmDelete:Delete this grouping?`;
  protected readonly archiveHeading = $localize`:@@setConfirmArchive:Archive this grouping?`;
  protected readonly deleteLabel = $localize`:@@deleteAction:Delete`;
  protected readonly archiveLabel = $localize`:@@archiveAction:Archive`;
}
