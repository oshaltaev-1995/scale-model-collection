import { Component, EventEmitter, Input, Output, signal } from '@angular/core';

import {
  CatalogueIllustrationCandidateSource,
  CatalogueIllustrationQueuePublicationState,
  CatalogueIllustrationReviewItem,
} from '../core/catalogue-media.service';
import { CatalogueMediaPlaceholder } from '../ui/catalogue-media-placeholder';

@Component({
  imports: [CatalogueMediaPlaceholder],
  selector: 'app-catalogue-media-review-grid',
  styleUrl: './catalogue-media-review-grid.scss',
  templateUrl: './catalogue-media-review-grid.html',
})
export class CatalogueMediaReviewGrid {
  protected readonly unavailablePreviews = signal<ReadonlySet<string>>(new Set());
  @Input() items: CatalogueIllustrationReviewItem[] = [];
  @Input() selectedIds: string[] = [];

  @Output() readonly selectionChanged = new EventEmitter<{ id: string; selected: boolean }>();
  @Output() readonly itemOpened = new EventEmitter<CatalogueIllustrationReviewItem>();

  protected isSelected(itemId: string): boolean {
    return this.selectedIds.includes(itemId);
  }

  protected markPreviewUnavailable(url: string): void {
    this.unavailablePreviews.update((urls) => new Set([...urls, url]));
  }

  protected cardMediaUrl(item: CatalogueIllustrationReviewItem): string {
    return (
      item.candidate_thumbnail_url ??
      item.selection?.thumbnail_url ??
      item.selection?.detail_url ??
      ''
    );
  }

  protected itemMeta(item: CatalogueIllustrationReviewItem): string {
    return [
      item.series_name ?? item.manufacturer_name,
      item.issue_number ? `#${item.issue_number}` : null,
      item.article_number,
    ]
      .filter(Boolean)
      .join(' · ');
  }

  protected imageStateLabel(item: CatalogueIllustrationReviewItem): string {
    if (item.candidate_status === 'awaiting_upload') {
      return $localize`:@@catalogueMediaAuditAwaitingUpload:Awaiting upload`;
    }
    return {
      no_image: $localize`:@@catalogueIllustrationQueueNoImage:No image`,
      processing: $localize`:@@catalogueIllustrationQueueProcessing:Processing`,
      needs_review: $localize`:@@catalogueIllustrationQueueNeedsReview:Needs review`,
      ready: $localize`:@@catalogueIllustrationQueueReady:Ready to publish`,
      published: $localize`:@@catalogueIllustrationQueuePublished:Published`,
      replacement: $localize`:@@catalogueIllustrationQueueReplacement:Replacement prepared`,
      failed: $localize`:@@catalogueIllustrationQueueFailed:Needs attention`,
    }[item.image_state];
  }

  protected candidateSourceLabel(source: CatalogueIllustrationCandidateSource | null): string {
    if (!source) return $localize`:@@catalogueIllustrationSourceUnknown:Source not set`;
    return {
      manual_upload: $localize`:@@catalogueIllustrationSourceManual:Manual upload`,
      factory: $localize`:@@catalogueIllustrationSourceFactory:Factory candidate`,
      migration: $localize`:@@catalogueIllustrationSourceMigration:Historical image`,
    }[source];
  }

  protected candidateCountNoun(count: number): string {
    const absolute = Math.abs(count);
    const remainder100 = absolute % 100;
    const remainder10 = absolute % 10;
    if (remainder10 === 1 && remainder100 !== 11) {
      return $localize`:@@catalogueIllustrationCandidateCountOne:image`;
    }
    if (remainder10 >= 2 && remainder10 <= 4 && (remainder100 < 12 || remainder100 > 14)) {
      return $localize`:@@catalogueIllustrationCandidateCountFew:images`;
    }
    return $localize`:@@catalogueIllustrationCandidateCount:images`;
  }

  protected publicationStateLabel(state: CatalogueIllustrationQueuePublicationState): string {
    return {
      unpublished: $localize`:@@catalogueIllustrationPublicationUnpublished:Not published`,
      legacy_cohort: $localize`:@@catalogueIllustrationPublicationLegacy:Published by historical cohort`,
      active: $localize`:@@catalogueIllustrationPublicationActive:Current public image`,
      replacement_staged: $localize`:@@catalogueIllustrationPublicationReplacementStaged:Replacement staged`,
      update_required: $localize`:@@catalogueIllustrationPublicationUpdateRequired:Publication needs review`,
      revoked: $localize`:@@catalogueIllustrationPublicationRevoked:Publication revoked`,
    }[state];
  }
}
