import { HttpErrorResponse } from '@angular/common/http';
import {
  afterNextRender,
  Component,
  computed,
  inject,
  Injector,
  LOCALE_ID,
  OnDestroy,
  OnInit,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { map, Subscription } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { canAdministerSite } from '../core/catalogue-access';
import {
  AuthoringItemPage,
  AuthoringRecord,
  authoringDisplayName,
  CatalogueAuthoringKind,
  CatalogueAuthoringService,
} from '../core/catalogue-authoring.service';
import { InfoDisclosure } from '../ui/info-disclosure';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { CataloguePagination } from './catalogue-pagination';

const ARCHIVE_ROUTE = '/admin/catalogue-archive';

@Component({
  selector: 'app-catalogue-archive-page',
  imports: [FormsModule, RouterLink, DialogFocusDirective, CataloguePagination, InfoDisclosure],
  templateUrl: './catalogue-archive-page.html',
  styleUrl: './catalogue-archive-page.scss',
})
export class CatalogueArchivePage implements OnInit, OnDestroy {
  private readonly injector = inject(Injector);
  private readonly auth = inject(AuthService);
  private readonly api = inject(CatalogueAuthoringService);
  private readonly locale = inject(LOCALE_ID);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private routeRequest?: Subscription;
  private listRequest?: Subscription;
  private restoreRequest?: Subscription;
  private generation = 0;
  private restoreTrigger?: HTMLButtonElement;

  protected readonly isOwner = computed(() => canAdministerSite(this.auth.user()));
  protected readonly kind = signal<CatalogueAuthoringKind>('manufacturers');
  protected readonly records = signal<AuthoringRecord[]>([]);
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly pageSize = 24;
  protected readonly pageCount = computed(() =>
    Math.max(1, Math.ceil(this.total() / this.pageSize)),
  );
  protected readonly loading = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly restoring = signal(false);
  protected readonly restoreRecord = signal<AuthoringRecord | null>(null);
  protected readonly restoreError = signal('');
  protected readonly restoreConflict = signal(false);
  protected search = '';
  private appliedSearch = '';
  private returnUrl = ARCHIVE_ROUTE;

  ngOnInit(): void {
    if (!this.isOwner()) return;
    this.routeRequest = this.route.queryParamMap.subscribe((params) => {
      const kind = params.get('kind');
      this.kind.set(kind === 'items' || kind === 'series' ? kind : 'manufacturers');
      const page = Number(params.get('page') ?? '1');
      this.page.set(Number.isSafeInteger(page) && page > 0 ? page : 1);
      this.appliedSearch = (params.get('q') ?? '').trim().slice(0, 200);
      this.search = this.appliedSearch;
      this.returnUrl = this.router.serializeUrl(
        this.router.createUrlTree([ARCHIVE_ROUTE], {
          queryParams: {
            kind: this.kind(),
            q: this.appliedSearch || null,
            page: this.page() === 1 ? null : this.page(),
          },
        }),
      );
      this.notice.set('');
      this.restoreRequest?.unsubscribe();
      this.restoring.set(false);
      this.closeRestore();
      this.load();
    });
  }

  ngOnDestroy(): void {
    this.generation += 1;
    this.routeRequest?.unsubscribe();
    this.listRequest?.unsubscribe();
    this.restoreRequest?.unsubscribe();
  }

  protected recordName(record: AuthoringRecord): string {
    return authoringDisplayName(record, this.locale);
  }

  protected setKind(kind: CatalogueAuthoringKind): void {
    if (this.restoring() || kind === this.kind()) return;
    void this.router.navigate([ARCHIVE_ROUTE], { queryParams: { kind } });
  }

  protected clearSearch(): void {
    this.search = '';
    this.applySearch();
  }

  protected applySearch(): void {
    if (this.restoring()) return;
    const q = this.search.trim().slice(0, 200);
    this.search = q;
    if (q === this.appliedSearch && this.page() === 1) {
      this.load();
      return;
    }
    void this.router.navigate([ARCHIVE_ROUTE], {
      queryParams: { kind: this.kind(), q: q || null },
    });
  }

  protected goToPage(page: number): void {
    if (this.restoring() || page < 1 || page > this.pageCount() || page === this.page()) return;
    void this.router.navigate([ARCHIVE_ROUTE], {
      queryParams: {
        kind: this.kind(),
        q: this.appliedSearch || null,
        page: page === 1 ? null : page,
      },
    });
  }

  protected retry(): void {
    if (!this.restoring()) this.load();
  }

  protected hasSearch(): boolean {
    return this.appliedSearch.length > 0;
  }

  protected editorRoute(record: AuthoringRecord): string[] {
    return this.kind() === 'items' ? ['/catalogue/manage/items', record.id] : ['/catalogue/manage'];
  }

  protected editorQuery(record: AuthoringRecord): Record<string, string> {
    const returnUrl = this.returnUrl;
    return this.kind() === 'items'
      ? { edit: '1', return: returnUrl }
      : { kind: this.kind(), edit: record.id, return: returnUrl };
  }

  protected openRestore(record: AuthoringRecord, trigger: HTMLButtonElement): void {
    if (!this.isOwner() || this.restoring() || record.editorial_state !== 'archived') return;
    this.restoreTrigger = trigger;
    this.restoreRecord.set({ ...record });
    this.restoreError.set('');
    this.restoreConflict.set(false);
  }

  protected closeRestore(): void {
    if (this.restoring()) return;
    this.restoreRecord.set(null);
    const trigger = this.restoreTrigger;
    this.restoreTrigger = undefined;
    // Wait until Angular has removed inert from the record list.
    if (trigger) afterNextRender(() => trigger.focus(), { injector: this.injector });
    this.restoreError.set('');
    this.restoreConflict.set(false);
  }

  protected reloadAfterConflict(): void {
    this.closeRestore();
    this.load();
  }

  protected confirmRestore(): void {
    const record = this.restoreRecord();
    if (
      !this.isOwner() ||
      this.restoring() ||
      this.restoreConflict() ||
      record?.editorial_state !== 'archived'
    )
      return;
    const generation = this.generation;
    const kind = this.kind();
    this.restoring.set(true);
    this.restoreError.set('');
    this.restoreRequest = this.api.action(kind, record, 'publish').subscribe({
      next: (restored) => {
        if (generation !== this.generation) return;
        this.restoring.set(false);
        if (restored.editorial_state !== 'published' || restored.id !== record.id) {
          this.restoreError.set(
            $localize`:@@catalogueArchiveRestoreNotVerified:Could not confirm that this record was restored. Reload the archive before trying again.`,
          );
          this.restoreConflict.set(true);
          return;
        }
        this.closeRestore();
        this.notice.set($localize`:@@catalogueArchiveRestored:Record restored to the Catalogue.`);
        this.load();
      },
      error: (error: unknown) => {
        if (generation !== this.generation) return;
        this.restoring.set(false);
        this.restoreConflict.set(this.api.isConflict(error));
        this.restoreError.set(
          error instanceof HttpErrorResponse &&
            error.error?.detail?.code === 'CATALOGUE_PARENT_NOT_PUBLISHED'
            ? $localize`:@@catalogueArchiveParentsRequired:Restore the manufacturer first and, for a model in a series, restore that series too.`
            : this.api.errorMessage(error),
        );
      },
    });
  }

  private load(): void {
    if (!this.isOwner()) return;
    this.listRequest?.unsubscribe();
    const generation = ++this.generation;
    this.loading.set(true);
    this.error.set('');
    this.records.set([]);
    const kind = this.kind();
    const page = this.page();
    const request =
      kind === 'items'
        ? this.api.listItemsPage({
            editorialState: 'archived',
            q: this.appliedSearch,
            page,
            pageSize: this.pageSize,
          })
        : this.api.list(kind, this.appliedSearch).pipe(
            map((records): AuthoringItemPage => {
              const archived = records.filter((record) => record.editorial_state === 'archived');
              return {
                items: archived.slice((page - 1) * this.pageSize, page * this.pageSize),
                page,
                page_size: this.pageSize,
                total: archived.length,
              };
            }),
          );
    this.listRequest = request.subscribe({
      next: (result) => {
        if (generation !== this.generation) return;
        this.loading.set(false);
        this.total.set(result.total);
        const last = Math.max(1, Math.ceil(result.total / this.pageSize));
        if (page > last) {
          void this.router.navigate([ARCHIVE_ROUTE], {
            queryParams: { kind, q: this.appliedSearch || null, page: last === 1 ? null : last },
            replaceUrl: true,
          });
          return;
        }
        this.records.set(result.items.filter((record) => record.editorial_state === 'archived'));
      },
      error: (error: unknown) => {
        if (generation !== this.generation) return;
        this.loading.set(false);
        this.total.set(0);
        this.error.set(
          error instanceof HttpErrorResponse && error.status === 403
            ? $localize`:@@catalogueOwnerEditorRequired:Catalogue editing is available to the project administrator.`
            : $localize`:@@catalogueArchiveLoadError:Could not load the Catalogue archive. Try again.`,
        );
      },
    });
  }
}
