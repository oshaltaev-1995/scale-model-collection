import {
  Component,
  computed,
  DestroyRef,
  ElementRef,
  viewChild,
  inject,
  input,
  OnInit,
  output,
  signal,
} from '@angular/core';
import { firstValueFrom } from 'rxjs';
import { CollectionItem, CollectionService, ItemMedia } from '../core/collection.service';
import { nativeRuntimeAvailable } from '../core/native-runtime.service';
import { CataloguePreview, catalogueViewerUrl } from '../ui/catalogue-preview';
import { CatalogueImageActions } from '../ui/catalogue-image-actions';
import type { PhotoFramePosition } from '../core/photo-position';
import { ShelfPhotoFrames } from './shelf-photo-frames';
import { PhotoFrame, PhotoPositions } from '../ui/photo-frame';
import { InfoDisclosure } from '../ui/info-disclosure';
import { ShelfPhotoOrder } from './shelf-photo-order';
import { PhotoViewer } from '../ui/photo-viewer';
import {
  InvalidPhotoError,
  personalPhotoLimit,
  photoBytes,
  PhotoDraft,
  photoType,
  uploadPersonalPhoto,
} from './shelf-photo';

function derivative(row: ItemMedia, kind: 'thumbnail' | 'detail') {
  return (
    row.derivatives.find((d) => d.kind === kind)?.url ??
    row.derivatives.find((d) => d.kind === 'gallery')?.url ??
    ''
  );
}

@Component({
  selector: 'app-shelf-gallery',
  providers: [PhotoPositions, ShelfPhotoFrames],
  imports: [
    CataloguePreview,
    PhotoFrame,
    CatalogueImageActions,
    InfoDisclosure,
    PhotoViewer,
    ShelfPhotoOrder,
  ],
  templateUrl: './shelf-gallery.html',
  styleUrl: './shelf-gallery.scss',
})
export class ShelfGallery implements OnInit {
  readonly item = input.required<CollectionItem | null>();
  readonly editing = input.required<boolean>();
  readonly busy = input.required<boolean>();
  readonly retryUpload = input(false);
  readonly working = output<boolean>();
  readonly updated = output<CollectionItem>();
  readonly savePhotos = output<void>();
  readonly resetMessage = output<void>();
  protected readonly frames = inject(PhotoPositions);
  protected readonly frameSaves = inject(ShelfPhotoFrames);

  protected saveFrame({ id, value }: { id: string; value: PhotoFramePosition }) {
    if (this.media().some((row) => row.id === id)) void this.frameSaves.save(id, value);
  }

  private readonly api = inject(CollectionService);
  private readonly destroy = inject(DestroyRef);
  private readonly abort = new AbortController();
  private readonly media = signal<ItemMedia[]>([]);
  private readonly drafts = signal<PhotoDraft[]>([]);
  readonly pending = computed(() => this.drafts().length > 0);
  protected readonly limit = personalPhotoLimit;
  protected readonly managerOpen = signal(false);
  protected readonly manage = computed(() => this.editing() || this.managerOpen());
  protected readonly viewer = signal(false);
  protected readonly androidPicker =
    nativeRuntimeAvailable() && /Android/u.test(navigator.userAgent);
  protected replacingPhoto = false;
  private readonly photoSource = viewChild<ElementRef<HTMLDialogElement>>('photoSource');
  protected readonly error = signal('');
  readonly progress = signal('');
  protected readonly loading = signal(false);
  protected readonly unavailable = signal(false);
  protected readonly broken = signal(false);
  protected readonly selectedId = signal('');
  private readonly draftCover = signal('');
  protected readonly toRemove = signal<{ id: string; thumb: string; alt: string } | null>(null);
  private sequence = 0;
  private fetchVersion = 0;
  private poll?: ReturnType<typeof setTimeout>;
  private refreshed = new Map<string, number>();

  private readonly panel = viewChild<ElementRef<HTMLElement>>('panel');
  private readonly feedback = viewChild<ElementRef<HTMLElement>>('feedback');
  private readonly order = signal<string[]>([]);
  protected readonly dragging = signal('');
  protected readonly dropTarget = signal('');
  protected readonly ordering = signal(false);
  private readonly originals = computed(() => {
    const drafts = this.drafts();
    return [
      ...this.media()
        .filter(
          (row) =>
            row.processing_status !== 'failed' &&
            !drafts.some((d) => d.uploadId === row.id || d.replacesId === row.id),
        )
        .map((row) => ({
          id: row.id,
          alt: row.original_filename,
          src: derivative(row, 'detail'),
          thumb: derivative(row, 'thumbnail'),
          ready: row.processing_status === 'ready',
          awaiting: row.processing_status === 'awaiting_upload',
          local: false,
          primary: row.is_primary,
          replacement: false,
        })),
      ...drafts.map((d) => ({
        id: d.id,
        alt: d.file.name,
        src: d.preview,
        thumb: d.preview,
        ready: true,
        awaiting: false,
        local: true,
        primary: !!d.replacesId && this.media().some((m) => m.id === d.replacesId && m.is_primary),
        replacement: !!d.replacesId,
      })),
    ];
  });
  protected readonly photos = computed(() => {
    const list = this.originals();
    const order = this.order();
    if (!order.length) return list;
    const rank = new Map(order.map((id, i) => [id, i]));
    return [...list].sort(
      (a, b) => (rank.get(a.id) ?? order.length) - (rank.get(b.id) ?? order.length),
    );
  });
  protected readonly position = computed(() =>
    this.photos().findIndex((p) => p.id === this.active()?.id),
  );
  protected readonly cover = computed(
    () =>
      this.draftCover() ||
      this.photos().find((p) => p.primary)?.id ||
      this.originals().find((p) => p.ready)?.id,
  );
  protected readonly active = computed(
    () =>
      this.photos().find((p) => p.id === this.selectedId()) ??
      this.photos().find((p) => p.id === this.cover()) ??
      this.photos()[0],
  );
  protected readonly main = computed(() => {
    if (this.broken()) return '';
    const p = this.active();
    return p ? p.src : (this.item()?.display_image?.url ?? '');
  });
  protected readonly large = computed(() => {
    const list = this.photos().filter((p) => !!p.src);
    if (list.length) return list;
    const image = this.item()?.display_image;
    const src = !this.active() && this.main() && image ? catalogueViewerUrl(image) : this.main();
    return [{ id: 'catalogue', src, alt: this.item()?.name ?? '' }];
  });
  protected readonly atLimit = computed(() => this.photos().length >= this.limit);
  protected readonly processing = computed(() => this.photos().some((p) => !p.ready));
  protected readonly canManage = computed(
    () => !this.busy() && !this.ordering() && !this.loading() && !this.unavailable(),
  );

  focusProblem() {
    requestAnimationFrame(() => {
      if (this.destroy.destroyed) return;
      const notice = this.feedback()?.nativeElement;
      notice?.focus({ preventScroll: true });
      notice?.scrollIntoView?.({ block: 'center' });
    });
  }

  protected openManager() {
    this.managerOpen.set(true);
    requestAnimationFrame(() => {
      if (!this.destroy.destroyed && this.manage()) {
        const panel = this.panel()?.nativeElement;
        panel?.focus({ preventScroll: true });
        panel?.scrollIntoView?.({ block: 'nearest' });
      }
    });
  }

  protected startDrag(event: DragEvent, id: string) {
    if (!this.canManage() || !this.manage() || !event.dataTransfer) return;
    this.dragging.set(id);
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('text/plain', id);
  }

  protected dragOver(event: DragEvent, id: string) {
    if (!this.dragging()) return;
    event.preventDefault();
    this.dropTarget.set(id);
  }

  protected endDrag() {
    this.dragging.set('');
    this.dropTarget.set('');
  }

  protected drop(event: DragEvent, index: number) {
    event.preventDefault();
    const id = this.dragging();
    this.endDrag();
    if (id) void this.move(id, index);
  }

  protected async move(id: string, destination: number) {
    const ids = this.photos().map((p) => p.id);
    const from = ids.indexOf(id);
    if (
      !this.canManage() ||
      from < 0 ||
      from === destination ||
      destination < 0 ||
      destination >= ids.length
    )
      return;
    ids.splice(from, 1);
    ids.splice(destination, 0, id);
    this.select(id);
    this.order.set(ids);
    this.error.set('');
    // The server accepts only a complete set of persisted IDs. Keep drafts local until save.
    const item = this.item();
    if (!item || this.pending()) return;
    this.working.emit(true);
    try {
      await this.persistOrder(item.id);
    } finally {
      this.working.emit(false);
    }
  }

  private async persistOrder(itemId: string) {
    if (!this.order().length) return true;
    const ids = this.photos().map((p) => p.id);
    clearTimeout(this.poll);
    this.ordering.set(true);
    try {
      this.media.set(await firstValueFrom(this.api.reorderMedia(itemId, ids)));
      this.order.set([]);
      if (this.processing()) this.poll = setTimeout(() => void this.reload(itemId, 8, true), 2500);
      return true;
    } catch {
      this.order.set([]);
      if (this.destroy.destroyed) return false;
      await this.reload(itemId, 8, true);
      if (!this.unavailable()) {
        const saved = this.photos();
        if (saved.length === ids.length && saved.every((p, i) => p.id === ids[i])) return true;
        this.error.set(
          $localize`:@@shelfOrderFailed:Could not save the photo order. Try moving the photo again.`,
        );
      }
      return false;
    } finally {
      this.ordering.set(false);
    }
  }

  ngOnInit() {
    this.destroy.onDestroy(() => {
      this.abort.abort();
      clearTimeout(this.poll);
      this.releaseDrafts();
    });
    const row = this.item();
    if (
      row &&
      (row.personal_media_summary?.ready_count ||
        row.personal_media_summary?.processing_count ||
        row.display_image?.source === 'personal')
    )
      void this.reload(row.id);
  }

  private async reload(id: string, attempts = 8, refreshItem = false) {
    const version = ++this.fetchVersion;
    clearTimeout(this.poll);
    this.loading.set(true);
    try {
      const [rows, current] = await Promise.all([
        firstValueFrom(this.api.listMedia(id)),
        refreshItem ? firstValueFrom(this.api.getItem(id)) : undefined,
      ]);
      if (this.destroy.destroyed || version !== this.fetchVersion) return;
      this.frameSaves.restore(rows);
      this.media.set(rows);
      this.broken.set(false);
      if (current) this.updated.emit(current);
      if (this.unavailable()) this.error.set('');
      this.unavailable.set(false);
      if (this.processing() && attempts > 0) {
        this.poll = setTimeout(() => void this.reload(id, attempts - 1, true), 2500);
      }
    } catch {
      if (version === this.fetchVersion) {
        this.unavailable.set(true);
        this.error.set($localize`:@@shelfGalleryFailed:Could not load the other photos.`);
      }
    } finally {
      if (version === this.fetchVersion) this.loading.set(false);
    }
  }

  protected retry() {
    const row = this.item();
    if (row) void this.reload(row.id, 8, true);
  }

  protected refresh(id: string) {
    const now = Date.now();
    if (!this.item() || id.startsWith('local-') || now - (this.refreshed.get(id) ?? 0) < 10000) {
      if (id === (this.active()?.id ?? 'catalogue')) this.broken.set(true);
      return;
    }
    this.refreshed.set(id, now);
    this.retry();
  }

  protected select(id: string) {
    this.selectedId.set(id);
    this.broken.set(false);
  }

  protected pickPhoto(input: HTMLInputElement) {
    if (!this.canManage() || input.disabled) return;
    const dialog = this.photoSource()?.nativeElement;
    if (!dialog) {
      input.click();
      return;
    }
    this.replacingPhoto = !input.multiple;
    dialog.showModal();
  }

  protected choose(input: HTMLInputElement, replace = false) {
    const files = Array.from(input.files ?? []);
    input.value = '';
    if (!this.canManage() || !files.length) return;
    this.resetMessage.emit();
    this.error.set('');
    const current = replace ? this.active() : undefined;
    if (replace && (!current?.ready || files.length !== 1)) return;
    if (!replace && this.photos().length + files.length > this.limit) {
      this.error.set(
        $localize`:@@shelfFiveMax:Choose fewer files. Each model can have up to five photos.`,
      );
      return;
    }
    if (files.some((f) => !photoType(f) || !f.size)) {
      this.error.set($localize`:@@shelfInvalidPhoto:Choose a JPEG, PNG, WebP or HEIC photo.`);
      return;
    }
    if (files.some((f) => f.size > photoBytes)) {
      this.error.set($localize`:@@shelfPhotoTooLarge:Each photo must be 20 MiB or smaller.`);
      return;
    }
    const next: PhotoDraft[] = files.map((file) => ({
      id: 'local-' + ++this.sequence,
      file,
      preview: /hei[cf]/iu.test(photoType(file) ?? '') ? '' : URL.createObjectURL(file),
    }));
    if (current) {
      const prior = this.drafts().find((d) => d.id === current.id);
      const wasCover = this.cover() === current.id;
      const order = this.photos().map((p) => (p.id === current.id ? next[0].id : p.id));
      next[0].replacesId = prior ? prior.replacesId : current.id;
      if (prior) this.discard(prior);
      if (wasCover) this.draftCover.set(next[0].id);
      this.order.set(order);
    }
    this.drafts.update((list) => [...list, ...next]);
    this.select(next[0].id);
    this.managerOpen.set(true);
  }

  private releaseDrafts() {
    for (const d of this.drafts()) if (d.preview) URL.revokeObjectURL(d.preview);
    this.order.set([]);
    this.drafts.set([]);
    this.draftCover.set('');
  }

  cancel() {
    this.releaseDrafts();
    this.select('');
    this.error.set('');
    this.resetMessage.emit();
    this.managerOpen.set(false);
  }

  private discard(d: PhotoDraft) {
    if (d.preview) URL.revokeObjectURL(d.preview);
    this.drafts.update((list) => list.filter((x) => x !== d));
    if (this.draftCover() === d.id) this.draftCover.set('');
  }

  async upload(id: string) {
    const batch = this.drafts();
    clearTimeout(this.poll);
    this.error.set('');
    try {
      for (const [index, d] of batch.entries()) {
        this.progress.set(index + 1 + ' / ' + batch.length);
        const row = await uploadPersonalPhoto(this.api, id, d, this.abort.signal);
        const frame = this.frames.saved(d.id, row.id);
        if (d.replacesId) this.frameSaves.forget(d.replacesId);
        if (frame) await this.frameSaves.save(row.id, frame);
        const chosen = this.draftCover() === d.id;
        this.order.update((ids) => ids.map((key) => (key === d.id ? row.id : key)));
        this.discard(d);
        // Keep the intended cover across a failed upload later in the same batch.
        if (chosen && !row.is_primary) this.draftCover.set(row.id);
        this.media.update((list) => [
          ...list.filter((m) => m.id !== row.id && m.id !== d.replacesId),
          row,
        ]);
        if (this.selectedId() === d.id) this.select(row.id);
      }
      const cover = this.draftCover();
      if (cover && this.photos().some((p) => p.id === cover && p.ready)) {
        try {
          await firstValueFrom(this.api.setPrimaryMedia(cover));
          this.markPrimary(cover);
        } catch {
          // Check the server after saving the order in case only the response was lost.
        }
      }
      const orderSaved = await this.persistOrder(id);
      if (this.draftCover()) {
        this.draftCover.set('');
        await this.reload(id, 8, true);
        if (!this.media().some((m) => m.id === cover && m.is_primary)) {
          this.select(cover);
          this.managerOpen.set(true);
          if (!this.unavailable() && orderSaved)
            this.error.set($localize`:@@shelfCoverFailed:Photo saved. Choose the cover again.`);
          return false;
        }
      }
      return orderSaved;
    } catch (error) {
      // An unacknowledged reservation has no server ID to merge with its preview yet.
      if (!this.destroy.destroyed && !this.drafts().some((d) => d.intent))
        await this.reload(id, 8, true);
      if (!this.destroy.destroyed && error instanceof InvalidPhotoError) {
        this.select(error.draftId);
        this.managerOpen.set(true);
      }
      throw error;
    } finally {
      this.progress.set('');
    }
  }

  private markPrimary(id: string) {
    this.media.update((list) => list.map((m) => ({ ...m, is_primary: m.id === id })));
    this.draftCover.set('');
  }

  protected async makeCover() {
    const p = this.active();
    if (!p?.ready || !this.canManage()) return;
    if (p.local) {
      this.draftCover.set(p.id);
      return;
    }
    if (p.primary) {
      this.draftCover.set('');
      return;
    }
    await this.change(p.id, false);
  }

  protected askRemove(dialog: HTMLDialogElement) {
    const p = this.active();
    if (!p || !this.canManage()) return;
    if (p.local) {
      const draft = this.drafts().find((d) => d.id === p.id)!;
      this.discard(draft);
      // A partial upload can leave an unsaved cover choice on an already uploaded
      // photo. Once the last draft is discarded there is no Save button for it.
      if (!this.pending()) this.draftCover.set('');
      this.order.update((ids) =>
        !this.pending()
          ? []
          : ids.flatMap((id) => (id !== p.id ? [id] : draft.replacesId ? [draft.replacesId] : [])),
      );
      this.select(draft.replacesId ?? '');
      if (!this.photos().length) this.managerOpen.set(false);
      this.error.set('');
      this.resetMessage.emit();
    } else {
      this.toRemove.set(p);
      dialog.showModal();
    }
  }

  protected async remove(dialog: HTMLDialogElement) {
    const p = this.toRemove();
    if (!p || !this.canManage()) return;
    dialog.close();
    await this.change(p.id, true);
  }

  private async change(id: string, remove: boolean) {
    const item = this.item();
    if (!item) return;
    clearTimeout(this.poll);
    this.working.emit(true);
    this.resetMessage.emit();
    this.error.set('');
    try {
      if (remove) {
        await firstValueFrom(this.api.deleteMedia(id));
        this.frameSaves.forget(id);
        if (this.draftCover() === id) this.draftCover.set('');
        this.media.update((list) => list.filter((m) => m.id !== id));
        if (!this.photos().length) this.managerOpen.set(false);
        this.select('');
      } else {
        await firstValueFrom(this.api.setPrimaryMedia(id));
        this.markPrimary(id);
      }
      await this.reload(item.id, 8, true);
    } catch {
      this.error.set(
        $localize`:@@shelfGalleryChangeFailed:Could not update the photos. Try again.`,
      );
    } finally {
      this.working.emit(false);
    }
  }
}
