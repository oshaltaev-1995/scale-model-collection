import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import {
  CatalogueLogo,
  CatalogueLogoRightsBasis,
  CatalogueLogoService,
  CatalogueLogoTargetKind,
} from '../core/catalogue-logo.service';
import { CatalogueAuthoringService } from '../core/catalogue-authoring.service';
import { CatalogueService } from '../core/catalogue.service';

@Component({
  imports: [FormsModule, RouterLink],
  selector: 'app-catalogue-logo-page',
  styleUrl: './catalogue-logo-page.scss',
  templateUrl: './catalogue-logo-page.html',
})
export class CatalogueLogoPage implements OnInit {
  private readonly api = inject(CatalogueLogoService);
  private readonly authoring = inject(CatalogueAuthoringService);
  private readonly catalogue = inject(CatalogueService);
  protected readonly logos = signal<CatalogueLogo[]>([]);
  protected readonly targets = signal<
    { kind: CatalogueLogoTargetKind; key: string; label: string }[]
  >([]);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly notice = signal('');
  protected targetKind: CatalogueLogoTargetKind = 'series';
  protected targetKey = '';
  protected selectedFile: File | null = null;
  protected rightsBasis: CatalogueLogoRightsBasis | '' = '';
  protected sourceUrl = '';
  protected rightsHolder = '';
  protected author = '';
  protected usageContext =
    'Small authentic logo beside the corresponding Catalogue name and factual series information; not OMA VERSTAS branding or a partnership claim.';
  protected legalNote = '';
  protected publicAttribution = '';

  ngOnInit(): void {
    this.reload();
    Promise.all([
      firstValueFrom(this.authoring.list('manufacturers')),
      firstValueFrom(this.authoring.list('series')),
      firstValueFrom(this.catalogue.listManufacturerGroups()),
    ]).then(([manufacturers, series, groups]) =>
      this.targets.set([
        ...groups.items.map((row) => ({
          kind: 'manufacturer_group' as const,
          key: row.key,
          label: row.display_name || row.name || row.key,
        })),
        ...manufacturers
          .filter((row) => row.editorial_state !== 'archived')
          .map((row) => ({
            kind: 'manufacturer' as const,
            key: row.id,
            label: row.display_name_ru || row.display_name_en || row.name,
          })),
        ...series
          .filter((row) => row.editorial_state !== 'archived')
          .map((row) => ({
            kind: 'series' as const,
            key: row.id,
            label: row.display_name_ru || row.display_name_en || row.name,
          })),
      ]),
    );
  }

  protected availableTargets(): { kind: CatalogueLogoTargetKind; key: string; label: string }[] {
    return this.targets().filter((row) => row.kind === this.targetKind);
  }

  protected chooseFile(event: Event): void {
    this.selectedFile = (event.target as HTMLInputElement).files?.[0] ?? null;
  }

  protected async upload(): Promise<void> {
    const rightsBasis = this.rightsBasis;
    if (!this.selectedFile || !this.targetKey || !rightsBasis || !this.hasRightsEvidence()) return;
    this.busy.set(true);
    this.error.set('');
    try {
      const file = this.selectedFile;
      const intent = await firstValueFrom(
        this.api.createUploadIntent({
          target_kind: this.targetKind,
          target_key: this.targetKey,
          filename: file.name,
          media_type: file.type,
          rights_basis: rightsBasis,
          source_url: this.sourceUrl.trim() || null,
          rights_holder: this.rightsHolder || null,
          author: this.author || null,
          usage_context: this.usageContext,
          legal_note: this.legalNote,
          public_attribution: this.publicAttribution || null,
        }),
      );
      const body = new FormData();
      for (const [key, value] of Object.entries(intent.upload.fields)) body.append(key, value);
      body.append('file', file, file.name);
      const response = await fetch(intent.upload.url, {
        method: 'POST',
        body,
        credentials: 'omit',
      });
      if (!response.ok) throw new Error('upload failed');
      await firstValueFrom(this.api.finalize(intent.logo.id));
      this.selectedFile = null;
      this.notice.set(
        $localize`:@@catalogueLogoActivated:Logo activated. The previous active version, if any, was preserved and disabled.`,
      );
      this.reload();
    } catch {
      this.error.set(
        $localize`:@@catalogueLogoUploadError:Could not validate and activate the logo.`,
      );
    } finally {
      this.busy.set(false);
    }
  }

  protected disable(row: CatalogueLogo): void {
    if (this.busy() || row.status !== 'active') return;
    this.busy.set(true);
    this.api.disable(row.id).subscribe({
      next: () => {
        this.busy.set(false);
        this.reload();
      },
      error: () => {
        this.busy.set(false);
        this.error.set($localize`:@@catalogueLogoDisableError:Could not disable the logo.`);
      },
    });
  }

  protected hasRightsEvidence(): boolean {
    if (!this.rightsBasis) return false;
    if (!this.localArtwork() && !this.sourceUrl.trim()) return false;
    if (this.rightsBasis === 'statutory_exception') {
      return Boolean(this.author.trim() && this.publicAttribution.trim());
    }
    if (this.rightsBasis === 'licensed' || this.rightsBasis === 'rights_holder_permission') {
      return Boolean(this.rightsHolder.trim());
    }
    if (this.rightsBasis === 'own_work') return Boolean(this.author.trim());
    return true;
  }

  protected localArtwork(): boolean {
    return this.rightsBasis === 'own_work' || this.rightsBasis === 'generated';
  }

  private reload(): void {
    this.api.list().subscribe({
      next: (rows) => this.logos.set(rows),
      error: () =>
        this.error.set($localize`:@@catalogueLogoListError:Could not load Catalogue logos.`),
    });
  }
}
