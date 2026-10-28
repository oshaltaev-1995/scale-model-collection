import { Component, Input } from '@angular/core';

export interface CatalogueMediaQueueSummaryCounts {
  total: number;
  suitable: number;
  requires_review: number;
  replacement_required: number;
  no_image: number;
  published: number;
}

@Component({
  selector: 'app-catalogue-media-queue-summary',
  styleUrl: './catalogue-media-queue-summary.scss',
  templateUrl: './catalogue-media-queue-summary.html',
})
export class CatalogueMediaQueueSummary {
  @Input({ required: true }) counts!: CatalogueMediaQueueSummaryCounts;
  @Input() total = 0;
  @Input() scopeLabel = '';
}
