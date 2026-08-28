import { HttpErrorResponse } from '@angular/common/http';
import {
  Component,
  computed,
  HostListener,
  inject,
  OnDestroy,
  OnInit,
  signal,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize, firstValueFrom } from 'rxjs';

import {
  Category,
  CharacteristicDefinition,
  CharacteristicValue,
  CollectionItem,
  CollectionService,
  CustomEvent,
  Disposition,
  HistoricalDate,
  AcquisitionRecord,
  ItemMedia,
  MediaDerivative,
  PackagingRecord,
  PhotoType,
  Valuation,
} from '../core/collection.service';
import { DisplayFormatService } from '../core/display-format.service';
import { colourSwatch } from '../ui/colour-swatch';
import { DialogFocusDirective } from '../ui/dialog-focus.directive';

type EditorItem = CollectionItem & { production_date: HistoricalDate | null };
type ItemDialog = 'valuation' | 'event' | 'disposition' | 'void-disposition' | null;

@Component({
  imports: [DialogFocusDirective, FormsModule, RouterLink],
  selector: 'app-item-page',
  templateUrl: './item-page.html',
})
export class ItemPage implements OnInit, OnDestroy {
  private readonly api = inject(CollectionService);
  private readonly display = inject(DisplayFormatService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  protected readonly item = signal<EditorItem | null>(null);
  protected readonly draft = signal<EditorItem | null>(null);
  protected readonly loading = signal(true);
  protected readonly saving = signal(false);
  protected readonly editing = signal(false);
  protected readonly photoManagement = signal(false);
  protected readonly actionMenuOpen = signal(false);
  protected readonly dialog = signal<ItemDialog>(null);
  protected readonly categories = signal<Category[]>([]);
  protected readonly definitions = signal<CharacteristicDefinition[]>([]);
  protected readonly values = signal<Record<string, unknown>>({});
  protected readonly saved = signal('');
  protected readonly error = signal('');
  protected readonly valuations = signal<Valuation[]>([]);
  protected readonly dispositions = signal<Disposition[]>([]);
  protected readonly customEvents = signal<CustomEvent[]>([]);
  protected readonly acquisition = signal<AcquisitionRecord | null>(null);
  protected readonly packaging = signal<PackagingRecord | null>(null);
  protected readonly packagingRecords = signal<PackagingRecord[]>([]);
  protected readonly media = signal<ItemMedia[]>([]);
  protected readonly selectedMediaId = signal('');
  protected readonly uploading = signal(false);
  protected readonly mediaMessage = signal('');
  protected readonly activeMediaCount = computed(
    () => this.media().filter((row) => row.processing_status !== 'failed').length,
  );
  protected readonly selectedMedia = computed(
    () =>
      this.media().find((row) => row.id === this.selectedMediaId()) ??
      this.media().find((row) => row.is_primary && row.processing_status === 'ready') ??
      this.media().find((row) => row.processing_status === 'ready') ??
      null,
  );
  protected readonly currentValuations = computed(() =>
    this.valuations().filter((row) => row.is_current && !row.voided_at),
  );
  protected readonly activeDisposition = computed(
    () => this.dispositions().find((row) => !row.voided_at) ?? null,
  );
  protected readonly categoryName = computed(
    () => this.categories().find((row) => row.id === this.item()?.category_id)?.name ?? '',
  );
  private mediaPoll: ReturnType<typeof setTimeout> | undefined;
  protected productionPrecision = '';
  protected productionStart = '';
  protected productionEnd = '';
  protected productionDisplay = '';
  protected acquisitionType = 'purchase';
  protected acquisitionPrecision: HistoricalDate['precision'] = 'exact_day';
  protected acquisitionStart = '';
  protected acquisitionEnd = '';
  protected acquisitionDisplay = '';
  protected acquisitionSeller = '';
  protected acquisitionSource = '';
  protected acquisitionPrice = '';
  protected acquisitionCurrency = '';
  protected acquisitionNotes = '';
  protected packagingPresence: PackagingRecord['presence'] = 'unknown';
  protected packagingKind: PackagingRecord['kind'] = 'unknown';
  protected packagingCondition: PackagingRecord['condition'] = 'unknown';
  protected packagingDescription = '';
  protected packagingPrecision: HistoricalDate['precision'] = 'exact_day';
  protected packagingStart = '';
  protected packagingEnd = '';
  protected packagingDisplay = '';
  protected packagingSeller = '';
  protected packagingSource = '';
  protected packagingPrice = '';
  protected packagingCurrency = '';
  protected packagingNotes = '';
  protected packagingEditId = '';
  protected valuationAmount = '';
  protected valuationCurrency = '';
  protected valuationSource = '';
  protected valuationNotes = '';
  protected valuationPrecision: HistoricalDate['precision'] = 'exact_day';
  protected valuationStart = '';
  protected valuationEnd = '';
  protected valuationDisplay = '';
  protected valuationCorrectionId = '';
  protected valuationCorrectionReason = '';
  protected dispositionKind: Disposition['kind'] = 'sale';
  protected dispositionPrecision: HistoricalDate['precision'] = 'exact_day';
  protected dispositionStart = '';
  protected dispositionEnd = '';
  protected dispositionDisplay = '';
  protected dispositionAmount = '';
  protected dispositionCurrency = '';
  protected dispositionCounterparty = '';
  protected dispositionChannel = '';
  protected dispositionNotes = '';
  protected dispositionVoidReason = '';
  protected customEventType: CustomEvent['event_type'] = 'note';
  protected customEventPrecision: HistoricalDate['precision'] = 'exact_day';
  protected customEventStart = '';
  protected customEventEnd = '';
  protected customEventDisplay = '';
  protected customEventTitle = '';
  protected customEventNotes = '';
  protected customEventEditId = '';
  private messageTimer: ReturnType<typeof setTimeout> | undefined;
  private dialogReturnFocus: HTMLElement | null = null;

  ngOnInit(): void {
    const id = this.route.snapshot.paramMap.get('itemId');
    if (!id) return;
    this.api
      .getItem(id)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (item) => {
          this.item.set(item);
          this.draft.set(structuredClone(item));
          this.productionPrecision = item.production_date?.precision ?? '';
          this.productionStart = item.production_date?.start ?? '';
          this.productionEnd = item.production_date?.end ?? '';
          this.productionDisplay = item.production_date?.display_text ?? '';
          this.loadCollectionData(item);
          this.loadHistory(item.id);
          this.loadSupportingRecords(item.id);
          this.loadMedia(item.id);
        },
        error: () => this.error.set($localize`:@@itemLoadError:Could not load the item.`),
      });
  }

  ngOnDestroy(): void {
    if (this.mediaPoll) clearTimeout(this.mediaPoll);
    if (this.messageTimer) clearTimeout(this.messageTimer);
  }

  private loadMedia(itemId: string, poll = true): void {
    this.api.listMedia(itemId).subscribe({
      next: (rows) => {
        this.media.set(rows);
        const current = this.selectedMediaId();
        if (!rows.some((row) => row.id === current && row.processing_status === 'ready')) {
          this.selectedMediaId.set(
            rows.find((row) => row.is_primary && row.processing_status === 'ready')?.id ??
              rows.find((row) => row.processing_status === 'ready')?.id ??
              '',
          );
        }
        if (
          poll &&
          rows.some((row) =>
            ['awaiting_upload', 'quarantined', 'processing'].includes(row.processing_status),
          )
        ) {
          if (this.mediaPoll) clearTimeout(this.mediaPoll);
          this.mediaPoll = setTimeout(() => this.loadMedia(itemId), 1500);
        }
      },
      error: () => this.error.set($localize`:@@mediaLoadError:Could not load private photos.`),
    });
  }

  protected derivative(
    row: ItemMedia | null,
    kind: MediaDerivative['kind'],
  ): MediaDerivative | null {
    return row?.derivatives.find((candidate) => candidate.kind === kind) ?? null;
  }

  protected async selectPhoto(row: ItemMedia): Promise<void> {
    if (row.processing_status !== 'ready') return;
    this.selectedMediaId.set(row.id);
    try {
      const grant = await firstValueFrom(this.api.getMediaReadGrant(row.id, 'detail'));
      this.media.update((rows) =>
        rows.map((candidate) =>
          candidate.id === row.id
            ? {
                ...candidate,
                derivatives: candidate.derivatives.map((value) =>
                  value.kind === 'detail'
                    ? { ...value, url: grant.url, url_expires_at: grant.expires_at }
                    : value,
                ),
              }
            : candidate,
        ),
      );
    } catch {
      this.error.set($localize`:@@mediaReadError:Could not open this private photo.`);
    }
  }

  protected async uploadFiles(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const files = [...(input.files ?? [])];
    const item = this.item();
    if (!item || files.length === 0 || this.uploading()) return;
    this.uploading.set(true);
    this.error.set('');
    try {
      for (const file of files) await this.uploadFile(item.id, file);
      this.mediaMessage.set(
        $localize`:@@mediaProcessingMessage:Upload complete. Private derivatives are processing.`,
      );
      this.loadMedia(item.id);
    } catch (reason) {
      this.error.set(this.mediaError(reason));
      this.loadMedia(item.id);
    } finally {
      this.uploading.set(false);
      input.value = '';
    }
  }

  private async uploadFile(itemId: string, file: File): Promise<void> {
    if (file.size > 20 * 1024 * 1024) throw new Error('MEDIA_FILE_TOO_LARGE');
    const mediaType = this.uploadMediaType(file);
    const intent = await firstValueFrom(this.api.createUploadIntent(itemId, file.name, mediaType));
    const body = new FormData();
    for (const [key, value] of Object.entries(intent.upload.fields)) body.append(key, value);
    body.append('file', file, file.name);
    let response: Response;
    try {
      response = await fetch(intent.upload.url, { method: 'POST', body, credentials: 'omit' });
    } catch (reason) {
      await firstValueFrom(this.api.deleteMedia(intent.media.id)).catch(() => undefined);
      throw reason;
    }
    if (!response.ok) {
      await firstValueFrom(this.api.deleteMedia(intent.media.id)).catch(() => undefined);
      throw new Error('MEDIA_DIRECT_UPLOAD_FAILED');
    }
    await firstValueFrom(this.api.finalizeUpload(intent.media.id));
  }

  private uploadMediaType(file: File): string {
    const declared = file.type.toLowerCase();
    if (['image/jpeg', 'image/png', 'image/webp', 'image/heic', 'image/heif'].includes(declared)) {
      return declared;
    }
    const extension = file.name.toLowerCase().split('.').pop();
    const types: Record<string, string> = {
      jpg: 'image/jpeg',
      jpeg: 'image/jpeg',
      png: 'image/png',
      webp: 'image/webp',
      heic: 'image/heic',
      heif: 'image/heif',
    };
    const inferred = extension ? types[extension] : undefined;
    if (!inferred) throw new Error('MEDIA_TYPE_UNSUPPORTED');
    return inferred;
  }

  private mediaError(reason: unknown): string {
    const responseCode =
      typeof reason === 'object' && reason !== null && 'error' in reason
        ? ((reason as { error?: { code?: string; detail?: { code?: string } } }).error?.detail
            ?.code ?? (reason as { error?: { code?: string } }).error?.code)
        : undefined;
    const code = responseCode ?? (reason instanceof Error ? reason.message : '');
    const messages: Record<string, string> = {
      MEDIA_FILE_TOO_LARGE: $localize`:@@mediaTooLarge:This photo is larger than 20 MiB.`,
      MEDIA_PHOTO_LIMIT_REACHED: $localize`:@@mediaLimitReached:An item can have at most 10 active photos.`,
      MEDIA_HEIF_DISABLED: $localize`:@@mediaHeifDisabled:HEIC/HEIF is temporarily unavailable. Convert the photo to JPEG, PNG or WebP.`,
      MEDIA_TYPE_UNSUPPORTED: $localize`:@@mediaUnsupported:Use JPEG, PNG, WebP, HEIC or HEIF.`,
      MEDIA_DIRECT_UPLOAD_FAILED: $localize`:@@mediaUploadFailed:The private upload failed. Please try again.`,
    };
    return (
      messages[code] ?? $localize`:@@mediaUploadFailed:The private upload failed. Please try again.`
    );
  }

  protected setPrimary(row: ItemMedia): void {
    this.api.setPrimaryMedia(row.id).subscribe({
      next: () => {
        this.selectedMediaId.set(row.id);
        this.loadMedia(row.collection_item_id, false);
      },
      error: () => this.error.set($localize`:@@mediaPrimaryError:Could not set the primary photo.`),
    });
  }

  protected movePhoto(row: ItemMedia, offset: -1 | 1): void {
    const item = this.item();
    const rows = this.media().filter((candidate) => candidate.processing_status !== 'failed');
    const index = rows.findIndex((candidate) => candidate.id === row.id);
    const target = index + offset;
    if (!item || index < 0 || target < 0 || target >= rows.length) return;
    const reordered = [...rows];
    [reordered[index], reordered[target]] = [reordered[target], reordered[index]];
    this.api
      .reorderMedia(
        item.id,
        reordered.map((candidate) => candidate.id),
      )
      .subscribe({
        next: (result) =>
          this.media.set([
            ...result,
            ...this.media().filter((candidate) => candidate.processing_status === 'failed'),
          ]),
        error: () => this.error.set($localize`:@@mediaOrderError:Could not reorder photos.`),
      });
  }

  protected canMovePhoto(row: ItemMedia, offset: -1 | 1): boolean {
    const rows = this.media().filter((candidate) => candidate.processing_status !== 'failed');
    const index = rows.findIndex((candidate) => candidate.id === row.id);
    return index >= 0 && index + offset >= 0 && index + offset < rows.length;
  }

  protected changePhotoType(row: ItemMedia, photoType: PhotoType | null): void {
    this.api.updateMediaType(row.id, photoType).subscribe({
      next: (updated) =>
        this.media.update((rows) =>
          rows.map((candidate) => (candidate.id === updated.id ? updated : candidate)),
        ),
      error: () => this.error.set($localize`:@@mediaTypeError:Could not update the photo type.`),
    });
  }

  protected removePhoto(row: ItemMedia): void {
    if (!globalThis.confirm($localize`:@@mediaDeleteConfirm:Delete this private photo?`)) return;
    this.api.deleteMedia(row.id).subscribe({
      next: () => this.loadMedia(row.collection_item_id, false),
      error: () => this.error.set($localize`:@@mediaDeleteError:Could not delete the photo.`),
    });
  }

  protected photoTypeLabel(value: PhotoType | null): string {
    if (value === null) return $localize`:@@photoUnspecified:Photo`;
    const labels: Record<PhotoType, string> = {
      general: $localize`:@@photoGeneral:General`,
      front: $localize`:@@photoFront:Front`,
      rear: $localize`:@@photoRear:Rear`,
      side: $localize`:@@photoSide:Side`,
      bottom: $localize`:@@photoBottom:Bottom`,
      interior: $localize`:@@photoInterior:Interior`,
      packaging: $localize`:@@photoPackaging:Packaging`,
      marking: $localize`:@@photoMarking:Marking`,
      defect: $localize`:@@photoDefect:Defect`,
      other: $localize`:@@photoOther:Other`,
    };
    return labels[value];
  }

  protected mediaStatusLabel(row: ItemMedia): string {
    if (row.processing_status === 'failed') {
      const failures: Record<string, string> = {
        MEDIA_UPLOAD_EXPIRED: $localize`:@@mediaExpired:Upload expired`,
        MEDIA_FILE_TOO_LARGE: $localize`:@@mediaTooLarge:This photo is larger than 20 MiB.`,
        MEDIA_DIMENSION_TOO_LARGE: $localize`:@@mediaDimensionTooLarge:Image width or height is too large.`,
        MEDIA_IMAGE_TOO_LARGE: $localize`:@@mediaPixelsTooLarge:Decoded image resolution is too large.`,
        MEDIA_CORRUPT: $localize`:@@mediaCorrupt:The photo file is corrupt.`,
        MEDIA_ANIMATED_NOT_SUPPORTED: $localize`:@@mediaAnimated:Animated or multi-frame photos are not supported.`,
        MEDIA_UNSUPPORTED_FORMAT: $localize`:@@mediaUnsupported:Use JPEG, PNG, WebP, HEIC or HEIF.`,
        MEDIA_TYPE_MISMATCH: $localize`:@@mediaUnsupported:Use JPEG, PNG, WebP, HEIC or HEIF.`,
        MEDIA_PROCESSING_FAILED: $localize`:@@mediaProcessingFailed:Photo processing failed. You can remove it and try again.`,
      };
      return failures[row.error_code ?? ''] ?? $localize`:@@mediaRejected:Photo rejected`;
    }
    if (row.processing_status === 'ready') return $localize`:@@mediaReady:Ready`;
    return $localize`:@@mediaProcessing:Processing`;
  }

  private reloadItem(): void {
    const item = this.item();
    if (!item) return;
    this.api.getItem(item.id).subscribe((updated) => {
      this.item.set(updated);
      this.draft.set(structuredClone(updated));
      this.loadHistory(updated.id);
      this.loadSupportingRecords(updated.id);
    });
  }

  private loadHistory(itemId: string): void {
    this.api.listValuations(itemId).subscribe((rows) => this.valuations.set(rows));
    this.api.listDispositions(itemId).subscribe((rows) => this.dispositions.set(rows));
    this.api.listCustomEvents(itemId).subscribe((rows) => this.customEvents.set(rows));
  }

  private loadSupportingRecords(itemId: string): void {
    this.api.getAcquisition(itemId).subscribe((row) => {
      this.acquisition.set(row);
      this.acquisitionType = row?.acquisition_type ?? 'purchase';
      this.acquisitionPrecision = row?.date?.precision ?? 'exact_day';
      this.acquisitionStart = row?.date?.start ?? '';
      this.acquisitionEnd = row?.date?.end ?? '';
      this.acquisitionDisplay = row?.date?.display_text ?? '';
      this.acquisitionSeller = row?.seller_name ?? '';
      this.acquisitionSource = row?.source ?? '';
      this.acquisitionPrice = row?.price ?? '';
      this.acquisitionCurrency = row?.currency ?? '';
      this.acquisitionNotes = row?.notes ?? '';
    });
    this.api.listPackaging(itemId).subscribe((rows) => {
      this.packagingRecords.set(rows);
      this.packaging.set(rows.find((row) => row.is_current && !row.voided_at) ?? null);
    });
  }

  protected startPackagingCorrection(row: PackagingRecord): void {
    this.packagingEditId = row.id;
    this.packagingPresence = row.presence;
    this.packagingKind = row.kind;
    this.packagingCondition = row.condition;
    this.packagingDescription = row.description ?? '';
    this.packagingPrecision = row.acquired_date?.precision ?? 'exact_day';
    this.packagingStart = row.acquired_date?.start ?? '';
    this.packagingEnd = row.acquired_date?.end ?? '';
    this.packagingDisplay = row.acquired_date?.display_text ?? '';
    this.packagingSeller = row.seller_name ?? '';
    this.packagingSource = row.source ?? '';
    this.packagingPrice = row.acquisition_price ?? '';
    this.packagingCurrency = row.currency ?? '';
    this.packagingNotes = row.notes ?? '';
    this.editing.set(true);
  }

  protected cancelPackagingCorrection(): void {
    this.resetPackagingForm();
  }

  private resetPackagingForm(): void {
    this.packagingEditId = '';
    this.packagingPresence = 'unknown';
    this.packagingKind = 'unknown';
    this.packagingCondition = 'unknown';
    this.packagingDescription = '';
    this.packagingPrecision = 'exact_day';
    this.packagingStart = '';
    this.packagingEnd = '';
    this.packagingDisplay = '';
    this.packagingSeller = '';
    this.packagingSource = '';
    this.packagingPrice = '';
    this.packagingCurrency = '';
    this.packagingNotes = '';
  }

  protected startEdit(): void {
    const item = this.item();
    if (!item) return;
    this.draft.set(structuredClone(item));
    this.productionPrecision = item.production_date?.precision ?? '';
    this.productionStart = item.production_date?.start ?? '';
    this.productionEnd = item.production_date?.end ?? '';
    this.productionDisplay = item.production_date?.display_text ?? '';
    this.clearMessages();
    this.editing.set(true);
  }

  protected cancelEdit(): void {
    const item = this.item();
    if (item) this.draft.set(structuredClone(item));
    this.clearMessages();
    this.editing.set(false);
  }

  protected openDialog(kind: Exclude<ItemDialog, null>, trigger?: EventTarget | null): void {
    this.dialogReturnFocus =
      trigger instanceof HTMLElement
        ? trigger
        : document.activeElement instanceof HTMLElement
          ? document.activeElement
          : null;
    this.actionMenuOpen.set(false);
    this.dialog.set(kind);
    setTimeout(() => document.querySelector<HTMLElement>('.dialog button')?.focus());
  }

  protected openDisposition(kind: Disposition['kind'], trigger?: EventTarget | null): void {
    this.dispositionKind = kind;
    this.openDialog('disposition', trigger);
  }

  protected closeDialog(): void {
    this.dialog.set(null);
    const target = this.dialogReturnFocus;
    this.dialogReturnFocus = null;
    setTimeout(() => target?.focus());
  }

  protected openPhotoManagement(trigger?: EventTarget | null): void {
    this.dialogReturnFocus =
      trigger instanceof HTMLElement
        ? trigger
        : document.activeElement instanceof HTMLElement
          ? document.activeElement
          : null;
    this.photoManagement.set(true);
  }

  protected closePhotoManagement(): void {
    this.photoManagement.set(false);
    const target = this.dialogReturnFocus;
    this.dialogReturnFocus = null;
    setTimeout(() => target?.focus());
  }

  @HostListener('document:keydown.escape')
  protected closeTransientUi(): void {
    if (this.dialog()) this.closeDialog();
    if (this.photoManagement()) this.closePhotoManagement();
    if (this.actionMenuOpen()) {
      this.actionMenuOpen.set(false);
      setTimeout(() => document.querySelector<HTMLElement>('.icon-action')?.focus());
    }
  }

  protected toggleActionMenu(): void {
    const opening = !this.actionMenuOpen();
    this.actionMenuOpen.set(opening);
    if (opening) setTimeout(() => document.querySelector<HTMLElement>('.menu button')?.focus());
  }

  protected restore(): void {
    const item = this.item();
    if (!item) return;
    this.api.restoreItem(item.id).subscribe((updated) => this.item.set(updated));
  }

  private loadCollectionData(item: CollectionItem): void {
    this.api.listCategories(item.collection_id).subscribe((rows) => this.categories.set(rows));
    this.api.listDefinitions(item.collection_id).subscribe((rows) => this.definitions.set(rows));
    this.api.getValues(item.id).subscribe((rows) => {
      this.values.set(Object.fromEntries(rows.map((row) => [row.definition_id, row.value])));
    });
  }

  protected setValue(definitionId: string, value: unknown): void {
    this.values.update((values) => ({ ...values, [definitionId]: value }));
  }

  protected toggleMulti(definitionId: string, option: string, checked: boolean): void {
    const current = this.values()[definitionId];
    const values = Array.isArray(current)
      ? current.filter((value): value is string => typeof value === 'string')
      : [];
    this.setValue(
      definitionId,
      checked ? [...new Set([...values, option])] : values.filter((value) => value !== option),
    );
  }

  protected multiChecked(definitionId: string, option: string): boolean {
    const value = this.values()[definitionId];
    return Array.isArray(value) && value.includes(option);
  }

  protected saveOverview(): void {
    const item = this.item();
    const draft = this.draft();
    if (!item || !draft || this.saving()) return;
    const production_date = this.historicalDate(
      this.productionPrecision,
      this.productionStart,
      this.productionEnd,
      this.productionDisplay,
    );
    if (this.productionPrecision && !production_date) {
      this.error.set(
        $localize`:@@productionDateValidation:Complete the production date for the selected precision.`,
      );
      return;
    }
    if (!draft.name.trim()) {
      this.error.set($localize`:@@itemNameValidation:Enter an item name.`);
      return;
    }
    this.clearMessages();
    this.saving.set(true);
    this.api
      .updateItem(item.id, {
        name: draft.name,
        vehicle_type: draft.vehicle_type,
        prototype_brand: draft.prototype_brand,
        prototype_model: draft.prototype_model,
        model_manufacturer: draft.model_manufacturer,
        model_number: draft.model_number,
        article_number: draft.article_number,
        series: draft.series,
        scale: draft.scale,
        colour: draft.colour,
        production_date,
        condition: draft.condition,
        category_id: draft.category_id,
        description: draft.description,
        private_notes: draft.private_notes,
      })
      .pipe(finalize(() => this.saving.set(false)))
      .subscribe({
        next: (updated) => {
          this.item.set(updated);
          this.draft.set(structuredClone(updated));
          this.editing.set(false);
          this.showSaved($localize`:@@overviewSaved:Overview saved.`);
        },
        error: (reason: unknown) =>
          this.error.set(
            this.validationMessage(
              reason,
              $localize`:@@overviewSaveError:Could not save overview.`,
            ),
          ),
      });
  }

  protected saveCharacteristics(): void {
    const item = this.item();
    if (!item || this.saving()) return;
    const values: CharacteristicValue[] = this.definitions()
      .filter((definition) => definition.is_active)
      .filter((definition) => {
        const value = this.values()[definition.id];
        return value !== undefined && value !== '' && (!Array.isArray(value) || value.length > 0);
      })
      .map((definition) => ({
        definition_id: definition.id,
        value:
          definition.value_type === 'date'
            ? this.historicalDate('exact_day', String(this.values()[definition.id]), '', '')
            : this.values()[definition.id],
      }));
    this.saving.set(true);
    this.api
      .putValues(item.id, values)
      .pipe(finalize(() => this.saving.set(false)))
      .subscribe({
        next: () => this.showSaved($localize`:@@characteristicsSaved:Characteristics saved.`),
        error: () =>
          this.error.set($localize`:@@characteristicsSaveError:Could not save characteristics.`),
      });
  }

  protected saveAcquisition(): void {
    const item = this.item();
    if (!item || this.saving()) return;
    const date = this.historicalDate(
      this.acquisitionPrecision,
      this.acquisitionStart,
      this.acquisitionEnd,
      this.acquisitionDisplay,
    );
    if ((this.acquisitionStart || this.acquisitionDisplay) && !date) {
      this.error.set($localize`:@@acquisitionDateValidation:Complete the acquisition date.`);
      return;
    }
    if (this.acquisitionPrice && !this.acquisitionCurrency.trim()) {
      this.error.set(
        $localize`:@@moneyCurrencyValidation:Enter a three-letter currency for the amount.`,
      );
      return;
    }
    this.clearMessages();
    this.saving.set(true);
    this.api
      .putAcquisition(item.id, {
        acquisition_type: this.acquisitionType,
        date,
        seller_name: this.acquisitionSeller || null,
        source: this.acquisitionSource || null,
        price: this.acquisitionPrice || null,
        currency: this.acquisitionPrice ? this.acquisitionCurrency : null,
        notes: this.acquisitionNotes || null,
      })
      .pipe(finalize(() => this.saving.set(false)))
      .subscribe({
        next: () => {
          this.loadSupportingRecords(item.id);
          this.showSaved($localize`:@@acquisitionSaved:Acquisition saved.`);
        },
        error: (reason: unknown) =>
          this.error.set(
            this.validationMessage(
              reason,
              $localize`:@@acquisitionSaveError:Could not save acquisition.`,
            ),
          ),
      });
  }

  protected savePackaging(): void {
    const item = this.item();
    if (!item || this.saving()) return;
    const acquiredDate = this.historicalDate(
      this.packagingPrecision,
      this.packagingStart,
      this.packagingEnd,
      this.packagingDisplay,
    );
    if ((this.packagingStart || this.packagingDisplay) && !acquiredDate) {
      this.error.set(
        $localize`:@@packagingDateValidation:Complete the packaging acquisition date.`,
      );
      return;
    }
    if (this.packagingPrice && !this.packagingCurrency.trim()) {
      this.error.set(
        $localize`:@@moneyCurrencyValidation:Enter a three-letter currency for the amount.`,
      );
      return;
    }
    this.clearMessages();
    this.saving.set(true);
    const input = {
      presence: this.packagingPresence,
      kind: this.packagingPresence === 'present' ? this.packagingKind : 'unknown',
      condition: this.packagingPresence === 'present' ? this.packagingCondition : 'unknown',
      description: this.packagingDescription || null,
      acquired_date: acquiredDate,
      seller_name: this.packagingSeller || null,
      source: this.packagingSource || null,
      acquisition_price: this.packagingPrice || null,
      currency: this.packagingPrice ? this.packagingCurrency : null,
      notes: this.packagingNotes || null,
    };
    const operation = this.packagingEditId
      ? this.api.correctPackaging(item.id, this.packagingEditId, input)
      : this.api.createPackaging(item.id, input);
    operation.pipe(finalize(() => this.saving.set(false))).subscribe({
      next: () => {
        this.resetPackagingForm();
        this.loadSupportingRecords(item.id);
        this.showSaved($localize`:@@packagingSaved:Packaging history saved.`);
      },
      error: (reason: unknown) =>
        this.error.set(
          this.validationMessage(
            reason,
            $localize`:@@packagingSaveError:Could not save packaging.`,
          ),
        ),
    });
  }

  protected voidPackaging(row: PackagingRecord): void {
    const item = this.item();
    if (!item || row.voided_at) return;
    const reason = globalThis.prompt(
      $localize`:@@voidPackagingReason:Why should this packaging record be voided?`,
    );
    if (!reason?.trim()) return;
    this.api.voidPackaging(item.id, row.id, reason.trim()).subscribe({
      next: () => this.loadSupportingRecords(item.id),
      error: () =>
        this.error.set($localize`:@@voidPackagingError:Could not void packaging record.`),
    });
  }

  protected move(): void {
    const item = this.item();
    if (!item) return;
    const role = item.holding_role === 'collection' ? 'duplicate' : 'collection';
    this.api.setHoldingRole(item.id, role).subscribe((updated) => this.item.set(updated));
  }

  protected moveLabel(): string {
    return this.item()?.holding_role === 'collection'
      ? $localize`:@@moveToDuplicates:Move to duplicates`
      : $localize`:@@moveToCollection:Move to collection`;
  }

  protected saveValuation(): void {
    const item = this.item();
    const valuationDate = this.historicalDate(
      this.valuationPrecision,
      this.valuationStart,
      this.valuationEnd,
      this.valuationDisplay,
    );
    if (
      !item ||
      this.saving() ||
      !valuationDate ||
      !this.valuationAmount ||
      !this.valuationCurrency.trim()
    )
      return;
    const input: Record<string, unknown> = {
      date: valuationDate,
      amount: this.valuationAmount,
      currency: this.valuationCurrency,
      source: this.valuationSource.trim() || null,
      notes: this.valuationNotes.trim() || null,
    };
    const request = this.valuationCorrectionId
      ? this.api.correctValuation(item.id, this.valuationCorrectionId, {
          ...input,
          reason: this.valuationCorrectionReason,
        })
      : this.api.addValuation(item.id, input);
    this.saving.set(true);
    request.pipe(finalize(() => this.saving.set(false))).subscribe({
      next: () => {
        this.resetValuationForm();
        this.loadHistory(item.id);
        this.closeDialog();
        this.showSaved($localize`:@@valuationSaved:Valuation saved.`);
      },
      error: () => this.error.set($localize`:@@valuationSaveError:Could not save valuation.`),
    });
  }

  protected startValuationCorrection(valuation: Valuation): void {
    this.valuationCorrectionId = valuation.id;
    this.valuationAmount = valuation.amount;
    this.valuationCurrency = valuation.currency;
    this.valuationSource = valuation.source ?? '';
    this.valuationNotes = valuation.notes ?? '';
    this.valuationPrecision = valuation.date.precision;
    this.valuationStart = valuation.date.start ?? '';
    this.valuationEnd = valuation.date.end ?? '';
    this.valuationDisplay = valuation.date.display_text ?? '';
    this.openDialog('valuation');
  }

  protected voidValuation(valuation: Valuation): void {
    const item = this.item();
    const reason = globalThis.prompt(
      $localize`:@@valuationVoidReason:Why is this valuation incorrect?`,
    );
    if (!item || !reason?.trim()) return;
    this.api.voidValuation(item.id, valuation.id, reason.trim()).subscribe({
      next: () => this.loadHistory(item.id),
      error: () => this.error.set($localize`:@@valuationVoidError:Could not void valuation.`),
    });
  }

  private resetValuationForm(): void {
    this.valuationAmount = '';
    this.valuationCurrency = '';
    this.valuationSource = '';
    this.valuationNotes = '';
    this.valuationPrecision = 'exact_day';
    this.valuationStart = '';
    this.valuationEnd = '';
    this.valuationDisplay = '';
    this.valuationCorrectionId = '';
    this.valuationCorrectionReason = '';
  }

  protected dispose(): void {
    const item = this.item();
    const occurred = this.historicalDate(
      this.dispositionPrecision,
      this.dispositionStart,
      this.dispositionEnd,
      this.dispositionDisplay,
    );
    if (!item || this.saving() || !occurred) return;
    const action = this.dispositionLabel(this.dispositionKind);
    if (!globalThis.confirm($localize`:@@dispositionConfirm:Confirm ${action}:action:?`)) return;
    this.saving.set(true);
    this.api
      .disposeItem(item.id, {
        kind: this.dispositionKind,
        date: occurred,
        amount:
          this.dispositionKind === 'sale' && this.dispositionAmount ? this.dispositionAmount : null,
        currency:
          this.dispositionKind === 'sale' && this.dispositionAmount
            ? this.dispositionCurrency
            : null,
        counterparty: this.dispositionCounterparty.trim() || null,
        channel: this.dispositionChannel.trim() || null,
        notes: this.dispositionNotes.trim() || null,
      })
      .pipe(finalize(() => this.saving.set(false)))
      .subscribe({
        next: () => {
          this.reloadItem();
          this.closeDialog();
          this.showSaved(
            $localize`:@@dispositionSaved:Disposition recorded. The item remains in Former Items until you archive it.`,
          );
        },
        error: () => this.error.set($localize`:@@dispositionError:Could not record disposition.`),
      });
  }

  protected voidActiveDisposition(disposition: Disposition): void {
    const item = this.item();
    if (!item || !this.dispositionVoidReason.trim()) return;
    if (
      !globalThis.confirm(
        $localize`:@@voidDispositionConfirm:Void this disposition and restore ownership?`,
      )
    )
      return;
    this.api.voidDisposition(item.id, disposition.id, this.dispositionVoidReason.trim()).subscribe({
      next: () => {
        this.dispositionVoidReason = '';
        this.reloadItem();
        this.closeDialog();
      },
      error: () => this.error.set($localize`:@@voidDispositionError:Could not void disposition.`),
    });
  }

  protected archive(): void {
    const item = this.item();
    if (!item || !globalThis.confirm($localize`:@@archiveConfirm:Archive this former item?`))
      return;
    this.api.archiveItem(item.id).subscribe((updated) => this.item.set(updated));
  }

  protected unarchive(): void {
    const item = this.item();
    if (!item) return;
    this.api.unarchiveItem(item.id).subscribe((updated) => this.item.set(updated));
  }

  protected softDelete(): void {
    const item = this.item();
    if (!item) return;
    const message = $localize`:@@deleteRecoveryConfirm:Delete this archived item? It will move to Recently Deleted and can be restored for 30 days. It is not permanently deleted now.`;
    if (!globalThis.confirm(message)) return;
    this.api.softDeleteItem(item.id).subscribe(() => void this.router.navigate(['/collections']));
  }

  protected saveCustomEvent(): void {
    const item = this.item();
    const occurred = this.historicalDate(
      this.customEventPrecision,
      this.customEventStart,
      this.customEventEnd,
      this.customEventDisplay,
    );
    if (!item || this.saving() || !occurred) return;
    const input = {
      event_type: this.customEventType,
      date: occurred,
      title: this.customEventTitle.trim() || null,
      notes: this.customEventNotes.trim() || null,
    };
    const request = this.customEventEditId
      ? this.api.updateCustomEvent(item.id, this.customEventEditId, input)
      : this.api.createCustomEvent(item.id, input);
    this.saving.set(true);
    request.pipe(finalize(() => this.saving.set(false))).subscribe({
      next: () => {
        this.resetCustomEventForm();
        this.loadHistory(item.id);
        this.closeDialog();
        this.showSaved($localize`:@@customEventSaved:History event saved.`);
      },
      error: () => this.error.set($localize`:@@customEventError:Could not save history event.`),
    });
  }

  protected editCustomEvent(event: CustomEvent): void {
    this.customEventEditId = event.id;
    this.customEventType = event.event_type;
    this.customEventPrecision = event.date.precision;
    this.customEventStart = event.date.start ?? '';
    this.customEventEnd = event.date.end ?? '';
    this.customEventDisplay = event.date.display_text ?? '';
    this.customEventTitle = event.title ?? '';
    this.customEventNotes = event.notes ?? '';
    this.openDialog('event');
  }

  protected deleteCustomEvent(event: CustomEvent): void {
    const item = this.item();
    if (
      !item ||
      !globalThis.confirm($localize`:@@removeHistoryConfirm:Remove this custom history event?`)
    )
      return;
    this.api.deleteCustomEvent(item.id, event.id).subscribe(() => this.loadHistory(item.id));
  }

  private resetCustomEventForm(): void {
    this.customEventEditId = '';
    this.customEventType = 'note';
    this.customEventPrecision = 'exact_day';
    this.customEventStart = '';
    this.customEventEnd = '';
    this.customEventDisplay = '';
    this.customEventTitle = '';
    this.customEventNotes = '';
  }

  protected dispositionLabel(kind: string): string {
    const labels: Record<string, string> = {
      sale: $localize`:@@dispositionSale:Sale`,
      exchange: $localize`:@@dispositionExchange:Exchange`,
      gift: $localize`:@@dispositionGift:Gift`,
      lost: $localize`:@@dispositionLost:Loss`,
      disposed: $localize`:@@dispositionDisposed:Disposed`,
      other: $localize`:@@dispositionOther:Other disposition`,
    };
    return labels[kind] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected lifecycleLabel(value: string): string {
    const labels: Record<string, string> = {
      owned: $localize`:@@lifecycleOwned:Owned`,
      sold: $localize`:@@lifecycleSold:Sold`,
      exchanged: $localize`:@@lifecycleExchanged:Exchanged`,
      gifted: $localize`:@@lifecycleGifted:Gifted`,
      lost: $localize`:@@lifecycleLost:Lost`,
      disposed: $localize`:@@lifecycleDisposed:Disposed`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected holdingRoleLabel(value: string): string {
    const labels: Record<string, string> = {
      collection: $localize`:@@currentCollection:Collection`,
      duplicate: $localize`:@@duplicates:Duplicates`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected hasExceptionalState(item: CollectionItem): boolean {
    return (
      item.lifecycle_status !== 'owned' ||
      item.holding_role === 'duplicate' ||
      Boolean(item.archived_at || item.deleted_at)
    );
  }

  protected colourStyle(value: string | null): string {
    return colourSwatch(value);
  }

  protected hasRecordedCharacteristics(): boolean {
    return this.definitions().some((definition) => this.characteristicValue(definition) !== '');
  }

  protected conditionLabel(value: string | null): string {
    if (!value) return '';
    const labels: Record<string, string> = {
      mint: $localize`:@@conditionMint:Mint`,
      excellent: $localize`:@@conditionExcellent:Excellent`,
      good: $localize`:@@conditionGood:Good`,
      fair: $localize`:@@conditionFair:Fair`,
      poor: $localize`:@@conditionPoor:Poor`,
      damaged: $localize`:@@conditionDamaged:Damaged`,
      unknown: $localize`:@@conditionUnknown:Unknown`,
      other: $localize`:@@conditionOther:Other`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected packagingKindLabel(value: PackagingRecord['kind']): string {
    const labels: Record<PackagingRecord['kind'], string> = {
      original: $localize`:@@packagingKindOriginal:Original`,
      replacement: $localize`:@@packagingKindReplacement:Replacement`,
      unknown: $localize`:@@conditionUnknown:Unknown`,
    };
    return labels[value];
  }

  protected packagingConditionLabel(value: PackagingRecord['condition']): string {
    const labels: Record<PackagingRecord['condition'], string> = {
      normal: $localize`:@@packagingConditionNormal:Normal`,
      damaged: $localize`:@@packagingConditionDamaged:Damaged`,
      unknown: $localize`:@@conditionUnknown:Unknown`,
    };
    return labels[value];
  }

  protected characteristicValue(definition: CharacteristicDefinition): string {
    const value = this.values()[definition.id];
    if (value === true) return $localize`:@@yes:Yes`;
    if (value === false) return $localize`:@@no:No`;
    if (Array.isArray(value)) return value.join(', ');
    if (value && typeof value === 'object' && 'precision' in value) {
      return this.dateLabel(value as HistoricalDate);
    }
    return value === undefined || value === null ? '' : String(value);
  }

  protected hasAdvancedFields(item: CollectionItem): boolean {
    return Boolean(
      item.prototype_brand || item.prototype_model || item.series || item.vehicle_type,
    );
  }

  protected hasSecondaryInformation(item: CollectionItem): boolean {
    return Boolean(
      this.hasAdvancedFields(item) ||
      this.hasRecordedCharacteristics() ||
      this.customEvents().length ||
      this.valuations().length ||
      this.packagingRecords().length,
    );
  }

  protected eventTypeLabel(value: string): string {
    const labels: Record<string, string> = {
      purchase: $localize`:@@acquisitionPurchase:Purchase`,
      inheritance: $localize`:@@acquisitionInheritance:Inheritance`,
      present: $localize`:@@packagingPresent:Present`,
      none: $localize`:@@packagingNone:None`,
      unknown: $localize`:@@conditionUnknown:Unknown`,
      valuation: $localize`:@@timelineValuation:Valuation`,
      sale: $localize`:@@dispositionSale:Sale`,
      exchange: $localize`:@@dispositionExchange:Exchange`,
      gift: $localize`:@@dispositionGift:Gift`,
      lost: $localize`:@@dispositionLost:Loss`,
      disposed: $localize`:@@dispositionDisposed:Disposed`,
      restoration: $localize`:@@eventRestoration:Restoration`,
      repair: $localize`:@@eventRepair:Repair`,
      defect: $localize`:@@eventDefect:Defect discovered`,
      replaced_part: $localize`:@@eventReplacedPart:Part replaced`,
      provenance: $localize`:@@eventProvenance:Provenance note`,
      note: $localize`:@@eventNote:Collector note`,
      other: $localize`:@@eventOther:Other`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected statusLabel(value: string): string {
    const labels: Record<string, string> = {
      voided: $localize`:@@voided:Voided`,
      superseded: $localize`:@@superseded:Superseded`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected valuationStatusLabel(valuation: Valuation): string {
    const superseded = this.valuations().some(
      (candidate) => candidate.supersedes_valuation_id === valuation.id,
    );
    return this.statusLabel(superseded ? 'superseded' : 'voided');
  }

  protected dateLabel(value: HistoricalDate | null): string {
    return this.display.historicalDate(value);
  }

  protected money(amount: string | null, currency: string | null): string {
    return this.display.money(amount, currency);
  }

  private historicalDate(
    precision: string,
    start: string,
    end: string,
    displayText: string,
  ): HistoricalDate | null {
    if (!precision || (precision !== 'unknown' && !start)) return null;
    if (precision === 'range' && !end) return null;
    if (precision === 'approximate' && !displayText.trim()) return null;
    if (precision === 'month') {
      const parsed = new Date(`${start}T00:00:00Z`);
      if (Number.isNaN(parsed.getTime())) return null;
      const year = parsed.getUTCFullYear();
      const month = parsed.getUTCMonth();
      const first = `${year}-${String(month + 1).padStart(2, '0')}-01`;
      const lastDay = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
      const last = `${year}-${String(month + 1).padStart(2, '0')}-${String(lastDay).padStart(2, '0')}`;
      return {
        precision: 'month',
        start: first,
        end: last,
        display_text: displayText.trim() || `${year}-${String(month + 1).padStart(2, '0')}`,
      };
    }
    if (precision === 'year') {
      const year = Number(start.slice(0, 4));
      if (!Number.isInteger(year) || year < 1 || year > 9999) return null;
      return {
        precision: 'year',
        start: `${String(year).padStart(4, '0')}-01-01`,
        end: `${String(year).padStart(4, '0')}-12-31`,
        display_text: displayText.trim() || String(year),
      };
    }
    return {
      precision: precision as HistoricalDate['precision'],
      start: precision === 'unknown' ? null : start,
      end: precision === 'unknown' || precision === 'exact_day' ? null : end || null,
      display_text: displayText || null,
    };
  }

  private clearMessages(): void {
    this.saved.set('');
    this.error.set('');
    if (this.messageTimer) clearTimeout(this.messageTimer);
  }

  private showSaved(message: string): void {
    this.clearMessages();
    this.saved.set(message);
    this.messageTimer = setTimeout(() => this.saved.set(''), 3500);
  }

  private validationMessage(reason: unknown, fallback: string): string {
    if (!(reason instanceof HttpErrorResponse) || reason.status !== 422) return fallback;
    const details = Array.isArray(reason.error?.detail) ? reason.error.detail : [];
    const field = details[0]?.loc?.at?.(-1);
    const fields: Record<string, string> = {
      name: $localize`:@@itemNameValidation:Enter an item name.`,
      production_date: $localize`:@@productionDateValidation:Complete the production date for the selected precision.`,
      date: $localize`:@@dateSectionValidation:Complete the date for the selected precision.`,
      currency: $localize`:@@moneyCurrencyValidation:Enter a three-letter currency for the amount.`,
      category_id: $localize`:@@categoryValidation:Choose a valid category from this collection.`,
    };
    return typeof field === 'string' && fields[field] ? fields[field] : fallback;
  }
}
