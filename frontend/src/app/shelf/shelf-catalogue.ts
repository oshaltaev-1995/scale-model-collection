import {
  Component,
  DestroyRef,
  ElementRef,
  inject,
  LOCALE_ID,
  input,
  OnChanges,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subscription } from 'rxjs';
import { CatalogueCard } from '../catalogue/catalogue-card';
import { CataloguePagination } from '../catalogue/catalogue-pagination';
import { CatalogueItemPage, CatalogueService } from '../core/catalogue.service';
import type { ShelfFilters } from '../core/collection.service';

const PAGE_SIZE = 24;

@Component({
  selector: 'app-shelf-catalogue',
  imports: [CatalogueCard, CataloguePagination],
  templateUrl: './shelf-catalogue.html',
  styleUrl: './shelf-catalogue.scss',
})
export class ShelfCatalogue implements OnChanges {
  readonly filters = input.required<Pick<ShelfFilters, 'q' | 'sort'>>();
  readonly cleared = output<void>();
  readonly collectionChanged = output<void>();
  private readonly api = inject(CatalogueService);
  private readonly destroy = inject(DestroyRef);
  private readonly title = viewChild.required<ElementRef<HTMLElement>>('title');
  private request?: Subscription;
  protected readonly results = signal<CatalogueItemPage | null>(null);
  protected readonly failed = signal(false);
  protected query = {
    q: '',
    sort: 'catalogue' as ShelfFilters['sort'],
    page: 1,
    pageSize: PAGE_SIZE,
  };
  protected pages = 0;
  protected readonly formatCount = new Intl.NumberFormat(inject(LOCALE_ID)).format;

  ngOnChanges() {
    this.load(1);
  }

  protected go(page: number) {
    this.load(page);
    const heading = this.title().nativeElement;
    heading.focus({ preventScroll: true });
    heading.scrollIntoView({ block: 'start' });
  }

  protected load(page: number) {
    this.request?.unsubscribe();
    this.results.set(null);
    this.failed.set(false);
    this.query = { ...this.filters(), page, pageSize: PAGE_SIZE };
    this.request = this.api
      .listItems(this.query)
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: (result) => {
          this.pages = Math.ceil(result.total / PAGE_SIZE);
          this.results.set(result);
        },
        error: () => this.failed.set(true),
      });
  }
}
