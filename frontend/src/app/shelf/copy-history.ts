import { Component, input } from '@angular/core';
import { draftDate, HistoryDate, readDate } from './history-date';
import { FormsModule } from '@angular/forms';
import {
  AcquisitionType,
  CopyHistory,
  DispositionType,
  ShelfDeparture,
} from '../core/collection.service';

export const methods: Record<AcquisitionType, string> = {
  purchase: $localize`:@@ledgerPurchase:Purchase`,
  gift: $localize`:@@ledgerGift:Gift`,
  exchange: $localize`:@@ledgerExchange:Exchange`,
  inheritance: $localize`:@@ledgerInheritance:Inheritance`,
  other: $localize`:@@ledgerOther:Other`,
};
export const departures: Record<DispositionType, string> = {
  other: $localize`:@@ledgerArchived:Archived`,
  sale: $localize`:@@ledgerSale:Sale`,
  exchange: methods.exchange,
  gift: $localize`:@@ledgerGiven:Given away`,
  lost: $localize`:@@ledgerLost:Lost`,
  disposed: $localize`:@@ledgerDisposed:Written off`,
};
export function localDay(d = new Date()) {
  return [
    String(d.getFullYear()).padStart(4, '0'),
    String(d.getMonth() + 1).padStart(2, '0'),
    String(d.getDate()).padStart(2, '0'),
  ].join('-');
}
function amountInput(value?: string | null) {
  return value?.replace(/(\.\d*?)0+$/u, '$1').replace(/\.$/u, '') ?? '';
}
function amount(value: string) {
  return value.trim().replace(',', '.') || null;
}
function valid(value: string, code: string) {
  const n = amount(value);
  return n === null || (/^\d{1,16}(\.\d{1,4})?$/u.test(n) && /^[a-zA-Z]{3}$/u.test(code.trim()));
}

export function historyDraft(value?: CopyHistory) {
  const a = value?.acquisition,
    d = value?.departure;
  return {
    method: a?.acquisition_type ?? ('' as AcquisitionType | ''),
    acquired: draftDate(a?.date),
    price: amountInput(a?.price),
    currency: a?.currency ?? 'RUB',
    source: a?.source ?? '',
    packaging: value?.packaging ?? '',
    kind: d?.kind ?? 'other',
    left: draftDate(d?.date),
    proceeds: amountInput(d?.amount),
    saleCurrency: d?.currency ?? a?.currency ?? 'RUB',
  };
}
type Draft = ReturnType<typeof historyDraft>;
export function validHistory(v: Draft, archive: boolean, onlyDeparture = false) {
  const acquired = readDate(v.acquired),
    left = readDate(v.left);
  const last = left?.end ?? left?.start;
  return (
    acquired !== undefined &&
    (!archive || left !== undefined) &&
    (onlyDeparture || valid(v.price, v.currency)) &&
    (!archive || v.kind !== 'sale' || valid(v.proceeds, v.saleCurrency)) &&
    !(archive && acquired?.start && last && acquired.start > last)
  );
}
export function departureValue(v: Draft): ShelfDeparture {
  const proceeds = v.kind === 'sale' ? amount(v.proceeds) : null;
  return {
    kind: v.kind,
    date: readDate(v.left) ?? {
      precision: 'unknown',
      start: null,
      end: null,
      display_text: null,
    },
    amount: proceeds,
    currency: proceeds ? v.saleCurrency.trim().toUpperCase() : null,
  };
}
export function historyChanges(
  v: Draft,
  archive: boolean,
  previous?: CopyHistory,
): CopyHistory | undefined {
  const start = historyDraft(previous);
  const result: CopyHistory = {};
  const a = previous?.acquisition;
  if (
    v.method !== start.method ||
    readDate(v.acquired) !== readDate(start.acquired) ||
    amount(v.price) !== amount(start.price) ||
    v.source.trim() !== start.source.trim() ||
    (amount(v.price) && v.currency.trim().toUpperCase() !== start.currency)
  ) {
    const price = amount(v.price);
    result.acquisition = {
      acquisition_type: v.method || 'purchase',
      source: v.source.trim() || null,
      price,
      currency: price ? v.currency.trim().toUpperCase() : null,
      date: readDate(v.acquired) ?? null,
      seller_name: a?.seller_name ?? null,
      notes: a?.notes ?? null,
    };
  }
  if (v.packaging !== start.packaging) result.packaging = v.packaging.trim() || null;
  if (
    archive &&
    (v.kind !== start.kind ||
      readDate(v.left) !== readDate(start.left) ||
      amount(v.proceeds) !== amount(start.proceeds) ||
      (amount(v.proceeds) && v.saleCurrency.trim().toUpperCase() !== start.saleCurrency))
  )
    result.departure = departureValue(v);
  return Object.keys(result).length ? result : undefined;
}

@Component({
  selector: 'app-copy-history',
  imports: [FormsModule, HistoryDate],
  templateUrl: './copy-history.html',
  styleUrl: './copy-history.scss',
})
export class CopyHistoryFields {
  readonly draft = input.required<Draft>();
  readonly archive = input(false);
  readonly onlyDeparture = input(false);
  readonly expanded = input(false);
  readonly disabled = input(false);
  readonly previous = input<CopyHistory>();
  protected readonly read = readDate;
  protected readonly methods = Object.entries(methods);
  protected readonly departures = Object.entries(departures);
  protected readonly valid = validHistory;
  protected readonly opts = { standalone: true };
}
