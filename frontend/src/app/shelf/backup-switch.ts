import { Component, input, model } from '@angular/core';

@Component({
  selector: 'app-backup-switch',
  styleUrl: './backup-switch.scss',
  template: `
    <div class="backup-switch" role="group" aria-labelledby="report-title">
      <button type="button" [attr.aria-pressed]="!restoring()" (click)="restoring.set(false)">
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4" />
        </svg>
        <span i18n="@@shelfZipDownload">Download</span>
      </button>
      <button
        type="button"
        [attr.aria-pressed]="restoring()"
        [disabled]="busy()"
        (click)="restoring.set(true)"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M3 10a9 9 0 1 1 2 8M3 4v6h6M12 7v5l3 2" />
        </svg>
        <span i18n="@@shelfZipRestore">Restore</span>
      </button>
    </div>
  `,
})
export class BackupSwitch {
  readonly restoring = model.required<boolean>();
  readonly busy = input(false);
}
