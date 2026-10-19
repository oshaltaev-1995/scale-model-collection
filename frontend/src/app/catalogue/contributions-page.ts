import { DatePipe } from '@angular/common';
import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import {
  CatalogueContribution,
  CatalogueContributionService,
  CorrectionContributionInput,
  MissingItemContributionInput,
  MissingSeriesContributionInput,
} from '../core/catalogue-contribution.service';
import { AuthService } from '../core/auth.service';
import { canManageCatalogue } from '../core/catalogue-access';
import { CatalogueItemReference, CatalogueService } from '../core/catalogue.service';
import { InfoDisclosure } from '../ui/info-disclosure';

@Component({
  imports: [DatePipe, FormsModule, InfoDisclosure, RouterLink],
  selector: 'app-contributions-page',
  styleUrl: './contributions-page.scss',
  templateUrl: './contributions-page.html',
})
export class ContributionsPage implements OnInit {
  protected readonly auth = inject(AuthService);
  private readonly api = inject(CatalogueContributionService);
  private readonly catalogue = inject(CatalogueService);
  private readonly route = inject(ActivatedRoute);

  protected readonly contributions = signal<CatalogueContribution[]>([]);
  protected readonly reviewQueue = signal<CatalogueContribution[]>([]);
  protected readonly target = signal<CatalogueItemReference | null>(null);
  protected readonly loading = signal(true);
  protected readonly submitting = signal(false);
  protected readonly actionPendingId = signal('');
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly reviewNotes = signal<Record<string, string>>({});
  protected readonly canManageCatalogue = canManageCatalogue;

  protected mode: 'missing_item' | 'missing_series' | 'correction' = 'missing_item';
  protected manufacturerName = '';
  protected name = '';
  protected brandName = '';
  protected seriesName = '';
  protected scaleDenominator = '43';
  protected articleNumber = '';
  protected issueNumber = '';
  protected prototypeModel = '';
  protected colourName = '';
  protected releaseDate = '';
  protected alias = '';
  protected variantDescription = '';
  protected explanation = '';
  protected evidenceUrl = '';
  protected evidenceReference = '';

  ngOnInit(): void {
    const targetId =
      this.route.snapshot.queryParamMap.get('targetCatalogueItemId') ??
      this.route.snapshot.queryParamMap.get('catalogueItemId');
    if (targetId) {
      this.mode = 'correction';
      this.scaleDenominator = '';
      this.catalogue.getItem(targetId).subscribe({
        next: (target) => this.target.set(target),
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
    }
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.error.set('');
    this.api
      .listMine()
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (result) => this.contributions.set(result.items),
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
    if (canManageCatalogue(this.auth.user())) {
      this.api.listPending().subscribe({
        next: (result) => this.reviewQueue.set(result.items),
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
    }
  }

  protected submit(): void {
    this.error.set('');
    this.notice.set('');
    if (!this.explanation.trim()) {
      this.error.set(
        $localize`:@@contributionExplanationRequired:Explain why this Catalogue change is needed.`,
      );
      return;
    }
    const input =
      this.mode === 'correction'
        ? this.correctionInput()
        : this.mode === 'missing_series'
          ? this.missingSeriesInput()
          : this.missingInput();
    if (!input) return;
    this.submitting.set(true);
    this.api
      .create(input)
      .pipe(finalize(() => this.submitting.set(false)))
      .subscribe({
        next: (created) => {
          this.notice.set(
            $localize`:@@contributionSubmitted:Your Catalogue proposal was submitted for review.`,
          );
          this.contributions.update((rows) => [created, ...rows]);
          this.resetForm();
        },
        error: (error) => this.error.set(this.api.errorMessage(error)),
      });
  }

  private missingInput(): MissingItemContributionInput | null {
    if (!this.manufacturerName.trim() || !this.name.trim()) {
      this.error.set(
        $localize`:@@contributionIdentityRequired:Manufacturer and model name are required.`,
      );
      return null;
    }
    const proposed: MissingItemContributionInput['proposed'] = {
      manufacturer_name: this.manufacturerName.trim(),
      name: this.name.trim(),
    };
    this.addOptionalStrings(proposed);
    const scaleText = this.scaleDenominator ?? '';
    const scale = Number(scaleText);
    if (scaleText.trim() && Number.isInteger(scale) && scale > 0) {
      proposed.scale_denominator = scale;
    }
    return {
      contribution_type: 'missing_item',
      proposed,
      explanation: this.explanation.trim(),
      ...this.evidenceInput(),
    };
  }

  private correctionInput(): CorrectionContributionInput | null {
    const target = this.target();
    if (!target) {
      this.error.set(
        $localize`:@@contributionTargetRequired:Choose an existing Catalogue entry to correct.`,
      );
      return null;
    }
    const proposed: Record<string, string | number> = {};
    this.addOptionalStrings(proposed);
    if (this.manufacturerName.trim()) proposed['manufacturer_name'] = this.manufacturerName.trim();
    if (this.name.trim()) proposed['name'] = this.name.trim();
    const scaleText = this.scaleDenominator ?? '';
    const scale = Number(scaleText);
    if (scaleText.trim() && Number.isInteger(scale) && scale > 0) {
      proposed['scale_denominator'] = scale;
    }
    if (!Object.keys(proposed).length) {
      this.error.set($localize`:@@contributionChangeRequired:Enter at least one proposed change.`);
      return null;
    }
    return {
      contribution_type: 'correction',
      target_catalogue_item_id: target.id,
      proposed,
      explanation: this.explanation.trim(),
      ...this.evidenceInput(),
    };
  }

  private missingSeriesInput(): MissingSeriesContributionInput | null {
    if (!this.manufacturerName.trim() || !this.seriesName.trim()) {
      this.error.set(
        $localize`:@@contributionSeriesIdentityRequired:Manufacturer and series name are required.`,
      );
      return null;
    }
    return {
      contribution_type: 'missing_series',
      proposed: {
        manufacturer_name: this.manufacturerName.trim(),
        series_name: this.seriesName.trim(),
      },
      explanation: this.explanation.trim(),
      ...this.evidenceInput(),
    };
  }

  private addOptionalStrings(target: Record<string, string | number>): void {
    for (const [key, value] of Object.entries({
      brand_name: this.brandName,
      series_name: this.seriesName,
      article_number: this.articleNumber,
      issue_number: this.issueNumber,
      prototype_model: this.prototypeModel,
      colour_name: this.colourName,
      release_date: this.releaseDate,
      alias: this.alias,
      variant_description: this.variantDescription,
    })) {
      if (value.trim()) target[key] = value.trim();
    }
  }

  private evidenceInput(): { evidence_url?: string; evidence_reference?: string } {
    return {
      ...(this.evidenceUrl.trim() ? { evidence_url: this.evidenceUrl.trim() } : {}),
      ...(this.evidenceReference.trim()
        ? { evidence_reference: this.evidenceReference.trim() }
        : {}),
    };
  }

  protected withdraw(row: CatalogueContribution): void {
    this.act(row.id, this.api.withdraw(row.id));
  }

  protected approve(row: CatalogueContribution): void {
    this.act(row.id, this.api.approve(row.id, this.reviewNotes()[row.id]));
  }

  protected reject(row: CatalogueContribution): void {
    const note = this.reviewNotes()[row.id]?.trim();
    if (!note) {
      this.error.set(
        $localize`:@@contributionRejectionReasonRequired:Enter a reason before rejecting this proposal.`,
      );
      return;
    }
    this.act(row.id, this.api.reject(row.id, note));
  }

  private act(id: string, request: ReturnType<CatalogueContributionService['withdraw']>): void {
    this.actionPendingId.set(id);
    this.error.set('');
    request.pipe(finalize(() => this.actionPendingId.set(''))).subscribe({
      next: (updated) => {
        this.contributions.update((rows) => rows.map((row) => (row.id === id ? updated : row)));
        this.reviewQueue.update((rows) => rows.filter((row) => row.id !== id));
      },
      error: (error) => this.error.set(this.api.errorMessage(error)),
    });
  }

  protected setReviewNote(id: string, value: string): void {
    this.reviewNotes.update((notes) => ({ ...notes, [id]: value }));
  }

  protected subject(row: CatalogueContribution): string {
    return String(
      row.proposed['name'] ??
        row.proposed['series_name'] ??
        row.target_snapshot?.['name'] ??
        'Catalogue proposal',
    );
  }

  protected fields(row: CatalogueContribution): [string, unknown][] {
    return Object.entries(row.proposed).filter(([key]) => key !== 'variant_description');
  }

  protected currentValue(row: CatalogueContribution, field: string): unknown {
    return row.target_snapshot?.[field] ?? '—';
  }

  protected fieldLabel(field: string): string {
    const labels: Record<string, string> = {
      manufacturer_name: $localize`:@@contributionFieldManufacturer:Manufacturer`,
      name: $localize`:@@contributionFieldName:Model name`,
      brand_name: $localize`:@@contributionFieldBrand:Brand`,
      series_name: $localize`:@@contributionFieldSeries:Series`,
      scale_denominator: $localize`:@@contributionFieldScale:Scale denominator`,
      article_number: $localize`:@@contributionFieldArticle:Article`,
      issue_number: $localize`:@@contributionFieldIssue:Issue / catalogue number`,
      prototype_model: $localize`:@@contributionFieldPrototype:Prototype model`,
      colour_name: $localize`:@@contributionFieldColour:Colour`,
      release_date: $localize`:@@contributionFieldReleaseDate:Release date`,
      alias: $localize`:@@contributionFieldAlias:Alias`,
    };
    return labels[field] ?? field;
  }

  protected statusLabel(status: CatalogueContribution['status']): string {
    return {
      pending: $localize`:@@contributionStatusPending:Pending`,
      approved: $localize`:@@contributionStatusApproved:Approved`,
      rejected: $localize`:@@contributionStatusRejected:Rejected`,
      withdrawn: $localize`:@@contributionStatusWithdrawn:Withdrawn`,
    }[status];
  }

  protected typeLabel(type: CatalogueContribution['contribution_type']): string {
    const labels: Record<CatalogueContribution['contribution_type'], string> = {
      missing_item: $localize`:@@contributionTypeMissing:Missing Catalogue entry`,
      missing_series: $localize`:@@contributionTypeMissingSeries:Missing Catalogue series`,
      correction: $localize`:@@contributionTypeCorrection:Catalogue correction`,
    };
    return labels[type];
  }

  private resetForm(): void {
    this.explanation = '';
    this.evidenceUrl = '';
    this.evidenceReference = '';
    this.variantDescription = '';
    if (this.mode !== 'correction') {
      this.manufacturerName = '';
      this.name = '';
      this.brandName = '';
      this.seriesName = '';
      this.articleNumber = '';
      this.issueNumber = '';
      this.prototypeModel = '';
      this.colourName = '';
      this.releaseDate = '';
      this.alias = '';
    }
  }
}
