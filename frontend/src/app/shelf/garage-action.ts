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
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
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
import { ShelfPicker, shelfSection } from './shelf-sections';
import { CollectionService, ShelfSection } from '../core/collection.service';
import { GarageIcon } from '../ui/garage-icon';

export function modelSnapshot(
  item: CatalogueItemReference,
  execution?: CatalogueExecution | null,
  colour?: CatalogueExecutionColour | null,
  generation?: CatalogueGeneration,
  exampleMediaId?: string,
) {
  return {
    catalogue_item_id: item.id,
    name: item.name.slice(0, 240),
    model_manufacturer: catalogueMakerLabel(item).slice(0, 160),
    prototype_brand: (item.brand?.display_name || item.brand?.name)?.slice(0, 160),
    prototype_model: item.prototype_model?.slice(0, 200),
    series: (item.series?.display_name || item.series?.name)?.slice(0, 160),
    scale: item.scale?.display_name,
    issue_number: item.issue_number?.slice(0, 64),
    model_number: (
      execution?.model_numbers?.[0]?.code ||
      item.model_numbers?.[0]?.code ||
      item.guide?.number
    )?.slice(0, 100),
    article_number: (execution?.trade_articles?.[0]?.code || item.article_number)?.slice(0, 100),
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
  imports: [CopyHistoryFields, GarageIcon, RouterLink, ShelfPicker],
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
  readonly addedToCollection = output<void>();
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
  protected readonly copies = linkedSignal({
    source: this.scope,
    computation: (): OwnedCatalogueCopy[] => [],
  });
  protected readonly saved = linkedSignal({ source: this.scope, computation: (): string => '' });
  protected readonly owned = computed(
    () =>
      !!this.auth.user() &&
      !!(
        (this.saved() && this.destination() !== 'archive') ||
        this.copies().length ||
        (this.projectedViewer() === this.viewerId() && this.item().owned)
      ),
  );
  private readonly route = inject(ActivatedRoute);
  protected readonly destination = signal<ShelfSection>('collection');
  protected readonly busy = signal(false);
  protected readonly failed = signal(false);
  protected readonly staleChoice = signal(false);
  // Do not mount a default destination on every closed catalogue card.
  // Show choices only after this copy's ownership lookup has completed.
  protected readonly checking = signal(true);
  protected readonly label = computed(() =>
    this.owned()
      ? $localize`:@@shelfOwned:In my collection`
      : $localize`:@@shelfAdd:Add to my collection`,
  );
  private lookup?: Subscription;
  private mountedPanel?: HTMLDialogElement;

  constructor() {
    this.destroy.onDestroy(() => this.mountedPanel?.remove());
  }

  protected details = historyDraft();
  protected readonly retryingAdd = signal(false);
  protected readonly validHistory = validHistory;
  protected open() {
    this.details = historyDraft();
    this.retryingAdd.set(false);
    // Looping carousels move keyed cards between DOM positions. A moved
    // <dialog> loses its modal top layer, even though its open flag stays set.
    const panel = this.dialog().nativeElement;
    if (!this.mountedPanel) {
      panel.ownerDocument.body.append(panel);
      this.mountedPanel = panel;
    }
    this.saved.set('');
    this.destination.set(shelfSection(this.route.snapshot.queryParamMap?.get('shelf')));
    panel.showModal();
    this.staleChoice.set(false);
    this.checkCopies();
  }

  // A lost response can mean the copy was actually saved. Refresh ownership
  // before allowing another explicit submit, keeping this dialog's draft.
  protected checkCopies() {
    this.failed.set(false);
    if (!this.auth.user()) return;
    this.checking.set(true);
    const scope = this.scope();
    this.lookup = this.catalogue
      .listOwnedCopies(scope.id, 1, true)
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: (result) => {
          this.checking.set(false);
          if (this.scope() === scope) {
            this.copies.set(result.items);
            this.saved.set('');
          }
        },
        error: () => {
          this.checking.set(false);
          this.failed.set(true);
        },
      });
  }
  protected close() {
    this.lookup?.unsubscribe();
    this.dialog().nativeElement.close();
    this.checking.set(true);
    // Keep the success dialog mounted until the visitor closes it, even in a missing-only list.
    if (this.saved() && this.destination() === 'collection') this.addedToCollection.emit();
  }
  protected add() {
    const user = this.auth.user();
    if (
      !user?.default_collection_id ||
      this.busy() ||
      this.checking() ||
      this.saved() ||
      !validHistory(this.details, this.destination() === 'archive')
    )
      return;
    const scope = this.scope();
    this.busy.set(true);
    this.api
      .createPersonalModel(user.default_collection_id, {
        shelf_section: this.destination(),
        copy_history: historyChanges(this.details, this.destination() === 'archive'),
        ...modelSnapshot(
          this.item(),
          this.execution(),
          this.colour(),
          this.generation(),
          this.exampleMediaId(),
        ),
      })
      .pipe(takeUntilDestroyed(this.destroy))
      .subscribe({
        next: (row) => {
          this.busy.set(false);
          if (this.scope() === scope) this.saved.set(row.id);
        },
        error: (error) => {
          this.busy.set(false);
          if (
            error?.error?.detail?.code === 'INVALID_CATALOGUE_SELECTION' ||
            error?.error?.code === 'INVALID_CATALOGUE_SELECTION'
          ) {
            this.staleChoice.set(true);
          } else {
            this.retryingAdd.set(true);
            this.failed.set(true);
          }
        },
      });
  }
}
