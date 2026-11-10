import { KeyValuePipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { finalize, forkJoin } from 'rxjs';

import {
  CatalogueMergeCandidate,
  CatalogueMergeItem,
  CatalogueMergePreview,
  CatalogueMergeService,
} from '../core/catalogue-merge.service';
import { AuthService } from '../core/auth.service';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';

@Component({
  imports: [FormsModule, KeyValuePipe, RouterLink, DialogFocusDirective],
  selector: 'app-duplicate-review-page',
  styleUrl: './duplicate-review-page.scss',
  templateUrl: './duplicate-review-page.html',
})
export class DuplicateReviewPage implements OnInit {
  private readonly api = inject(CatalogueMergeService);
  private readonly route = inject(ActivatedRoute);
  protected readonly auth = inject(AuthService);

  protected readonly candidates = signal<CatalogueMergeCandidate[]>([]);
  protected readonly sourceResults = signal<CatalogueMergeCandidate[]>([]);
  protected readonly duplicateResults = signal<CatalogueMergeCandidate[]>([]);
  protected readonly candidatesLoaded = signal(false);
  protected readonly selectedSource = signal<CatalogueMergeItem | null>(null);
  protected readonly selectedCandidate = signal<CatalogueMergeItem | null>(null);
  protected readonly previewPlan = signal<CatalogueMergePreview | null>(null);
  protected readonly loading = signal(false);
  protected readonly merging = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly confirmationOpen = signal(false);

  protected itemId = this.route.snapshot.queryParamMap.get('catalogueItemId') ?? '';
  protected sourceQuery = '';
  protected duplicateQuery = '';
  protected sourceSearchId = '';
  protected duplicateSearchId = '';
  protected selectedCandidateId = '';
  protected secondItemId = '';
  protected survivor: 'source' | 'candidate' = 'source';
  protected reason = '';
  protected confirmed = false;
  private confirmationTrigger: HTMLElement | null = null;

  ngOnInit(): void {
    if (!this.itemId) return;
    this.loading.set(true);
    this.api
      .item(this.itemId)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (row) => {
          this.selectedSource.set(row.item);
          this.sourceQuery = this.itemLabel(row.item);
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  protected searchItems(side: 'source' | 'duplicate'): void {
    const query = (side === 'source' ? this.sourceQuery : this.duplicateQuery).trim();
    if (query.length < 2) {
      this.error.set($localize`:@@catalogueMergeSearchRequired:Enter at least two characters.`);
      return;
    }
    this.loading.set(true);
    this.error.set('');
    this.api
      .search(query)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (rows) => {
          if (side === 'source') this.sourceResults.set(rows);
          else this.duplicateResults.set(rows);
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  protected chooseSearchResult(side: 'source' | 'duplicate'): void {
    const id = side === 'source' ? this.sourceSearchId : this.duplicateSearchId;
    const rows = side === 'source' ? this.sourceResults() : this.duplicateResults();
    const row = rows.find((value) => value.item.id === id)?.item ?? null;
    if (side === 'source') {
      this.selectedSource.set(row);
      this.itemId = row?.id ?? '';
      this.candidates.set([]);
      this.candidatesLoaded.set(false);
    } else {
      this.selectedCandidate.set(row);
      this.secondItemId = row?.id ?? '';
    }
    this.previewPlan.set(null);
    this.confirmed = false;
  }

  protected discover(): void {
    const itemId = this.itemId.trim();
    if (!itemId) {
      this.error.set($localize`:@@catalogueMergeItemRequired:Enter a Catalogue item ID.`);
      return;
    }
    this.loading.set(true);
    this.error.set('');
    this.notice.set('');
    this.previewPlan.set(null);
    this.selectedCandidate.set(null);
    this.candidatesLoaded.set(false);
    this.selectedCandidateId = '';
    this.secondItemId = '';
    forkJoin({ source: this.api.item(itemId), candidates: this.api.candidates(itemId) })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: ({ source, candidates }) => {
          this.selectedSource.set(source.item);
          this.sourceQuery = this.itemLabel(source.item);
          this.candidates.set(candidates);
          this.candidatesLoaded.set(true);
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  protected chooseCandidate(): void {
    const candidate = this.candidates().find((row) => row.item.id === this.selectedCandidateId);
    this.selectedCandidate.set(candidate?.item ?? null);
    this.secondItemId = candidate?.item.id ?? '';
    this.previewPlan.set(null);
    this.confirmed = false;
  }

  protected preview(): void {
    const candidateId = this.secondItemId.trim();
    if (!candidateId) {
      this.error.set($localize`:@@catalogueMergeCandidateRequired:Choose a duplicate candidate.`);
      return;
    }
    const sourceId = this.itemId.trim();
    const survivorId = this.survivor === 'source' ? sourceId : candidateId;
    const duplicateId = this.survivor === 'source' ? candidateId : sourceId;
    this.loading.set(true);
    this.error.set('');
    this.notice.set('');
    this.confirmed = false;
    this.api
      .preview(survivorId, duplicateId)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (plan) => this.previewPlan.set(plan),
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  protected useDirectPair(): void {
    this.selectedCandidateId = '';
    this.selectedCandidate.set(null);
    this.previewPlan.set(null);
    this.confirmed = false;
  }

  protected execute(): void {
    const plan = this.previewPlan();
    if (!plan || !plan.executable || !this.confirmed || !this.reason.trim()) {
      this.error.set(
        $localize`:@@catalogueMergeConfirmationRequired:Enter a reason and explicitly confirm the reviewed merge.`,
      );
      return;
    }
    this.merging.set(true);
    this.error.set('');
    this.api
      .execute(plan, this.reason.trim())
      .pipe(finalize(() => this.merging.set(false)))
      .subscribe({
        next: (result) => {
          this.notice.set(
            $localize`:@@catalogueMergeSucceeded:The duplicate was consolidated into the selected canonical Catalogue item.`,
          );
          this.previewPlan.set(result);
          this.confirmed = false;
          this.closeConfirmation(false);
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  protected openConfirmation(event: Event): void {
    if (!this.confirmed || !this.reason.trim()) return;
    this.confirmationTrigger = event.currentTarget as HTMLElement;
    this.confirmationOpen.set(true);
    setTimeout(() => document.querySelector<HTMLElement>('#merge-confirm-action')?.focus());
  }

  protected closeConfirmation(restoreFocus = true): void {
    this.confirmationOpen.set(false);
    if (restoreFocus) setTimeout(() => this.confirmationTrigger?.focus());
  }

  protected itemValue(item: CatalogueMergeItem, field: keyof CatalogueMergeItem): string {
    const value = item[field];
    if (Array.isArray(value)) return value.join(', ') || '—';
    return value === null || value === '' ? '—' : String(value);
  }

  protected itemLabel(item: CatalogueMergeItem): string {
    return [item.manufacturer, item.name, item.series, item.issue_number, item.article_number]
      .filter(Boolean)
      .join(' · ');
  }

  protected mediaSide(side: 'survivor' | 'duplicate') {
    return this.previewPlan()?.media[side] ?? null;
  }

  protected summaryLabel(key: string): string {
    const labels: Record<string, string> = {
      manufacturer: $localize`:@@catalogueMergeFieldManufacturer:Manufacturer`,
      brand: $localize`:@@catalogueMergeFieldBrand:Brand`,
      series: $localize`:@@catalogueMergeFieldSeries:Series`,
      scale: $localize`:@@catalogueMergeFieldScale:Scale`,
      name: $localize`:@@catalogueMergeFieldName:Name`,
      article_number: $localize`:@@catalogueMergeFieldArticle:Article number`,
      issue_number: $localize`:@@catalogueMergeFieldIssue:Issue number`,
      prototype_model: $localize`:@@catalogueMergeFieldPrototype:Prototype model`,
      colour_name: $localize`:@@catalogueMergeFieldColour:Colour`,
      release_date: $localize`:@@catalogueMergeFieldReleaseDate:Release date`,
      collection_items: $localize`:@@catalogueMergeSummaryCollectionItems:Personal Collection links`,
      source_links: $localize`:@@catalogueMergeSummarySourceLinks:Catalogue source links`,
      aliases: $localize`:@@catalogueMergeSummaryAliases:Aliases`,
      variants: $localize`:@@catalogueMergeSummaryVariants:Variants`,
      article_assignments: $localize`:@@catalogueMergeSummaryArticles:Article assignments`,
      price_evidence: $localize`:@@catalogueMergeSummaryPrices:Price evidence`,
      production_assignments: $localize`:@@catalogueMergeSummaryProduction:Production assignments`,
      match_dismissals: $localize`:@@catalogueMergeSummaryDismissals:Match dismissals`,
      pending_contributions: $localize`:@@catalogueMergeSummaryPendingContributions:Pending contributions`,
      contributions: $localize`:@@catalogueMergeSummaryContributions:Contribution references`,
      historical_contributions: $localize`:@@catalogueMergeSummaryHistoricalContributions:Historical contributions`,
      source_records: $localize`:@@catalogueMergeSummarySourceRecords:Historical source records`,
      inbound_tombstones: $localize`:@@catalogueMergeSummaryTombstones:Earlier consolidated records`,
      catalogue_media: $localize`:@@catalogueMergeSummaryMedia:Catalogue images`,
      catalogue_media_approved: $localize`:@@catalogueMergeSummaryMediaApproved:Approved Catalogue images`,
      catalogue_media_pending: $localize`:@@catalogueMergeSummaryMediaPending:Pending image submissions`,
      catalogue_media_historical: $localize`:@@catalogueMergeSummaryMediaHistorical:Hidden or terminal image records`,
      catalogue_media_primaries: $localize`:@@catalogueMergeSummaryMediaPrimaries:Primary images to resolve`,
      catalogue_media_exact_collisions: $localize`:@@catalogueMergeSummaryMediaCollisions:Exact image collisions`,
      media_selections: $localize`:@@catalogueMergeSummarySelections:Image selection history`,
      media_decisions: $localize`:@@catalogueMergeSummaryDecisions:Suitability history`,
      item_publications: $localize`:@@catalogueMergeSummaryItemPublications:Item publication and revocation history`,
      cohort_publication_memberships: $localize`:@@catalogueMergeSummaryCohortPublications:Cohort publication history`,
      quick_publish_intents: $localize`:@@catalogueMergeSummaryQuickPublish:Quick Publish history`,
      batch_publication_items: $localize`:@@catalogueMergeSummaryBatchPublications:Batch publication history`,
      rewire_collection_items: $localize`:@@catalogueMergeActionCollectionItems:Relink personal Items`,
      rewire_source_links: $localize`:@@catalogueMergeActionSourceLinks:Relink active source links`,
      move_aliases: $localize`:@@catalogueMergeActionAliases:Move unique aliases`,
      deduplicate_aliases: $localize`:@@catalogueMergeActionDeduplicateAliases:Deduplicate aliases`,
      move_variants: $localize`:@@catalogueMergeActionVariants:Move variants`,
      move_article_assignments: $localize`:@@catalogueMergeActionArticles:Move article assignments`,
      move_price_evidence: $localize`:@@catalogueMergeActionPrices:Move price evidence`,
      move_production_assignments: $localize`:@@catalogueMergeActionProduction:Move production assignments`,
      remove_obsolete_dismissals: $localize`:@@catalogueMergeActionDismissals:Remove obsolete match dismissals`,
      retain_historical_contributions: $localize`:@@catalogueMergeActionContributions:Retain historical contributions`,
      retain_historical_source_records: $localize`:@@catalogueMergeActionSourceRecords:Retain historical source records`,
      flatten_inbound_tombstones: $localize`:@@catalogueMergeActionTombstones:Point earlier tombstones to the survivor`,
      rewire_catalogue_media: $localize`:@@catalogueMergeActionMedia:Move Catalogue image records`,
      consolidate_catalogue_media_exact_duplicates: $localize`:@@catalogueMergeActionMediaDuplicates:Consolidate exact image duplicates`,
      retain_catalogue_media_rights_records: $localize`:@@catalogueMergeActionMediaRights:Retain image rights records`,
      resolve_catalogue_media_primary: $localize`:@@catalogueMergeActionMediaPrimary:Resolve the primary image`,
      retain_media_selection_history: $localize`:@@catalogueMergeActionSelectionHistory:Retain image selection history`,
      retain_media_decision_history: $localize`:@@catalogueMergeActionDecisionHistory:Retain suitability history`,
      retain_item_publication_history: $localize`:@@catalogueMergeActionItemPublicationHistory:Retain item publication and revocation history`,
      retain_cohort_publication_history: $localize`:@@catalogueMergeActionCohortPublicationHistory:Retain cohort publication history`,
      retain_quick_publish_history: $localize`:@@catalogueMergeActionQuickPublishHistory:Retain Quick Publish history`,
      retain_batch_publication_history: $localize`:@@catalogueMergeActionBatchPublicationHistory:Retain batch publication history`,
    };
    return labels[key] ?? key.replaceAll('_', ' ');
  }

  protected conflictLabel(code: string): string {
    const labels: Record<string, string> = {
      incompatible_manufacturer: $localize`:@@catalogueMergeConflictManufacturer:Different manufacturers`,
      incompatible_brand: $localize`:@@catalogueMergeConflictBrand:Incompatible brands`,
      incompatible_series: $localize`:@@catalogueMergeConflictSeries:Incompatible Series`,
      incompatible_scale: $localize`:@@catalogueMergeConflictScale:Incompatible scales`,
      incompatible_issue_number: $localize`:@@catalogueMergeConflictIssue:Incompatible issue numbers`,
      incompatible_prototype_model: $localize`:@@catalogueMergeConflictPrototype:Incompatible prototype models`,
      incompatible_colour_name: $localize`:@@catalogueMergeConflictColour:Incompatible colours`,
      incompatible_release_date: $localize`:@@catalogueMergeConflictReleaseDate:Incompatible release dates`,
      insufficient_duplicate_identity: $localize`:@@catalogueMergeConflictIdentity:Insufficient duplicate identity evidence`,
      ambiguous_variant_collision: $localize`:@@catalogueMergeConflictVariant:Ambiguous variant identity`,
      active_quick_publish: $localize`:@@catalogueMergeConflictActiveQuick:Quick Publish is still active for one of these records`,
      active_batch_publication: $localize`:@@catalogueMergeConflictActiveBatch:Batch publication is still active for one of these records`,
    };
    return (
      labels[code] ?? $localize`:@@catalogueMergeConflictUnknown:Unrecognized identity conflict`
    );
  }
}
