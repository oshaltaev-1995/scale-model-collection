import { catalogueNavigationState } from './catalogue-navigation-state';
import {
  Component,
  computed,
  DestroyRef,
  ElementRef,
  HostListener,
  inject,
  LOCALE_ID,
  OnDestroy,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { catchError, distinctUntilChanged, map, of, Subscription, switchMap } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { canAdministerSite } from '../core/catalogue-access';
import { AuthoringRecord, CatalogueAuthoringService } from '../core/catalogue-authoring.service';
import { CatalogueReportContext } from '../core/catalogue-report';
import { CatalogueItemReference, CatalogueService } from '../core/catalogue.service';
import { CataloguePreview } from '../ui/catalogue-preview';
import { EditorLeaveState, EditorUnsavedChangesDialog } from '../ui/editor-unsaved-changes';
import { CataloguePackaging } from './catalogue-packaging';
import { Packaging, packagingFor } from './catalogue-packaging-data';

@Component({
  selector: 'app-catalogue-guide-page',
  imports: [CataloguePreview, RouterLink, EditorUnsavedChangesDialog, CataloguePackaging],
  templateUrl: './catalogue-guide-page.html',
  styleUrl: './catalogue-guide-page.scss',
})
export class CatalogueGuidePage implements OnDestroy {
  protected readonly catalogueState = catalogueNavigationState();
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(CatalogueService);
  private readonly authoring = inject(CatalogueAuthoringService);
  private readonly destroy = inject(DestroyRef);
  private readonly auth = inject(AuthService);
  private readonly field = inject(LOCALE_ID).startsWith('ru') ? 'description_ru' : 'description_en';
  private editorRequest?: Subscription;
  private readonly editor = viewChild<ElementRef<HTMLTextAreaElement>>('editor');
  private readonly pencil = viewChild<ElementRef<HTMLButtonElement>>('pencil');

  protected readonly mayEdit = computed(() => canAdministerSite(this.auth.user()));
  protected readonly item = signal<(CatalogueItemReference & { packaging?: Packaging }) | null>(
    null,
  );
  protected readonly packaging = computed(() =>
    this.route.snapshot.data?.['offlineGuide']
      ? (this.item()?.packaging ?? null)
      : packagingFor(this.item()?.id, this.field === 'description_ru'),
  );
  private readonly packagingSection = viewChild('packagingSection', { read: ElementRef });
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  protected readonly selectedKey = signal('');
  protected readonly imageFailed = signal(false);
  protected readonly editRecord = signal<AuthoringRecord | null>(null);
  protected readonly busy = signal(false);
  protected readonly saved = signal(false);
  protected readonly draft = signal('');
  private readonly initial = signal('');
  protected readonly dirty = computed(
    () => !!this.editRecord() && this.draft().trim() !== this.initial().trim(),
  );
  protected readonly leave = new EditorLeaveState();

  constructor() {
    inject(CatalogueReportContext).register(() => this.reportSelection());
    this.auth.ensureInitialized().pipe(takeUntilDestroyed()).subscribe();
    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((query) => {
      this.selectedKey.set(query.get('generation') ?? '');
    });
    this.route.paramMap
      .pipe(
        map((params) => params.get('catalogueItemId') ?? ''),
        distinctUntilChanged(),
        switchMap((id) => {
          this.editorRequest?.unsubscribe();
          this.editRecord.set(null);
          this.busy.set(false);
          this.saved.set(false);
          this.loading.set(true);
          this.item.set(null);
          this.error.set('');
          this.imageFailed.set(false);
          return this.api.getItem(id).pipe(
            catchError((err) => {
              this.error.set(this.api.errorMessage(err));
              return of(null);
            }),
          );
        }),
        takeUntilDestroyed(),
      )
      .subscribe((item) => {
        this.item.set(item);
        if (this.packaging() && this.route.snapshot.fragment === 'packaging') {
          this.selectedKey.set('packaging');
        }
        this.loading.set(false);
      });
  }

  private reportSelection() {
    const item = this.item();
    const generation = item?.guide?.generations.find((stage) => stage.key === this.selectedKey());
    const query = this.route.snapshot.queryParamMap;
    // The guide preserves the model's selection until the reader changes chapters.
    if (generation?.key !== (query.get('generation') || undefined)) return { item, generation };
    const option = item?.guide?.options?.find((row) => row.id === query.get('execution'));
    if (!option) return { item, generation };
    const colourId = query.get('colour') ?? '';
    const shade = option.shades.find((row) => 'guide-' + row.key === colourId);
    const savedColour = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/iu.test(colourId);
    return {
      item,
      generation,
      execution: { id: option.id, name: option.name, designation: null },
      colour: shade || savedColour ? { id: colourId, name: shade?.name ?? '' } : null,
    };
  }

  protected jumpToPackaging(): void {
    const section = this.packagingSection();
    if (section) this.jump('packaging', section.nativeElement);
  }

  protected jump(key: string, section: Element): void {
    if (!(section instanceof HTMLElement)) return;
    this.selectedKey.set(key);
    section.focus({ preventScroll: true });
    section.scrollIntoView({ block: 'start' });
  }

  protected edit(): void {
    const item = this.item();
    if (!this.mayEdit() || !item?.guide || this.busy()) return;
    const fallback = item.guide.description;
    this.busy.set(true);
    this.saved.set(false);
    this.error.set('');
    this.editorRequest = this.authoring.get('items', item.id).subscribe({
      next: (record) => {
        this.busy.set(false);
        if (record.id !== item.id || record.editorial_state !== 'published') {
          this.error.set($localize`:@@guideUnavailable:This guide is unavailable.`);
          return;
        }
        const text = record[this.field] || fallback;
        this.editRecord.set(record);
        this.initial.set(text);
        this.draft.set(text);
        requestAnimationFrame(() => this.editor()?.nativeElement.focus());
      },
      error: (error) => this.fail(error),
    });
  }

  protected save(): void {
    const record = this.editRecord();
    const item = this.item();
    const text = this.draft().trim();
    if (
      !this.mayEdit() ||
      this.busy() ||
      !record ||
      !item?.guide ||
      item.id !== record.id ||
      !text ||
      !this.dirty()
    )
      return;
    this.error.set('');
    this.busy.set(true);
    const guide = item.guide;
    this.editorRequest = this.authoring
      .update('items', record, {
        name: record.name,
        [this.field]: text,
      })
      .subscribe({
        next: (result) => {
          this.item.set({ ...item, guide: { ...guide, description: result[this.field] || text } });
          this.busy.set(false);
          this.saved.set(true);
          this.cancel();
        },
        error: (error) => this.fail(error),
      });
  }

  protected cancel(): void {
    if (this.busy()) return;
    this.editRecord.set(null);
    this.error.set('');
    requestAnimationFrame(() => this.pencil()?.nativeElement.focus());
  }

  private fail(error: unknown): void {
    this.busy.set(false);
    this.error.set(this.authoring.errorMessage(error));
  }

  @HostListener('window:beforeunload', ['$event'])
  protected beforeUnload(event: BeforeUnloadEvent): void {
    if (this.dirty()) event.preventDefault();
  }

  canDeactivate(): boolean | Promise<boolean> {
    return this.leave.request(this.dirty());
  }

  ngOnDestroy(): void {
    this.editorRequest?.unsubscribe();
    this.leave.destroy();
  }
}
