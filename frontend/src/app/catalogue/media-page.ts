import { CommonModule } from '@angular/common';
import { Component, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { firstValueFrom, finalize } from 'rxjs';

import {
  CatalogueMediaRightsBasis,
  CatalogueMediaSubmissionRightsBasis,
  CatalogueMediaService,
  CatalogueMediaSubmission,
} from '../core/catalogue-media.service';
import { CollectionService } from '../core/collection.service';
import { InfoDisclosure } from '../ui/info-disclosure';

@Component({
  imports: [CommonModule, FormsModule, InfoDisclosure],
  selector: 'app-catalogue-media-page',
  styleUrl: './media-page.scss',
  templateUrl: './media-page.html',
})
export class CatalogueMediaPage implements OnInit, OnDestroy {
  private readonly api = inject(CatalogueMediaService);
  private readonly catalogue = inject(CollectionService);
  private readonly route = inject(ActivatedRoute);

  protected readonly submissions = signal<CatalogueMediaSubmission[]>([]);
  protected readonly loading = signal(true);
  protected readonly submitting = signal(false);
  protected readonly error = signal('');
  protected readonly message = signal('');
  protected readonly targetLabel = signal('');
  protected readonly previewUrl = signal('');
  protected catalogueItemId = '';
  protected selectedFile: File | null = null;
  protected rightsBasis: CatalogueMediaSubmissionRightsBasis = 'own_work';
  protected sourceUrl = '';
  protected licenceName = '';
  protected licenceUrl = '';
  protected permissionReference = '';
  protected evidenceNote = '';
  protected attributionRequired = false;
  protected publicAttribution = '';
  protected caption = '';
  protected rightsConfirmed = false;
  private pollTimer?: ReturnType<typeof setTimeout>;

  ngOnInit(): void {
    this.catalogueItemId = this.route.snapshot.queryParamMap.get('catalogueItemId') ?? '';
    if (this.catalogueItemId) {
      this.catalogue.getCatalogueItem(this.catalogueItemId).subscribe({
        next: (item) => this.targetLabel.set(`${item.manufacturer.name} · ${item.name}`),
        error: () =>
          this.error.set(
            $localize`:@@catalogueMediaTargetError:The Catalogue target is unavailable.`,
          ),
      });
    }
    this.loadSubmissions();
  }

  ngOnDestroy(): void {
    if (this.pollTimer) clearTimeout(this.pollTimer);
    if (this.previewUrl()) URL.revokeObjectURL(this.previewUrl());
  }

  protected selectFile(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0] ?? null;
    if (this.previewUrl()) URL.revokeObjectURL(this.previewUrl());
    this.selectedFile = file;
    this.previewUrl.set(file ? URL.createObjectURL(file) : '');
    this.error.set('');
  }

  protected async submit(): Promise<void> {
    if (!this.selectedFile || !this.catalogueItemId || this.submitting()) return;
    const file = this.selectedFile;
    if (file.size > 20 * 1024 * 1024) {
      this.error.set($localize`:@@catalogueMediaErrorTooLarge:This image is larger than 20 MiB.`);
      return;
    }
    this.submitting.set(true);
    this.error.set('');
    this.message.set($localize`:@@catalogueMediaUploading:Uploading and validating image…`);
    try {
      const mediaType = this.uploadMediaType(file);
      const intent = await firstValueFrom(
        this.api.createUploadIntent(this.catalogueItemId, file.name, mediaType, null),
      );
      const body = new FormData();
      for (const [key, value] of Object.entries(intent.upload.fields)) body.append(key, value);
      body.append('file', file, file.name);
      const upload = await fetch(intent.upload.url, {
        method: 'POST',
        body,
        credentials: 'omit',
      });
      if (!upload.ok) throw new Error('CATALOGUE_MEDIA_DIRECT_UPLOAD_FAILED');
      await firstValueFrom(
        this.api.finalize(intent.submission.id, {
          rights_basis: this.rightsBasis,
          rights_confirmed: this.rightsConfirmed,
          source_url: this.sourceUrl.trim() || undefined,
          licence_name: this.licenceName.trim() || undefined,
          licence_url: this.licenceUrl.trim() || undefined,
          permission_reference: this.permissionReference.trim() || undefined,
          evidence_note: this.evidenceNote.trim() || undefined,
          attribution_required: this.attributionRequired,
          public_attribution: this.publicAttribution.trim() || undefined,
          caption: this.caption.trim() || undefined,
        }),
      );
      this.message.set(
        $localize`:@@catalogueMediaSubmitted:The image is processing and will remain pending until a reviewer decides.`,
      );
      this.resetForm();
      this.loadSubmissions(true);
    } catch (reason) {
      this.message.set('');
      this.error.set(this.api.errorMessage(reason));
    } finally {
      this.submitting.set(false);
    }
  }

  protected withdraw(row: CatalogueMediaSubmission): void {
    this.error.set('');
    this.api.withdraw(row.id).subscribe({
      next: () => {
        this.message.set(
          $localize`:@@catalogueMediaWithdrawn:The pending Catalogue image submission was withdrawn.`,
        );
        this.loadSubmissions();
      },
      error: (reason) => this.error.set(this.api.errorMessage(reason)),
    });
  }

  protected canWithdraw(row: CatalogueMediaSubmission): boolean {
    return ['awaiting_upload', 'quarantined', 'processing', 'pending_review'].includes(row.status);
  }

  protected statusLabel(status: CatalogueMediaSubmission['status']): string {
    const labels: Record<CatalogueMediaSubmission['status'], string> = {
      awaiting_upload: $localize`:@@catalogueMediaStatusAwaiting:Awaiting upload`,
      quarantined: $localize`:@@catalogueMediaStatusQuarantined:Processing queued`,
      processing: $localize`:@@catalogueMediaStatusProcessing:Processing`,
      pending_review: $localize`:@@catalogueMediaStatusPending:Pending review`,
      approved: $localize`:@@catalogueMediaStatusApproved:Approved`,
      rejected: $localize`:@@catalogueMediaStatusRejected:Rejected`,
      withdrawn: $localize`:@@catalogueMediaStatusWithdrawn:Withdrawn`,
      hidden: $localize`:@@catalogueMediaStatusHidden:Hidden / unpublished`,
      duplicate: $localize`:@@catalogueMediaStatusDuplicate:Exact duplicate`,
      failed: $localize`:@@catalogueMediaStatusFailed:Processing failed`,
    };
    return labels[status];
  }

  protected rightsLabel(basis: CatalogueMediaRightsBasis | null): string {
    if (!basis) return '—';
    const labels: Record<CatalogueMediaRightsBasis, string> = {
      own_work: $localize`:@@catalogueMediaRightsOwnWork:Own work`,
      licensed: $localize`:@@catalogueMediaRightsLicensed:Licensed`,
      rights_holder_permission: $localize`:@@catalogueMediaRightsPermission:Rights-holder permission`,
      public_domain: $localize`:@@catalogueMediaRightsPublicDomain:Public domain`,
      generated: $localize`:@@catalogueMediaRightsGenerated:Generated illustration`,
    };
    return labels[basis];
  }

  protected derivative(row: CatalogueMediaSubmission): string {
    return row.derivatives.find((value) => value.kind === 'thumbnail')?.url ?? '';
  }

  private loadSubmissions(poll = false): void {
    this.loading.set(true);
    this.api
      .listMine()
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (page) => {
          this.submissions.set(page.items);
          if (
            poll &&
            page.items.some((row) => ['quarantined', 'processing'].includes(row.status))
          ) {
            this.pollTimer = setTimeout(() => this.loadSubmissions(true), 1500);
          }
        },
        error: (reason) => this.error.set(this.api.errorMessage(reason)),
      });
  }

  private resetForm(): void {
    if (this.previewUrl()) URL.revokeObjectURL(this.previewUrl());
    this.previewUrl.set('');
    this.selectedFile = null;
    this.sourceUrl = '';
    this.licenceName = '';
    this.licenceUrl = '';
    this.permissionReference = '';
    this.evidenceNote = '';
    this.attributionRequired = false;
    this.publicAttribution = '';
    this.caption = '';
    this.rightsConfirmed = false;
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
}
