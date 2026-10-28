import { CommonModule } from '@angular/common';
import {
  Component,
  DestroyRef,
  ElementRef,
  OnDestroy,
  OnInit,
  ViewChild,
  computed,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  Subject,
  catchError,
  debounceTime,
  distinctUntilChanged,
  finalize,
  firstValueFrom,
  of,
  switchMap,
} from 'rxjs';

import {
  CatalogueLogoHistoryItem,
  CatalogueLogoOperation,
  CatalogueLogoRightsBasis,
  CatalogueLogoService,
  CatalogueLogoTarget,
  CatalogueLogoTargetDetail,
  CatalogueLogoTargetKind,
  CatalogueLogoTargetSearch,
  CatalogueLogoUploadIntent,
} from '../core/catalogue-logo.service';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { InfoDisclosure } from '../ui/info-disclosure';
import { SearchablePicker, SearchablePickerOption } from '../ui/searchable-picker';

type SupportedMediaType = 'image/jpeg' | 'image/png' | 'image/webp';

@Component({
  imports: [
    CommonModule,
    DialogFocusDirective,
    FormsModule,
    InfoDisclosure,
    RouterLink,
    SearchablePicker,
  ],
  selector: 'app-catalogue-logo-page',
  styleUrl: './catalogue-logo-page.scss',
  templateUrl: './catalogue-logo-page.html',
})
export class CatalogueLogoPage implements OnInit, OnDestroy {
  private readonly api = inject(CatalogueLogoService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly searches = new Subject<{ query: string; kind: CatalogueLogoTargetKind }>();
  private previewObjectUrl: string | null = null;

  @ViewChild('errorAlert') private errorAlert?: ElementRef<HTMLElement>;
  @ViewChild('successStatus') private successStatus?: ElementRef<HTMLElement>;

  protected readonly targets = signal<CatalogueLogoTarget[]>([]);
  protected readonly targetLoading = signal(false);
  protected readonly targetNextCursor = signal<string | null>(null);
  protected readonly detail = signal<CatalogueLogoTargetDetail | null>(null);
  protected readonly history = signal<CatalogueLogoHistoryItem[]>([]);
  protected readonly historyNextCursor = signal<string | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly operation = signal<CatalogueLogoOperation | null>(null);
  protected readonly previewUrl = signal<string | null>(null);
  protected readonly disableDialogOpen = signal(false);
  protected readonly targetPickerLabel = $localize`:@@catalogueLogoTarget:Catalogue target`;
  protected readonly targetPickerPlaceholder = $localize`:@@catalogueLogoTargetSearchPlaceholder:Search by name`;
  protected readonly targetPickerEmpty = $localize`:@@catalogueLogoTargetSearchEmpty:No matching targets`;

  protected readonly pickerOptions = computed<SearchablePickerOption[]>(() =>
    this.targets().map((target) => ({
      value: target.key,
      label: target.label,
      description: [this.targetTypeLabel(target.kind), target.parent_label]
        .filter(Boolean)
        .join(' · '),
    })),
  );

  protected targetKind: CatalogueLogoTargetKind = 'manufacturer';
  protected targetKey = '';
  protected targetQuery = '';
  protected selectedFile: File | null = null;
  protected rightsBasis: CatalogueLogoRightsBasis | '' = '';
  protected sourceUrl = '';
  protected rightsHolder = '';
  protected author = '';
  protected usageContext = '';
  protected legalNote = '';
  protected publicAttribution = '';
  protected rightsConfirmed = false;
  protected returnTo = '/catalogue/manage';
  private commandKey = crypto.randomUUID();

  ngOnInit(): void {
    this.searches
      .pipe(
        debounceTime(180),
        distinctUntilChanged(
          (left, right) => left.query === right.query && left.kind === right.kind,
        ),
        switchMap(({ query, kind }) => {
          this.targetLoading.set(true);
          return this.api.searchTargets({ q: query, targetKind: kind, limit: 20 }).pipe(
            catchError(() => {
              this.showError(
                $localize`:@@catalogueLogoTargetSearchError:Could not search Catalogue targets.`,
              );
              return of<CatalogueLogoTargetSearch>({ items: [], next_cursor: null, limit: 20 });
            }),
            finalize(() => this.targetLoading.set(false)),
          );
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((result) => {
        this.targets.set(result.items);
        this.targetNextCursor.set(result.next_cursor);
      });

    const params = this.route.snapshot.queryParamMap;
    const requestedKind = params.get('kind');
    if (this.isTargetKind(requestedKind)) this.targetKind = requestedKind;
    const requestedReturn = params.get('returnTo');
    if (requestedReturn?.startsWith('/catalogue/')) this.returnTo = requestedReturn;
    this.targetKey = params.get('target') ?? '';
    this.searches.next({ query: '', kind: this.targetKind });
    if (this.targetKey) void this.loadTarget();
    const operationId = params.get('operation');
    if (operationId) void this.loadOperation(operationId);
  }

  ngOnDestroy(): void {
    this.revokePreview();
  }

  protected searchTargets(query: string): void {
    this.targetQuery = query;
    this.searches.next({ query, kind: this.targetKind });
  }

  protected async loadMoreTargets(): Promise<void> {
    const cursor = this.targetNextCursor();
    if (!cursor || this.targetLoading()) return;
    this.targetLoading.set(true);
    try {
      const result = await firstValueFrom(
        this.api.searchTargets({
          q: this.targetQuery,
          targetKind: this.targetKind,
          limit: 20,
          cursor,
        }),
      );
      const known = new Set(this.targets().map((target) => target.key));
      this.targets.update((targets) => [
        ...targets,
        ...result.items.filter((target) => !known.has(target.key)),
      ]);
      this.targetNextCursor.set(result.next_cursor);
    } catch {
      this.showError(
        $localize`:@@catalogueLogoTargetSearchError:Could not search Catalogue targets.`,
      );
    } finally {
      this.targetLoading.set(false);
    }
  }

  protected changeTargetKind(): void {
    this.targetKey = '';
    this.detail.set(null);
    this.history.set([]);
    this.operation.set(null);
    this.targetQuery = '';
    this.searches.next({ query: '', kind: this.targetKind });
    void this.updateUrl(null);
  }

  protected selectTarget(key: string): void {
    this.targetKey = key;
    this.operation.set(null);
    this.error.set('');
    this.notice.set('');
    if (!key) {
      this.detail.set(null);
      this.history.set([]);
      void this.updateUrl(null);
      return;
    }
    void this.updateUrl(null);
    void this.loadTarget();
  }

  protected chooseFile(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0] ?? null;
    this.error.set('');
    if (file && !this.isSupportedMediaType(file.type)) {
      this.selectedFile = null;
      this.revokePreview();
      this.showError($localize`:@@catalogueLogoFileTypeError:Choose a JPEG, PNG or WebP image.`);
      return;
    }
    this.selectedFile = file;
    this.commandKey = crypto.randomUUID();
    this.revokePreview();
    if (file) {
      this.previewObjectUrl = URL.createObjectURL(file);
      this.previewUrl.set(this.previewObjectUrl);
    }
  }

  protected async saveAndActivate(): Promise<void> {
    const file = this.selectedFile;
    const basis = this.rightsBasis;
    if (!file || !basis || !this.canSubmit()) {
      this.showError(
        $localize`:@@catalogueLogoCompleteRequired:Complete the required rights information before activation.`,
      );
      return;
    }
    this.busy.set(true);
    this.error.set('');
    this.notice.set('');
    try {
      const checksum = await this.sha256(file);
      const intent = await firstValueFrom(
        this.api.createUploadIntent({
          target_kind: this.targetKind,
          target_key: this.targetKey,
          filename: file.name,
          media_type: file.type as SupportedMediaType,
          rights_basis: basis,
          source_url: this.sourceUrl.trim() || null,
          rights_holder: this.rightsHolder.trim() || null,
          author: this.author.trim() || null,
          usage_context: this.usageContext.trim(),
          legal_note: this.legalNote.trim(),
          public_attribution: this.publicAttribution.trim() || null,
          rights_confirmed: true,
          idempotency_key: this.commandKey,
          expected_active_logo_id: this.detail()?.active?.id ?? null,
          expected_content_sha256: checksum,
        }),
      );
      this.operation.set(intent.operation);
      await this.updateUrl(intent.operation.id);
      if (intent.upload) await this.uploadFile(intent.upload, file);
      const operation = await firstValueFrom(this.api.finalizeOperation(intent.operation.id));
      this.operation.set(operation);
      await this.loadTarget();
      if (operation.status === 'succeeded') {
        this.notice.set($localize`:@@catalogueLogoActivated:Logo saved and activated.`);
        this.resetFormAfterSuccess();
        queueMicrotask(() => this.successStatus?.nativeElement.focus());
      } else if (operation.status === 'succeeded_preview_unavailable') {
        this.notice.set(
          $localize`:@@catalogueLogoActivatedPreviewUnavailable:Logo activated. Its preview is temporarily unavailable.`,
        );
        this.resetFormAfterSuccess();
        queueMicrotask(() => this.successStatus?.nativeElement.focus());
      } else if (operation.status === 'processing') {
        this.notice.set(
          $localize`:@@catalogueLogoProcessing:Logo processing is still in progress. You can safely check its status.`,
        );
      } else {
        this.showOperationFailure(operation);
      }
    } catch {
      this.showError(
        $localize`:@@catalogueLogoUploadError:Could not complete this exact activation. Your file and form are still available.`,
      );
    } finally {
      this.busy.set(false);
    }
  }

  protected async resumeOperation(): Promise<void> {
    const current = this.operation();
    if (!current || this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    try {
      const result =
        current.status === 'succeeded_preview_unavailable'
          ? await firstValueFrom(this.api.retryVerification(current.id))
          : await firstValueFrom(this.api.finalizeOperation(current.id));
      this.operation.set(result);
      await this.loadTarget();
      if (result.status === 'succeeded') {
        this.notice.set($localize`:@@catalogueLogoVerified:Activation is verified.`);
        queueMicrotask(() => this.successStatus?.nativeElement.focus());
      } else if (result.status === 'processing') {
        this.notice.set(
          $localize`:@@catalogueLogoStillProcessing:This exact operation is still processing.`,
        );
      } else {
        this.showOperationFailure(result);
      }
    } catch {
      this.showError(
        $localize`:@@catalogueLogoStatusError:Could not check this activation right now.`,
      );
    } finally {
      this.busy.set(false);
    }
  }

  protected async refreshOperation(): Promise<void> {
    const current = this.operation();
    if (!current || this.busy()) return;
    this.busy.set(true);
    try {
      await this.loadOperation(current.id);
      await this.loadTarget();
    } finally {
      this.busy.set(false);
    }
  }

  protected openDisableDialog(): void {
    if (this.detail()?.active) this.disableDialogOpen.set(true);
  }

  protected closeDisableDialog(): void {
    this.disableDialogOpen.set(false);
  }

  protected async confirmDisable(): Promise<void> {
    const active = this.detail()?.active;
    if (!active || this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    try {
      const result = await firstValueFrom(this.api.disable(active.id, crypto.randomUUID()));
      this.operation.set(result);
      this.disableDialogOpen.set(false);
      await this.updateUrl(result.id);
      await this.loadTarget();
      if (result.status === 'succeeded') {
        this.notice.set(
          $localize`:@@catalogueLogoDisabled:Logo disabled. The public Catalogue now uses its text fallback.`,
        );
        queueMicrotask(() => this.successStatus?.nativeElement.focus());
      } else {
        this.showOperationFailure(result);
      }
    } catch {
      this.disableDialogOpen.set(false);
      this.showError(
        $localize`:@@catalogueLogoDisableError:Could not disable the exact active logo. Refresh and try again.`,
      );
    } finally {
      this.busy.set(false);
    }
  }

  protected async loadMoreHistory(): Promise<void> {
    const cursor = this.historyNextCursor();
    if (!cursor || !this.targetKey || this.busy()) return;
    this.busy.set(true);
    try {
      const page = await firstValueFrom(
        this.api.getTarget(this.targetKind, this.targetKey, cursor),
      );
      const known = new Set(this.history().map((row) => row.id));
      this.history.update((rows) => [...rows, ...page.history.filter((row) => !known.has(row.id))]);
      this.historyNextCursor.set(page.history_next_cursor);
    } catch {
      this.showError($localize`:@@catalogueLogoHistoryError:Could not load more logo history.`);
    } finally {
      this.busy.set(false);
    }
  }

  protected canSubmit(): boolean {
    if (
      this.busy() ||
      !this.targetKey ||
      !this.selectedFile ||
      !this.rightsBasis ||
      !this.rightsConfirmed ||
      this.usageContext.trim().length < 10 ||
      this.legalNote.trim().length < 10
    ) {
      return false;
    }
    if (this.requiresExternalSource() && !this.sourceUrl.trim()) return false;
    if (this.requiresRightsHolder() && !this.rightsHolder.trim()) return false;
    if (this.requiresAuthor() && !this.author.trim()) return false;
    if (this.rightsBasis === 'statutory_exception' && !this.publicAttribution.trim()) return false;
    return true;
  }

  protected requiresExternalSource(): boolean {
    return Boolean(this.rightsBasis && !['own_work', 'generated'].includes(this.rightsBasis));
  }

  protected requiresRightsHolder(): boolean {
    return this.rightsBasis === 'licensed' || this.rightsBasis === 'rights_holder_permission';
  }

  protected requiresAuthor(): boolean {
    return this.rightsBasis === 'own_work' || this.rightsBasis === 'statutory_exception';
  }

  protected showsPublicAttribution(): boolean {
    return Boolean(
      this.rightsBasis &&
      ['licensed', 'rights_holder_permission', 'public_domain', 'statutory_exception'].includes(
        this.rightsBasis,
      ),
    );
  }

  protected targetTypeLabel(kind: CatalogueLogoTargetKind): string {
    if (kind === 'manufacturer') return $localize`:@@manufacturerLabel:Manufacturer`;
    if (kind === 'series') return $localize`:@@series:Series`;
    return $localize`:@@catalogueLogoCatalogueSection:Catalogue section`;
  }

  protected rightsLabel(basis: CatalogueLogoRightsBasis): string {
    const labels: Record<CatalogueLogoRightsBasis, string> = {
      own_work: $localize`:@@catalogueMediaRightsOwnWork:Own work`,
      generated: $localize`:@@catalogueLogoGeneratedArtwork:Original generated OMA navigation artwork`,
      licensed: $localize`:@@catalogueMediaRightsLicensed:Licensed`,
      rights_holder_permission: $localize`:@@catalogueMediaRightsPermission:Rights-holder permission`,
      public_domain: $localize`:@@catalogueMediaRightsPublicDomain:Public domain`,
      statutory_exception: $localize`:@@catalogueLogoStatutoryException:Information use under a documented statutory exception`,
    };
    return labels[basis];
  }

  protected logoStatusLabel(status: string): string {
    const labels: Record<string, string> = {
      active: $localize`:@@catalogueLogoStatusActive:Active`,
      disabled: $localize`:@@catalogueLogoStatusDisabled:Disabled`,
      failed: $localize`:@@catalogueLogoStatusFailed:Failed`,
      awaiting_upload: $localize`:@@catalogueLogoStatusPending:Pending`,
    };
    return labels[status] ?? status;
  }

  protected operationTitle(operation: CatalogueLogoOperation): string {
    if (operation.status === 'succeeded') {
      return operation.operation_kind === 'disable'
        ? $localize`:@@catalogueLogoDisabledShort:Logo disabled`
        : $localize`:@@catalogueLogoActivatedShort:Logo activated`;
    }
    if (operation.status === 'succeeded_preview_unavailable') {
      return $localize`:@@catalogueLogoActivatedPreviewUnavailableShort:Activated; preview temporarily unavailable`;
    }
    if (operation.status === 'processing' || operation.status === 'activated') {
      return $localize`:@@catalogueLogoProcessingShort:Activation in progress`;
    }
    if (operation.status === 'awaiting_upload') {
      return $localize`:@@catalogueLogoAwaitingUpload:Waiting for the exact file`;
    }
    if (operation.status === 'stale') {
      return $localize`:@@catalogueLogoStaleShort:Catalogue changed before activation`;
    }
    return $localize`:@@catalogueLogoNeedsAttention:Activation needs attention`;
  }

  protected operationCanResume(operation: CatalogueLogoOperation): boolean {
    return (
      operation.status === 'awaiting_upload' ||
      operation.status === 'processing' ||
      operation.status === 'activated' ||
      (operation.status === 'failed' && operation.retryable) ||
      operation.status === 'succeeded_preview_unavailable'
    );
  }

  private async loadTarget(): Promise<void> {
    if (!this.targetKey) return;
    this.targetLoading.set(true);
    try {
      const result = await firstValueFrom(this.api.getTarget(this.targetKind, this.targetKey));
      this.detail.set(result);
      this.history.set(result.history);
      this.historyNextCursor.set(result.history_next_cursor);
      const existing = this.targets().some((target) => target.key === result.target.key);
      if (!existing) this.targets.update((targets) => [result.target, ...targets]);
      if (!this.operation() && result.latest_operation) this.operation.set(result.latest_operation);
    } catch {
      this.detail.set(null);
      this.showError($localize`:@@catalogueLogoDetailError:Could not load this Catalogue target.`);
    } finally {
      this.targetLoading.set(false);
    }
  }

  private async loadOperation(operationId: string): Promise<void> {
    try {
      const result = await firstValueFrom(this.api.getOperation(operationId));
      this.operation.set(result);
      if (!this.targetKey) {
        this.targetKind = result.target_kind;
        this.targetKey = result.target_key;
        this.searches.next({ query: '', kind: this.targetKind });
        await this.loadTarget();
      }
    } catch {
      this.showError(
        $localize`:@@catalogueLogoStatusError:Could not check this activation right now.`,
      );
    }
  }

  private async uploadFile(
    upload: NonNullable<CatalogueLogoUploadIntent['upload']>,
    file: File,
  ): Promise<void> {
    const form = new FormData();
    for (const [key, value] of Object.entries(upload.fields)) form.append(key, value);
    form.append('file', file, file.name);
    const response = await fetch(upload.url, { method: 'POST', body: form, credentials: 'omit' });
    if (!response.ok) throw new Error('logo upload failed');
  }

  private showOperationFailure(operation: CatalogueLogoOperation): void {
    if (operation.status === 'stale') {
      this.showError(
        $localize`:@@catalogueLogoStaleError:The active logo changed before this operation completed. The reviewed replacement was not activated.`,
      );
      return;
    }
    this.showError(
      operation.retryable
        ? $localize`:@@catalogueLogoRetryableError:A temporary error interrupted this exact activation. It can be retried safely.`
        : $localize`:@@catalogueLogoNewIntentError:This file could not be activated. Review the file and start a new attempt.`,
    );
  }

  private showError(message: string): void {
    this.error.set(message);
    this.notice.set('');
    queueMicrotask(() => this.errorAlert?.nativeElement.focus());
  }

  private resetFormAfterSuccess(): void {
    this.selectedFile = null;
    this.rightsConfirmed = false;
    this.commandKey = crypto.randomUUID();
    this.revokePreview();
  }

  private revokePreview(): void {
    if (this.previewObjectUrl) URL.revokeObjectURL(this.previewObjectUrl);
    this.previewObjectUrl = null;
    this.previewUrl.set(null);
  }

  private async updateUrl(operationId: string | null): Promise<void> {
    await this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        kind: this.targetKind,
        target: this.targetKey || null,
        operation: operationId,
        returnTo: this.returnTo,
      },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
  }

  private async sha256(file: File): Promise<string> {
    const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
    return [...new Uint8Array(digest)].map((value) => value.toString(16).padStart(2, '0')).join('');
  }

  private isSupportedMediaType(value: string): value is SupportedMediaType {
    return value === 'image/jpeg' || value === 'image/png' || value === 'image/webp';
  }

  private isTargetKind(value: string | null): value is CatalogueLogoTargetKind {
    return value === 'manufacturer' || value === 'series' || value === 'manufacturer_group';
  }
}
