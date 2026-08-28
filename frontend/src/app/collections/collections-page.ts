import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import {
  Category,
  CharacteristicDefinition,
  CollectionItem,
  CollectionService,
  CollectionSummary,
  activeCollectionChoices,
  actualDefaultCollection,
} from '../core/collection.service';
import { DisplayFormatService } from '../core/display-format.service';
import { colourSwatch } from '../ui/colour-swatch';

@Component({
  imports: [FormsModule, RouterLink],
  selector: 'app-collections-page',
  templateUrl: './collections-page.html',
})
export class CollectionsPage implements OnInit {
  private readonly itemSections = [
    'collection',
    'duplicate',
    'former',
    'archive',
    'deleted',
  ] as const;
  private readonly api = inject(CollectionService);
  private readonly display = inject(DisplayFormatService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  protected readonly collections = signal<CollectionSummary[]>([]);
  protected readonly items = signal<CollectionItem[]>([]);
  protected readonly categories = signal<Category[]>([]);
  protected readonly definitions = signal<CharacteristicDefinition[]>([]);
  protected readonly selectedId = signal('');
  protected readonly section = signal<
    'collection' | 'duplicate' | 'former' | 'archive' | 'deleted'
  >('collection');
  protected readonly view = signal<'table' | 'gallery'>('gallery');
  protected readonly loading = signal(false);
  protected readonly total = signal(0);
  protected readonly page = signal(1);
  protected readonly error = signal('');
  protected readonly showQuickAdd = signal(false);
  protected readonly showCollectionForm = signal(false);
  protected readonly showSettings = signal(false);
  protected newItemName = '';
  protected newCollectionName = '';
  protected collectionEditName = '';
  protected collectionEditDescription = '';
  protected search = '';
  protected sortBy = 'created_at';
  protected filterCondition = '';
  protected filterManufacturer = '';
  protected filterScale = '';
  protected filterVehicleType = '';
  protected filterCategoryId = '';
  protected newCategoryName = '';
  protected newCharacteristicName = '';
  protected newCharacteristicType: CharacteristicDefinition['value_type'] = 'text';
  protected newCharacteristicOptions = '';

  ngOnInit(): void {
    const requestedSection = this.route.snapshot.queryParamMap.get('section');
    if (
      ['collection', 'duplicate', 'former', 'archive', 'deleted'].includes(requestedSection ?? '')
    ) {
      this.section.set(
        requestedSection as 'collection' | 'duplicate' | 'former' | 'archive' | 'deleted',
      );
    }
    this.showQuickAdd.set(this.route.snapshot.queryParamMap.get('quickAdd') === '1');
    this.loadCollections();
  }

  protected selected(): CollectionSummary | undefined {
    return this.collections().find((collection) => collection.id === this.selectedId());
  }

  protected activeCollections(): CollectionSummary[] {
    return activeCollectionChoices(this.collections());
  }

  protected archivedCollectionLabel(): string {
    return $localize`:@@archivedCollectionLabel:Archived`;
  }

  protected workspaceTitle(): string {
    return this.selected()?.name ?? $localize`:@@collectionsTitle:Collections`;
  }

  protected loadCollections(preferredId?: string): void {
    this.loading.set(true);
    this.api
      .listCollections()
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (collections) => {
          this.collections.set(collections);
          const selected =
            collections.find((collection) => collection.id === preferredId) ??
            actualDefaultCollection(collections);
          if (selected) {
            this.selectCollection(selected.id);
          } else {
            this.selectedId.set('');
            this.error.set(
              $localize`:@@defaultCollectionInvariantError:No valid default collection is configured. Collection targets are unavailable until this is corrected.`,
            );
          }
        },
        error: () => this.error.set($localize`:@@collectionsLoadError:Could not load collections.`),
      });
  }

  protected selectCollection(id: string): void {
    this.selectedId.set(id);
    this.page.set(1);
    const selected = this.collections().find((collection) => collection.id === id);
    this.collectionEditName = selected?.name ?? '';
    this.collectionEditDescription = selected?.description ?? '';
    this.loadItems();
    this.api.listCategories(id).subscribe((rows) => this.categories.set(rows));
    this.api.listDefinitions(id).subscribe((rows) => this.definitions.set(rows));
  }

  protected chooseSection(
    section: 'collection' | 'duplicate' | 'former' | 'archive' | 'deleted',
  ): void {
    this.section.set(section);
    this.page.set(1);
    this.loadItems();
  }

  protected navigateStateTabs(event: KeyboardEvent): void {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    const currentIndex = this.itemSections.indexOf(this.section());
    let nextIndex: number;
    if (event.key === 'Home') nextIndex = 0;
    else if (event.key === 'End') nextIndex = this.itemSections.length - 1;
    else if (event.key === 'ArrowRight') nextIndex = (currentIndex + 1) % this.itemSections.length;
    else nextIndex = (currentIndex - 1 + this.itemSections.length) % this.itemSections.length;
    this.chooseSection(this.itemSections[nextIndex]);
    const tablist = event.currentTarget as HTMLElement;
    setTimeout(() => {
      const selected = tablist.querySelector<HTMLElement>('[role="tab"][aria-selected="true"]');
      selected?.focus();
      selected?.scrollIntoView({ block: 'nearest', inline: 'center' });
    });
  }

  protected loadItems(): void {
    if (!this.selectedId()) return;
    const section = this.section();
    const isCurrent = section === 'collection' || section === 'duplicate';
    this.loading.set(true);
    this.api
      .listItems(this.selectedId(), {
        view: isCurrent ? 'current' : section,
        role: isCurrent ? section : undefined,
        q: this.search,
        sort_by: this.sortBy,
        condition: this.filterCondition,
        manufacturer: this.filterManufacturer,
        scale: this.filterScale,
        vehicle_type: this.filterVehicleType,
        category_id: this.filterCategoryId,
        page: this.page(),
        page_size: 24,
      })
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (result) => {
          this.items.set(result.items);
          this.total.set(result.total);
        },
        error: () => this.error.set($localize`:@@itemsLoadError:Could not load items.`),
      });
  }

  protected createItem(): void {
    const name = this.newItemName.trim();
    if (!name || !this.selectedId()) return;
    if (this.selected()?.archived_at) {
      this.error.set(
        $localize`:@@archivedCollectionTargetError:Archived collections cannot receive new items. Restore the collection first.`,
      );
      return;
    }
    this.loading.set(true);
    this.api
      .createItem(this.selectedId(), name)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (item) => {
          this.newItemName = '';
          this.showQuickAdd.set(false);
          this.loadCollections(this.selectedId());
          void this.router.navigate(['/items', item.id]);
        },
        error: () => this.error.set($localize`:@@itemCreateError:Could not save the item.`),
      });
  }

  protected createCollection(): void {
    const name = this.newCollectionName.trim();
    if (!name) return;
    this.api.createCollection(name).subscribe({
      next: (collection) => {
        this.newCollectionName = '';
        this.showCollectionForm.set(false);
        this.loadCollections(collection.id);
      },
      error: () => this.error.set($localize`:@@collectionCreateError:Could not create collection.`),
    });
  }

  protected setDefault(): void {
    if (!this.selectedId() || this.selected()?.archived_at) return;
    this.api.setDefault(this.selectedId()).subscribe(() => this.loadCollections(this.selectedId()));
  }

  protected archiveCollection(): void {
    const selected = this.selected();
    if (!selected || selected.is_default || selected.archived_at) return;
    if (
      !globalThis.confirm(
        $localize`:@@archiveCollectionConfirm:Archive this collection? Its items and history will remain available, but it cannot receive new items.`,
      )
    )
      return;
    this.api.archiveCollection(selected.id).subscribe({
      next: () => this.loadCollections(selected.id),
      error: () =>
        this.error.set($localize`:@@archiveCollectionError:Could not archive the collection.`),
    });
  }

  protected restoreCollection(): void {
    const selected = this.selected();
    if (!selected?.archived_at) return;
    this.api.restoreCollection(selected.id).subscribe({
      next: () => this.loadCollections(selected.id),
      error: () =>
        this.error.set($localize`:@@restoreCollectionError:Could not restore the collection.`),
    });
  }

  protected saveCollection(): void {
    const name = this.collectionEditName.trim();
    if (!name || !this.selectedId()) return;
    this.api
      .updateCollection(this.selectedId(), {
        name,
        description: this.collectionEditDescription.trim() || null,
      })
      .subscribe(() => this.loadCollections(this.selectedId()));
  }

  protected deleteCollection(): void {
    const selected = this.selected();
    if (!selected || selected.is_default) return;
    const message = $localize`:@@deleteCollectionConfirm:Delete this empty collection? Collection settings will also be removed. This cannot be undone.`;
    if (!globalThis.confirm(message)) return;
    this.error.set('');
    this.api.deleteCollection(selected.id).subscribe({
      next: () => {
        this.showSettings.set(false);
        this.loadCollections();
      },
      error: (reason: unknown) => {
        const code = reason instanceof HttpErrorResponse ? reason.error?.detail?.code : undefined;
        const messages: Record<string, string> = {
          COLLECTION_DEFAULT_DELETE_FORBIDDEN: $localize`:@@defaultCollectionDeleteError:The default collection cannot be deleted. Choose another default first.`,
          COLLECTION_NOT_EMPTY: $localize`:@@nonEmptyCollectionDeleteError:This collection still contains items, including former, archived or recently deleted items. Remove those items first.`,
          COLLECTION_TRANSFER_HISTORY_EXISTS: $localize`:@@collectionTransferHistoryDeleteError:This collection is referenced by import or export history and cannot be permanently deleted.`,
        };
        this.error.set(
          messages[code] ?? $localize`:@@collectionDeleteError:Could not delete the collection.`,
        );
      },
    });
  }

  protected move(item: CollectionItem): void {
    const target = item.holding_role === 'collection' ? 'duplicate' : 'collection';
    this.api
      .setHoldingRole(item.id, target)
      .subscribe(() => this.loadCollections(this.selectedId()));
  }

  protected createCategory(): void {
    const name = this.newCategoryName.trim();
    if (!name || !this.selectedId()) return;
    this.api.createCategory(this.selectedId(), name).subscribe(() => {
      this.newCategoryName = '';
      this.api.listCategories(this.selectedId()).subscribe((rows) => this.categories.set(rows));
    });
  }

  protected toggleCategory(category: Category): void {
    this.api
      .updateCategory(this.selectedId(), category.id, { is_active: !category.is_active })
      .subscribe((updated) =>
        this.categories.update((rows) =>
          rows.map((row) => (row.id === updated.id ? updated : row)),
        ),
      );
  }

  protected saveCategory(category: Category): void {
    this.api
      .updateCategory(this.selectedId(), category.id, {
        name: category.name,
        sort_order: category.sort_order,
      })
      .subscribe(() =>
        this.api.listCategories(this.selectedId()).subscribe((rows) => this.categories.set(rows)),
      );
  }

  protected saveDefinition(definition: CharacteristicDefinition): void {
    this.api
      .updateDefinition(this.selectedId(), definition.id, {
        name: definition.name,
        sort_order: definition.sort_order,
      })
      .subscribe(() =>
        this.api.listDefinitions(this.selectedId()).subscribe((rows) => this.definitions.set(rows)),
      );
  }

  protected categoryAction(category: Category): string {
    return category.is_active
      ? $localize`:@@deactivateCategory:Deactivate`
      : $localize`:@@activateCategory:Activate`;
  }

  protected moveLabel(): string {
    return this.section() === 'collection'
      ? $localize`:@@moveToDuplicates:Move to duplicates`
      : $localize`:@@moveToCollection:Move to collection`;
  }

  protected archive(item: CollectionItem): void {
    if (!globalThis.confirm($localize`:@@archiveConfirm:Archive this former item?`)) return;
    this.api.archiveItem(item.id).subscribe({
      next: () => this.loadCollections(this.selectedId()),
      error: () => this.error.set($localize`:@@archiveError:Could not archive the item.`),
    });
  }

  protected unarchive(item: CollectionItem): void {
    this.api.unarchiveItem(item.id).subscribe({
      next: () => this.loadCollections(this.selectedId()),
      error: () => this.error.set($localize`:@@unarchiveError:Could not unarchive the item.`),
    });
  }

  protected softDelete(item: CollectionItem): void {
    const message = $localize`:@@deleteRecoveryConfirm:Delete this archived item? It will move to Recently Deleted and can be restored for 30 days. It is not permanently deleted now.`;
    if (!globalThis.confirm(message)) return;
    this.api.softDeleteItem(item.id).subscribe({
      next: () => this.loadCollections(this.selectedId()),
      error: () => this.error.set($localize`:@@deleteItemError:Could not delete the item.`),
    });
  }

  protected restore(item: CollectionItem): void {
    this.api.restoreItem(item.id).subscribe({
      next: () => this.loadCollections(this.selectedId()),
      error: () => this.error.set($localize`:@@restoreItemError:Could not restore the item.`),
    });
  }

  protected lifecycleLabel(value: string): string {
    const labels: Record<string, string> = {
      owned: $localize`:@@lifecycleOwned:Owned`,
      sold: $localize`:@@lifecycleSold:Sold`,
      exchanged: $localize`:@@lifecycleExchanged:Exchanged`,
      gifted: $localize`:@@lifecycleGifted:Gifted`,
      lost: $localize`:@@lifecycleLost:Lost`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected conditionLabel(value: string | null): string {
    if (!value) return '—';
    const labels: Record<string, string> = {
      mint: $localize`:@@conditionMint:Mint`,
      excellent: $localize`:@@conditionExcellent:Excellent`,
      good: $localize`:@@conditionGood:Good`,
      fair: $localize`:@@conditionFair:Fair`,
      poor: $localize`:@@conditionPoor:Poor`,
      damaged: $localize`:@@conditionDamaged:Damaged`,
      unknown: $localize`:@@conditionUnknown:Unknown`,
      other: $localize`:@@conditionOther:Other`,
    };
    return labels[value] ?? $localize`:@@unknownValue:Unknown value`;
  }

  protected colourStyle(value: string | null): string {
    return colourSwatch(value);
  }

  protected productionLabel(item: CollectionItem): string {
    return item.production_date ? this.display.historicalDate(item.production_date) : '—';
  }

  protected emptyTitle(): string {
    if (this.section() === 'former') return $localize`:@@emptyFormer:No former items`;
    if (this.section() === 'archive') return $localize`:@@emptyArchive:Archive is empty`;
    if (this.section() === 'deleted') return $localize`:@@emptyDeleted:Nothing recently deleted`;
    return $localize`:@@emptyItemsTitle:No items here yet`;
  }

  protected manufacturerFallback(): string {
    return $localize`:@@manufacturerNotRecorded:Manufacturer not recorded`;
  }

  protected scaleFallback(): string {
    return $localize`:@@scaleNotRecorded:Scale not recorded`;
  }

  protected createCharacteristic(): void {
    const name = this.newCharacteristicName.trim();
    if (!name || !this.selectedId()) return;
    const requiresOptions = ['select', 'multi_select'].includes(this.newCharacteristicType);
    const options = requiresOptions
      ? this.newCharacteristicOptions
          .split(',')
          .map((value) => value.trim())
          .filter(Boolean)
      : null;
    this.api
      .createDefinition(this.selectedId(), {
        name,
        value_type: this.newCharacteristicType,
        options,
      })
      .subscribe(() => {
        this.newCharacteristicName = '';
        this.newCharacteristicOptions = '';
        this.api.listDefinitions(this.selectedId()).subscribe((rows) => this.definitions.set(rows));
      });
  }

  protected previous(): void {
    if (this.page() > 1) {
      this.page.update((value) => value - 1);
      this.loadItems();
    }
  }

  protected next(): void {
    if (this.page() * 24 < this.total()) {
      this.page.update((value) => value + 1);
      this.loadItems();
    }
  }
}
