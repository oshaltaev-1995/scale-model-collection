import { DatePipe } from '@angular/common';
import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import {
  CatalogueContribution,
  CatalogueContributionService,
} from '../core/catalogue-contribution.service';
import { AuthService } from '../core/auth.service';
import { canManageCatalogue } from '../core/catalogue-access';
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

  protected readonly contributions = signal<CatalogueContribution[]>([]);
  protected readonly reviewQueue = signal<CatalogueContribution[]>([]);
  protected readonly loading = signal(true);
  protected readonly actionPendingId = signal('');
  protected readonly error = signal('');
  protected readonly reviewNotes = signal<Record<string, string>>({});
  protected readonly canManageCatalogue = canManageCatalogue;

  ngOnInit(): void {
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
}
