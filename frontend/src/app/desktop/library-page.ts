import { CatalogueChannel } from './catalogue-channel';
import { DesktopCatalogue } from './catalogue';
import { Component, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { DesktopWorkspace } from './workspace';
import { NativeRuntimeService } from '../core/native-runtime.service';
import type { LocalRestorePreview } from '../core/local-collection.service';

@Component({
  imports: [FormsModule, RouterLink],
  templateUrl: './library-page.html',
  styleUrl: './library-page.scss',
})
export class LibraryPage {
  protected readonly workspace = inject(DesktopWorkspace);
  private readonly db = this.workspace.storage;
  private readonly native = inject(NativeRuntimeService);
  private readonly router = inject(Router);
  protected readonly busy = signal(false);
  protected readonly error = signal(false);
  protected readonly preview = signal<LocalRestorePreview | null>(null);
  protected name = '';
  private file?: File;
  protected readonly updates = inject(CatalogueChannel);
  protected readonly reload = () => window.location.reload();
  constructor() {
    void inject(DesktopCatalogue)
      .pack()
      .catch(() => this.updates.phase.set('failed'));
  }
  private async run(task: () => Promise<void>) {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set(false);
    try {
      await task();
    } catch {
      this.error.set(true);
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
  protected export() {
    return this.run(async () => {
      const blob = await this.db.exportPortableZip(this.workspace.active());
      await this.db.inspectPortableZip(new File([blob], 'backup.zip'));
      await this.native.saveBlob(
        blob,
        'OMA-Verstas-' + new Date().toISOString().slice(0, 10) + '.zip',
      );
    });
  }
  protected choose() {
    return this.run(async () => {
      this.preview.set(null);
      this.file = (await this.native.pickPortableZip())?.file;
      if (this.file) this.preview.set(await this.db.inspectPortableZip(this.file));
    });
  }
  protected restore() {
    return this.run(async () => {
      if (!this.file || !this.preview()) return;
      const previous = new Set(this.workspace.libraries().map((r) => r.id));
      await this.db.importPortableZip(this.file);
      this.file = undefined;
      this.preview.set(null);
      const libraries = await this.db.listCollections();
      this.workspace.libraries.set(libraries);
      const created = libraries.find((r) => !previous.has(r.id));
      if (created) await this.open(created.id);
    });
  }
}
