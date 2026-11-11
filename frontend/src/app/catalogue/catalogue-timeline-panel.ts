import { CommonModule } from '@angular/common';
import {
  Component,
  ElementRef,
  inject,
  Input,
  OnChanges,
  OnDestroy,
  signal,
  SimpleChanges,
  ViewChild,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import {
  CatalogueTimelineEvent,
  CatalogueTimelineFamily,
  CatalogueTimelinePage,
  CatalogueTimelineService,
} from '../core/catalogue-timeline.service';

interface TechnicalRow {
  label: string;
  value: string;
}

@Component({
  imports: [CommonModule, RouterLink],
  selector: 'app-catalogue-timeline-panel',
  styleUrl: './catalogue-timeline-panel.scss',
  templateUrl: './catalogue-timeline-panel.html',
})
export class CatalogueTimelinePanel implements OnChanges, OnDestroy {
  private readonly api = inject(CatalogueTimelineService);
  private generation = 0;
  private destroyed = false;

  @Input({ required: true }) itemId = '';
  @Input() initialPage: CatalogueTimelinePage | null = null;
  @Input() openInitially = false;
  @Input() returnUrl = '/catalogue/manage';
  @ViewChild('panelSummary') private panelSummary?: ElementRef<HTMLElement>;

  protected readonly open = signal(false);
  protected readonly loading = signal(false);
  protected readonly loadingMore = signal(false);
  protected readonly error = signal('');
  protected readonly events = signal<CatalogueTimelineEvent[]>([]);
  protected readonly nextCursor = signal<string | null>(null);
  protected readonly activeFamily = signal<CatalogueTimelineFamily | null>(null);
  protected readonly itemContext = signal<CatalogueTimelinePage['item'] | null>(null);
  protected readonly failedPreviews = signal<ReadonlySet<string>>(new Set());

  protected readonly families: { value: CatalogueTimelineFamily | null; label: string }[] = [
    { value: null, label: $localize`:@@catalogueTimelineAll:All` },
    { value: 'record', label: $localize`:@@catalogueTimelineRecord:Record` },
    { value: 'provenance', label: $localize`:@@catalogueTimelineProvenance:Sources` },
    { value: 'media', label: $localize`:@@catalogueTimelineMedia:Images` },
    { value: 'publication', label: $localize`:@@catalogueTimelinePublication:Publication` },
    { value: 'automation', label: $localize`:@@catalogueTimelineAutomation:Processes` },
    { value: 'merge', label: $localize`:@@catalogueTimelineMerge:Merges` },
  ];

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['itemId'] || changes['initialPage']) {
      this.reset();
      if (this.initialPage?.item.id === this.itemId) {
        this.applyPage(this.initialPage, false);
      }
      if (this.openInitially) {
        this.open.set(true);
        if (!this.events().length && !this.error()) void this.load(false);
      }
      return;
    }
    if (changes['openInitially']) {
      this.open.set(this.openInitially);
      if (this.openInitially && !this.events().length && !this.loading() && !this.error()) {
        void this.load(false);
      }
    }
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    this.generation += 1;
  }

  protected toggled(event: Event): void {
    const details = event.currentTarget as HTMLDetailsElement;
    this.open.set(details.open);
    if (details.open && !this.events().length && !this.loading() && !this.error()) {
      void this.load(false);
    }
  }

  protected chooseFamily(family: CatalogueTimelineFamily | null): void {
    if (family === this.activeFamily()) return;
    this.activeFamily.set(family);
    this.generation += 1;
    this.events.set([]);
    this.nextCursor.set(null);
    this.loading.set(false);
    this.loadingMore.set(false);
    this.error.set('');
    void this.load(false);
  }

  protected retry(): void {
    this.error.set('');
    void this.load(false);
  }

  protected loadMore(): void {
    if (!this.nextCursor() || this.loadingMore()) return;
    void this.load(true);
  }

  protected closeDetails(event: Event): void {
    const summary = event.currentTarget as HTMLElement;
    const details = summary.closest<HTMLDetailsElement>('details');
    if (!details?.open) return;
    details.open = false;
    summary.focus();
    event.stopPropagation();
  }

  protected title(event: CatalogueTimelineEvent): string {
    const titles: Record<string, string> = {
      'record.created': $localize`:@@catalogueTimelineEventRecordCreated:Catalogue record created`,
      'record.authoring_created': $localize`:@@catalogueTimelineEventAuthoringCreated:Catalogue record created`,
      'record.authoring_updated': $localize`:@@catalogueTimelineEventRecordUpdated:Catalogue details updated`,
      'record.published': $localize`:@@catalogueTimelineEventRecordPublished:Catalogue record published`,
      'record.archived': $localize`:@@catalogueTimelineEventRecordArchived:Catalogue record archived`,
      'record.deleted': $localize`:@@catalogueTimelineEventRecordDeleted:Catalogue record deleted`,
      'provenance.source_observed': $localize`:@@catalogueTimelineEventSourceObserved:Source record observed`,
      'provenance.source_reviewed': $localize`:@@catalogueTimelineEventSourceReviewed:Source record reviewed`,
      'provenance.source_applied': $localize`:@@catalogueTimelineEventSourceApplied:Source record applied`,
      'provenance.source_linked': $localize`:@@catalogueTimelineEventSourceLinked:Source linked to the model`,
      'provenance.fact_asserted': $localize`:@@catalogueTimelineEventFactAsserted:Catalogue fact supported`,
      'media.submitted': $localize`:@@catalogueTimelineEventMediaSubmitted:Image candidate added`,
      'media.approved': $localize`:@@catalogueTimelineEventMediaApproved:Image candidate approved`,
      'media.rejected': $localize`:@@catalogueTimelineEventMediaRejected:Image candidate rejected`,
      'media.hidden': $localize`:@@catalogueTimelineEventMediaHidden:Image hidden`,
      'media.unhidden': $localize`:@@catalogueTimelineEventMediaUnhidden:Image restored`,
      'media.withdrawn': $localize`:@@catalogueTimelineEventMediaWithdrawn:Image withdrawn`,
      'media.selected': $localize`:@@catalogueTimelineEventMediaSelected:Active image selected`,
      'media.suitability_recorded': $localize`:@@catalogueTimelineEventSuitability:Suitability decision recorded`,
      'publication.item_published': $localize`:@@catalogueTimelineEventItemPublished:Image published for this model`,
      'publication.item_revoked': $localize`:@@catalogueTimelineEventItemRevoked:Published image revoked`,
      'publication.cohort_published': $localize`:@@catalogueTimelineEventCohortPublished:Published through a historical group`,
      'publication.cohort_revoked': $localize`:@@catalogueTimelineEventCohortRevoked:Historical group publication revoked`,
      'automation.quick_authorized': $localize`:@@catalogueTimelineEventQuickAuthorized:Quick Publish authorized`,
      'automation.quick_step': $localize`:@@catalogueTimelineEventQuickStep:Quick Publish step recorded`,
      'automation.batch_authorized': $localize`:@@catalogueTimelineEventBatchAuthorized:Batch publication authorized`,
      'automation.batch_result': $localize`:@@catalogueTimelineEventBatchResult:Batch item completed`,
      'merge.completed': $localize`:@@catalogueTimelineEventMerged:Duplicate merge completed`,
    };
    return (
      titles[event.event_type] ??
      $localize`:@@catalogueTimelineEventRecorded:Catalogue event recorded`
    );
  }

  protected summary(event: CatalogueTimelineEvent): string {
    const p = event.parameters;
    if (p.role === 'original_duplicate') {
      return $localize`:@@catalogueTimelineOriginalDuplicate:This is the original duplicate record.`;
    }
    if (p.role === 'survivor') {
      return $localize`:@@catalogueTimelineMergeSurvivor:This record survived the merge.`;
    }
    return '';
  }

  protected familyLabel(family: CatalogueTimelineFamily): string {
    return this.families.find((entry) => entry.value === family)?.label ?? family;
  }

  protected actorText(event: CatalogueTimelineEvent): string {
    if (event.actor_relationship === 'authorized_by') {
      return event.actor_label
        ? $localize`:@@catalogueTimelineAuthorizedBy:Authorized by ${event.actor_label}`
        : $localize`:@@catalogueTimelineAuthorizationActorUnavailable:Authorization actor unavailable`;
    }
    if (event.actor_label) return event.actor_label;
    if (event.event_type.startsWith('provenance.') || event.event_type === 'record.created') {
      return $localize`:@@catalogueTimelineNoActorRecorded:No actor was recorded`;
    }
    return $localize`:@@catalogueTimelineActorUnavailable:Historical actor unavailable`;
  }

  protected outcomeText(event: CatalogueTimelineEvent): string {
    if (event.event_type === 'media.suitability_recorded') {
      if (event.parameters.decision === 'suitable') {
        return $localize`:@@catalogueTimelineOutcomeSuitable:Suitable for this model.`;
      }
      if (event.parameters.decision === 'replacement_required') {
        return $localize`:@@catalogueTimelineOutcomeReplacementRequired:Replacement required.`;
      }
    }
    if (!['automation.quick_step', 'automation.batch_result'].includes(event.event_type)) {
      return '';
    }
    const result = event.parameters.result ?? event.parameters.outcome;
    if (result === 'success' || result === 'succeeded') {
      return $localize`:@@catalogueTimelineOutcomeSucceeded:Completed successfully.`;
    }
    if (result === 'skipped') {
      return $localize`:@@catalogueTimelineOutcomeSkipped:Skipped without publishing.`;
    }
    if (result === 'stale') {
      return $localize`:@@catalogueTimelineOutcomeStale:Stopped because the approved data changed.`;
    }
    if (result === 'blocked') {
      return $localize`:@@catalogueTimelineOutcomeBlocked:Blocked by required checks.`;
    }
    if (result === 'failed') {
      return $localize`:@@catalogueTimelineOutcomeFailed:Failed without a confirmed publication.`;
    }
    return '';
  }

  protected evidenceQualification(event: CatalogueTimelineEvent): string {
    if (event.parameters.review_basis === 'legacy_current_state') {
      return $localize`:@@catalogueTimelineLegacyCurrentState:Legacy review state; no separate action record.`;
    }
    return '';
  }

  protected previewFailed(eventId: string): boolean {
    return this.failedPreviews().has(eventId);
  }

  protected previewDidFail(eventId: string): void {
    if (this.failedPreviews().has(eventId)) return;
    this.failedPreviews.update((failed) => new Set(failed).add(eventId));
  }

  protected technicalRows(event: CatalogueTimelineEvent): TechnicalRow[] {
    const details = event.technical_details;
    const rows: TechnicalRow[] = [
      { label: $localize`:@@catalogueTimelineEventId:Event ID`, value: event.event_id },
      { label: $localize`:@@catalogueTimelineSourceKind:Source type`, value: event.source.kind },
      { label: $localize`:@@catalogueTimelineSourceId:Source ID`, value: event.source.id },
    ];
    const parameterCodes = Object.entries(event.parameters)
      .filter((entry): entry is [string, string] => typeof entry[1] === 'string' && entry[1] !== '')
      .map(([name, value]) => `${name}=${value}`)
      .join('; ');
    if (parameterCodes) {
      rows.push({
        label: $localize`:@@catalogueTimelineEventParameters:Event parameters`,
        value: parameterCodes,
      });
    }
    const candidates: [string, unknown][] = [
      [$localize`:@@catalogueTimelineStateCode:State code`, details.state_code],
      [$localize`:@@catalogueTimelineActionCode:Action code`, details.action_code],
      [$localize`:@@catalogueTimelineFactKey:Fact`, details.fact_key],
      [$localize`:@@catalogueTimelineEvidenceOrigin:Evidence origin`, details.evidence_origin],
      [$localize`:@@catalogueTimelineEvidenceStatus:Evidence status`, details.evidence_status],
      [$localize`:@@catalogueTimelineRightsBasis:Rights basis`, details.rights_basis],
      [$localize`:@@catalogueTimelineSelectionSource:Selection source`, details.selection_source],
      [$localize`:@@catalogueTimelineDecisionSource:Decision source`, details.decision_source],
      [$localize`:@@catalogueTimelineReviewBasis:Review evidence`, details.review_basis],
      [$localize`:@@catalogueTimelinePolicyVersion:Policy version`, details.policy_version],
      [$localize`:@@catalogueTimelineOutcomeCode:Outcome code`, details.outcome_code],
      [$localize`:@@catalogueTimelineEventNumber:Event number`, details.event_number],
      [$localize`:@@catalogueTimelineBatchOrdinal:Batch position`, details.ordinal],
    ];
    for (const [label, value] of candidates) {
      if (value !== null && value !== undefined && value !== '') {
        rows.push({ label, value: String(value) });
      }
    }
    return rows;
  }

  private reset(): void {
    this.generation += 1;
    this.open.set(this.openInitially);
    this.loading.set(false);
    this.loadingMore.set(false);
    this.error.set('');
    this.events.set([]);
    this.nextCursor.set(null);
    this.activeFamily.set(null);
    this.itemContext.set(null);
    this.failedPreviews.set(new Set());
  }

  private async load(append: boolean): Promise<void> {
    const cursor = append ? this.nextCursor() : null;
    if (append && !cursor) return;
    const generation = ++this.generation;
    const itemId = this.itemId;
    const family = this.activeFamily();
    if (append) this.loadingMore.set(true);
    else this.loading.set(true);
    this.error.set('');
    try {
      const page = await firstValueFrom(
        this.api.get(itemId, {
          cursor,
          families: family ? [family] : [],
        }),
      );
      if (!this.isCurrent(generation, itemId, family)) return;
      this.applyPage(page, append);
    } catch {
      if (!this.isCurrent(generation, itemId, family)) return;
      this.error.set(
        $localize`:@@catalogueTimelineLoadError:The history could not be loaded. Try again.`,
      );
    } finally {
      if (this.isCurrent(generation, itemId, family)) {
        if (append) this.loadingMore.set(false);
        else this.loading.set(false);
      }
    }
  }

  private isCurrent(
    generation: number,
    itemId: string,
    family: CatalogueTimelineFamily | null,
  ): boolean {
    return (
      !this.destroyed &&
      generation === this.generation &&
      itemId === this.itemId &&
      family === this.activeFamily()
    );
  }

  private applyPage(page: CatalogueTimelinePage, append: boolean): void {
    if (page.item.id !== this.itemId) return;
    this.itemContext.set(page.item);
    if (append) {
      const existing = new Set(this.events().map((event) => event.event_id));
      this.events.update((events) => [
        ...events,
        ...page.items.filter((event) => !existing.has(event.event_id)),
      ]);
    } else this.events.set(page.items);
    this.nextCursor.set(page.next_cursor);
  }
}
