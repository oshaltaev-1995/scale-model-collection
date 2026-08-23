import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';

import {
  Category,
  CharacteristicDefinition,
  CharacteristicValue,
  CollectionItem,
  CollectionService,
  HistoricalDate,
} from '../core/collection.service';

type EditorItem = CollectionItem & { production_date: HistoricalDate | null };

@Component({
  imports: [FormsModule, RouterLink],
  selector: 'app-item-page',
  styleUrl: './item-page.scss',
  templateUrl: './item-page.html',
})
export class ItemPage implements OnInit {
  private readonly api = inject(CollectionService);
  private readonly route = inject(ActivatedRoute);
  protected readonly item = signal<EditorItem | null>(null);
  protected readonly categories = signal<Category[]>([]);
  protected readonly definitions = signal<CharacteristicDefinition[]>([]);
  protected readonly values = signal<Record<string, unknown>>({});
  protected readonly saved = signal('');
  protected readonly error = signal('');
  protected productionPrecision = '';
  protected productionStart = '';
  protected productionEnd = '';
  protected productionDisplay = '';
  protected acquisitionType = 'purchase';
  protected acquisitionDate = '';
  protected acquisitionSeller = '';
  protected acquisitionSource = '';
  protected acquisitionPrice = '';
  protected acquisitionCurrency = '';
  protected packagingStatus = 'unknown';
  protected packagingDescription = '';
  protected packagingDate = '';

  ngOnInit(): void {
    const id = this.route.snapshot.paramMap.get('itemId');
    if (!id) return;
    this.api.getItem(id).subscribe({
      next: (item) => {
        this.item.set(item);
        this.productionPrecision = item.production_date?.precision ?? '';
        this.productionStart = item.production_date?.start ?? '';
        this.productionEnd = item.production_date?.end ?? '';
        this.productionDisplay = item.production_date?.display_text ?? '';
        this.loadCollectionData(item);
      },
      error: () => this.error.set($localize`:@@itemLoadError:Could not load the item.`),
    });
  }

  private loadCollectionData(item: CollectionItem): void {
    this.api.listCategories(item.collection_id).subscribe((rows) => this.categories.set(rows));
    this.api.listDefinitions(item.collection_id).subscribe((rows) => this.definitions.set(rows));
    this.api.getValues(item.id).subscribe((rows) => {
      this.values.set(Object.fromEntries(rows.map((row) => [row.definition_id, row.value])));
    });
  }

  protected setValue(definitionId: string, value: unknown): void {
    this.values.update((values) => ({ ...values, [definitionId]: value }));
  }

  protected toggleMulti(definitionId: string, option: string, checked: boolean): void {
    const current = this.values()[definitionId];
    const values = Array.isArray(current)
      ? current.filter((value): value is string => typeof value === 'string')
      : [];
    this.setValue(
      definitionId,
      checked ? [...new Set([...values, option])] : values.filter((value) => value !== option),
    );
  }

  protected multiChecked(definitionId: string, option: string): boolean {
    const value = this.values()[definitionId];
    return Array.isArray(value) && value.includes(option);
  }

  protected saveOverview(): void {
    const item = this.item();
    if (!item) return;
    const production_date = this.historicalDate(
      this.productionPrecision,
      this.productionStart,
      this.productionEnd,
      this.productionDisplay,
    );
    this.api.updateItem(item.id, { ...item, production_date }).subscribe({
      next: (updated) => {
        this.item.set(updated);
        this.saved.set($localize`:@@overviewSaved:Overview saved.`);
      },
      error: () => this.error.set($localize`:@@overviewSaveError:Could not save overview.`),
    });
  }

  protected saveCharacteristics(): void {
    const item = this.item();
    if (!item) return;
    const values: CharacteristicValue[] = this.definitions()
      .filter((definition) => definition.is_active)
      .filter((definition) => {
        const value = this.values()[definition.id];
        return value !== undefined && value !== '' && (!Array.isArray(value) || value.length > 0);
      })
      .map((definition) => ({
        definition_id: definition.id,
        value:
          definition.value_type === 'date'
            ? this.historicalDate('exact_day', String(this.values()[definition.id]), '', '')
            : this.values()[definition.id],
      }));
    this.api.putValues(item.id, values).subscribe({
      next: () => this.saved.set($localize`:@@characteristicsSaved:Characteristics saved.`),
      error: () =>
        this.error.set($localize`:@@characteristicsSaveError:Could not save characteristics.`),
    });
  }

  protected saveAcquisition(): void {
    const item = this.item();
    if (!item) return;
    this.api
      .putAcquisition(item.id, {
        acquisition_type: this.acquisitionType,
        date: this.historicalDate('exact_day', this.acquisitionDate, '', this.acquisitionDate),
        seller_name: this.acquisitionSeller || null,
        source: this.acquisitionSource || null,
        price: this.acquisitionPrice || null,
        currency: this.acquisitionPrice ? this.acquisitionCurrency : null,
        notes: null,
      })
      .subscribe({
        next: () => this.saved.set($localize`:@@acquisitionSaved:Acquisition saved.`),
        error: () => this.error.set($localize`:@@acquisitionSaveError:Could not save acquisition.`),
      });
  }

  protected savePackaging(): void {
    const item = this.item();
    if (!item) return;
    this.api
      .putPackaging(item.id, {
        status: this.packagingStatus,
        description: this.packagingDescription || null,
        acquired_date: this.historicalDate('exact_day', this.packagingDate, '', this.packagingDate),
        seller_name: null,
        source: null,
        acquisition_price: null,
        currency: null,
        notes: null,
      })
      .subscribe({
        next: () => this.saved.set($localize`:@@packagingSaved:Packaging saved.`),
        error: () => this.error.set($localize`:@@packagingSaveError:Could not save packaging.`),
      });
  }

  protected move(): void {
    const item = this.item();
    if (!item) return;
    const role = item.holding_role === 'collection' ? 'duplicate' : 'collection';
    this.api.setHoldingRole(item.id, role).subscribe((updated) => this.item.set(updated));
  }

  protected moveLabel(): string {
    return this.item()?.holding_role === 'collection'
      ? $localize`:@@moveToDuplicates:Move to duplicates`
      : $localize`:@@moveToCollection:Move to collection`;
  }

  private historicalDate(
    precision: string,
    start: string,
    end: string,
    displayText: string,
  ): HistoricalDate | null {
    if (!precision || (precision !== 'unknown' && !start)) return null;
    return {
      precision: precision as HistoricalDate['precision'],
      start: precision === 'unknown' ? null : start,
      end: end || null,
      display_text: displayText || null,
    };
  }
}
