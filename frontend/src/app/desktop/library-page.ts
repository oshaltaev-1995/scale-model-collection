import { localDay } from '../shelf/copy-history';
import { MOBILE_WORKSPACE } from '../mobile/mobile-mode';
import { InfoDisclosure } from '../ui/info-disclosure';
import { CatalogueChannel } from './catalogue-channel';
import { DesktopCatalogue } from './catalogue';
import { afterRenderEffect, Component, ElementRef, inject, signal, viewChild } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { DesktopWorkspace } from './workspace';
import { NativeRuntimeService } from '../core/native-runtime.service';
import { TELEGRAM_CHANNEL_HANDLE, TELEGRAM_CHANNEL_URL } from '../core/project-links';
import type { LocalRestorePreview } from '../core/local-collection.service';

@Component({
  imports: [FormsModule, RouterLink, InfoDisclosure],
  templateUrl: './library-page.html',
  styleUrl: './library-page.scss',
})
export class LibraryPage {
  protected readonly workspace = inject(DesktopWorkspace);
  protected readonly mobile = inject(MOBILE_WORKSPACE);
  protected readonly channelUrl = TELEGRAM_CHANNEL_URL;
  protected readonly channelHandle = TELEGRAM_CHANNEL_HANDLE;
  protected readonly channelFailed = signal(false);
  protected readonly shareReady = signal<Blob | null>(null);
  protected confirmation = '';
  protected remove(id: string, name: string) {
    return this.run(async () => {
      if (!this.mobile || id !== this.workspace.active() || !name || this.confirmation !== name)
        return;
      this.confirmation = '';
      this.shareReady.set(null);
      await this.db.deleteCollection(id);
      localStorage.removeItem('oma-desktop-stars.' + id);
      await this.workspace.start();
      if (!this.workspace.failed()) await this.router.navigateByUrl('/collections');
    });
  }
  protected share() {
    return this.run(async () => {
      const file = this.shareReady();
      if (file && (await this.native.saveBlob(file, this.fileName()))) this.shareReady.set(null);
    });
  }
  private fileName() {
    return 'OMA-Verstas-' + localDay() + '.zip';
  }

  private readonly db = this.workspace.storage;
  private readonly native = inject(NativeRuntimeService);
  private readonly router = inject(Router);
  protected readonly busy = signal(false);
  protected readonly error = signal<'backup' | 'collection' | null>(null);
  protected readonly preview = signal<LocalRestorePreview | null>(null);
  protected name = '';
  private readonly zipResult = viewChild<ElementRef<HTMLElement>>('zipResult');
  private readonly failure = viewChild<ElementRef<HTMLElement>>('failure');
  private file?: File;
  protected readonly updates = inject(CatalogueChannel);
  protected readonly reload = () => window.location.reload();
  constructor() {
    if (this.mobile) {
      // ZIP results appear below the button and can be covered by the fixed tab bar.
      afterRenderEffect(() => {
        if (this.busy()) return;
        const result = (this.failure() ?? this.zipResult())?.nativeElement;
        result?.focus({ preventScroll: true });
        result?.scrollIntoView?.({ block: 'nearest', inline: 'nearest' });
      });
    }
    void inject(DesktopCatalogue)
      .pack()
      .catch(() => this.updates.phase.set('failed'));
  }
  protected async openChannel(event: MouseEvent) {
    event.preventDefault();
    this.channelFailed.set(false);
    try {
      this.channelFailed.set(!(await this.native.openExternal(this.channelUrl)));
    } catch {
      this.channelFailed.set(true);
    }
  }
  private async run(task: () => Promise<void>) {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set(null);
    try {
      await task();
    } catch (error) {
      this.error.set(
        error instanceof Error && error.message.startsWith('LOCAL_RESTORE_')
          ? 'backup'
          : 'collection',
      );
    } finally {
      this.busy.set(false);
    }
  }
  protected async open(id: string) {
    this.workspace.select(id);
    await this.router.navigateByUrl('/collections');
  }
  protected create() {
    return this.run(async () => {
      if (!this.name.trim()) return;
      const library = await this.db.createCollection(this.name);
      this.workspace.libraries.set(await this.db.listCollections());
      await this.open(library.id);
    });
  }
  private clearTransfer() {
    this.shareReady.set(null);
    this.preview.set(null);
    this.file = undefined;
  }
  protected export() {
    return this.run(async () => {
      if (this.mobile) this.clearTransfer();
      const blob = await this.db.exportPortableZip(this.workspace.active());
      await this.db.inspectPortableZip(new File([blob], 'backup.zip'));
      // A slow export can exhaust the activation required by the iOS share sheet.
      if (this.mobile) this.shareReady.set(blob);
      else await this.native.saveBlob(blob, this.fileName());
    });
  }
  protected choose() {
    return this.run(async () => {
      this.clearTransfer();
      const selected = await this.native.pickPortableZip();
      this.file = selected?.file;
      if (this.file) this.preview.set(await this.db.inspectPortableZip(this.file));
    });
  }
  protected restore() {
    return this.run(async () => {
      if (!this.file || !this.preview()) return;
      const { collectionIds } = await this.db.restorePortableCollections(this.file);
      this.file = undefined;
      this.preview.set(null);
      const libraries = await this.db.listCollections();
      this.workspace.libraries.set(libraries);
      if (collectionIds[0]) await this.open(collectionIds[0]);
    });
  }
}
