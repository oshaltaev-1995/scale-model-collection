import { Component, EventEmitter, HostListener, Input, Output } from '@angular/core';

import {
  CatalogueBatchPublication,
  CatalogueBatchPublicationItem,
  CatalogueIllustrationBatchPreview,
} from '../core/catalogue-media.service';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';

@Component({
  imports: [DialogFocusDirective],
  selector: 'app-catalogue-batch-publication-panel',
  styleUrl: './catalogue-batch-publication-panel.scss',
  templateUrl: './catalogue-batch-publication-panel.html',
})
export class CatalogueBatchPublicationPanel {
  @Input() selectedCount = 0;
  @Input() loading = false;
  @Input() publication: CatalogueBatchPublication | null = null;
  @Input() preview: CatalogueIllustrationBatchPreview | null = null;
  @Input() confirming = false;
  @Input() submitting = false;
  @Input() actionableCount = 0;
  @Input() owner = false;
  @Input() history: CatalogueBatchPublication[] = [];

  @Output() readonly previewRequested = new EventEmitter<void>();
  @Output() readonly selectionCleared = new EventEmitter<void>();
  @Output() readonly resultClosed = new EventEmitter<void>();
  @Output() readonly itemOpened = new EventEmitter<CatalogueBatchPublicationItem>();
  @Output() readonly confirmationRequested = new EventEmitter<Event>();
  @Output() readonly publicationConfirmed = new EventEmitter<void>();
  @Output() readonly confirmationClosed = new EventEmitter<void>();
  @Output() readonly historyOpened = new EventEmitter<CatalogueBatchPublication>();

  @HostListener('document:keydown.escape')
  protected closeConfirmationWithEscape(): void {
    if (this.confirming && !this.submitting) this.confirmationClosed.emit();
  }

  protected effectLabel(
    effect: CatalogueIllustrationBatchPreview['items'][number]['effect'],
  ): string {
    return {
      new: $localize`:@@catalogueIllustrationEffectNew:New public image`,
      replacement: $localize`:@@catalogueIllustrationEffectReplacement:Replace public image`,
      unchanged: $localize`:@@catalogueIllustrationEffectUnchanged:Public image unchanged`,
      withheld: $localize`:@@catalogueIllustrationEffectWithheld:Remains unpublished`,
    }[effect];
  }

  protected batchStatusLabel(status: CatalogueBatchPublication['status']): string {
    return {
      queued: $localize`:@@catalogueBatchStatusQueued:Waiting to start`,
      running: $localize`:@@catalogueBatchStatusRunning:Publishing selected images`,
      completed: $localize`:@@catalogueBatchStatusCompleted:Batch complete`,
      failed: $localize`:@@catalogueBatchStatusFailed:Batch stopped`,
    }[status];
  }

  protected batchResultLabel(result: CatalogueBatchPublicationItem['result']): string {
    if (!result) return $localize`:@@catalogueBatchResultPending:Pending`;
    return {
      success: $localize`:@@catalogueBatchResultSuccess:Published`,
      skipped: $localize`:@@catalogueBatchResultSkipped:Already current`,
      stale: $localize`:@@catalogueBatchResultStale:Changed — check again`,
      blocked: $localize`:@@catalogueBatchResultBlocked:Blocked`,
      failed: $localize`:@@catalogueBatchResultFailed:Needs attention`,
    }[result];
  }

  protected batchItemNeedsAction(item: CatalogueBatchPublicationItem): boolean {
    return item.result === 'stale' || item.result === 'blocked' || item.result === 'failed';
  }

  protected blockerLabel(blocker: string): string {
    const labels: Record<string, string> = {
      item_not_published: $localize`:@@catalogueIllustrationBlockerItemDraft:Model record is not published.`,
      item_merged: $localize`:@@catalogueIllustrationBlockerMerged:Model was merged into another record.`,
      manufacturer_not_published: $localize`:@@catalogueIllustrationBlockerManufacturer:Manufacturer is not published.`,
      series_not_published: $localize`:@@catalogueIllustrationBlockerSeries:Series is not published.`,
      selection_missing: $localize`:@@catalogueIllustrationBlockerSelection:No image is selected.`,
      checksum_missing: $localize`:@@catalogueIllustrationBlockerChecksum:Image checksum is missing.`,
      media_review_stale: $localize`:@@catalogueIllustrationBlockerMediaReview:Technical approval is out of date.`,
      media_not_approved: $localize`:@@catalogueIllustrationBlockerApproval:Image is not technically approved.`,
      rights_incomplete: $localize`:@@catalogueIllustrationBlockerRights:Rights information is incomplete.`,
      content_kind_invalid: $localize`:@@catalogueIllustrationBlockerKind:Image type is not allowed for publication.`,
      canonical_media_not_approved: $localize`:@@catalogueIllustrationBlockerCanonical:Canonical media is not approved.`,
      canonical_review_stale: $localize`:@@catalogueIllustrationBlockerCanonicalReview:Canonical media approval is out of date.`,
      canonical_media_mismatch: $localize`:@@catalogueIllustrationBlockerMismatch:Selected and canonical bytes do not match.`,
      canonical_rights_incomplete: $localize`:@@catalogueIllustrationBlockerCanonicalRights:Canonical media rights are incomplete.`,
      derivatives_incomplete: $localize`:@@catalogueIllustrationBlockerDerivatives:Required image sizes are not ready.`,
      suitability_missing: $localize`:@@catalogueIllustrationBlockerSuitability:Suitability has not been confirmed.`,
      suitability_stale: $localize`:@@catalogueIllustrationBlockerSuitabilityStale:Suitability confirmation is out of date.`,
      replacement_required: $localize`:@@catalogueIllustrationBlockerReplacement:A replacement is required.`,
    };
    return labels[blocker] ?? blocker.replaceAll('_', ' ');
  }
}
