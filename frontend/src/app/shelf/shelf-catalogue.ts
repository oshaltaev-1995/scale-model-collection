import {
  Component,
  computed,
  effect,
  untracked,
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
import { injectPhoneLayout, pageForSize, PHONE_PAGE_SIZE } from '../ui/phone-layout';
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
  private readonly phone = injectPhoneLayout();
  private readonly pageSize = computed(() => (this.phone() ? PHONE_PAGE_SIZE : PAGE_SIZE));
  private request?: Subscription;
  protected readonly results = signal<CatalogueItemPage | null>(null);
  protected readonly failed = signal(false);
  protected query = {
    q: '',
    sort: 'catalogue' as ShelfFilters['sort'],
    page: 1,
    pageSize: this.pageSize(),
  };
  protected pages = 0;
  protected readonly formatCount = new Intl.NumberFormat(inject(LOCALE_ID)).format;

  constructor() {
    effect(() => {
      const size = this.pageSize();
      if (size === this.query.pageSize) return;
      const page = pageForSize(this.query.page, this.query.pageSize, size);
      untracked(() => this.load(page));
    });
  }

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
    this.query = { ...this.filters(), page, pageSize: this.pageSize() };
    this.request = this.api
      .listItems(this.query)
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: (result) => {
          this.pages = Math.ceil(result.total / this.query.pageSize);
          this.results.set(result);
        },
        error: () => this.failed.set(true),
      });
  }
}
