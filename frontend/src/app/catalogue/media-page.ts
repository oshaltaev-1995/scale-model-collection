import { CommonModule } from '@angular/common';
import { Component, DestroyRef, inject, OnDestroy, OnInit, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink, UrlTree } from '@angular/router';
import { distinctUntilChanged, firstValueFrom, finalize, map, Subscription } from 'rxjs';

import {
  CatalogueMediaContentKind,
  CatalogueMediaPrototypeGranularity,
  CatalogueMediaRightsBasis,
  CatalogueMediaSubmissionRightsBasis,
  CatalogueMediaService,
  CatalogueMediaSubmission,
} from '../core/catalogue-media.service';
import { CatalogueService } from '../core/catalogue.service';
import { CatalogueAuthoringService } from '../core/catalogue-authoring.service';
import { InfoDisclosure } from '../ui/info-disclosure';
import {
  CatalogueMediaDestination,
  CatalogueMediaWorkspaceNav,
} from './catalogue-media-workspace-nav';

@Component({
  imports: [CatalogueMediaWorkspaceNav, CommonModule, FormsModule, InfoDisclosure, RouterLink],
  selector: 'app-catalogue-media-page',
  styleUrl: './media-page.scss',
  templateUrl: './media-page.html',
})
export class CatalogueMediaPage implements OnInit, OnDestroy {
  private readonly api = inject(CatalogueMediaService);
  private readonly catalogue = inject(CatalogueService);
  private readonly authoring = inject(CatalogueAuthoringService);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  protected readonly router = inject(Router);

  protected readonly submissions = signal<CatalogueMediaSubmission[]>([]);
  protected readonly loading = signal(true);
  protected readonly submissionPage = signal(1);
  protected readonly submissionPages = signal(1);
  protected readonly listError = signal('');
  private readonly failedPreviews = signal<ReadonlySet<string>>(new Set());
  protected readonly submitting = signal(false);
  protected readonly error = signal('');
  protected readonly message = signal('');
  protected readonly targetLabel = signal('');
  protected readonly previewUrl = signal('');
  protected catalogueItemId = '';
  protected selectedFile: File | null = null;
  protected contentKind: CatalogueMediaContentKind = 'photograph';
  protected prototypeGranularity: CatalogueMediaPrototypeGranularity = 'exact_modification';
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
  private clientRequestId: string | null = null;
  private pollTimer?: ReturnType<typeof setTimeout>;
  private pollingSubmissions = false;
  private submissionsRequest?: Subscription;
  private requestedSubmissionPage = 1;

  ngOnInit(): void {
    this.catalogueItemId = this.route.snapshot.queryParamMap.get('catalogueItemId') ?? '';
    if (this.catalogueItemId) {
      this.catalogue.getItem(this.catalogueItemId).subscribe({
        next: (item) => this.targetLabel.set(`${item.manufacturer.name} · ${item.name}`),
        error: () =>
          this.authoring.list('items').subscribe({
            next: (items) => {
              const item = items.find((candidate) => candidate.id === this.catalogueItemId);
              if (item) this.targetLabel.set(item.name);
              else
                this.error.set(
                  $localize`:@@catalogueMediaTargetError:The Catalogue target is unavailable.`,
                );
            },
            error: () =>
              this.error.set(
                $localize`:@@catalogueMediaTargetError:The Catalogue target is unavailable.`,
              ),
          }),
      });
    }
    this.route.queryParamMap
      .pipe(
        map((params) => {
          const value = params.get('submissions_page');
          return value && /^[1-9]\d{0,4}$/u.test(value) ? Number(value) : 1;
        }),
        distinctUntilChanged(),
        takeUntilDestroyed(this.destroyRef),
      )
      .subscribe((page) => {
        this.requestedSubmissionPage = page;
        this.loadSubmissions();
      });
  }

  ngOnDestroy(): void {
    if (this.pollTimer) clearTimeout(this.pollTimer);
    this.submissionsRequest?.unsubscribe();
    if (this.previewUrl()) URL.revokeObjectURL(this.previewUrl());
  }

  protected imagesReturn(): UrlTree {
    const value = this.route.snapshot.queryParamMap.get('return');
    if (value?.startsWith('/catalogue/media-review?')) {
      const tree = this.router.parseUrl(value);
      if (tree.queryParamMap.get('view') === 'images') return tree;
    }
    return this.router.createUrlTree(['/catalogue/media-review'], {
      queryParams: { view: 'images' },
    });
  }

  protected openWorkspace(view: CatalogueMediaDestination): void {
    const target =
      view === 'images'
        ? this.imagesReturn()
        : this.router.createUrlTree(['/catalogue/media-review'], {
            queryParams: view === 'models' ? {} : { view },
          });
    void this.router.navigateByUrl(target);
  }

  protected selectFile(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0] ?? null;
    if (this.previewUrl()) URL.revokeObjectURL(this.previewUrl());
    this.selectedFile = file;
    this.clientRequestId = file ? crypto.randomUUID() : null;
    this.previewUrl.set(file ? URL.createObjectURL(file) : '');
    this.error.set('');
  }

  protected contentKindChanged(event: Event): void {
    this.contentKind = (event.target as HTMLSelectElement).value as CatalogueMediaContentKind;
    if (this.contentKind === 'prototype_illustration') {
      this.rightsBasis = 'generated';
    } else if (this.rightsBasis === 'generated') {
      this.rightsBasis = 'own_work';
    }
  }

  protected rightsBasisChanged(event: Event): void {
    this.rightsBasis = (event.target as HTMLSelectElement)
      .value as CatalogueMediaSubmissionRightsBasis;
  }

  protected async submit(): Promise<void> {
    if (
      !this.selectedFile ||
      !this.catalogueItemId ||
      this.submitting() ||
      (this.contentKind === 'prototype_illustration' && !this.evidenceNote.trim())
    )
      return;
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
        this.api.createUploadIntent(this.catalogueItemId, file.name, mediaType, null, {
          contentKind: this.contentKind,
          prototypeGranularity:
            this.contentKind === 'prototype_illustration' ? this.prototypeGranularity : null,
          clientRequestId: this.clientRequestId,
        }),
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
        $localize`:@@catalogueMediaSubmitted:The image is processing and will remain pending until an Owner Admin makes the publication decision.`,
      );
      this.resetForm();
      if (this.requestedSubmissionPage === 1) this.loadSubmissions(true);
      else {
        this.pollingSubmissions = true;
        this.navigateToSubmissionsPage(1, true);
      }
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

  protected approve(row: CatalogueMediaSubmission): void {
    if (!row.review_fingerprint || this.submitting()) return;
    this.submitting.set(true);
    this.api
      .approve(row, $localize`:@@catalogueMediaOwnerApproval:Owner approved the manual candidate.`)
      .pipe(finalize(() => this.submitting.set(false)))
      .subscribe({
        next: () => {
          this.message.set(
            $localize`:@@catalogueMediaApprovedNotice:Candidate approved. Select it explicitly before suitability review.`,
          );
          this.loadSubmissions();
        },
        error: (reason) => this.error.set(this.api.errorMessage(reason)),
      });
  }

  protected selectCandidate(row: CatalogueMediaSubmission): void {
    if (this.submitting()) return;
    this.submitting.set(true);
    this.error.set('');
    this.message.set('');
    this.api
      .selectCandidate(row.id)
      .pipe(
        takeUntilDestroyed(this.destroyRef),
        finalize(() => this.submitting.set(false)),
      )
      .subscribe({
        next: (selected) => {
          if (selected.is_selected) {
            this.submissions.update((rows) =>
              rows.map((candidate) =>
                candidate.target.id === selected.target.id
                  ? { ...candidate, is_selected: candidate.id === selected.id }
                  : candidate,
              ),
            );
          }
          this.message.set(
            $localize`:@@catalogueMediaSelectedNotice:Candidate selected. Confirm that this image matches the model before publishing.`,
          );
          this.loadSubmissions();
        },
        error: (reason) => this.error.set(this.api.errorMessage(reason)),
      });
  }

  protected goToSubmissionsPage(page: number): void {
    if (this.loading() || page < 1 || page > this.submissionPages()) return;
    this.pollingSubmissions = false;
    this.navigateToSubmissionsPage(page);
  }

  private navigateToSubmissionsPage(page: number, replaceUrl = false): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { submissions_page: page > 1 ? page : null },
      queryParamsHandling: 'merge',
      replaceUrl,
    });
  }

  protected retrySubmissions(): void {
    this.loadSubmissions();
  }

  protected canApprove(row: CatalogueMediaSubmission): boolean {
    return row.status === 'pending_review' && !!row.review_fingerprint;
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
    const url = row.derivatives.find((value) => value.kind === 'thumbnail')?.url ?? '';
    return this.failedPreviews().has(url) ? '' : url;
  }

  protected previewUnavailable(url: string): void {
    this.failedPreviews.update((current) => new Set(current).add(url));
  }

  private loadSubmissions(poll = false): void {
    if (this.destroyRef.destroyed) return;
    this.pollingSubmissions ||= poll;
    if (this.pollTimer) clearTimeout(this.pollTimer);
    this.submissionsRequest?.unsubscribe();
    this.loading.set(true);
    this.listError.set('');
    this.submissionsRequest = this.api
      .listMine(this.requestedSubmissionPage, this.catalogueItemId)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (page) => {
          this.submissions.set(page.items);
          this.submissionPage.set(page.page);
          this.submissionPages.set(Math.max(1, Math.ceil(page.total / page.page_size)));
          this.failedPreviews.set(new Set());
          this.pollingSubmissions &&= page.items.some((row) =>
            ['quarantined', 'processing'].includes(row.status),
          );
          if (this.pollingSubmissions) {
            this.pollTimer = setTimeout(() => this.loadSubmissions(true), 1500);
          }
        },
        error: (reason) => this.listError.set(this.api.errorMessage(reason)),
      });
  }

  private resetForm(): void {
    if (this.previewUrl()) URL.revokeObjectURL(this.previewUrl());
    this.previewUrl.set('');
    this.selectedFile = null;
    this.clientRequestId = null;
    this.contentKind = 'photograph';
    this.prototypeGranularity = 'exact_modification';
    this.rightsBasis = 'own_work';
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
    if (['image/jpeg', 'image/png', 'image/webp'].includes(declared)) {
      return declared;
    }
    const extension = file.name.toLowerCase().split('.').pop();
    const types: Record<string, string> = {
      jpg: 'image/jpeg',
      jpeg: 'image/jpeg',
      png: 'image/png',
      webp: 'image/webp',
    };
    const inferred = extension ? types[extension] : undefined;
    if (!inferred) throw new Error('MEDIA_TYPE_UNSUPPORTED');
    return inferred;
  }
}
