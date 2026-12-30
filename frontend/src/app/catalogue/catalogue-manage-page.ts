import {
  AfterViewInit,
  HostListener,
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
import { NgTemplateOutlet } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { finalize, Subscription } from 'rxjs';

import { AccountApiService } from '../account/account-api.service';
import { CatalogueEditorFeedback } from './catalogue-editor-feedback';
import { ConfirmAction } from '../ui/confirm-action';
import { AuthService } from '../core/auth.service';
import { canAdministerSite } from '../core/catalogue-access';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { CatalogueService } from '../core/catalogue.service';
import {
  authoringDisplayName,
  AuthoringInput,
  AuthoringRecord,
  CatalogueAuthoringService,
} from '../core/catalogue-authoring.service';
import { SearchablePicker, SearchablePickerOption } from '../ui/searchable-picker';
import { InfoDisclosure } from '../ui/info-disclosure';
import {
  catalogueEditorDestination,
  catalogueEditorReturnTree,
  EditorLeaveState,
  EditorUnsavedChangesDialog,
  safeCatalogueEditorReturn,
} from '../ui/editor-unsaved-changes';
import { CatalogueLocalizedLogos } from './catalogue-localized-logos';

type EditorKind = 'manufacturers' | 'series';

@Component({
  imports: [
    FormsModule,
    NgTemplateOutlet,
    ConfirmAction,
    CatalogueEditorFeedback,
    RouterLink,
    SearchablePicker,
    InfoDisclosure,
    CatalogueLocalizedLogos,
    EditorUnsavedChangesDialog,
  ],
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
  protected readonly ru = this.locale.startsWith('ru');
  private readonly subscriptions = new Subscription();
  private recordRequest?: Subscription;
  private focusTimer?: ReturnType<typeof setTimeout>;
  private generation = 0;
  private routeIdentity = '';
  private editId = '';
  private creationManufacturer = '';
  private formBaseline: string | null = null;
  protected readonly leaveState = new EditorLeaveState();
  protected readonly localeNavigation = inject(PendingLocaleNavigationService);
  private readonly localeGuard = this.localeNavigation.register(() => this.canDeactivate());
  private profileLoaded = false;
  protected readonly logoGroup = signal<'deagostini' | 'nash-avtoprom' | null>(null);
  protected readonly logoTargetLoading = signal(false);
  protected readonly logoTargetFailed = signal(false);
  private groupLoadVersion = 0;
  protected readonly isOwner = computed(() => canAdministerSite(this.auth.user()));
  protected readonly kind = signal<EditorKind>('manufacturers');
  protected readonly selected = signal<AuthoringRecord | null>(null);
  protected readonly manufacturers = signal<AuthoringRecord[]>([]);
  protected readonly loading = signal(true);
  protected readonly loadFailed = signal(false);
  protected readonly saving = signal(false);
  protected readonly confirmingArchive = signal(false);
  protected readonly logoBusy = signal(false);
  protected readonly logoDirty = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly conflict = signal(false);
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
    this.localeGuard.destroy();
    this.leaveState.destroy();
    this.generation += 1;
    this.subscriptions.unsubscribe();
    this.recordRequest?.unsubscribe();
    if (this.focusTimer) clearTimeout(this.focusTimer);
  }

  protected returnTree() {
    return catalogueEditorReturnTree(this.returnUrl);
  }

  canDeactivate(nextUrl?: string): boolean | Promise<boolean> {
    const next = catalogueEditorDestination(nextUrl);
    if (next?.pathname === '/catalogue/manage') {
      const kind = next.searchParams.get('kind');
      const id = next.searchParams.get('edit');
      const identity = `${kind}:${id || 'new'}${id ? '' : `:${next.searchParams.get('manufacturer') || ''}`}`;
      if (identity === this.routeIdentity) return true;
    }
    return this.leaveState.request(this.hasPendingChanges());
  }

  @HostListener('window:beforeunload', ['$event'])
  protected beforeUnload(event: BeforeUnloadEvent): void {
    if (this.localeGuard.consumeApprovedUnload()) return;
    if (!this.hasPendingChanges()) return;
    event.preventDefault();
    event.returnValue = '';
  }

  protected hasPendingChanges(): boolean {
    return Boolean(
      this.isOwner() &&
      (this.saving() || this.logoBusy() || this.logoDirty() || this.metadataDirty()),
    );
  }

  protected metadataDirty(): boolean {
    return this.formBaseline !== null && this.formSnapshot() !== this.formBaseline;
  }

  private formSnapshot(): string {
    return JSON.stringify([
      this.name,
      this.displayNameEn,
      this.displayNameRu,
      this.descriptionEn,
      this.descriptionRu,
      this.manufacturerId,
      this.officialWebsiteUrl,
      this.displayOrder,
      this.showEmptyManufacturer,
      this.releaseState,
      this.catalogueCompleteness,
      this.expectedItemCount,
      this.compositionSourceUrl,
      this.compositionSourceNote,
      this.releaseStart,
      this.releaseEnd,
      this.releaseDatePrecision,
    ]);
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
    const identity = `${kind}:${id || 'new'}${id ? '' : `:${params.get('manufacturer') || ''}`}`;
    if (identity === this.routeIdentity) return;
    this.editId = id || '';
    this.groupLoadVersion += 1;
    this.logoGroup.set(null);
    this.logoTargetLoading.set(false);
    this.logoTargetFailed.set(false);
    if (kind === 'manufacturers' && id) this.resolveLogoTarget(id);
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
      this.selected()?.editorial_state !== 'deleted' &&
      this.name.trim() &&
      (this.kind() === 'manufacturers' || this.manufacturerId),
    );
  }

  protected saveDisabledReason(): string {
    if (this.saving()) return $localize`:@@catalogueSaveInProgress:Saving changes…`;
    if (this.logoBusy())
      return $localize`:@@catalogueFinishLogoFirst:Finish the current logo upload before changing this record.`;
    if (!this.name.trim() && this.kind() === 'series' && !this.manufacturerId)
      return $localize`:@@catalogueSaveNameAndManufacturerRequired:Enter the original name and choose a manufacturer / publisher.`;
    if (!this.name.trim()) return $localize`:@@catalogueSaveNameRequired:Enter the original name.`;
    if (this.kind() === 'series' && !this.manufacturerId)
      return $localize`:@@catalogueSaveManufacturerRequired:Choose a manufacturer / publisher.`;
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
            this.saving.set(false);
            this.populate(record);
            if (addNext) {
              const decision = this.leaveState.request(this.logoDirty() || this.logoBusy());
              const proceed = () => {
                if (generation !== this.generation || this.logoBusy()) return;
                this.creationManufacturer = this.manufacturerId;
                this.routeIdentity = `${this.kind()}:new:${this.creationManufacturer}`;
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
              };
              if (decision === true) proceed();
              else if (decision !== false)
                void decision.then((leave) => {
                  if (leave) proceed();
                });
            } else if (!selected) {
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
            this.notice.set($localize`:@@catalogueAuthoringSaved:Catalogue record saved.`);
          },
          error: (error) => {
            if (generation === this.generation) this.showError(error);
          },
        }),
    );
  }

  protected lifecycle(action: 'publish' | 'archive', discardLogoDraft = false): void {
    const record = this.selected();
    if (
      !this.isOwner() ||
      !record ||
      this.saving() ||
      this.logoBusy() ||
      record.editorial_state === 'deleted'
    )
      return;
    if (action === 'archive' && this.logoDirty() && !discardLogoDraft) {
      const generation = this.generation;
      const decision = this.leaveState.request(true);
      if (decision !== true && decision !== false)
        void decision.then((leave) => {
          if (leave && generation === this.generation) this.lifecycle(action, true);
        });
      return;
    }
    if (action === 'archive' && !this.confirmingArchive()) {
      this.error.set('');
      this.conflict.set(false);
      this.confirmingArchive.set(true);
      return;
    }
    const generation = this.generation;
    this.saving.set(true);
    this.error.set('');
    this.notice.set('');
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
            this.confirmingArchive.set(false);
            if (this.metadataDirty()) this.selected.set(result);
            else this.populate(result);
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

  protected archiveSubject(record: AuthoringRecord): string {
    return authoringDisplayName(record, this.locale);
  }

  protected reloadConflict(): void {
    this.confirmingArchive.set(false);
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
  protected retryLogoTarget(): void {
    if (this.isOwner() && this.editId && !this.logoBusy()) this.resolveLogoTarget(this.editId);
  }
  private resolveLogoTarget(targetId: string): void {
    const groupVersion = ++this.groupLoadVersion;
    this.logoTargetLoading.set(true);
    this.logoTargetFailed.set(false);
    this.subscriptions.add(
      this.catalogue.listManufacturerGroups().subscribe({
        next: (page) => {
          if (groupVersion !== this.groupLoadVersion || this.editId !== targetId) return;
          const group = page.items.find(
            (entry) =>
              (entry.key === 'deagostini' || entry.key === 'nash-avtoprom') &&
              entry.landing_manufacturer_id === targetId,
          );
          this.logoGroup.set(
            group?.key === 'deagostini' || group?.key === 'nash-avtoprom' ? group.key : null,
          );
          this.logoTargetLoading.set(false);
        },
        error: () => {
          if (groupVersion !== this.groupLoadVersion) return;
          this.logoTargetLoading.set(false);
          this.logoTargetFailed.set(true);
        },
      }),
    );
  }
  protected logoTarget(record: AuthoringRecord | null): {
    kind: 'manufacturer' | 'series' | 'manufacturer_group';
    key: string;
  } {
    const group = this.logoGroup();
    return group
      ? { kind: 'manufacturer_group', key: group }
      : { kind: this.kind() === 'series' ? 'series' : 'manufacturer', key: record?.id ?? '' };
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
    this.formBaseline = this.formSnapshot();
    this.conflict.set(false);
  }
  private resetForm(): void {
    this.recordRequest?.unsubscribe();
    this.selected.set(null);
    this.confirmingArchive.set(false);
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
    this.error.set('');
    this.notice.set('');
    this.conflict.set(false);
    this.loadFailed.set(false);
    this.logoBusy.set(false);
    this.saving.set(false);
    this.logoDirty.set(false);
    this.formBaseline = this.formSnapshot();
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
    return safeCatalogueEditorReturn(value);
  }
  private focusHeading(): void {
    if (this.focusTimer) clearTimeout(this.focusTimer);
    this.focusTimer = setTimeout(() =>
      this.editorHeading?.nativeElement.focus({ preventScroll: true }),
    );
  }
}
