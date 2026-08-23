import { Component, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import {
  Category,
  CharacteristicDefinition,
  CharacteristicValue,
  CollectionItem,
  CollectionService,
  CustomEvent,
  Disposition,
  HistoricalDate,
  TimelineEntry,
  Valuation,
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
  private readonly router = inject(Router);
  protected readonly item = signal<EditorItem | null>(null);
  protected readonly categories = signal<Category[]>([]);
  protected readonly definitions = signal<CharacteristicDefinition[]>([]);
  protected readonly values = signal<Record<string, unknown>>({});
  protected readonly saved = signal('');
  protected readonly error = signal('');
  protected readonly valuations = signal<Valuation[]>([]);
  protected readonly dispositions = signal<Disposition[]>([]);
  protected readonly timeline = signal<TimelineEntry[]>([]);
  protected readonly customEvents = signal<CustomEvent[]>([]);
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
  protected valuationAmount = '';
  protected valuationCurrency = '';
  protected valuationSource = '';
  protected valuationNotes = '';
  protected valuationPrecision: HistoricalDate['precision'] = 'exact_day';
  protected valuationStart = '';
  protected valuationEnd = '';
  protected valuationDisplay = '';
  protected valuationCorrectionId = '';
  protected valuationCorrectionReason = '';
  protected dispositionKind: Disposition['kind'] = 'sale';
  protected dispositionPrecision: HistoricalDate['precision'] = 'exact_day';
  protected dispositionStart = '';
  protected dispositionEnd = '';
  protected dispositionDisplay = '';
  protected dispositionAmount = '';
  protected dispositionCurrency = '';
  protected dispositionCounterparty = '';
  protected dispositionChannel = '';
  protected dispositionNotes = '';
  protected dispositionVoidReason = '';
  protected customEventType: CustomEvent['event_type'] = 'note';
  protected customEventPrecision: HistoricalDate['precision'] = 'exact_day';
  protected customEventStart = '';
  protected customEventEnd = '';
  protected customEventDisplay = '';
  protected customEventTitle = '';
  protected customEventNotes = '';
  protected customEventEditId = '';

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
        this.loadHistory(item.id);
      },
      error: () => this.error.set($localize`:@@itemLoadError:Could not load the item.`),
    });
  }

  private reloadItem(): void {
    const item = this.item();
    if (!item) return;
    this.api.getItem(item.id).subscribe((updated) => {
      this.item.set(updated);
      this.loadHistory(updated.id);
    });
  }

  private loadHistory(itemId: string): void {
    this.api.listValuations(itemId).subscribe((rows) => this.valuations.set(rows));
    this.api.listDispositions(itemId).subscribe((rows) => this.dispositions.set(rows));
    this.api.listCustomEvents(itemId).subscribe((rows) => this.customEvents.set(rows));
    this.api.getTimeline(itemId).subscribe((rows) => this.timeline.set(rows));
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

  protected saveValuation(): void {
    const item = this.item();
    const valuationDate = this.historicalDate(
      this.valuationPrecision,
      this.valuationStart,
      this.valuationEnd,
      this.valuationDisplay,
    );
    if (!item || !valuationDate || !this.valuationAmount || !this.valuationCurrency.trim()) return;
    const input: Record<string, unknown> = {
      date: valuationDate,
      amount: this.valuationAmount,
      currency: this.valuationCurrency,
      source: this.valuationSource.trim() || null,
      notes: this.valuationNotes.trim() || null,
    };
    const request = this.valuationCorrectionId
      ? this.api.correctValuation(item.id, this.valuationCorrectionId, {
          ...input,
          reason: this.valuationCorrectionReason,
        })
      : this.api.addValuation(item.id, input);
    request.subscribe({
      next: () => {
        this.resetValuationForm();
        this.loadHistory(item.id);
        this.saved.set($localize`:@@valuationSaved:Valuation saved.`);
      },
      error: () => this.error.set($localize`:@@valuationSaveError:Could not save valuation.`),
    });
  }

  protected startValuationCorrection(valuation: Valuation): void {
    this.valuationCorrectionId = valuation.id;
    this.valuationAmount = valuation.amount;
    this.valuationCurrency = valuation.currency;
    this.valuationSource = valuation.source ?? '';
    this.valuationNotes = valuation.notes ?? '';
    this.valuationPrecision = valuation.date.precision;
    this.valuationStart = valuation.date.start ?? '';
    this.valuationEnd = valuation.date.end ?? '';
    this.valuationDisplay = valuation.date.display_text ?? '';
  }

  protected voidValuation(valuation: Valuation): void {
    const item = this.item();
    const reason = globalThis.prompt(
      $localize`:@@valuationVoidReason:Why is this valuation incorrect?`,
    );
    if (!item || !reason?.trim()) return;
    this.api.voidValuation(item.id, valuation.id, reason.trim()).subscribe({
      next: () => this.loadHistory(item.id),
      error: () => this.error.set($localize`:@@valuationVoidError:Could not void valuation.`),
    });
  }

  private resetValuationForm(): void {
    this.valuationAmount = '';
    this.valuationCurrency = '';
    this.valuationSource = '';
    this.valuationNotes = '';
    this.valuationPrecision = 'exact_day';
    this.valuationStart = '';
    this.valuationEnd = '';
    this.valuationDisplay = '';
    this.valuationCorrectionId = '';
    this.valuationCorrectionReason = '';
  }

  protected dispose(): void {
    const item = this.item();
    const occurred = this.historicalDate(
      this.dispositionPrecision,
      this.dispositionStart,
      this.dispositionEnd,
      this.dispositionDisplay,
    );
    if (!item || !occurred) return;
    const action = this.dispositionLabel(this.dispositionKind);
    if (!globalThis.confirm($localize`:@@dispositionConfirm:Confirm ${action}:action:?`)) return;
    this.api
      .disposeItem(item.id, {
        kind: this.dispositionKind,
        date: occurred,
        amount:
          this.dispositionKind === 'sale' && this.dispositionAmount ? this.dispositionAmount : null,
        currency:
          this.dispositionKind === 'sale' && this.dispositionAmount
            ? this.dispositionCurrency
            : null,
        counterparty: this.dispositionCounterparty.trim() || null,
        channel: this.dispositionChannel.trim() || null,
        notes: this.dispositionNotes.trim() || null,
      })
      .subscribe({
        next: () => {
          this.reloadItem();
          this.saved.set(
            $localize`:@@dispositionSaved:Disposition recorded. The item remains in Former Items until you archive it.`,
          );
        },
        error: () => this.error.set($localize`:@@dispositionError:Could not record disposition.`),
      });
  }

  protected voidActiveDisposition(disposition: Disposition): void {
    const item = this.item();
    if (!item || !this.dispositionVoidReason.trim()) return;
    if (
      !globalThis.confirm(
        $localize`:@@voidDispositionConfirm:Void this disposition and restore ownership?`,
      )
    )
      return;
    this.api.voidDisposition(item.id, disposition.id, this.dispositionVoidReason.trim()).subscribe({
      next: () => {
        this.dispositionVoidReason = '';
        this.reloadItem();
      },
      error: () => this.error.set($localize`:@@voidDispositionError:Could not void disposition.`),
    });
  }

  protected archive(): void {
    const item = this.item();
    if (!item || !globalThis.confirm($localize`:@@archiveConfirm:Archive this former item?`))
      return;
    this.api.archiveItem(item.id).subscribe((updated) => this.item.set(updated));
  }

  protected unarchive(): void {
    const item = this.item();
    if (!item) return;
    this.api.unarchiveItem(item.id).subscribe((updated) => this.item.set(updated));
  }

  protected softDelete(): void {
    const item = this.item();
    if (!item) return;
    const message = $localize`:@@deleteRecoveryConfirm:Delete this archived item? It will move to Recently Deleted and can be restored for 30 days. It is not permanently deleted now.`;
    if (!globalThis.confirm(message)) return;
    this.api.softDeleteItem(item.id).subscribe(() => void this.router.navigate(['/collections']));
  }

  protected saveCustomEvent(): void {
    const item = this.item();
    const occurred = this.historicalDate(
      this.customEventPrecision,
      this.customEventStart,
      this.customEventEnd,
      this.customEventDisplay,
    );
    if (!item || !occurred) return;
    const input = {
      event_type: this.customEventType,
      date: occurred,
      title: this.customEventTitle.trim() || null,
      notes: this.customEventNotes.trim() || null,
    };
    const request = this.customEventEditId
      ? this.api.updateCustomEvent(item.id, this.customEventEditId, input)
      : this.api.createCustomEvent(item.id, input);
    request.subscribe({
      next: () => {
        this.resetCustomEventForm();
        this.loadHistory(item.id);
      },
      error: () => this.error.set($localize`:@@customEventError:Could not save history event.`),
    });
  }

  protected editCustomEvent(event: CustomEvent): void {
    this.customEventEditId = event.id;
    this.customEventType = event.event_type;
    this.customEventPrecision = event.date.precision;
    this.customEventStart = event.date.start ?? '';
    this.customEventEnd = event.date.end ?? '';
    this.customEventDisplay = event.date.display_text ?? '';
    this.customEventTitle = event.title ?? '';
    this.customEventNotes = event.notes ?? '';
  }

  protected deleteCustomEvent(event: CustomEvent): void {
    const item = this.item();
    if (
      !item ||
      !globalThis.confirm($localize`:@@removeHistoryConfirm:Remove this custom history event?`)
    )
      return;
    this.api.deleteCustomEvent(item.id, event.id).subscribe(() => this.loadHistory(item.id));
  }

  private resetCustomEventForm(): void {
    this.customEventEditId = '';
    this.customEventType = 'note';
    this.customEventPrecision = 'exact_day';
    this.customEventStart = '';
    this.customEventEnd = '';
    this.customEventDisplay = '';
    this.customEventTitle = '';
    this.customEventNotes = '';
  }

  protected dispositionLabel(kind: string): string {
    const labels: Record<string, string> = {
      sale: $localize`:@@dispositionSale:Sale`,
      exchange: $localize`:@@dispositionExchange:Exchange`,
      gift: $localize`:@@dispositionGift:Gift`,
      lost: $localize`:@@dispositionLost:Loss`,
    };
    return labels[kind] ?? kind;
  }

  protected lifecycleLabel(value: string): string {
    const labels: Record<string, string> = {
      owned: $localize`:@@lifecycleOwned:Owned`,
      sold: $localize`:@@lifecycleSold:Sold`,
      exchanged: $localize`:@@lifecycleExchanged:Exchanged`,
      gifted: $localize`:@@lifecycleGifted:Gifted`,
      lost: $localize`:@@lifecycleLost:Lost`,
    };
    return labels[value] ?? value;
  }

  protected holdingRoleLabel(value: string): string {
    return value === 'duplicate'
      ? $localize`:@@duplicates:Duplicates`
      : $localize`:@@currentCollection:Collection`;
  }

  protected timelineKindLabel(kind: string): string {
    const labels: Record<string, string> = {
      acquisition: $localize`:@@timelineAcquisition:Acquisition`,
      packaging: $localize`:@@timelinePackaging:Packaging`,
      valuation: $localize`:@@timelineValuation:Valuation`,
      disposition: $localize`:@@timelineDisposition:Disposition`,
      custom_event: $localize`:@@timelineCustomEvent:Collector event`,
    };
    return labels[kind] ?? kind;
  }

  protected eventTypeLabel(value: string): string {
    const labels: Record<string, string> = {
      purchase: $localize`:@@acquisitionPurchase:Purchase`,
      inheritance: $localize`:@@acquisitionInheritance:Inheritance`,
      present: $localize`:@@packagingPresent:Present`,
      none: $localize`:@@packagingNone:None`,
      unknown: $localize`:@@conditionUnknown:Unknown`,
      valuation: $localize`:@@timelineValuation:Valuation`,
      sale: $localize`:@@dispositionSale:Sale`,
      exchange: $localize`:@@dispositionExchange:Exchange`,
      gift: $localize`:@@dispositionGift:Gift`,
      lost: $localize`:@@dispositionLost:Loss`,
      restoration: $localize`:@@eventRestoration:Restoration`,
      repair: $localize`:@@eventRepair:Repair`,
      defect: $localize`:@@eventDefect:Defect discovered`,
      replaced_part: $localize`:@@eventReplacedPart:Part replaced`,
      provenance: $localize`:@@eventProvenance:Provenance note`,
      note: $localize`:@@eventNote:Collector note`,
      other: $localize`:@@eventOther:Other`,
    };
    return labels[value] ?? value;
  }

  protected statusLabel(value: string): string {
    const labels: Record<string, string> = {
      voided: $localize`:@@voided:Voided`,
      superseded: $localize`:@@superseded:Superseded`,
    };
    return labels[value] ?? value;
  }

  protected valuationStatusLabel(valuation: Valuation): string {
    const superseded = this.valuations().some(
      (candidate) => candidate.supersedes_valuation_id === valuation.id,
    );
    return this.statusLabel(superseded ? 'superseded' : 'voided');
  }

  protected dateLabel(value: HistoricalDate | null): string {
    if (!value) return $localize`:@@dateNotRecorded:Date not recorded`;
    if (value.display_text) return value.display_text;
    if (value.precision === 'unknown') return $localize`:@@dateUnknown:Unknown`;
    return value.end && value.end !== value.start
      ? `${value.start ?? ''} – ${value.end}`
      : (value.start ?? '');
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
