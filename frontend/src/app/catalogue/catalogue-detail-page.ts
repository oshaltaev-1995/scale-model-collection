import { DatePipe } from '@angular/common';
import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize, Subscription } from 'rxjs';

import {
  CatalogueFactProvenance,
  CatalogueItemProvenance,
  CatalogueItemReference,
  CatalogueService,
} from '../core/catalogue.service';

@Component({
  imports: [DatePipe, RouterLink],
  selector: 'app-catalogue-detail-page',
  styleUrl: './catalogue-detail-page.scss',
  templateUrl: './catalogue-detail-page.html',
})
export class CatalogueDetailPage implements OnInit, OnDestroy {
  private readonly api = inject(CatalogueService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private routeSubscription?: Subscription;
  private itemRequest?: Subscription;
  private provenanceRequest?: Subscription;
  private requestGeneration = 0;

  protected readonly item = signal<CatalogueItemReference | null>(null);
  protected readonly provenance = signal<CatalogueItemProvenance | null>(null);
  protected readonly loading = signal(true);
  protected readonly provenanceLoading = signal(false);
  protected readonly notFound = signal(false);
  protected readonly error = signal('');
  protected readonly provenanceError = signal('');

  ngOnInit(): void {
    this.routeSubscription = this.route.paramMap.subscribe((params) => {
      const id = params.get('catalogueItemId');
      if (id) this.load(id);
    });
  }

  ngOnDestroy(): void {
    this.requestGeneration += 1;
    this.routeSubscription?.unsubscribe();
    this.itemRequest?.unsubscribe();
    this.provenanceRequest?.unsubscribe();
  }

  protected retry(): void {
    const id = this.route.snapshot.paramMap.get('catalogueItemId');
    if (id) this.load(id);
  }

  protected retryProvenance(): void {
    const current = this.item();
    if (current) this.loadProvenance(current.id, this.requestGeneration);
  }

  protected factLabel(key: string): string {
    const labels: Record<string, string> = {
      manufacturer: $localize`:@@catalogueFactManufacturer:Manufacturer`,
      brand: $localize`:@@catalogueFactBrand:Brand`,
      series: $localize`:@@catalogueFactSeries:Series`,
      scale: $localize`:@@catalogueFactScale:Scale`,
      name: $localize`:@@catalogueFactName:Name`,
      article_number: $localize`:@@catalogueFactArticle:Article`,
      issue_number: $localize`:@@catalogueFactIssue:Issue`,
      prototype_model: $localize`:@@catalogueFactPrototype:Prototype`,
      colour_name: $localize`:@@catalogueFactColour:Colour`,
      release_date: $localize`:@@catalogueFactReleaseDate:Release date`,
      alias: $localize`:@@catalogueFactAlias:Alias`,
    };
    return labels[key] ?? key.replaceAll('_', ' ');
  }

  protected factValue(fact: CatalogueFactProvenance): string {
    const value = fact.current_value;
    if (value === null || value === undefined || value === '') return '—';
    if (Array.isArray(value)) return value.map(String).join(', ');
    if (typeof value === 'object') return JSON.stringify(value);
    return String(value);
  }

  protected factStatus(status: CatalogueFactProvenance['status']): string {
    const labels: Record<CatalogueFactProvenance['status'], string> = {
      verified: $localize`:@@catalogueStatusVerified:Verified`,
      strong: $localize`:@@catalogueStatusStrong:Strong evidence`,
      supported: $localize`:@@catalogueStatusSupported:Supported`,
      uncertain: $localize`:@@catalogueStatusUncertain:Uncertain`,
      conflicting: $localize`:@@catalogueStatusConflicting:Conflicting`,
      unsupported: $localize`:@@catalogueStatusUnsupported:No source attached`,
    };
    return labels[status];
  }

  protected originLabel(origin: string): string {
    const labels: Record<string, string> = {
      external_dataset: $localize`:@@catalogueOriginDataset:External dataset`,
      manufacturer_documentation: $localize`:@@catalogueOriginManufacturer:Manufacturer documentation`,
      packaging: $localize`:@@catalogueOriginPackaging:Packaging`,
      collector_reference: $localize`:@@catalogueOriginCollector:Collector reference`,
      reviewed_user_contribution: $localize`:@@catalogueOriginContribution:Reviewed contribution`,
      curated_historical_evidence: $localize`:@@catalogueOriginHistorical:Curated historical evidence`,
      operator_curation: $localize`:@@catalogueOriginOperator:Operator curation`,
      derived_from_existing_source: $localize`:@@catalogueOriginDerived:Derived from existing source`,
      other: $localize`:@@catalogueOriginOther:Other reviewed source`,
    };
    return labels[origin] ?? origin.replaceAll('_', ' ');
  }

  private load(id: string): void {
    const generation = ++this.requestGeneration;
    this.itemRequest?.unsubscribe();
    this.provenanceRequest?.unsubscribe();
    this.item.set(null);
    this.provenance.set(null);
    this.error.set('');
    this.provenanceError.set('');
    this.notFound.set(false);
    this.loading.set(true);
    this.itemRequest = this.api
      .getItem(id)
      .pipe(
        finalize(() => {
          if (generation === this.requestGeneration) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (item) => {
          if (generation !== this.requestGeneration) return;
          if (item.merged_into_id && item.merged_into_id !== item.id) {
            void this.router.navigate(['/catalogue/items', item.merged_into_id], {
              replaceUrl: true,
            });
            return;
          }
          this.item.set(item);
          this.loadProvenance(item.id, generation);
        },
        error: (error) => {
          if (generation !== this.requestGeneration) return;
          if (this.api.isNotFound(error)) this.notFound.set(true);
          else this.error.set(this.api.errorMessage(error));
        },
      });
  }

  private loadProvenance(id: string, generation: number): void {
    this.provenanceRequest?.unsubscribe();
    this.provenanceLoading.set(true);
    this.provenanceError.set('');
    this.provenanceRequest = this.api
      .getProvenance(id)
      .pipe(
        finalize(() => {
          if (generation === this.requestGeneration) this.provenanceLoading.set(false);
        }),
      )
      .subscribe({
        next: (provenance) => {
          if (generation === this.requestGeneration) this.provenance.set(provenance);
        },
        error: () => {
          if (generation === this.requestGeneration) {
            this.provenanceError.set(
              $localize`:@@catalogueDetailProvenanceUnavailable:Provenance unavailable`,
            );
          }
        },
      });
  }
}
