import {
  AfterViewInit,
  Component,
  ElementRef,
  inject,
  LOCALE_ID,
  OnDestroy,
  OnInit,
  signal,
  ViewChild,
  computed,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { finalize, Subscription } from 'rxjs';

import { AccountApiService } from '../account/account-api.service';
import { AuthService } from '../core/auth.service';
import { CatalogueService } from '../core/catalogue.service';
import {
  authoringDisplayName,
  AuthoringInput,
  AuthoringRecord,
  CatalogueAuthoringService,
} from '../core/catalogue-authoring.service';
import { SearchablePicker, SearchablePickerOption } from '../ui/searchable-picker';
import { CatalogueLogoPage } from './catalogue-logo-page';

type EditorKind = 'manufacturers' | 'series';

@Component({
  imports: [FormsModule, RouterLink, SearchablePicker, CatalogueLogoPage],
  selector: 'app-catalogue-manage-page',
  styleUrl: './catalogue-manage-page.scss',
  templateUrl: './catalogue-manage-page.html',
})
export class CatalogueManagePage implements OnInit, AfterViewInit, OnDestroy {
  @ViewChild('editorHeading') private editorHeading?: ElementRef<HTMLElement>;
  private readonly api = inject(CatalogueAuthoringService);
  private readonly catalogue = inject(CatalogueService);
  private readonly account = inject(AccountApiService);
  private readonly auth = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly locale = inject(LOCALE_ID);
  private readonly subscriptions = new Subscription();
  private recordRequest?: Subscription;
  private exportRequest?: Subscription;
  private focusTimer?: ReturnType<typeof setTimeout>;
  private generation = 0;
  private routeIdentity = '';
  private editId = '';
  private creationManufacturer = '';
  private profileLoaded = false;
  protected readonly logoGroup = signal<'deagostini' | 'nash-avtoprom' | null>(null);
  private groupLoadVersion = 0;
  protected readonly isOwner = computed(() => Boolean(this.auth.user()?.is_owner_admin));
  protected readonly kind = signal<EditorKind>('manufacturers');
  protected readonly selected = signal<AuthoringRecord | null>(null);
  protected readonly manufacturers = signal<AuthoringRecord[]>([]);
  protected readonly loading = signal(true);
  protected readonly loadFailed = signal(false);
  protected readonly saving = signal(false);
  protected readonly logoBusy = signal(false);
  protected readonly groupLogoBusy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly conflict = signal(false);
  protected readonly exportParts = signal<number[]>([]);
  protected readonly accountName = signal('');
  protected returnUrl = '/catalogue';
  protected name = '';
  protected displayNameEn = '';
  protected displayNameRu = '';
  protected descriptionEn = '';
  protected descriptionRu = '';
  protected manufacturerId = '';
  protected officialWebsiteUrl = '';
  protected displayOrder = 0;
  protected showEmptyManufacturer = false;
  protected releaseState: 'ongoing' | 'completed' | 'unknown' = 'unknown';
  protected catalogueCompleteness: 'complete' | 'incomplete' | 'unknown' = 'unknown';
  protected expectedItemCount: number | null = null;
  protected compositionSourceUrl = '';
  protected compositionSourceNote = '';
  protected releaseStart = '';
  protected releaseEnd = '';
  protected releaseDatePrecision: 'exact_day' | 'year' | 'unknown' = 'unknown';

  ngOnInit(): void {
    if (!this.isOwner()) {
      this.loading.set(false);
      return;
    }
    this.subscriptions.add(this.route.queryParamMap.subscribe((params) => this.applyRoute(params)));
  }

  ngAfterViewInit(): void {
    this.focusHeading();
  }

  ngOnDestroy(): void {
    this.generation += 1;
    this.subscriptions.unsubscribe();
    this.recordRequest?.unsubscribe();
    this.exportRequest?.unsubscribe();
    if (this.focusTimer) clearTimeout(this.focusTimer);
  }

  private applyRoute(params: ParamMap): void {
    const kind = params.get('kind');
    const id = params.get('edit');
    const create = params.get('create') === '1';
    this.returnUrl = this.safeReturn(params.get('return'));
    if (kind === 'items' && (id || create)) {
      const maker = params.get('maker') ?? '';
      void this.router.navigate(['/catalogue/manage/items', id || 'new'], {
        replaceUrl: true,
        queryParams: {
          return: this.returnUrl,
          manufacturer:
            params.get('manufacturer') ||
            (maker.startsWith('manufacturer:') ? maker.slice(13) : null),
          series: params.get('series'),
          group: params.get('group') || (maker.startsWith('group:') ? maker.slice(6) : null),
          candidate: params.get('candidate'),
          history: params.get('history'),
          edit: id ? '1' : null,
        },
      });
      return;
    }
    if ((kind !== 'manufacturers' && kind !== 'series') || (!id && !create)) {
      void this.router.navigate(['/catalogue'], { replaceUrl: true });
      return;
    }
    this.editId = id || '';
    const group = params.get('logoGroup');
    this.logoGroup.set(null);
    const groupVersion = ++this.groupLoadVersion;
    if (kind === 'manufacturers' && id && (group === 'deagostini' || group === 'nash-avtoprom')) {
      const targetId = id;
      this.subscriptions.add(
        this.catalogue.listManufacturerGroups().subscribe({
          next: (page) => {
            if (
              groupVersion === this.groupLoadVersion &&
              this.editId === targetId &&
              page.items.some(
                (entry) => entry.key === group && entry.landing_manufacturer_id === targetId,
              )
            )
              this.logoGroup.set(group);
          },
          error: () => {
            /* The manufacturer editor remains available without optional group artwork. */
          },
        }),
      );
    }
    if (!this.profileLoaded) {
      this.profileLoaded = true;
      this.subscriptions.add(
        this.account.profile().subscribe({
          next: (profile) => this.accountName.set(profile.account_name?.trim() || ''),
          error: () => {
            /* An optional author prefill must not block editing. */
          },
        }),
      );
    }
    const identity = `${kind}:${id || 'new'}`;
    if (identity === this.routeIdentity) return;
    this.generation += 1;
    this.routeIdentity = identity;
    this.kind.set(kind);
    this.editId = id || '';
    this.creationManufacturer = params.get('manufacturer') || '';
    this.resetForm();
    if (kind === 'series') this.loadManufacturers();
    if (id) this.loadRecord(id);
    else this.loading.set(false);
    this.focusHeading();
  }

  protected editorTitle(): string {
    const record = this.selected();
    const recordName = record && authoringDisplayName(record, this.locale);
    if (this.kind() === 'manufacturers') {
      return recordName
        ? $localize`:@@catalogueEditManufacturerTitle:Edit manufacturer: ${recordName}:RECORD_NAME:`
        : $localize`:@@catalogueNewManufacturerTitle:New manufacturer`;
    }
    return recordName
      ? $localize`:@@catalogueEditSeriesTitle:Edit series: ${recordName}:RECORD_NAME:`
      : $localize`:@@catalogueNewSeriesTitle:New series`;
  }

  protected canSave(): boolean {
    return Boolean(
      this.isOwner() &&
      !this.loading() &&
      !this.loadFailed() &&
      !this.saving() &&
      !this.logoBusy() &&
      !this.groupLogoBusy() &&
      this.selected()?.editorial_state !== 'deleted' &&
      this.name.trim() &&
      (this.kind() === 'manufacturers' || this.manufacturerId),
    );
  }

  protected saveDisabledReason(): string {
    if (this.saving()) return $localize`:@@catalogueSaveInProgress:Saving changes…`;
    if (this.logoBusy() || this.groupLogoBusy())
      return $localize`:@@catalogueFinishLogoFirst:Finish the current logo upload before changing this record.`;
    if (!this.name.trim() && this.kind() === 'series' && !this.manufacturerId)
      return $localize`:@@catalogueSaveNameAndManufacturerRequired:Enter a canonical name and choose a manufacturer / publisher to enable saving.`;
    if (!this.name.trim())
      return $localize`:@@catalogueSaveNameRequired:Enter a canonical name to enable saving.`;
    if (this.kind() === 'series' && !this.manufacturerId)
      return $localize`:@@catalogueSaveManufacturerRequired:Choose a manufacturer / publisher to enable saving.`;
    return '';
  }

  protected save(addNext = false): void {
    if (!this.canSave()) return;
    const generation = this.generation;
    const selected = this.selected();
    this.saving.set(true);
    this.error.set('');
    this.notice.set('');
    this.conflict.set(false);
    const operation = selected
      ? this.api.update(this.kind(), selected, this.input())
      : this.api.create(this.kind(), this.input());
    this.subscriptions.add(
      operation
        .pipe(
          finalize(() => {
            if (generation === this.generation) this.saving.set(false);
          }),
        )
        .subscribe({
          next: (record) => {
            if (generation !== this.generation) return;
            if (addNext) {
              this.creationManufacturer = this.manufacturerId;
              this.routeIdentity = `${this.kind()}:new`;
              this.editId = '';
              this.resetForm();
              void this.router.navigate([], {
                relativeTo: this.route,
                replaceUrl: true,
                queryParams: {
                  kind: this.kind(),
                  create: '1',
                  edit: null,
                  manufacturer: this.creationManufacturer || null,
                  return: this.returnUrl,
                },
              });
            } else {
              this.populate(record);
              if (!selected) {
                this.routeIdentity = `${this.kind()}:${record.id}`;
                this.editId = record.id;
                void this.router.navigate([], {
                  relativeTo: this.route,
                  replaceUrl: true,
                  queryParams: {
                    kind: this.kind(),
                    edit: record.id,
                    create: null,
                    return: this.returnUrl,
                    logoGroup: this.logoGroup(),
                  },
                });
              }
            }
            this.notice.set($localize`:@@catalogueAuthoringSaved:Catalogue record saved.`);
          },
          error: (error) => {
            if (generation === this.generation) this.showError(error);
          },
        }),
    );
  }

  protected lifecycle(action: 'publish' | 'archive'): void {
    const record = this.selected();
    if (
      !this.isOwner() ||
      !record ||
      this.saving() ||
      this.logoBusy() ||
      this.groupLogoBusy() ||
      record.editorial_state === 'deleted'
    )
      return;
    if (
      action === 'archive' &&
      !globalThis.confirm(
        $localize`:@@catalogueArchiveConfirm:Archive ${record.name}:RECORD_NAME:?`,
      )
    )
      return;
    const generation = this.generation;
    this.saving.set(true);
    this.error.set('');
    this.conflict.set(false);
    this.subscriptions.add(
      this.api
        .action(this.kind(), record, action)
        .pipe(
          finalize(() => {
            if (generation === this.generation) this.saving.set(false);
          }),
        )
        .subscribe({
          next: (result) => {
            if (generation !== this.generation) return;
            this.populate(result);
            this.notice.set(
              action === 'publish'
                ? $localize`:@@cataloguePublishedNotice:Record published.`
                : $localize`:@@catalogueArchivedNotice:Record archived.`,
            );
          },
          error: (error) => {
            if (generation === this.generation) this.showError(error);
          },
        }),
    );
  }

  protected reloadConflict(): void {
    if (this.editId) this.loadRecord(this.editId);
  }
  protected manufacturerOptions(): SearchablePickerOption[] {
    return this.manufacturers()
      .filter((row) => row.editorial_state !== 'archived' && row.editorial_state !== 'deleted')
      .map((row) => ({ value: row.id, label: authoringDisplayName(row, this.locale) }));
  }
  protected publicRecordPath(record: AuthoringRecord): string[] {
    return ['/catalogue', this.kind(), record.id];
  }
  protected logoTarget(record: AuthoringRecord): { kind: 'manufacturer' | 'series'; key: string } {
    return { kind: this.kind() === 'series' ? 'series' : 'manufacturer', key: record.id };
  }
  protected statusLabel(status: AuthoringRecord['editorial_state']): string {
    return {
      archived: $localize`:@@catalogueStatusArchived:Archived`,
      deleted: $localize`:@@catalogueStatusDeleted:Deleted`,
      draft: $localize`:@@catalogueStatusDraft:Draft`,
      published: $localize`:@@catalogueStatusPublished:Published`,
    }[status];
  }
  protected exportUrl(record: AuthoringRecord, part = 1): string {
    return this.api.materialsExportUrl(
      this.kind() === 'series' ? 'series' : 'manufacturer',
      record.id,
      part,
    );
  }

  private loadRecord(id: string): void {
    this.recordRequest?.unsubscribe();
    this.loading.set(true);
    this.loadFailed.set(false);
    this.error.set('');
    const generation = this.generation;
    this.recordRequest = this.api
      .get(this.kind(), id)
      .pipe(
        finalize(() => {
          if (generation === this.generation) this.loading.set(false);
        }),
      )
      .subscribe({
        next: (record) => {
          if (generation === this.generation) this.populate(record);
        },
        error: (error) => {
          if (generation === this.generation) {
            this.loadFailed.set(true);
            this.showError(error);
          }
        },
      });
  }
  private loadManufacturers(): void {
    const generation = this.generation;
    this.subscriptions.add(
      this.api.list('manufacturers').subscribe({
        next: (records) => {
          if (generation === this.generation) this.manufacturers.set(records);
        },
        error: (error) => {
          if (generation === this.generation) this.showError(error);
        },
      }),
    );
  }
  private populate(record: AuthoringRecord): void {
    this.selected.set(record);
    this.name = record.name;
    this.displayNameEn = record.display_name_en ?? '';
    this.displayNameRu = record.display_name_ru ?? '';
    this.descriptionEn = record.description_en ?? '';
    this.descriptionRu = record.description_ru ?? '';
    this.manufacturerId = record.manufacturer_id ?? '';
    this.officialWebsiteUrl = record.official_website_url ?? '';
    this.displayOrder = record.display_order ?? 0;
    this.showEmptyManufacturer = record.is_catalogue_placeholder ?? false;
    this.releaseState = record.release_state ?? 'unknown';
    this.catalogueCompleteness = record.catalogue_completeness ?? 'unknown';
    this.expectedItemCount = record.expected_item_count ?? null;
    this.compositionSourceUrl = record.composition_source_url ?? '';
    this.compositionSourceNote = record.composition_source_note ?? '';
    this.releaseStart = record.release_start ?? '';
    this.releaseEnd = record.release_end ?? '';
    this.releaseDatePrecision = record.release_date_precision ?? 'unknown';
    this.conflict.set(false);
    this.exportRequest?.unsubscribe();
    this.exportRequest = this.api
      .materialsExportPlan(this.kind() === 'series' ? 'series' : 'manufacturer', record.id)
      .subscribe({
        next: (plan) =>
          this.exportParts.set(Array.from({ length: plan.part_count }, (_, index) => index + 1)),
        error: () => this.exportParts.set([]),
      });
  }
  private resetForm(): void {
    this.recordRequest?.unsubscribe();
    this.exportRequest?.unsubscribe();
    this.selected.set(null);
    this.name = '';
    this.displayNameEn = '';
    this.displayNameRu = '';
    this.descriptionEn = '';
    this.descriptionRu = '';
    this.manufacturerId = this.creationManufacturer;
    this.officialWebsiteUrl = '';
    this.displayOrder = 0;
    this.showEmptyManufacturer = false;
    this.releaseState = 'unknown';
    this.catalogueCompleteness = 'unknown';
    this.expectedItemCount = null;
    this.compositionSourceUrl = '';
    this.compositionSourceNote = '';
    this.releaseStart = '';
    this.releaseEnd = '';
    this.releaseDatePrecision = 'unknown';
    this.exportParts.set([]);
    this.error.set('');
    this.notice.set('');
    this.conflict.set(false);
    this.loadFailed.set(false);
    this.logoBusy.set(false);
    this.groupLogoBusy.set(false);
    this.saving.set(false);
  }
  private input(): AuthoringInput {
    return {
      name: this.name.trim(),
      display_name_en: this.displayNameEn.trim() || null,
      display_name_ru: this.displayNameRu.trim() || null,
      description_en: this.descriptionEn.trim() || null,
      description_ru: this.descriptionRu.trim() || null,
      manufacturer_id: this.manufacturerId || null,
      official_website_url: this.officialWebsiteUrl.trim() || null,
      display_order: this.displayOrder,
      is_catalogue_placeholder: this.showEmptyManufacturer,
      release_state: this.releaseState,
      catalogue_completeness: this.catalogueCompleteness,
      expected_item_count: this.expectedItemCount,
      composition_source_url: this.compositionSourceUrl.trim() || null,
      composition_source_note: this.compositionSourceNote.trim() || null,
      release_start: this.releaseStart || null,
      release_end: this.releaseEnd || null,
      release_date_precision: this.releaseDatePrecision,
    };
  }
  private showError(error: unknown): void {
    this.error.set(this.api.errorMessage(error));
    this.conflict.set(this.api.isConflict(error));
  }
  private safeReturn(value: string | null): string {
    return value?.startsWith('/catalogue') && !value.startsWith('//') && !/[\\\r\n]/.test(value)
      ? value
      : '/catalogue';
  }
  private focusHeading(): void {
    if (this.focusTimer) clearTimeout(this.focusTimer);
    this.focusTimer = setTimeout(() =>
      this.editorHeading?.nativeElement.focus({ preventScroll: true }),
    );
  }
}
