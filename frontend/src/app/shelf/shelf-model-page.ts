import { ListingControls } from './listing-controls';
import { ReleaseFeatures } from '../core/release-features';
import { ProfileAccessService } from '../core/profile-onboarding.service';
import { PostDraft } from '../core/post-draft';
import { RuntimeCapabilityService } from '../core/runtime-capability.service';
import { draftDate } from './history-date';
import {
  CopyHistoryFields,
  historyDraft,
  historyChanges,
  validHistory,
  departures,
  methods,
  departureValue,
  localDay,
} from './copy-history';
import {
  afterNextRender,
  Component,
  computed,
  DestroyRef,
  ElementRef,
  HostListener,
  inject,
  Injector,
  LOCALE_ID,
  signal,
  viewChild,
} from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpErrorResponse } from '@angular/common/http';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { firstValueFrom } from 'rxjs';
import { DisplayFormatService } from '../core/display-format.service';
import { PendingLocaleNavigationService } from '../core/pending-locale-navigation.service';
import { AuthService } from '../core/auth.service';
import {
  CollectionItem,
  CollectionService,
  ItemUpdateInput,
  ShelfSection,
} from '../core/collection.service';
import { saratovLabel } from '../core/catalogue.service';
import { RequestAttempt } from '../core/request-attempt';
import { ConfirmAction } from '../ui/confirm-action';
import { EditorLeaveState, EditorUnsavedChangesDialog } from '../ui/editor-unsaved-changes';
import { sectionOf, shelfSection, sectionTitles, ShelfPicker } from './shelf-sections';
import { InfoDisclosure } from '../ui/info-disclosure';
import { ShelfGallery } from './shelf-gallery';
import { InvalidPhotoError } from './shelf-photo';

const fields = [
  ['name', $localize`:@@shelfName:Model name`, 240],
  ['model_manufacturer', $localize`:@@shelfManufacturer:Model manufacturer`, 160],
  ['series', $localize`:@@shelfSeries:Series`, 160],
  ['scale', $localize`:@@shelfScale:Scale`, 32],
  ['colour', $localize`:@@shelfColour:Colour`, 100],
  ['model_number', $localize`:@@shelfModelNumber:Model number`, 100],
  ['article_number', $localize`:@@shelfArticle:Article number`, 100],
  ['issue_number', $localize`:@@shelfIssue:Issue number`, 64],
  ['vehicle_type', $localize`:@@shelfType:Vehicle type`, 100],
  ['prototype_model', $localize`:@@shelfVehicleName:Vehicle make and model`, 200],
  ['description', $localize`:@@shelfDescription:Description`, 50000],
  ['private_notes', $localize`:@@shelfNotes:Private notes`, 100000],
] as const;
type Field = (typeof fields)[number][0];
type Draft = Record<Field | 'year', string>;
interface Problem {
  kind: 'model' | 'year' | 'photos' | 'invalidPhoto';
  message: string;
}
function productionYear(item: CollectionItem | null) {
  return item?.production_date?.precision === 'year'
    ? (item.production_date.start?.slice(0, 4) ?? '')
    : '';
}
export function vehicleName(item: CollectionItem | null) {
  const make = item?.prototype_brand?.trim() || '';
  const model = item?.prototype_model?.trim() || '';
  if (!make || !model) return make || model;
  const prefix = model.slice(0, make.length);
  if (
    prefix.toLowerCase() === make.toLowerCase() &&
    (!model[make.length] || /[\s-]/u.test(model[make.length]))
  )
    return model;
  return make + ' ' + model;
}

function fieldValue(item: CollectionItem | null, key: Field) {
  if (key === 'prototype_model') return vehicleName(item);
  return key === 'model_manufacturer' && item?.catalogue_section_key === 'saratov-lineage'
    ? saratovLabel()
    : item?.[key];
}
function editableValue(item: CollectionItem | null, key: Field) {
  return key === 'prototype_model' ? vehicleName(item) : item?.[key];
}
export function draft(item: CollectionItem | null) {
  return {
    ...Object.fromEntries(fields.map(([key]) => [key, editableValue(item, key) ?? ''])),
    year: productionYear(item),
  } as Draft;
}
export function modelFields(
  value: Draft,
  previous: CollectionItem | null,
): Partial<ItemUpdateInput> & { name: string } {
  const payload: Partial<ItemUpdateInput> & { name: string } = { name: value.name.trim() };
  for (const [key] of fields) {
    if (key === 'name') continue;
    const next = value[key].trim() || null;
    if (next === (editableValue(previous, key) || null)) continue;
    if (key === 'prototype_model' && previous?.prototype_brand) {
      // Preserve an existing multi-word make. Never guess a boundary in a new free-form name.
      const make = previous.prototype_brand.trim();
      if (next === make || next?.startsWith(make + ' ')) {
        payload.prototype_model = next.slice(make.length).trim() || null;
        continue;
      }
      payload.prototype_brand = null;
    }
    payload[key] = next;
  }
  if (value.year !== productionYear(previous)) {
    payload.production_date = value.year
      ? {
          precision: 'year',
          start: value.year + '-01-01',
          end: value.year + '-12-31',
          display_text: null,
        }
      : null;
  }
  if ('colour' in payload) payload.colour_hex = null;
  return payload;
}

@Component({
  selector: 'app-shelf-model-page',
  imports: [
    CopyHistoryFields,
    FormsModule,
    RouterLink,
    ConfirmAction,
    EditorUnsavedChangesDialog,
    ShelfPicker,
    ShelfGallery,
    InfoDisclosure,
    ListingControls,
  ],
  templateUrl: './shelf-model-page.html',
  styleUrl: './shelf-model-page.scss',
})
export class ShelfModelPage {
  protected readonly fieldValue = fieldValue;
  protected readonly socialCapabilities = inject(ReleaseFeatures).socialEnabled
    ? inject(RuntimeCapabilityService)
    : null;
  private readonly profile = inject(ProfileAccessService);
  protected readonly canShare = computed(
    () => this.socialCapabilities?.communityNetworkEnabled() && this.profile.active(),
  );
  private readonly postDraft = inject(PostDraft);
  protected shareModel() {
    const row = this.item(),
      owner = this.auth.user();
    if (!row || !owner || !this.canShare() || this.pendingPhotos()) return;
    this.postDraft.start(owner.id, row.id);
    void this.router.navigate(['/community'], { queryParams: { compose: 1 } });
  }
  private readonly api = inject(CollectionService);
  private readonly auth = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroy = inject(DestroyRef);
  private readonly injector = inject(Injector);
  private readonly creation = new RequestAttempt();
  private readonly localeGuard = inject(PendingLocaleNavigationService).register(() =>
    this.canDeactivate(),
  );
  private readonly abort = new AbortController();
  protected readonly display = inject(DisplayFormatService);
  protected readonly leave = new EditorLeaveState();
  protected readonly item = signal<CollectionItem | null>(null);
  protected readonly editing = signal(false);
  protected readonly loading = signal(false);
  protected readonly busy = signal(false);
  protected readonly problem = signal<Problem | null>(null);
  private readonly yearInput = viewChild<ElementRef<HTMLInputElement>>('yearInput');
  private readonly feedback = viewChild<ElementRef<HTMLElement>>('feedback');
  private feedbackWidth = 0;
  private readonly gallery = viewChild(ShelfGallery);
  protected readonly pendingPhotos = computed(() => this.gallery()?.pending() ?? false);
  protected readonly uploadProgress = computed(() => this.gallery()?.progress() ?? '');
  protected readonly fields = fields;
  protected readonly language = inject(LOCALE_ID).startsWith('ru') ? 'ru' : 'en';
  protected readonly catalogueParams = computed(() => {
    const choice = this.item()?.catalogue_selection;
    return choice
      ? {
          generation: choice.generation_key,
          execution: choice.execution_id,
          colour: choice.colour_id,
        }
      : null;
  });
  protected readonly confirmRemove = signal(false);
  private readonly origin = shelfSection(this.route.snapshot.queryParamMap.get('section'));
  protected readonly section = computed(() => {
    const row = this.item();
    return row ? sectionOf(row) : this.origin;
  });
  protected readonly titles = sectionTitles;
  protected readonly destination = signal<ShelfSection>(this.origin);
  protected readonly returnParams = computed(() => ({
    section: this.section() === 'collection' ? null : this.section(),
    page: this.section() === this.origin ? this.route.snapshot.queryParamMap.get('page') : null,
    view: this.route.snapshot.queryParamMap.get('view'),
    q: this.section() === this.origin ? this.route.snapshot.queryParamMap.get('q') : null,
    manufacturer:
      this.section() === this.origin ? this.route.snapshot.queryParamMap.get('manufacturer') : null,
    missing_manufacturer:
      this.section() === this.origin
        ? this.route.snapshot.queryParamMap.get('missing_manufacturer')
        : null,
    sort: this.section() === this.origin ? this.route.snapshot.queryParamMap.get('sort') : null,
  }));
  protected form = draft(null);
  protected details = historyDraft();
  protected exit = historyDraft();
  protected readonly validHistory = validHistory;
  protected readonly methods = methods;
  protected readonly departures = departures;
  protected openMove(panel: HTMLDialogElement) {
    this.destination.set(this.section() === 'collection' ? 'duplicates' : 'collection');
    this.exit = historyDraft(this.item()?.copy_history);
    this.exit.left = draftDate({
      precision: 'exact_day',
      start: localDay(),
      end: null,
      display_text: null,
    });
    panel.showModal();
  }
  private detailsPayload() {
    return historyChanges(
      this.details,
      (this.item() ? this.section() : this.destination()) === 'archive',
      this.item()?.copy_history,
    );
  }
  private version = 0;
  constructor() {
    this.route.paramMap
      .pipe(takeUntilDestroyed())
      .subscribe((params) => void this.load(params.get('itemId')));
    this.destroy.onDestroy(() => {
      this.localeGuard.destroy();
      this.abort.abort();
      this.leave.destroy();
    });
  }
  private async load(id: string | null) {
    const version = ++this.version;
    this.creation.clear();
    this.confirmRemove.set(false);
    this.loading.set(false);
    this.item.set(null);
    this.problem.set(null);
    this.editing.set(!id);
    this.form = draft(null);
    this.details = historyDraft();
    if (!id) return;
    this.loading.set(true);
    try {
      const row = await firstValueFrom(this.api.getItem(id));
      if (version !== this.version) return;
      if (row.deleted_at) throw new Error('Not on shelf');
      this.item.set(row);
      this.form = draft(row);
      this.details = historyDraft(row?.copy_history);
    } catch {
      if (version === this.version)
        this.report($localize`:@@shelfMissing:This model is not available in your collection.`);
    } finally {
      if (version === this.version) this.loading.set(false);
    }
  }
  protected edit() {
    this.form = draft(this.item());
    this.details = historyDraft(this.item()?.copy_history);
    this.editing.set(true);
    this.problem.set(null);
  }
  protected refreshMedia(row: CollectionItem) {
    const current = this.item();
    if (!current || row.id !== current.id) return;
    if (!this.editing()) {
      this.item.set(row);
      return;
    }
    // The form and its optimistic lock still belong to the original metadata snapshot.
    // A gallery poll can see another tab's changes before the user presses Save.
    this.item.set({
      ...current,
      display_image: row.display_image,
      display_delivery_state: row.display_delivery_state,
      personal_media_state: row.personal_media_state,
      personal_media_summary: row.personal_media_summary,
      primary_media_id: row.primary_media_id,
      primary_thumbnail_url: row.primary_thumbnail_url,
      primary_thumbnail_expires_at: row.primary_thumbnail_expires_at,
    });
  }
  protected cancel() {
    this.gallery()?.cancel();
    this.editing.set(false);
    this.problem.set(null);
    this.form = draft(this.item());
    this.details = historyDraft(this.item()?.copy_history);
    if (this.item() && !this.route.snapshot.paramMap.has('itemId'))
      void this.openCreated(this.item()!.id);
  }
  private openCreated(id: string) {
    return this.router.navigate(['/collections/models', id], {
      queryParams: this.returnParams(),
      replaceUrl: true,
    });
  }
  private report(message: string, kind: Problem['kind'] = 'model') {
    if (this.destroy.destroyed) return;
    const problem = { kind, message };
    this.problem.set(problem);
    // Saving a new item can expand the history fields and move the submit row.
    // Focus the result after Angular has finished laying out the saved form.
    afterNextRender(
      () => {
        if (this.problem() !== problem) return;
        const target = kind === 'year' ? this.yearInput() : this.feedback();
        this.feedbackWidth = window.innerWidth;
        target?.nativeElement.focus({ preventScroll: true });
        target?.nativeElement.scrollIntoView?.({ block: 'center' });
      },
      { injector: this.injector },
    );
  }
  @HostListener('window:resize')
  protected keepFeedbackVisible() {
    // Rotation reflows the form. Ignore height-only changes from the keyboard or browser bars.
    if (this.feedbackWidth === window.innerWidth) return;
    this.feedbackWidth = window.innerWidth;
    const alert = this.feedback()?.nativeElement;
    if (!alert || alert !== document.activeElement) return;
    // Chromium can finish switching the gallery to two columns after the first frame.
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        if (alert.isConnected && alert === document.activeElement)
          alert.scrollIntoView?.({ block: 'center' });
      }),
    );
  }
  protected clearProblem(kind: Problem['kind']) {
    const current = this.problem()?.kind;
    if (current === kind || (kind === 'photos' && current === 'invalidPhoto'))
      this.problem.set(null);
  }
  protected resumePhotos() {
    return this.problem()?.kind === 'photos' && this.pendingPhotos() && !this.changed();
  }
  protected async save() {
    if (this.busy()) return;
    const current = this.item(),
      user = this.auth.user(),
      hasPhotos = this.pendingPhotos();
    if (!user?.default_collection_id) return;
    if (this.form.year && !/^[1-9]\d{3}$/u.test(this.form.year)) {
      this.report($localize`:@@shelfYearError:Enter a four-digit year.`, 'year');
      return;
    }
    const archive = (current ? this.section() : this.destination()) === 'archive';
    if (!validHistory(this.details, archive)) return;
    const payload = { ...modelFields(this.form, current), copy_history: this.detailsPayload() };
    if (!payload.name) {
      this.report($localize`:@@shelfNameRequired:Enter the model name.`);
      return;
    }
    this.busy.set(true);
    this.problem.set(null);
    let persisted: CollectionItem | null = null;
    try {
      if (!current) {
        const fields = { ...payload, shelf_section: this.destination() };
        const requestId = this.creation.idFor(user.default_collection_id, JSON.stringify(fields));
        persisted = await firstValueFrom(
          this.api.createPersonalModel(user.default_collection_id, fields, requestId),
        );
        this.creation.clear();
      } else if (this.editing() && this.changed())
        persisted = await firstValueFrom(
          this.api.updateItem(current.id, payload, current.updated_at),
        );
      else persisted = current;
      this.abort.signal.throwIfAborted();
      this.item.set(persisted);
      this.form = draft(persisted);
      this.details = historyDraft(persisted?.copy_history);
      if (hasPhotos && !(await this.gallery()!.upload(persisted.id))) {
        this.gallery()?.focusProblem();
        return;
      }
      this.abort.signal.throwIfAborted();
      this.editing.set(false);
      if (!this.route.snapshot.paramMap.has('itemId')) {
        this.busy.set(false);
        await this.openCreated(persisted.id);
        return;
      }
      await this.load(persisted.id);
    } catch (error) {
      if (
        current &&
        !persisted &&
        error instanceof HttpErrorResponse &&
        error.status === 409 &&
        (error.error?.detail?.code ?? error.error?.code) === 'ITEM_CHANGED'
      ) {
        this.report(
          $localize`:@@shelfConcurrentEdit:This model changed elsewhere. Your edits have not been saved. Copy your changes and reload the page.`,
        );
        return;
      }
      if (persisted && this.pendingPhotos() && error instanceof InvalidPhotoError) {
        this.report(
          $localize`:@@shelfPhotoUnreadable:The model is saved. A photo could not be read. Remove it or choose a different file.`,
          'invalidPhoto',
        );
      } else if (persisted && this.pendingPhotos()) {
        this.report(
          $localize`:@@shelfPartialPhotos:Your model is saved. Some photos still need to be uploaded.`,
          'photos',
        );
      } else if (error instanceof HttpErrorResponse && (!error.status || error.status >= 500)) {
        this.report(
          $localize`:@@shelfSaveUnconfirmed:Could not confirm the save. Please try again.`,
        );
      } else {
        this.report(
          $localize`:@@shelfSaveError:Could not save your model. Please check the fields and try again.`,
        );
      }
    } finally {
      this.busy.set(false);
    }
  }
  protected async move(panel: HTMLDialogElement) {
    const row = this.item();
    const target = this.destination();
    if (
      !row ||
      target === this.section() ||
      this.busy() ||
      this.pendingPhotos() ||
      !validHistory(this.exit, target === 'archive', true)
    )
      return;
    this.busy.set(true);
    this.problem.set(null);
    try {
      const updated = await firstValueFrom(
        this.api.transferShelfItem(
          row,
          target,
          target === 'archive' ? departureValue(this.exit) : undefined,
        ),
      );
      if (this.item()?.id !== row.id) return;
      this.item.set(updated);
      this.busy.set(false);
      await this.router.navigate(['/collections'], { queryParams: this.returnParams() });
    } catch {
      this.report(
        $localize`:@@shelfMoveError:Could not move this model. Refresh the page and try again.`,
      );
    } finally {
      panel.close();
      this.busy.set(false);
    }
  }
  protected async remove() {
    const row = this.item();
    if (!row || this.busy() || !this.confirmRemove() || this.pendingPhotos()) return;
    this.busy.set(true);
    this.problem.set(null);
    try {
      await firstValueFrom(
        this.api.softDeleteItem(row, row.archived_at ? 'terminal_archive' : 'mistaken_entry'),
      );
      this.confirmRemove.set(false);
      this.busy.set(false);
      await this.router.navigate(['/collections'], {
        queryParams: this.returnParams(),
        replaceUrl: true,
      });
    } catch {
      this.confirmRemove.set(false);
      this.report(
        $localize`:@@shelfRemoveError:Could not remove this model. Reload the page and try again.`,
      );
    } finally {
      this.busy.set(false);
    }
  }
  private changed() {
    return (
      !!this.detailsPayload() ||
      this.form.year !== productionYear(this.item()) ||
      fields.some(([key]) => this.form[key] !== (editableValue(this.item(), key) ?? ''))
    );
  }
  private dirty() {
    return this.pendingPhotos() || (this.editing() && this.changed());
  }
  canDeactivate() {
    return !this.busy() && this.leave.request(this.dirty());
  }
  @HostListener('window:beforeunload', ['$event'])
  protected beforeUnload(event: BeforeUnloadEvent) {
    if (!this.localeGuard.consumeApprovedUnload() && (this.busy() || this.dirty()))
      event.preventDefault();
  }
}
