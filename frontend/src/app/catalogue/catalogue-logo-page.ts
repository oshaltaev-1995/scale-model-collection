import { CommonModule } from '@angular/common';
import {
  Component,
  DestroyRef,
  ElementRef,
  Input,
  HostListener,
  LOCALE_ID,
  OnChanges,
  OnDestroy,
  OnInit,
  SimpleChanges,
  ViewChild,
  computed,
  effect,
  inject,
  output,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  Subject,
  catchError,
  debounceTime,
  finalize,
  firstValueFrom,
  map,
  of,
  switchMap,
} from 'rxjs';

import {
  CatalogueLogoHistoryItem,
  CatalogueLogoLocaleScope,
  CatalogueLogoOperation,
  CatalogueLogoRightsBasis,
  CatalogueLogoService,
  CatalogueLogoTarget,
  CatalogueLogoTargetDetail,
  CatalogueLogoTargetKind,
  CatalogueLogoTargetSearch,
  CatalogueLogoUploadCommand,
  CatalogueLogoUploadIntent,
} from '../core/catalogue-logo.service';
import { AuthService } from '../core/auth.service';
import { canAdministerSite } from '../core/catalogue-access';
import { CatalogueService } from '../core/catalogue.service';
import {
  PendingLocaleGuard,
  PendingLocaleNavigationService,
} from '../core/pending-locale-navigation.service';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';
import { InfoDisclosure } from '../ui/info-disclosure';
import {
  catalogueEditorDestination,
  EditorLeaveState,
  EditorUnsavedChangesDialog,
  safeCatalogueEditorReturn,
} from '../ui/editor-unsaved-changes';
import { SearchablePicker, SearchablePickerOption } from '../ui/searchable-picker';

type SupportedMediaType = 'image/jpeg' | 'image/png' | 'image/webp';

interface ReviewedLogoCommand {
  file: File;
  payload: Omit<CatalogueLogoUploadCommand, 'expected_content_sha256'>;
}

interface TargetSearchRequest {
  query: string;
  kind: CatalogueLogoTargetKind;
  generation: number;
}

@Component({
  imports: [
    CommonModule,
    DialogFocusDirective,
    FormsModule,
    InfoDisclosure,
    EditorUnsavedChangesDialog,
    RouterLink,
    SearchablePicker,
  ],
  selector: 'app-catalogue-logo-page',
  styleUrl: './catalogue-logo-page.scss',
  templateUrl: './catalogue-logo-page.html',
})
export class CatalogueLogoPage implements OnInit, OnChanges, OnDestroy {
  @Input() embeddedTarget: Pick<CatalogueLogoTarget, 'kind' | 'key'> | null = null;
  @Input() authorName = '';
  @Input() embeddedLocale: 'ru' | 'en' | null = null;
  readonly busyChange = output<boolean>();
  readonly dirtyChange = output<boolean>();
  readonly leaveState = new EditorLeaveState();
  protected readonly localeNavigation = inject(PendingLocaleNavigationService);
  private localeGuard?: PendingLocaleGuard;
  private readonly auth = inject(AuthService);
  private readonly locale = inject(LOCALE_ID);
  protected readonly isOwner = computed(() => canAdministerSite(this.auth.user()));
  private initialized = false;
  private embeddedIdentity = '';
  private generatedAttestation = false;
  private contextChoicePending = false;
  private urlUpdateDepth = 0;
  private deleteReview: {
    kind: CatalogueLogoTargetKind;
    key: string;
    scope: CatalogueLogoLocaleScope;
    expectedActiveLogoId: string | null;
  } | null = null;
  private readonly api = inject(CatalogueLogoService);
  private readonly catalogue = inject(CatalogueService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly searches = new Subject<TargetSearchRequest>();
  private previewObjectUrl: string | null = null;
  private targetLoadVersion = 0;
  private operationLoadVersion = 0;
  private targetSearchGeneration = 0;

  @ViewChild('errorAlert') private errorAlert?: ElementRef<HTMLElement>;
  @ViewChild('successStatus') private successStatus?: ElementRef<HTMLElement>;
  @ViewChild('fileInput') private fileInput?: ElementRef<HTMLInputElement>;
  @ViewChild('targetKindSelect') private targetKindSelect?: ElementRef<HTMLSelectElement>;
  @ViewChild('localeScopeSelect') private localeScopeSelect?: ElementRef<HTMLSelectElement>;
  @ViewChild(SearchablePicker) private targetPicker?: SearchablePicker;

  protected readonly targets = signal<CatalogueLogoTarget[]>([]);
  protected readonly targetLoading = signal(false);
  protected readonly targetNextCursor = signal<string | null>(null);
  protected readonly detail = signal<CatalogueLogoTargetDetail | null>(null);
  protected readonly history = signal<CatalogueLogoHistoryItem[]>([]);
  protected readonly publicPreviewUrl = signal<string | null>(null);
  protected readonly publicPreviewFailed = signal(false);
  protected readonly publicPreviewLoading = signal(false);
  protected readonly historyNextCursor = signal<string | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected readonly operation = signal<CatalogueLogoOperation | null>(null);
  protected readonly previewUrl = signal<string | null>(null);
  protected readonly unavailablePreviewUrl = signal<string | null>(null);
  protected readonly disableDialogOpen = signal(false);
  protected readonly editing = signal(false);
  protected readonly newAttemptRequired = signal(false);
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
  protected localeScope: CatalogueLogoLocaleScope = 'default';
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
  protected returnLink = this.router.parseUrl(this.returnTo);
  private commandKey = crypto.randomUUID();

  constructor() {
    effect(() => this.busyChange.emit(this.busy()));
    effect(() => this.dirtyChange.emit(this.hasUnsavedChanges()));
  }

  hasUnsavedChanges(): boolean {
    return this.editing() || this.busy();
  }

  canDeactivate(nextUrl?: string): boolean | Promise<boolean> {
    if (this.embedded()) return true;
    // Saving and resuming update the durable command in the current URL without
    // disposing this editor or its local file.
    const destination = catalogueEditorDestination(nextUrl);
    if (
      this.urlUpdateDepth > 0 &&
      destination?.pathname === '/catalogue/logos' &&
      (destination.searchParams.get('kind') ?? 'manufacturer') === this.targetKind &&
      (destination.searchParams.get('target') ?? '') === this.targetKey &&
      (destination.searchParams.get('locale_scope') ?? 'default') === this.localeScope
    )
      return true;
    return this.leaveState.request(this.hasUnsavedChanges());
  }

  @HostListener('window:beforeunload', ['$event'])
  protected beforeUnload(event: BeforeUnloadEvent): void {
    if (this.localeGuard?.consumeApprovedUnload()) return;
    if (this.embedded() || !this.hasUnsavedChanges()) return;
    event.preventDefault();
    event.returnValue = '';
  }

  protected elementId(name: string): string {
    return this.embedded()
      ? `${name}-${this.targetKind}-${this.targetKey}-${this.localeScope}`
      : name;
  }

  protected embedded(): boolean {
    return this.embeddedTarget !== null;
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (!this.initialized || !this.isOwner()) return;
    if ((changes['embeddedTarget'] || changes['embeddedLocale']) && this.embeddedTarget)
      this.loadEmbeddedTarget();
    if (changes['authorName'] && this.rightsBasis === 'own_work' && !this.author.trim()) {
      this.author = this.authorName.trim();
    }
  }

  ngOnInit(): void {
    this.initialized = true;
    if (!this.embedded())
      this.localeGuard = this.localeNavigation.register(
        () => this.canDeactivate(),
        () => !this.embedded(),
      );
    if (!this.isOwner()) return;
    this.searches
      .pipe(
        debounceTime(180),
        switchMap((request) => {
          return this.api
            .searchTargets({ q: request.query, targetKind: request.kind, limit: 20 })
            .pipe(
              map((result) => ({ request, result })),
              catchError(() => {
                if (this.isCurrentTargetSearch(request)) {
                  this.showError(
                    $localize`:@@catalogueLogoTargetSearchError:Could not search Catalogue targets.`,
                  );
                }
                return of({
                  request,
                  result: { items: [], next_cursor: null, limit: 20 } as CatalogueLogoTargetSearch,
                });
              }),
              finalize(() => {
                if (this.isCurrentTargetSearch(request)) this.targetLoading.set(false);
              }),
            );
        }),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe(({ request, result }) => {
        if (!this.isCurrentTargetSearch(request)) return;
        this.targets.set(result.items);
        this.targetNextCursor.set(result.next_cursor);
      });

    if (this.embeddedTarget) {
      this.loadEmbeddedTarget();
      return;
    }
    const params = this.route.snapshot.queryParamMap;
    const requestedKind = params.get('kind');
    if (this.isTargetKind(requestedKind)) this.targetKind = requestedKind;
    const requestedScope = params.get('locale_scope');
    if (this.isLocaleScope(requestedScope)) this.localeScope = requestedScope;
    const requestedReturn = params.get('returnTo');
    if (requestedReturn) {
      this.returnTo = safeCatalogueEditorReturn(requestedReturn);
      this.returnLink = this.router.parseUrl(this.returnTo);
    }
    this.targetKey = params.get('target') ?? '';
    this.queueTargetSearch('');
    if (this.targetKey) void this.loadTarget();
    const operationId = params.get('operation');
    if (operationId) void this.loadOperation(operationId);
  }

  ngOnDestroy(): void {
    this.localeGuard?.destroy();
    this.leaveState.destroy();
    this.targetSearchGeneration += 1;
    this.targetLoadVersion += 1;
    this.operationLoadVersion += 1;
    this.revokePreview();
  }

  protected searchTargets(query: string): void {
    this.queueTargetSearch(query);
  }

  protected async loadMoreTargets(): Promise<void> {
    const cursor = this.targetNextCursor();
    if (!cursor || this.targetLoading()) return;
    const request: TargetSearchRequest = {
      query: this.targetQuery,
      kind: this.targetKind,
      generation: this.targetSearchGeneration,
    };
    this.targetLoading.set(true);
    try {
      const result = await firstValueFrom(
        this.api.searchTargets({
          q: request.query,
          targetKind: request.kind,
          limit: 20,
          cursor,
        }),
      );
      if (!this.isCurrentTargetSearch(request) || this.targetNextCursor() !== cursor) return;
      const known = new Set(this.targets().map((target) => target.key));
      this.targets.update((targets) => [
        ...targets,
        ...result.items.filter((target) => !known.has(target.key)),
      ]);
      this.targetNextCursor.set(result.next_cursor);
    } catch {
      if (this.isCurrentTargetSearch(request) && this.targetNextCursor() === cursor) {
        this.showError(
          $localize`:@@catalogueLogoTargetSearchError:Could not search Catalogue targets.`,
        );
      }
    } finally {
      if (this.isCurrentTargetSearch(request)) this.targetLoading.set(false);
    }
  }

  protected changeTargetKind(kind: string): void {
    this.restoreContextControls();
    if (this.busy() || this.embedded() || !this.isTargetKind(kind) || kind === this.targetKind)
      return;
    this.requestContextChange(() => {
      this.targetKind = kind;
      this.targetLoadVersion += 1;
      this.operationLoadVersion += 1;
      this.targetKey = '';
      this.detail.set(null);
      this.publicPreviewUrl.set(null);
      this.publicPreviewFailed.set(false);
      this.publicPreviewLoading.set(false);
      this.history.set([]);
      this.historyNextCursor.set(null);
      this.disableDialogOpen.set(false);
      this.operation.set(null);
      this.editing.set(false);
      this.newAttemptRequired.set(false);
      this.clearSelectedFile();
      this.invalidateReview();
      this.queueTargetSearch('');
      void this.updateUrl(null);
    });
  }

  protected selectTarget(key: string): void {
    this.restoreContextControls();
    if (this.busy() || this.embedded() || key === this.targetKey) return;
    this.requestContextChange(() => {
      this.targetLoadVersion += 1;
      this.operationLoadVersion += 1;
      this.targetKey = key;
      this.detail.set(null);
      this.publicPreviewUrl.set(null);
      this.publicPreviewFailed.set(false);
      this.publicPreviewLoading.set(false);
      this.history.set([]);
      this.historyNextCursor.set(null);
      this.disableDialogOpen.set(false);
      this.operation.set(null);
      this.editing.set(false);
      this.newAttemptRequired.set(false);
      this.clearSelectedFile();
      this.invalidateReview();
      this.error.set('');
      this.notice.set('');
      if (!key) {
        void this.updateUrl(null);
        return;
      }
      void this.updateUrl(null);
      void this.loadTarget();
    });
  }

  protected changeLocaleScope(scope: string): void {
    this.restoreContextControls();
    if (
      this.busy() ||
      !this.isLocaleScope(scope) ||
      scope === this.localeScope ||
      (this.embeddedLocale && scope !== this.embeddedLocale)
    )
      return;
    this.requestContextChange(() => {
      this.targetLoadVersion += 1;
      this.operationLoadVersion += 1;
      this.localeScope = scope;
      this.detail.set(null);
      this.publicPreviewUrl.set(null);
      this.publicPreviewFailed.set(false);
      this.publicPreviewLoading.set(false);
      this.history.set([]);
      this.historyNextCursor.set(null);
      this.operation.set(null);
      this.disableDialogOpen.set(false);
      this.editing.set(false);
      this.newAttemptRequired.set(false);
      this.clearSelectedFile();
      this.unavailablePreviewUrl.set(null);
      this.invalidateReview();
      this.error.set('');
      this.notice.set('');
      void this.updateUrl(null);
      if (this.targetKey) void this.loadTarget();
    });
  }

  private restoreContextControls(): void {
    if (this.targetKindSelect) this.targetKindSelect.nativeElement.value = this.targetKind;
    if (this.localeScopeSelect) this.localeScopeSelect.nativeElement.value = this.localeScope;
    if (this.targetPicker) this.targetPicker.value = this.targetKey;
  }

  private requestContextChange(apply: () => void): void {
    if (this.busy() || this.contextChoicePending) return;
    // Parent editor navigation guards own the fixed embedded language cards.
    if (this.embedded()) {
      apply();
      return;
    }
    const generation = this.targetLoadVersion;
    const identity = `${this.targetKind}:${this.targetKey}:${this.localeScope}`;
    const reviewedFile = this.selectedFile;
    const decision = this.leaveState.request(this.hasUnsavedChanges());
    if (typeof decision === 'boolean') {
      if (decision) apply();
      return;
    }
    this.contextChoicePending = true;
    void decision.then((leave) => {
      this.contextChoicePending = false;
      if (
        leave &&
        !this.busy() &&
        generation === this.targetLoadVersion &&
        identity === `${this.targetKind}:${this.targetKey}:${this.localeScope}` &&
        reviewedFile === this.selectedFile
      )
        apply();
    });
  }

  protected chooseFile(event: Event): void {
    if (this.busy()) return;
    const file = (event.target as HTMLInputElement).files?.[0] ?? null;
    this.error.set('');
    this.notice.set('');
    if (file && !this.isSupportedMediaType(file.type)) {
      this.clearSelectedFile();
      this.showError($localize`:@@catalogueLogoFileTypeError:Choose a JPEG, PNG or WebP image.`);
      return;
    }
    this.selectedFile = file;
    this.editing.set(Boolean(file));
    const currentOperation = this.operation();
    if (file && currentOperation && this.operationIsSuccess(currentOperation)) {
      this.operation.set(null);
      void this.updateUrl(null);
    }
    this.invalidateReview();
    this.revokePreview();
    if (file) {
      this.previewObjectUrl = URL.createObjectURL(file);
      this.previewUrl.set(this.previewObjectUrl);
    }
  }

  protected chooseLogo(): void {
    if (this.busy()) return;
    this.notice.set('');
    queueMicrotask(() => this.fileInput?.nativeElement.click());
  }

  protected cancelEditing(): void {
    if (this.busy()) return;
    this.editing.set(false);
    this.newAttemptRequired.set(false);
    this.clearSelectedFile();
    this.rightsConfirmed = false;
    if (this.operation()?.status === 'stale') this.operation.set(null);
    void this.updateUrl(this.operation()?.id ?? null);
  }

  protected invalidateReview(): void {
    if (this.generatedAttestation) {
      this.legalNote = '';
      this.generatedAttestation = false;
    }
    this.rightsConfirmed = false;
    this.commandKey = crypto.randomUUID();
  }

  protected rightsBasisChanged(): void {
    this.invalidateReview();
    if (this.rightsBasis === 'own_work' && !this.author.trim()) {
      this.author = this.authorName.trim();
    }
  }

  protected legalNoteChanged(): void {
    this.generatedAttestation = false;
    this.invalidateReview();
  }

  protected confirmRights(confirmed: boolean): void {
    this.rightsConfirmed = confirmed;
    if (!confirmed || !this.embedded() || !this.selectedFile) return;
    if (!['own_work', 'generated'].includes(this.rightsBasis)) return;
    const target = this.detail()?.target.label ?? '';
    if (!this.usageContext.trim()) {
      this.usageContext = $localize`:@@catalogueLogoInlineUsage:Catalogue navigation artwork for ${target}:TARGET_NAME: on OMA VERSTAS.`;
    }
    if (!this.legalNote.trim()) {
      const filename = this.selectedFile.name;
      this.legalNote =
        this.rightsBasis === 'own_work'
          ? $localize`:@@catalogueLogoInlineOwnWorkAttestation:The uploader explicitly confirmed own-work provenance and permission to use ${filename}:FILE_NAME: for this Catalogue target.`
          : $localize`:@@catalogueLogoInlineGeneratedAttestation:The uploader explicitly confirmed that ${filename}:FILE_NAME: is generated OMA navigation artwork permitted for this Catalogue target.`;
      this.generatedAttestation = true;
    }
  }

  protected startNewAttempt(): void {
    if (this.busy()) return;
    this.operation.set(null);
    this.newAttemptRequired.set(false);
    this.editing.set(true);
    this.invalidateReview();
    this.error.set('');
    this.notice.set(
      $localize`:@@catalogueLogoReviewAgain:Review the current logo and confirm the replacement again before saving.`,
    );
    void this.updateUrl(null);
  }

  protected async saveAndActivate(): Promise<void> {
    const command = this.captureCommand();
    if (!command) {
      this.showError(
        $localize`:@@catalogueLogoCompleteRequired:Complete the required rights information before activation.`,
      );
      return;
    }
    this.busy.set(true);
    this.error.set('');
    this.notice.set('');
    try {
      const checksum = await this.sha256(command.file);
      const intent = await firstValueFrom(
        this.api.createUploadIntent({
          ...command.payload,
          expected_content_sha256: checksum,
        }),
      );
      if (!this.intentMatchesContext(intent)) {
        this.showScopeMismatch();
        return;
      }
      this.operation.set(intent.operation);
      await this.updateUrl(intent.operation.id);
      if (intent.upload) await this.uploadFile(intent.upload, command.file);
      const operation = await firstValueFrom(this.api.finalizeOperation(intent.operation.id));
      if (!this.operationMatchesTarget(operation)) {
        this.showOperationMismatch(operation);
        return;
      }
      this.operation.set(operation);
      await this.loadTarget(
        command.payload.target_kind,
        command.payload.target_key,
        command.payload.locale_scope,
      );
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
    if (!this.isOwner()) return;
    const selected = this.operation();
    if (!selected || this.busy()) return;
    if (!this.operationMatchesTarget(selected)) {
      this.showOperationMismatch(selected);
      return;
    }
    this.busy.set(true);
    this.error.set('');
    try {
      const current = await firstValueFrom(this.api.getOperation(selected.id));
      if (!this.operationMatchesTarget(current)) {
        this.showOperationMismatch(current);
        return;
      }
      this.operation.set(current);
      let result = current;
      if (
        current.status === 'awaiting_upload' ||
        (current.status === 'failed' && current.retryable)
      ) {
        const file = this.selectedFile;
        if (!file) {
          this.editing.set(true);
          this.showError(
            $localize`:@@catalogueLogoSelectOriginalFile:Select the same local file again to continue this saved upload.`,
          );
          return;
        }
        const resume = await firstValueFrom(this.api.resumeUpload(current.id));
        if (
          !this.intentMatchesContext(resume) ||
          resume.operation.id !== current.id ||
          resume.logo.id !== current.logo_id
        ) {
          this.showScopeMismatch();
          return;
        }
        const checksum = await this.sha256(file);
        if (checksum !== resume.expected_content_sha256) {
          this.showError(
            $localize`:@@catalogueLogoRecoveryFileMismatch:The selected file does not match the file authorized for this operation.`,
          );
          return;
        }
        if (!resume.upload) {
          this.operation.set(resume.operation);
          this.showError(
            $localize`:@@catalogueLogoStatusChanged:The saved operation changed. Check its current status before continuing.`,
          );
          return;
        }
        await this.uploadFile(resume.upload, file);
        result = await firstValueFrom(this.api.finalizeOperation(current.id));
      } else if (current.status === 'succeeded_preview_unavailable') {
        result = await firstValueFrom(this.api.retryVerification(current.id));
      } else if (current.status === 'processing' || current.status === 'activated') {
        result = await firstValueFrom(this.api.finalizeOperation(current.id));
      }
      if (!this.operationMatchesTarget(result)) {
        this.showOperationMismatch(result);
        return;
      }
      this.operation.set(result);
      await this.loadTarget();
      if (result.status === 'succeeded') {
        this.notice.set($localize`:@@catalogueLogoVerified:Activation is verified.`);
        this.resetFormAfterSuccess();
        queueMicrotask(() => this.successStatus?.nativeElement.focus());
      } else if (result.status === 'succeeded_preview_unavailable') {
        this.notice.set(
          $localize`:@@catalogueLogoActivatedPreviewUnavailable:Logo activated. Its preview is temporarily unavailable.`,
        );
        this.resetFormAfterSuccess();
        queueMicrotask(() => this.successStatus?.nativeElement.focus());
      } else if (result.status === 'processing') {
        this.notice.set(
          $localize`:@@catalogueLogoStillProcessing:Logo processing is still in progress.`,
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

  protected canDeleteLogo(): boolean {
    const detail = this.detail();
    return Boolean(
      this.isOwner() &&
      !this.busy() &&
      detail &&
      detail.locale_scope === this.localeScope &&
      detail.target.kind === this.targetKind &&
      detail.target.key === this.targetKey &&
      (detail.active?.locale_scope === this.localeScope || this.publicPreviewUrl()),
    );
  }

  protected openDisableDialog(): void {
    if (!this.canDeleteLogo()) return;
    this.deleteReview = {
      kind: this.targetKind,
      key: this.targetKey,
      scope: this.localeScope,
      expectedActiveLogoId: this.detail()?.active?.id ?? null,
    };
    this.disableDialogOpen.set(true);
  }

  protected closeDisableDialog(): void {
    this.disableDialogOpen.set(false);
    this.deleteReview = null;
  }

  protected async confirmDisable(): Promise<void> {
    const reviewed = this.deleteReview;
    if (
      !this.isOwner() ||
      this.busy() ||
      !reviewed ||
      reviewed.kind !== this.targetKind ||
      reviewed.key !== this.targetKey ||
      reviewed.scope !== this.localeScope
    )
      return;
    this.busy.set(true);
    this.error.set('');
    try {
      const result = await firstValueFrom(
        this.api.clearTarget(reviewed.kind, reviewed.key, {
          locale_scope: reviewed.scope,
          expected_active_logo_id: reviewed.expectedActiveLogoId,
          idempotency_key: crypto.randomUUID(),
        }),
      );
      if (!this.operationMatchesTarget(result) || result.operation_kind !== 'clear') {
        this.showOperationMismatch(result);
        return;
      }
      this.operation.set(result);
      this.closeDisableDialog();
      await this.updateUrl(result.id);
      await this.loadTarget();
      if (result.status === 'succeeded') {
        this.resetFormAfterSuccess();
        this.notice.set($localize`:@@catalogueLogoDeletedShort:Logo deleted`);
        queueMicrotask(() => this.successStatus?.nativeElement.focus());
      } else {
        this.showOperationFailure(result);
      }
    } catch {
      this.closeDisableDialog();
      this.showError(
        $localize`:@@catalogueLogoDeleteError:Could not delete the logo. Refresh and try again.`,
      );
    } finally {
      this.busy.set(false);
    }
  }

  protected async loadMoreHistory(): Promise<void> {
    const cursor = this.historyNextCursor();
    if (!cursor || !this.targetKey || this.busy()) return;
    const kind = this.targetKind;
    const key = this.targetKey;
    const scope = this.localeScope;
    const version = this.targetLoadVersion;
    this.busy.set(true);
    try {
      const page = await firstValueFrom(this.api.getTarget(kind, key, cursor, scope));
      if (
        version !== this.targetLoadVersion ||
        this.targetKind !== kind ||
        this.targetKey !== key ||
        this.localeScope !== scope
      )
        return;
      if (!this.detailMatchesContext(page, kind, key, scope)) {
        this.showScopeMismatch();
        return;
      }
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
    const loaded = this.detail();
    const currentOperation = this.operation();
    if (
      !this.isOwner() ||
      this.busy() ||
      !this.editing() ||
      this.newAttemptRequired() ||
      !this.targetKey ||
      !loaded ||
      loaded.target.kind !== this.targetKind ||
      loaded.target.key !== this.targetKey ||
      loaded.locale_scope !== this.localeScope ||
      (currentOperation && !this.operationMatchesTarget(currentOperation)) ||
      !this.selectedFile ||
      !this.rightsBasis ||
      !this.rightsConfirmed ||
      this.usageContext.trim().length < 10 ||
      this.legalNote.trim().length < 10
    ) {
      return false;
    }
    if (
      currentOperation &&
      !['succeeded', 'succeeded_preview_unavailable'].includes(currentOperation.status)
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

  protected get targetPickerLabel(): string {
    return this.targetTypeLabel(this.targetKind);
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
      if (operation.operation_kind === 'clear')
        return $localize`:@@catalogueLogoDeletedShort:Logo deleted`;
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

  protected operationNeedsFile(operation: CatalogueLogoOperation): boolean {
    return (
      operation.status === 'awaiting_upload' ||
      (operation.status === 'failed' && operation.retryable)
    );
  }

  protected operationIsSuccess(operation: CatalogueLogoOperation): boolean {
    return operation.status === 'succeeded' || operation.status === 'succeeded_preview_unavailable';
  }

  protected canEditRights(): boolean {
    const current = this.operation();
    return !current || this.operationIsSuccess(current);
  }

  private loadEmbeddedTarget(): void {
    const target = this.embeddedTarget;
    const identity = target ? `${target.kind}:${target.key}:${this.embeddedLocale ?? ''}` : '';
    if (!target || identity === this.embeddedIdentity) return;
    // A selected local file belongs to this new record only. Any other target switch resets it.
    const fromDraft =
      this.embeddedIdentity === target.kind + '::' + (this.embeddedLocale ?? '') &&
      !!target.key &&
      !!this.selectedFile &&
      this.editing();
    this.embeddedIdentity = identity;
    this.targetLoadVersion += 1;
    this.operationLoadVersion += 1;
    this.targetSearchGeneration += 1;
    this.targetKind = target.kind;
    this.targetKey = target.key;
    this.localeScope =
      this.embeddedLocale ?? (this.locale.toLowerCase().startsWith('ru') ? 'ru' : 'en');
    if (fromDraft) {
      this.invalidateReview();
      void this.loadTarget();
      return;
    }
    this.detail.set(null);
    this.publicPreviewUrl.set(null);
    this.publicPreviewFailed.set(false);
    this.publicPreviewLoading.set(false);
    this.targets.set([]);
    this.history.set([]);
    this.historyNextCursor.set(null);
    this.operation.set(null);
    this.editing.set(false);
    this.disableDialogOpen.set(false);
    this.newAttemptRequired.set(false);
    this.clearSelectedFile();
    this.rightsBasis = '';
    this.author = '';
    this.sourceUrl = '';
    this.rightsHolder = '';
    this.usageContext = '';
    this.legalNote = '';
    this.publicAttribution = '';
    this.generatedAttestation = false;
    this.invalidateReview();
    this.error.set('');
    this.notice.set('');
    if (!target.key) {
      this.detail.set({
        target: { ...target, label: '', parent_label: null, editorial_state: 'draft' },
        locale_scope: this.localeScope,
        active: null,
        history: [],
        history_next_cursor: null,
        latest_operation: null,
      });
      return;
    }
    void this.loadTarget();
  }

  private async loadTarget(
    kind: CatalogueLogoTargetKind = this.targetKind,
    key: string = this.targetKey,
    scope: CatalogueLogoLocaleScope = this.localeScope,
  ): Promise<void> {
    if (!key) return;
    const version = ++this.targetLoadVersion;
    this.targetLoading.set(true);
    this.publicPreviewUrl.set(null);
    this.publicPreviewFailed.set(false);
    this.publicPreviewLoading.set(false);
    try {
      const result = await firstValueFrom(this.api.getTarget(kind, key, undefined, scope));
      if (
        version !== this.targetLoadVersion ||
        this.targetKind !== kind ||
        this.targetKey !== key ||
        this.localeScope !== scope
      ) {
        return;
      }
      if (!this.detailMatchesContext(result, kind, key, scope)) {
        this.detail.set(null);
        this.publicPreviewUrl.set(null);
        this.publicPreviewFailed.set(false);
        this.publicPreviewLoading.set(false);
        this.showError(
          $localize`:@@catalogueLogoDetailMismatch:The Catalogue target response did not match the selected target.`,
        );
        return;
      }
      this.detail.set(result);
      this.history.set(result.history);
      this.historyNextCursor.set(result.history_next_cursor);
      if (
        this.embedded() &&
        scope !== 'default' &&
        !result.active &&
        !result.cleared &&
        !result.history.length &&
        !result.latest_operation
      ) {
        this.publicPreviewLoading.set(true);
        void this.loadPublicPreview(kind, key, scope, version);
      }
      const existing = this.targets().some((target) => target.key === result.target.key);
      if (!existing) this.targets.update((targets) => [result.target, ...targets]);
      if (
        !this.operation() &&
        result.latest_operation &&
        this.operationMatchesTarget(result.latest_operation)
      ) {
        this.operation.set(result.latest_operation);
      }
    } catch {
      if (
        version === this.targetLoadVersion &&
        this.targetKind === kind &&
        this.targetKey === key &&
        this.localeScope === scope
      ) {
        this.detail.set(null);
        this.publicPreviewUrl.set(null);
        this.publicPreviewFailed.set(false);
        this.publicPreviewLoading.set(false);
        this.showError(
          $localize`:@@catalogueLogoDetailError:Could not load this Catalogue target.`,
        );
      }
    } finally {
      if (version === this.targetLoadVersion) this.targetLoading.set(false);
    }
  }

  private async loadPublicPreview(
    kind: CatalogueLogoTargetKind,
    key: string,
    scope: 'ru' | 'en',
    version: number,
  ): Promise<void> {
    try {
      let url: string | null | undefined;
      if (kind === 'manufacturer') {
        const result = await firstValueFrom(this.catalogue.getManufacturer(key, scope));
        url = result.manufacturer.logo_url;
      } else if (kind === 'series') {
        const result = await firstValueFrom(this.catalogue.getSeries(key, scope));
        url = result.series.logo_url;
      } else {
        const result = await firstValueFrom(this.catalogue.listManufacturerGroups(scope));
        url = result.items.find((row) => row.key === key)?.logo_url;
      }
      if (
        version === this.targetLoadVersion &&
        this.targetKind === kind &&
        this.targetKey === key &&
        this.localeScope === scope
      ) {
        this.publicPreviewUrl.set(url || null);
      }
    } catch {
      // A missing public projection never creates an active logo or alters its CAS/history.
    } finally {
      if (version === this.targetLoadVersion) this.publicPreviewLoading.set(false);
    }
  }

  private async loadOperation(operationId: string): Promise<void> {
    const version = ++this.operationLoadVersion;
    try {
      const result = await firstValueFrom(this.api.getOperation(operationId));
      if (version !== this.operationLoadVersion) return;
      if (result.locale_scope !== this.localeScope) {
        this.showScopeMismatch();
        return;
      }
      if (this.targetKey && !this.operationMatchesTarget(result)) {
        this.showError(
          $localize`:@@catalogueLogoOperationTargetMismatch:This saved operation belongs to another Catalogue target.`,
        );
        return;
      }
      if (!this.targetKey) {
        this.targetKind = result.target_kind;
        this.targetKey = result.target_key;
        this.queueTargetSearch('');
        await this.loadTarget();
      }
      if (version !== this.operationLoadVersion || !this.operationMatchesTarget(result)) return;
      this.operation.set(result);
      if (result.status === 'succeeded') {
        this.notice.set($localize`:@@catalogueLogoActivatedShort:Logo activated`);
        this.resetFormAfterSuccess();
      } else if (result.status === 'succeeded_preview_unavailable') {
        this.notice.set(
          $localize`:@@catalogueLogoActivatedPreviewUnavailable:Logo activated. Its preview is temporarily unavailable.`,
        );
        this.resetFormAfterSuccess();
      } else if (this.operationNeedsFile(result)) {
        this.editing.set(true);
      }
    } catch {
      if (version === this.operationLoadVersion) {
        this.showError(
          $localize`:@@catalogueLogoStatusError:Could not check this activation right now.`,
        );
      }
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
      this.newAttemptRequired.set(true);
      this.editing.set(Boolean(this.selectedFile));
      this.showError(
        $localize`:@@catalogueLogoStaleError:The active logo changed before this operation completed. The reviewed replacement was not activated.`,
      );
      return;
    }
    if (!operation.retryable) this.newAttemptRequired.set(true);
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
    this.editing.set(false);
    this.newAttemptRequired.set(false);
    this.clearSelectedFile();
    this.rightsConfirmed = false;
    this.commandKey = crypto.randomUUID();
  }

  private captureCommand(): ReviewedLogoCommand | null {
    const file = this.selectedFile;
    const basis = this.rightsBasis;
    const target = this.detail()?.target;
    if (!file || !basis || !target || !this.canSubmit()) return null;
    return {
      file,
      payload: {
        target_kind: target.kind,
        target_key: target.key,
        locale_scope: this.localeScope,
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
      },
    };
  }

  private operationMatchesTarget(operation: CatalogueLogoOperation): boolean {
    return (
      operation.target_kind === this.targetKind &&
      operation.target_key === this.targetKey &&
      operation.locale_scope === this.localeScope
    );
  }

  private detailMatchesContext(
    detail: CatalogueLogoTargetDetail,
    kind: CatalogueLogoTargetKind,
    key: string,
    scope: CatalogueLogoLocaleScope,
  ): boolean {
    return (
      detail.target.kind === kind &&
      detail.target.key === key &&
      detail.locale_scope === scope &&
      (!detail.active || detail.active.locale_scope === scope) &&
      detail.history.every((row) => row.locale_scope === scope) &&
      (!detail.latest_operation ||
        (detail.latest_operation.target_kind === kind &&
          detail.latest_operation.target_key === key &&
          detail.latest_operation.locale_scope === scope))
    );
  }

  private intentMatchesContext(intent: CatalogueLogoUploadIntent): boolean {
    return (
      this.operationMatchesTarget(intent.operation) &&
      intent.logo.target_kind === this.targetKind &&
      intent.logo.target_key === this.targetKey &&
      intent.logo.locale_scope === this.localeScope &&
      intent.logo.id === intent.operation.logo_id
    );
  }

  private showScopeMismatch(): void {
    this.showError(
      $localize`:@@catalogueLogoOperationScopeMismatch:This response belongs to another logo language. Select that language before continuing.`,
    );
  }

  private showOperationMismatch(operation: CatalogueLogoOperation): void {
    if (operation.locale_scope !== this.localeScope) this.showScopeMismatch();
    else
      this.showError(
        $localize`:@@catalogueLogoOperationTargetMismatch:This saved operation belongs to another Catalogue target.`,
      );
  }

  private isLocaleScope(value: string | null): value is CatalogueLogoLocaleScope {
    return value === 'default' || value === 'ru' || value === 'en';
  }

  private clearSelectedFile(): void {
    this.selectedFile = null;
    this.revokePreview();
    if (this.fileInput) this.fileInput.nativeElement.value = '';
  }

  private revokePreview(): void {
    if (this.previewObjectUrl) URL.revokeObjectURL(this.previewObjectUrl);
    this.previewObjectUrl = null;
    this.previewUrl.set(null);
  }

  private async updateUrl(operationId: string | null): Promise<void> {
    if (this.embedded()) return;
    this.urlUpdateDepth += 1;
    try {
      await this.router.navigate([], {
        relativeTo: this.route,
        queryParams: {
          kind: this.targetKind,
          target: this.targetKey || null,
          locale_scope: this.localeScope === 'default' ? null : this.localeScope,
          operation: operationId,
          returnTo: this.returnTo,
        },
        queryParamsHandling: 'merge',
        replaceUrl: true,
      });
    } finally {
      this.urlUpdateDepth -= 1;
    }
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

  private queueTargetSearch(query: string): void {
    this.targetQuery = query;
    this.targetSearchGeneration += 1;
    this.targetNextCursor.set(null);
    this.targetLoading.set(true);
    this.searches.next({
      query,
      kind: this.targetKind,
      generation: this.targetSearchGeneration,
    });
  }

  private isCurrentTargetSearch(request: TargetSearchRequest): boolean {
    return (
      request.generation === this.targetSearchGeneration &&
      request.query === this.targetQuery &&
      request.kind === this.targetKind
    );
  }
}
