import { Component, EventEmitter, Input, Output, signal } from '@angular/core';

import { CatalogueIllustrationMediaHistoryEntry } from '../core/catalogue-media.service';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';

@Component({
  imports: [CatalogueMediaPlaceholder],
  selector: 'app-catalogue-media-alternatives',
  styleUrl: './catalogue-media-alternatives.scss',
  templateUrl: './catalogue-media-alternatives.html',
})
export class CatalogueMediaAlternatives {
  @Input() entries: CatalogueIllustrationMediaHistoryEntry[] = [];
  @Input() selectedMediaId: string | null = null;
  @Input() owner = false;
  @Input() pending = false;

  @Output() readonly candidateSelected = new EventEmitter<CatalogueIllustrationMediaHistoryEntry>();
  protected readonly unavailablePreviews = signal<ReadonlySet<string>>(new Set());

  protected markPreviewUnavailable(url: string): void {
    this.unavailablePreviews.update((current) => new Set([...current, url]));
  }

  protected mediaUrl(entry: CatalogueIllustrationMediaHistoryEntry): string {
    return entry.url ?? '';
  }

  protected canSelect(entry: CatalogueIllustrationMediaHistoryEntry): boolean {
    return (
      this.owner &&
      entry.source === 'catalogue_media' &&
      entry.status === 'approved' &&
      entry.id !== this.selectedMediaId
    );
  }
}
