import {
  afterRenderEffect,
  Component,
  computed,
  ElementRef,
  inject,
  OnDestroy,
  OnInit,
  signal,
  viewChild,
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { catalogueShelfQuery } from './catalogue-shelf-query';
import {
  BehaviorSubject,
  catchError,
  combineLatest,
  EMPTY,
  forkJoin,
  Subscription,
  switchMap,
} from 'rxjs';

import {
  CatalogueManufacturer,
  CatalogueManufacturerGroup,
  CatalogueService,
} from '../core/catalogue.service';
import { ReleaseFeatures } from '../core/release-features';
import { injectCatalogueGrid } from './catalogue-grid';
import { CataloguePagination } from './catalogue-pagination';
import { CatalogueMark } from './catalogue-mark';
import { CatalogueBackLink } from './catalogue-back-link';
import { CatalogueSectionHeader } from './catalogue-section-header';

import { CatalogueEditLink } from './catalogue-edit-link';
import { CatalogueSectionActions } from './catalogue-section-actions';

import { CatalogueCount, CatalogueHoldings } from './catalogue-count';

@Component({
  providers: [CatalogueHoldings],
  selector: 'app-catalogue-manufacturer-group-page',
  imports: [
    CatalogueMark,
    CatalogueCount,
    CatalogueEditLink,
    CataloguePagination,
    CatalogueSectionActions,
    CatalogueBackLink,
    CatalogueSectionHeader,
    RouterLink,
  ],
  templateUrl: './manufacturer-group-page.html',
  styleUrl: './manufacturer-group-page.scss',
})
export class CatalogueManufacturerGroupPage implements OnInit, OnDestroy {
  protected readonly release = inject(ReleaseFeatures);
  private readonly api = inject(CatalogueService);
  private readonly route = inject(ActivatedRoute);
  protected readonly shelfQuery = catalogueShelfQuery(this.route);
  private readonly router = inject(Router);
  private readonly reload = new BehaviorSubject(0);
  private readonly heading = viewChild<ElementRef<HTMLHeadingElement>>('manufacturersHeading');
  private readonly paginationFocus = signal<{ page: number; key: string } | null>(null);
  private request?: Subscription;

  protected readonly groupKey = signal('');
  protected readonly group = signal<CatalogueManufacturerGroup | null>(null);
  protected readonly manufacturers = signal<CatalogueManufacturer[]>([]);
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  protected readonly page = signal(1);
  protected readonly total = signal(0);
  private readonly grid = injectCatalogueGrid(() => this.retry());
  protected readonly pageCount = computed(() =>
    Math.max(1, Math.ceil(this.total() / this.grid.pageSize())),
  );
  protected readonly selectedCollection = signal<string | null>(null);
  private readonly returnQuery = signal<Record<string, string[]>>({});

  constructor() {
    afterRenderEffect(() => {
      const request = this.paginationFocus();
      if (
        !request ||
        this.loading() ||
        this.error() ||
        this.page() !== request.page ||
        this.groupKey() !== request.key
      )
        return;
      const heading = this.heading()?.nativeElement;
      if (!heading) return;
      this.paginationFocus.set(null);
      heading.focus({ preventScroll: true });
      heading.scrollIntoView?.({ block: 'start', behavior: 'auto' });
    });
  }

  ngOnInit(): void {
    this.request = combineLatest([this.route.data, this.route.queryParamMap, this.reload])
      .pipe(
        switchMap(([data, query]) => {
          const key = String(data['sectionKey'] ?? '');
          const requestedPage = this.validPage(query.get('page'));
          const focus = this.paginationFocus();
          if (!focus || focus.key !== key || focus.page !== requestedPage)
            this.paginationFocus.set(null);
          this.groupKey.set(key);
          this.selectedCollection.set(
            this.release.personalCollectionsEnabled ? query.get('addToCollection') : null,
          );
          this.returnQuery.set(
            Object.fromEntries(
              query.keys
                .filter(
                  (key) =>
                    this.release.personalCollectionsEnabled ||
                    !['addToCollection', 'ownership'].includes(key),
                )
                .map((key) => [key, query.getAll(key)]),
            ),
          );
          this.loading.set(true);
          this.error.set('');
          return forkJoin({
            groups: this.api.listManufacturerGroups(),
            manufacturers: this.api.listGroupManufacturers(
              key,
              requestedPage,
              this.grid.pageSize(),
            ),
          }).pipe(
            catchError((error: unknown) => {
              this.error.set(this.api.errorMessage(error));
              this.loading.set(false);
              return EMPTY;
            }),
          );
        }),
      )
      .subscribe(({ groups, manufacturers }) => {
        const group = groups.items.find((row) => row.key === this.groupKey());
        this.group.set(group ?? null);
        this.manufacturers.set(group ? manufacturers.items : []);
        this.page.set(manufacturers.page);
        this.total.set(group ? manufacturers.total : 0);
        if (!group)
          this.error.set(
            $localize`:@@catalogueManufacturerGroupUnavailable:This catalogue group is unavailable.`,
          );
        this.loading.set(false);
      });
  }

  ngOnDestroy(): void {
    this.request?.unsubscribe();
  }

  protected retry(): void {
    this.reload.next(this.reload.value + 1);
  }

  protected manufacturerName(manufacturer: CatalogueManufacturer): string {
    return manufacturer.navigation_label || manufacturer.display_name || manufacturer.name;
  }

  protected creationReturnUrl(): string {
    return this.router.serializeUrl(
      this.router.createUrlTree(['/catalogue/sections', this.groupKey()], {
        queryParams: this.returnQuery(),
      }),
    );
  }

  protected goToPage(page: number): void {
    if (page < 1 || page > this.pageCount() || page === this.page()) return;
    const request = { page, key: this.groupKey() };
    this.paginationFocus.set(request);
    void this.router
      .navigate([], {
        relativeTo: this.route,
        queryParams: { page: page === 1 ? null : page },
        queryParamsHandling: 'merge',
      })
      .then(
        (navigated) => {
          if (!navigated && this.paginationFocus() === request) this.paginationFocus.set(null);
        },
        () => {
          if (this.paginationFocus() === request) this.paginationFocus.set(null);
        },
      );
  }

  private validPage(value: string | null): number {
    const page = Number(value);
    return Number.isSafeInteger(page) && page > 0 ? page : 1;
  }
}
