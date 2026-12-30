import { CopyHistoryFields, historyDraft, historyChanges, validHistory } from './copy-history';
import {
  Component,
  computed,
  DestroyRef,
  ElementRef,
  inject,
  input,
  linkedSignal,
  output,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { DatePipe } from '@angular/common';
import { Router, RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import { AuthService } from '../core/auth.service';
import {
  CatalogueGeneration,
  CatalogueExecution,
  CatalogueExecutionColour,
  catalogueMakerLabel,
  CatalogueItemReference,
  CatalogueService,
  OwnedCatalogueCopy,
} from '../core/catalogue.service';
import { sectionLabels, sectionOf } from './shelf-sections';
import { ConfirmAction } from '../ui/confirm-action';
import { CollectionItem, CollectionService } from '../core/collection.service';
import { RequestAttempt } from '../core/request-attempt';
import { GarageIcon } from '../ui/garage-icon';

export function modelSnapshot(
  item: CatalogueItemReference,
  execution?: CatalogueExecution | null,
  colour?: CatalogueExecutionColour | null,
  generation?: CatalogueGeneration,
  exampleMediaId?: string,
) {
  const brand = item.brand?.display_name || item.brand?.name;
  // Some records provide a make and a numbered name (e.g. Moskvich-427) only.
  // Leave edition names, liveries and other ambiguous titles out of the vehicle field.
  const numberedName =
    brand &&
    item.name.slice(0, brand.length).toLowerCase() === brand.toLowerCase() &&
    /^[- ]\d+\p{L}*(?:-\d+\p{L}*)*$/u.test(item.name.slice(brand.length));
  return {
    catalogue_item_id: item.id,
    name: item.name.slice(0, 240),
    model_manufacturer: (item.manufacturer.display_name || item.manufacturer.name).slice(0, 160),
    prototype_brand: brand?.slice(0, 160),
    prototype_model: (item.prototype_model || (numberedName ? item.name : undefined))?.slice(
      0,
      200,
    ),
    series: (item.series?.display_name || item.series?.name)?.slice(0, 160),
    scale: item.scale?.display_name,
    issue_number: item.issue_number?.slice(0, 64),
    model_number: (
      execution?.model_numbers?.[0]?.code ||
      item.model_numbers?.[0]?.code ||
      item.guide?.number
    )?.slice(0, 100),
    article_number: (
      execution?.trade_articles?.[0]?.code ||
      item.article_number ||
      item.trade_articles?.find((article) => article.scope === 'model_family')?.code
    )?.slice(0, 100),
    colour: (colour?.name || (!generation && !execution ? item.colour_name : null))?.slice(0, 100),
    colour_hex: colour?.colour_hex,
    catalogue_selection:
      generation || execution
        ? {
            generation_key: generation?.key,
            execution_id: execution?.id,
            colour_id: colour?.id,
            media_id: colour ? colour.image?.media_id : exampleMediaId,
          }
        : undefined,
  };
}

@Component({
  selector: 'app-garage-action',
  imports: [ConfirmAction, CopyHistoryFields, DatePipe, GarageIcon, RouterLink],
  templateUrl: './garage-action.html',
  styleUrl: './garage-action.scss',
})
export class GarageAction {
  protected readonly catalogueMakerLabel = catalogueMakerLabel;
  readonly item = input.required<CatalogueItemReference>();
  readonly detail = input(false);
  readonly execution = input<CatalogueExecution | null>();
  readonly colour = input<CatalogueExecutionColour | null>();
  readonly generation = input<CatalogueGeneration>();
  readonly exampleMediaId = input<string>();
  readonly resolving = input(false);
  readonly collectionChanged = output<void>();
  protected readonly auth = inject(AuthService);
  protected readonly router = inject(Router);
  private readonly catalogue = inject(CatalogueService);
  private readonly api = inject(CollectionService);
  private readonly destroy = inject(DestroyRef);
  private readonly dialog = viewChild.required<ElementRef<HTMLDialogElement>>('panel');
  private readonly itemId = computed(() => this.item().id);
  private readonly viewerId = computed(() => this.auth.user()?.id);
  private readonly scope = computed(() => ({ id: this.itemId(), viewer: this.viewerId() }));
  private readonly projectedViewer = linkedSignal({
    source: this.item,
    computation: () => untracked(() => this.auth.user()?.id),
  });
  protected readonly copies = this.scoped<OwnedCatalogueCopy[]>([]);
  protected readonly saved = this.scoped('');
  protected readonly removed = this.scoped('');
  protected readonly pending = this.scoped<CollectionItem | null>(null);
  protected readonly sectionOf = sectionOf;
  protected readonly labels = sectionLabels;
  protected readonly more = signal(false);
  protected readonly selection = signal('');
  protected readonly selected = computed(() => {
    const copies = this.copies();
    return copies.length === 1 && !this.more()
      ? copies[0]
      : copies.find((copy) => copy.id === this.selection());
  });
  // Once checked, even an empty list takes precedence over the catalogue projection.
  private readonly confirmedOwned = this.scoped<boolean | null>(null);
  protected readonly owned = computed(
    () =>
      !!this.auth.user() &&
      (this.confirmedOwned() ??
        (this.projectedViewer() === this.viewerId() && !!this.item().owned)),
  );
  private copyPage = 1;
  private scoped<T>(initial: T) {
    return linkedSignal({ source: this.scope, computation: () => initial });
  }
  private readonly writing = signal(false);
  protected readonly reading = signal(false);
  protected readonly busy = computed(() => this.reading() || this.writing());
  protected readonly failed = signal(false);
  protected readonly staleChoice = signal(false);
  protected readonly checking = this.scoped(true);
  protected readonly label = computed(() =>
    this.owned()
      ? $localize`:@@shelfOwned:Manage model in my collection`
      : $localize`:@@shelfAdd:Add to my collection`,
  );
  private lookup?: Subscription;
  private mountedPanel?: HTMLDialogElement;
  private readonly creation = new RequestAttempt();

  constructor() {
    this.destroy.onDestroy(() => this.mountedPanel?.remove());
  }

  protected details = historyDraft();
  protected readonly retryingAdd = signal(false);
  protected readonly retryWithHistory = signal(false);
  protected readonly validHistory = validHistory;
  protected open() {
    this.creation.clear();
    this.details = historyDraft();
    this.retryingAdd.set(false);
    this.retryWithHistory.set(false);
    // Looping carousels move keyed cards between DOM positions. A moved
    // <dialog> loses its modal top layer, even though its open flag stays set.
    const panel = this.dialog().nativeElement;
    if (!this.mountedPanel) {
      panel.ownerDocument.body.append(panel);
      this.mountedPanel = panel;
    }
    this.saved.set('');
    this.removed.set('');
    this.pending.set(null);
    panel.showModal();
    this.staleChoice.set(false);
    this.checkCopies();
  }

  // A lost response can mean the copy was actually saved. Refresh ownership
  // before allowing another explicit submit, keeping this dialog's draft.
  protected checkCopies(page = 1) {
    if (!this.auth.user() || this.busy()) return;
    this.lookup?.unsubscribe();
    this.failed.set(false);
    this.checking.set(true);
    if (page === 1) this.selection.set('');
    const scope = this.scope();
    this.lookup = this.catalogue
      .listOwnedCopies(scope.id, page, true)
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: (result) => {
          if (this.scope() !== scope) return;
          const rows = new Map((page > 1 ? this.copies() : []).map((copy) => [copy.id, copy]));
          for (const copy of result.items) rows.set(copy.id, copy);
          this.copies.set([...rows.values()]);
          this.more.set(result.has_more);
          this.copyPage = page;
          this.confirmedOwned.set(rows.size > 0);
          this.checking.set(false);
        },
        error: () => {
          if (this.scope() !== scope) return;
          this.checking.set(false);
          this.failed.set(true);
        },
      });
  }
  protected loadMore() {
    if (this.more() && !this.checking()) this.checkCopies(this.copyPage + 1);
  }
  protected prepareRemoval() {
    const copy = this.selected();
    if (!copy || this.busy() || this.checking() || this.pending()) return;
    const scope = this.scope();
    this.reading.set(true);
    // Resolve the exact owner's copy and version before asking for confirmation.
    this.api
      .getItem(copy.id)
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: (row) => {
          this.reading.set(false);
          if (scope !== this.scope()) return;
          if (
            row.id !== copy.id ||
            row.catalogue_item_id !== scope.id ||
            row.lifecycle_status !== 'owned' ||
            row.archived_at ||
            row.deleted_at
          ) {
            this.failed.set(true);
            return;
          }
          this.pending.set(row);
        },
        error: () => {
          this.reading.set(false);
          if (scope === this.scope()) this.failed.set(true);
        },
      });
  }
  protected remove() {
    const row = this.pending();
    if (!row || this.busy() || row.id !== this.selected()?.id) return;
    const scope = this.scope();
    this.writing.set(true);
    this.api
      .softDeleteItem(row, 'mistaken_entry')
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: () => {
          this.writing.set(false);
          if (scope !== this.scope()) return;
          this.pending.set(null);
          this.removed.set(row.name);
          this.copies.update((copies) => copies.filter((copy) => copy.id !== row.id));
          this.confirmedOwned.set(this.more() || this.copies().length > 0);
        },
        error: () => {
          this.writing.set(false);
          if (scope !== this.scope()) return;
          // A conflict or a lost response must lead to a new lookup, never an automatic retry.
          this.pending.set(null);
          this.failed.set(true);
        },
      });
  }
  protected close() {
    this.lookup?.unsubscribe();
    this.creation.clear();
    this.dialog().nativeElement.close();
    this.checking.set(true);
    // Keep the success dialog mounted until the visitor closes it, even in a missing-only list.
    if (this.saved() || this.removed()) this.collectionChanged.emit();
  }
  protected add() {
    const user = this.auth.user();
    if (
      !user?.default_collection_id ||
      this.busy() ||
      this.checking() ||
      this.saved() ||
      this.removed() ||
      this.pending() ||
      !validHistory(this.details, false)
    )
      return;
    const scope = this.scope();
    const fields = {
      shelf_section: 'collection' as const,
      copy_history: historyChanges(this.details, false),
      ...modelSnapshot(
        this.item(),
        this.execution(),
        this.colour(),
        this.generation(),
        this.exampleMediaId(),
      ),
    };
    const requestId = this.creation.idFor(user.default_collection_id, JSON.stringify(fields));
    this.writing.set(true);
    this.api
      .createPersonalModel(user.default_collection_id, fields, requestId)
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: (row) => {
          this.writing.set(false);
          this.creation.clear();
          if (this.scope() !== scope) return;
          this.saved.set(row.id);
          this.confirmedOwned.set(true);
        },
        error: (error) => {
          this.writing.set(false);
          if (this.scope() !== scope) return;
          if (
            error?.error?.detail?.code === 'INVALID_CATALOGUE_SELECTION' ||
            error?.error?.code === 'INVALID_CATALOGUE_SELECTION'
          ) {
            this.staleChoice.set(true);
          } else {
            this.retryingAdd.set(true);
            this.retryWithHistory.set(!!fields.copy_history);
            this.checkCopies();
          }
        },
      });
  }
}
