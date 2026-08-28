import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import {
  CollectionService,
  CollectionSummary,
  PersonalSearchResult,
  actualDefaultCollection,
} from '../core/collection.service';

@Component({
  imports: [FormsModule, RouterLink],
  selector: 'app-home-page',
  styleUrl: './home-page.scss',
  templateUrl: './home-page.html',
})
export class HomePage implements OnInit {
  private readonly api = inject(CollectionService);
  protected readonly collections = signal<CollectionSummary[]>([]);
  protected readonly results = signal<PersonalSearchResult[]>([]);
  protected readonly error = signal('');
  protected query = '';

  ngOnInit(): void {
    this.api.listCollections().subscribe({
      next: (rows) => {
        this.collections.set(rows);
        if (!actualDefaultCollection(rows)) {
          this.error.set(
            $localize`:@@defaultCollectionInvariantError:No valid default collection is configured. Collection targets are unavailable until this is corrected.`,
          );
        }
      },
      error: () => this.error.set($localize`:@@dailyCollectionsError:Could not load collections.`),
    });
    this.search();
  }

  protected search(): void {
    this.api.personalSearch({ q: this.query, page_size: 12 }).subscribe({
      next: (page) => this.results.set(page.items),
      error: () => this.error.set($localize`:@@personalSearchError:Could not search your items.`),
    });
  }

  protected defaultCollection(): CollectionSummary | undefined {
    return actualDefaultCollection(this.collections());
  }

  protected context(result: PersonalSearchResult): string {
    if (result.archived_at) return $localize`:@@archiveTab:Archive`;
    if (result.lifecycle_status !== 'owned') return $localize`:@@formerItems:Former Items`;
    if (result.holding_role === 'duplicate') return $localize`:@@duplicates:Duplicates`;
    return $localize`:@@currentCollection:Collection`;
  }
}
