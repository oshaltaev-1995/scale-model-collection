import { KeyValuePipe } from '@angular/common';
import { Component, OnDestroy, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import {
  isLocalTrash,
  LocalCollection,
  LocalCollectionItem,
  LocalCollectionService,
  LocalCollectionStats,
  LocalPhoto,
  LocalRestorePreview,
} from '../core/local-collection.service';
import { NativeRuntimeService } from '../core/native-runtime.service';
import { PhotoViewer, PhotoViewerImage } from '../ui/photo-viewer';

const LOCAL_COLLECTION_SELECTION_KEY = 'oma-verstas.local-collection.selected';

@Component({
  selector: 'app-local-collections-page',
  imports: [FormsModule, KeyValuePipe, PhotoViewer],
  templateUrl: './local-collections-page.html',
  styleUrl: './local-collections-page.scss',
})
export class LocalCollectionsPage implements OnInit, OnDestroy {
  private readonly storage = inject(LocalCollectionService);
  protected readonly native = inject(NativeRuntimeService);
  protected readonly collections = signal<LocalCollection[]>([]);
  protected readonly selectedId = signal('');
  protected readonly trash = signal<LocalCollectionItem[]>([]);
  protected readonly items = signal<LocalCollectionItem[]>([]);
  protected readonly selectedItem = signal<LocalCollectionItem | null>(null);
  protected readonly photos = signal<(LocalPhoto & { url: string })[]>([]);
  protected readonly photoLoadPending = signal(false);
  protected readonly photoLoadError = signal('');
  protected readonly photoViewerId = signal('');
  protected readonly photoViewerImages = computed<PhotoViewerImage[]>(() =>
    this.photos().map((photo) => ({
      id: photo.id,
      src: photo.url,
      alt: photo.filename,
      caption: photo.filename,
    })),
  );
  protected readonly itemPhotoUrls = signal<Record<string, string>>({});
  protected readonly stats = signal<LocalCollectionStats | null>(null);
  protected readonly busy = signal(false);
  protected readonly status = signal('');
  protected readonly error = signal('');
  protected readonly persistence = signal<boolean | null>(null);
  protected readonly estimate = signal<StorageEstimate | null>(null);
  protected readonly restoreFeedback = signal(false);
  protected readonly restorePreview = signal<LocalRestorePreview | null>(null);
  protected readonly restoreFilename = signal('');
  protected readonly showItemForm = signal(false);
  private editorPhotoGeneration = 0;
  private itemPhotoGeneration = 0;
  private itemListGeneration = 0;
  private operationGeneration = 0;
  private destroyed = false;
  private photoFocusAfterRefresh = '';
  protected newCollectionName = '';
  protected search = '';
  protected restoreFile: File | null = null;
  protected itemDraft = this.blankItem();

  async ngOnInit(): Promise<void> {
    await this.run(async () => {
      await this.refreshCollections();
      this.estimate.set(await this.storage.storageEstimate());
    });
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    this.operationGeneration += 1;
    this.itemListGeneration += 1;
    this.editorPhotoGeneration += 1;
    this.itemPhotoGeneration += 1;
    this.revokeEditorPhotoUrls();
    this.revokeItemPhotoUrls();
  }

  protected selectedCollection(): LocalCollection | undefined {
    return this.collections().find((row) => row.id === this.selectedId());
  }

  protected async requestPersistence(): Promise<void> {
    this.persistence.set(await this.storage.requestPersistentStorage());
  }

  protected async createCollection(): Promise<void> {
    await this.run(async () => {
      const collection = await this.storage.createCollection(this.newCollectionName);
      this.newCollectionName = '';
      await this.refreshCollections(collection.id);
      this.status.set(
        $localize`:@@localCollectionCreated:Local collection created on this device.`,
      );
    });
  }

  protected async selectCollection(value: string): Promise<void> {
    this.resetOperationContext();
    this.resetEditorPhotoBoundary();
    this.selectedId.set(value);
    this.persistSelectedCollection(value);
    this.selectedItem.set(null);
    this.showItemForm.set(false);
    await this.refreshItems();
  }

  protected async deleteCollection(): Promise<void> {
    const collection = this.selectedCollection();
    if (!collection) return;
    if (
      !confirm(
        $localize`:@@localDeleteCollectionConfirm:Delete this local collection and all of its local photos? This cannot be undone.`,
      )
    )
      return;
    await this.run(async () => {
      await this.storage.deleteCollection(collection.id);
      await this.refreshCollections();
      this.status.set(
        $localize`:@@localCollectionDeleted:Local collection deleted from this device.`,
      );
    });
  }

  protected startNewItem(): void {
    this.resetOperationContext();
    this.resetEditorPhotoBoundary();
    this.selectedItem.set(null);
    this.itemDraft = this.blankItem();
    this.showItemForm.set(true);
  }

  protected async editItem(item: LocalCollectionItem): Promise<void> {
    this.resetOperationContext();
    if (this.selectedItem()?.id !== item.id) this.resetEditorPhotoBoundary();
    this.selectedItem.set(item);
    this.itemDraft = { ...item, characteristics: { ...item.characteristics } };
    this.showItemForm.set(true);
    await this.loadPhotos(item.id);
  }

  protected cancelItem(): void {
    this.resetOperationContext();
    this.resetEditorPhotoBoundary();
    this.selectedItem.set(null);
    this.showItemForm.set(false);
  }

  protected async retryPhotos(): Promise<void> {
    const item = this.selectedItem();
    if (!item || this.photoLoadPending()) return;
    await this.loadPhotos(item.id);
  }

  protected async saveItem(): Promise<void> {
    const collectionId = this.selectedId();
    if (!collectionId) return;
    await this.run(async () => {
      const item = await this.storage.saveItem(collectionId, this.itemDraft);
      this.itemDraft = { ...item };
      this.selectedItem.set(item);
      await this.refreshItems();
      this.status.set($localize`:@@localItemSaved:Item saved locally.`);
    });
  }

  protected async restoreItem(item: LocalCollectionItem): Promise<void> {
    await this.run(async () => {
      await this.storage.restoreFromTrash(item);
      await this.refreshItems();
    });
  }

  protected async deleteItem(item: LocalCollectionItem): Promise<void> {
    if (
      !confirm(
        $localize`:@@localDeleteItemConfirm:Delete this local item and all its local photos from this device now? This cannot be undone.`,
      )
    )
      return;
    await this.run(async () => {
      await this.storage.deleteItem(item.id);
      this.cancelItem();
      await this.refreshItems();
      this.status.set($localize`:@@localItemDeleted:Local item deleted.`);
    });
  }

  protected async addPhotos(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const item = this.selectedItem();
    if (!item || !input.files?.length) return;
    const itemId = item.id;
    const collectionId = this.selectedId();
    await this.run(async (operation) => {
      for (const file of Array.from(input.files ?? [])) await this.storage.addPhoto(item.id, file);
      if (!this.isCurrentEditorOperation(operation, collectionId, itemId)) return;
      input.value = '';
      await this.loadPhotos(item.id);
      if (!this.isCurrentEditorOperation(operation, collectionId, itemId)) return;
      await this.refreshItemPhotos(this.items());
      if (!this.isCurrentEditorOperation(operation, collectionId, itemId)) return;
      await this.updateEstimate();
      if (!this.isCurrentEditorOperation(operation, collectionId, itemId)) return;
      this.status.set($localize`:@@localPhotosSaved:Photos saved on this device.`);
    });
  }

  protected async deletePhoto(photo: LocalPhoto): Promise<void> {
    if (!confirm($localize`:@@localDeletePhotoConfirm:Delete this local photo?`)) return;
    const item = this.selectedItem();
    const collectionId = this.selectedId();
    if (!item || photo.itemId !== item.id) return;
    await this.run(async (operation) => {
      const rows = this.photos();
      const index = rows.findIndex((row) => row.id === photo.id);
      this.photoFocusAfterRefresh = rows[index + 1]?.id ?? rows[index - 1]?.id ?? '';
      await this.storage.deletePhoto(photo);
      if (!this.isCurrentEditorOperation(operation, collectionId, item.id)) return;
      await this.loadPhotos(item.id);
      if (!this.isCurrentEditorOperation(operation, collectionId, item.id)) return;
      await this.refreshItemPhotos(this.items());
      if (!this.isCurrentEditorOperation(operation, collectionId, item.id)) return;
      await this.updateEstimate();
    });
  }

  protected async makePhotoPrimary(photo: LocalPhoto): Promise<void> {
    const item = this.selectedItem();
    if (!item || photo.itemId !== item.id || photo.isPrimary) return;
    const collectionId = this.selectedId();
    await this.run(async (operation) => {
      this.photoFocusAfterRefresh = photo.id;
      await this.storage.setPrimaryPhoto(item.id, photo.id);
      if (!this.isCurrentEditorOperation(operation, collectionId, item.id)) return;
      await this.loadPhotos(item.id);
      if (!this.isCurrentEditorOperation(operation, collectionId, item.id)) return;
      await this.refreshItemPhotos(this.items());
      if (!this.isCurrentEditorOperation(operation, collectionId, item.id)) return;
      this.status.set($localize`:@@localPhotoPrimarySaved:Primary photo updated.`);
    });
  }

  protected async movePhoto(photo: LocalPhoto, offset: -1 | 1): Promise<void> {
    const item = this.selectedItem();
    if (!item || photo.itemId !== item.id || !this.canMovePhoto(photo, offset)) return;
    const collectionId = this.selectedId();
    await this.run(async (operation) => {
      this.photoFocusAfterRefresh = photo.id;
      await this.storage.movePhoto(item.id, photo.id, offset);
      if (!this.isCurrentEditorOperation(operation, collectionId, item.id)) return;
      await this.loadPhotos(item.id);
      if (!this.isCurrentEditorOperation(operation, collectionId, item.id)) return;
      await this.refreshItemPhotos(this.items());
      if (!this.isCurrentEditorOperation(operation, collectionId, item.id)) return;
      this.status.set($localize`:@@localPhotoOrderSaved:Photo order updated.`);
    });
  }

  protected canMovePhoto(photo: LocalPhoto, offset: -1 | 1): boolean {
    const index = this.photos().findIndex((row) => row.id === photo.id);
    return index >= 0 && index + offset >= 0 && index + offset < this.photos().length;
  }

  protected async applySearch(): Promise<void> {
    await this.refreshItems();
  }

  private clearRestore(): void {
    this.restoreFile = null;
    this.restoreFilename.set('');
    this.restorePreview.set(null);
  }

  private async previewFile(file: File, generation: number): Promise<void> {
    this.restoreFilename.set(file.name);
    const preview = await this.storage.inspectPortableZip(file);
    if (!this.isCurrentOperation(generation)) return;
    this.restoreFile = file;
    this.restorePreview.set(preview);
  }

  protected async inspectRestore(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    await this.run(async (generation) => {
      this.clearRestore();
      if (file) await this.previewFile(file, generation);
    }, 'restore');
  }

  protected async inspectNativeRestore(): Promise<void> {
    await this.run(async (generation) => {
      this.clearRestore();
      const selected = await this.native.pickPortableZip();
      if (selected && this.isCurrentOperation(generation))
        await this.previewFile(selected.file, generation);
    }, 'restore');
  }

  protected async restore(): Promise<void> {
    const file = this.restoreFile;
    const preview = this.restorePreview();
    if (!file || !preview) return;
    await this.run(async () => {
      const result = await this.storage.importPortableZip(file);
      this.clearRestore();
      await this.refreshCollections();
      await this.updateEstimate();
      this.status.set(
        $localize`:@@localRestoreComplete:Restore complete. Collections · ${result.collections}:collections:, models · ${result.items}:items:, photos · ${result.photos}:photos:.`,
      );
    }, 'restore');
  }

  protected async exportCollection(): Promise<void> {
    const collection = this.selectedCollection();
    if (!collection) return;
    await this.run(async () => {
      const blob = await this.storage.exportPortableZip(collection.id);
      const filename = `${safeDownloadName(collection.name)}-portable-v1.3.zip`;
      if (this.native.isNative) {
        const saved = await this.native.saveBlob(blob, filename);
        if (!saved) return;
        this.status.set($localize`:@@localBackupCreated:Portable ZIP backup created.`);
        return;
      }
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = filename;
      anchor.click();
      URL.revokeObjectURL(url);
      this.status.set($localize`:@@localBackupCreated:Portable ZIP backup created.`);
    });
  }

  protected async openAccountMode(): Promise<void> {
    const locale = document.documentElement.lang === 'ru' ? 'ru' : 'en';
    await this.run(async () => {
      await this.native.openExternal(`https://omaverstas.com/${locale}/login`);
    });
  }

  protected storageUsage(): string {
    const value = this.estimate();
    if (!value?.usage || !value.quota)
      return $localize`:@@localStorageEstimateUnknown:Storage estimate unavailable.`;
    return `${formatBytes(value.usage)} / ${formatBytes(value.quota)}`;
  }

  protected editorTitle(): string {
    return this.selectedItem()
      ? $localize`:@@editLocalItem:Edit local item`
      : $localize`:@@addLocalItem:Add local item`;
  }

  protected itemPhotoUrl(itemId: string): string | undefined {
    return this.itemPhotoUrls()[itemId];
  }

  protected itemIdentity(item: LocalCollectionItem): string {
    return [item.modelManufacturer, item.series, item.scale].filter(Boolean).join(' · ');
  }

  protected itemPrice(item: LocalCollectionItem): string {
    return item.price === null ? '' : `${item.price}${item.currency ? ` ${item.currency}` : ''}`;
  }

  protected lifecycleLabel(status: string): string {
    const labels: Record<string, string> = {
      owned: $localize`:@@owned:Owned`,
      sold: $localize`:@@sold:Sold`,
      exchanged: $localize`:@@exchanged:Exchanged`,
      gifted: $localize`:@@gifted:Gifted`,
      lost: this.native.isNative
        ? $localize`:@@lost:Lost`
        : $localize`:@@historicalLossStatus:Reported lost`,
      disposed: this.native.isNative
        ? $localize`:@@disposed:Disposed`
        : $localize`:@@dispositionOther:Other disposition`,
    };
    return labels[status] ?? $localize`:@@localStatusUnknown:Status not specified`;
  }

  protected itemCardLabel(item: LocalCollectionItem): string {
    return $localize`:@@editLocalItemNamed:Edit ${item.name}:ITEM_NAME:`;
  }

  protected deletePhotoLabel(filename: string): string {
    return $localize`:@@deleteLocalPhotoNamed:Delete photo ${filename}:PHOTO_NAME:`;
  }

  protected makePhotoPrimaryLabel(filename: string): string {
    return $localize`:@@makeLocalPhotoPrimaryNamed:Make ${filename}:PHOTO_NAME: the primary photo`;
  }

  protected movePhotoLeftLabel(filename: string): string {
    return $localize`:@@moveLocalPhotoLeftNamed:Move ${filename}:PHOTO_NAME: earlier`;
  }

  protected movePhotoRightLabel(filename: string): string {
    return $localize`:@@moveLocalPhotoRightNamed:Move ${filename}:PHOTO_NAME: later`;
  }

  protected openPhotoViewer(photo: LocalPhoto): void {
    this.photoViewerId.set(photo.id);
  }

  private async refreshCollections(preferredId?: string): Promise<void> {
    const rows = await this.storage.listCollections();
    this.collections.set(rows.sort((a, b) => a.name.localeCompare(b.name)));
    const persistedId = this.persistedSelectedCollection();
    const selected =
      preferredId ??
      (rows.some((row) => row.id === this.selectedId())
        ? this.selectedId()
        : rows.some((row) => row.id === persistedId)
          ? persistedId
          : (rows[0]?.id ?? ''));
    this.selectedId.set(selected);
    this.persistSelectedCollection(selected);
    await this.refreshItems();
  }

  private persistedSelectedCollection(): string {
    try {
      return globalThis.localStorage?.getItem(LOCAL_COLLECTION_SELECTION_KEY) ?? '';
    } catch {
      return '';
    }
  }

  private persistSelectedCollection(collectionId: string): void {
    try {
      if (collectionId)
        globalThis.localStorage?.setItem(LOCAL_COLLECTION_SELECTION_KEY, collectionId);
      else globalThis.localStorage?.removeItem(LOCAL_COLLECTION_SELECTION_KEY);
    } catch {
      // Local collection data remains usable when preference storage is unavailable.
    }
  }

  private async refreshItems(): Promise<void> {
    const generation = ++this.itemListGeneration;
    const id = this.selectedId();
    if (!id) {
      this.items.set([]);
      this.trash.set([]);
      this.stats.set(null);
      this.revokeItemPhotoUrls();
      return;
    }
    let items: LocalCollectionItem[];
    let stats: LocalCollectionStats | null;
    try {
      [items, stats] = await Promise.all([
        this.storage.listItems(id, this.search),
        this.storage.stats(id),
      ]);
    } catch (error) {
      if (!this.destroyed && generation === this.itemListGeneration && this.selectedId() === id) {
        this.error.set(localError(error));
      }
      return;
    }
    if (this.destroyed || generation !== this.itemListGeneration || this.selectedId() !== id) {
      return;
    }
    const visible = items.filter((item) => !isLocalTrash(item));
    this.items.set(visible);
    this.trash.set(items.filter(isLocalTrash));
    this.stats.set(stats);
    await this.refreshItemPhotos(visible);
  }

  private async loadPhotos(itemId: string): Promise<void> {
    if (this.destroyed || this.selectedItem()?.id !== itemId || !this.showItemForm()) return;
    const generation = ++this.editorPhotoGeneration;
    this.photoLoadPending.set(true);
    this.photoLoadError.set('');
    const result: (LocalPhoto & { url: string })[] = [];
    let unavailable = false;
    let rows: LocalPhoto[];
    try {
      rows = await this.storage.listPhotos(itemId);
    } catch (error) {
      if (this.isCurrentPhotoLoad(itemId, generation)) {
        this.photoLoadPending.set(false);
        this.photoLoadError.set(localError(error));
      }
      return;
    }
    for (const photo of rows) {
      try {
        result.push({ ...photo, url: URL.createObjectURL(await this.storage.photoBlob(photo)) });
      } catch {
        unavailable = true;
      }
    }
    if (!this.isCurrentPhotoLoad(itemId, generation)) {
      for (const photo of result) URL.revokeObjectURL(photo.url);
      return;
    }
    this.revokeEditorPhotoUrls();
    this.photos.set(result);
    this.photoLoadPending.set(false);
    this.photoLoadError.set('');
    if (unavailable) {
      this.error.set(
        $localize`:@@localPhotoUnavailable:One or more local photos could not be opened. Your item data was not changed.`,
      );
    }
    this.restorePhotoFocus();
  }

  private isCurrentPhotoLoad(itemId: string, generation: number): boolean {
    return (
      !this.destroyed &&
      generation === this.editorPhotoGeneration &&
      this.selectedItem()?.id === itemId &&
      this.showItemForm()
    );
  }

  private resetEditorPhotoBoundary(): void {
    this.editorPhotoGeneration += 1;
    this.photoFocusAfterRefresh = '';
    this.photoViewerId.set('');
    this.photoLoadPending.set(false);
    this.photoLoadError.set('');
    this.revokeEditorPhotoUrls();
    this.photos.set([]);
  }

  private revokeEditorPhotoUrls(): void {
    for (const photo of this.photos()) URL.revokeObjectURL(photo.url);
  }

  private async refreshItemPhotos(items: LocalCollectionItem[]): Promise<void> {
    const generation = ++this.itemPhotoGeneration;
    const collectionId = this.selectedId();
    const urls: Record<string, string> = {};
    await Promise.all(
      items.map(async (item) => {
        try {
          const photos = await this.storage.listPhotos(item.id);
          const primary = photos.find((photo) => photo.isPrimary) ?? photos[0];
          if (primary) urls[item.id] = URL.createObjectURL(await this.storage.photoBlob(primary));
        } catch {
          // A missing local photo must not make the rest of the collection unreadable.
        }
      }),
    );
    if (
      this.destroyed ||
      generation !== this.itemPhotoGeneration ||
      this.selectedId() !== collectionId
    ) {
      for (const url of Object.values(urls)) URL.revokeObjectURL(url);
      return;
    }
    this.revokeItemPhotoUrls();
    this.itemPhotoUrls.set(urls);
  }

  private restorePhotoFocus(): void {
    const mediaId = this.photoFocusAfterRefresh;
    if (!mediaId) return;
    const itemId = this.selectedItem()?.id;
    const generation = this.editorPhotoGeneration;
    this.photoFocusAfterRefresh = '';
    setTimeout(() => {
      if (
        generation !== this.editorPhotoGeneration ||
        !itemId ||
        this.selectedItem()?.id !== itemId
      ) {
        return;
      }
      const card = [...document.querySelectorAll<HTMLElement>('[data-local-photo-id]')].find(
        (element) => element.dataset['localPhotoId'] === mediaId,
      );
      card?.querySelector<HTMLElement>('button')?.focus();
    });
  }

  private revokeItemPhotoUrls(): void {
    for (const url of Object.values(this.itemPhotoUrls())) URL.revokeObjectURL(url);
    this.itemPhotoUrls.set({});
  }

  private async updateEstimate(): Promise<void> {
    this.estimate.set(await this.storage.storageEstimate());
  }

  private async run(
    operation: (generation: number) => Promise<void>,
    location: 'main' | 'restore' = 'main',
  ): Promise<void> {
    this.restoreFeedback.set(location === 'restore');
    const generation = ++this.operationGeneration;
    this.busy.set(true);
    this.error.set('');
    this.status.set('');
    try {
      await operation(generation);
    } catch (error) {
      if (this.isCurrentOperation(generation)) this.error.set(localError(error));
    } finally {
      if (this.isCurrentOperation(generation)) this.busy.set(false);
    }
  }

  private isCurrentOperation(generation: number): boolean {
    return !this.destroyed && generation === this.operationGeneration;
  }

  private isCurrentEditorOperation(
    generation: number,
    collectionId: string,
    itemId: string,
  ): boolean {
    return (
      this.isCurrentOperation(generation) &&
      this.selectedId() === collectionId &&
      this.selectedItem()?.id === itemId &&
      this.showItemForm()
    );
  }

  private resetOperationContext(): void {
    this.restoreFeedback.set(false);
    this.operationGeneration += 1;
    this.busy.set(false);
    this.error.set('');
    this.status.set('');
  }

  private blankItem(): LocalCollectionItem {
    return {
      id: '',
      collectionId: '',
      name: '',
      modelManufacturer: '',
      issueNumber: '',
      series: '',
      scale: '',
      condition: 'unknown',
      lifecycleStatus: 'owned',
      holdingRole: 'collection',
      price: null,
      currency: null,
      acquisitionDate: null,
      notes: '',
      catalogueItemId: null,
      characteristics: {},
      createdAt: '',
      updatedAt: '',
    };
  }
}

function localError(error: unknown): string {
  const code = error instanceof Error ? error.message : '';
  const messages: Record<string, string> = {
    LOCAL_STORAGE_QUOTA: $localize`:@@localStorageQuotaError:This device has no space for the operation. Export a backup and free storage before retrying.`,
    LOCAL_RESTORE_ACCOUNT_DATA_UNSUPPORTED: $localize`:@@localAccountDataUnsupported:Account-data ZIP is not a Portable ZIP backup and cannot be restored here.`,
    LOCAL_RESTORE_CHECKSUM: $localize`:@@localRestoreChecksumError:The backup checksum does not match. Nothing was restored.`,
    LOCAL_RESTORE_PATH: $localize`:@@localRestorePathError:The ZIP contains an unsafe path. Nothing was restored.`,
    LOCAL_MONEY_INVALID: $localize`:@@localMoneyInvalid:Enter a non-negative amount with up to 16 digits before the decimal point and 4 after it.`,
    LOCAL_CURRENCY_INVALID: $localize`:@@localCurrencyInvalid:Use a three-letter currency code such as RUB or EUR.`,
  };
  return (
    messages[code] ??
    (code.startsWith('LOCAL_RESTORE_')
      ? $localize`:@@shelfZipInvalid:This file is not a valid OMA VERSTAS backup. Choose another ZIP.`
      : $localize`:@@localOperationError:The local operation could not be completed. Your existing local data was not replaced.`)
  );
}

function safeDownloadName(value: string): string {
  return (
    value
      .toLocaleLowerCase()
      .replace(/[^a-z0-9а-яё_-]+/giu, '-')
      .replace(/^-|-$/g, '') || 'collection'
  );
}

function formatBytes(value: number): string {
  if (value < 1024 * 1024) return `${Math.ceil(value / 1024)} KiB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MiB`;
}
