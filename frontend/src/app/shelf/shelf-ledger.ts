import type { HistoricalDate, LedgerEntry, ShelfSection } from '../core/collection.service';
import { methods, departures, localDay } from './copy-history';

export interface Period {
  from: string;
  to: string;
}
interface Movement {
  id: string;
  name: string;
  manufacturer: string;
  date: HistoricalDate | null;
  incoming: boolean;
  purchase: boolean;
  sale: boolean;
  label: string;
  amount: string | null;
  currency: string | null;
}
export interface Totals {
  acquired: number;
  bought: number;
  left: number;
  sold: number;
  missingPrices: number;
  money: Map<string, { spent: bigint; received: bigint; transactions: number }>;
}
function blank(): Totals {
  return { acquired: 0, bought: 0, left: 0, sold: 0, missingPrices: 0, money: new Map() };
}
// The API sends decimal strings with up to four fractional digits. Keep that precision throughout.
export function units(value: string) {
  const [whole, fraction = ''] = value.split('.');
  return BigInt(whole) * 10000n + BigInt(fraction.padEnd(4, '0'));
}
export function decimal(value: bigint) {
  const n = value < 0n ? -value : value;
  return (value < 0n ? '-' : '') + String(n / 10000n) + '.' + String(n % 10000n).padStart(4, '0');
}
function add(t: Totals, m: Movement) {
  if (m.incoming) t.acquired++;
  else t.left++;
  if (m.purchase) t.bought++;
  if (m.sale) t.sold++;
  if (!m.purchase && !m.sale) return;
  if (m.amount === null || !m.currency) {
    t.missingPrices++;
    return;
  }
  const pair = t.money.get(m.currency) ?? { spent: 0n, received: 0n, transactions: 0 };
  pair.transactions++;
  if (m.incoming) pair.spent += units(m.amount);
  else pair.received += units(m.amount);
  t.money.set(m.currency, pair);
}
function group(rows: Map<string, Totals>, key: string, event: Movement) {
  const totals = rows.get(key) ?? blank();
  add(totals, event);
  rows.set(key, totals);
}
// A period includes both dates. Its opening is before the first day's events,
// and its closing is after the last day's events. Never use the card creation
// timestamp as a proxy for the date the collector acquired a physical copy.
function eventBy(date: HistoricalDate | null, cutoff: string, closing: boolean, today: string) {
  const included = (day: string) => (closing ? day <= cutoff : day < cutoff);
  if (!date?.start || (date.precision === 'approximate' && !date.end)) {
    return included(today) ? 'yes' : 'unknown';
  }
  if (!included(date.start)) return 'no';
  return included(lastDay(date, date.start, today)) ? 'yes' : 'unknown';
}

function lastDay(date: HistoricalDate, start: string, today: string) {
  const end = date.end ?? start;
  // A recorded event in the current month or year has already happened.
  return (date.precision === 'year' || date.precision === 'month') && start <= today && end > today
    ? today
    : end;
}

export interface StockCount {
  min: number;
  max: number;
}
function stockAt(
  rows: LedgerEntry[],
  cutoff: string,
  closing: boolean,
  today: string,
): StockCount | null {
  if (cutoff > today) return null;
  let min = 0,
    max = 0;
  for (const row of rows) {
    const acquired = eventBy(row.acquisition_type ? row.date : null, cutoff, closing, today);
    if (acquired === 'no') continue;
    const departed =
      row.departure || row.section === 'archive'
        ? eventBy(row.departure?.date ?? null, cutoff, closing, today)
        : 'no';
    if (departed === 'yes') continue;
    // A copy may straddle a boundary but can never count more than once.
    max++;
    if (acquired === 'yes' && departed === 'no') min++;
  }
  return { min, max };
}

export function buildLedger(rows: LedgerEntry[], period: Period | null, today = localDay()) {
  const inventory: Record<ShelfSection, number> = { collection: 0, duplicates: 0, archive: 0 };
  const total = blank(),
    makers = new Map<string, Totals>(),
    timeline = new Map<string, Totals>();
  const holdings = new Map<string, typeof inventory>();
  const events: Movement[] = [];
  const month = period && period.from.slice(0, 4) === period.to.slice(0, 4);
  let undated = 0,
    partial = 0,
    unrecorded = 0;
  function record(m: Movement) {
    const start = m.date?.start,
      precision = m.date?.precision;
    const end = m.date && start ? lastDay(m.date, start, today) : null;
    if (!start || !end) {
      undated++;
      if (period) return;
    } else if (period && (start < period.from || end > period.to)) {
      if (start <= period.to && end >= period.from) partial++;
      return;
    }
    add(total, m);
    group(makers, m.manufacturer, m);
    const key =
      precision === 'year'
        ? start?.slice(0, 4)
        : precision === 'month' || precision === 'exact_day'
          ? start?.slice(0, month ? 7 : 4)
          : '';
    group(timeline, key ?? '', m);
    events.push(m);
  }
  for (const r of rows) {
    inventory[r.section]++;
    const info = {
      id: r.id,
      name: r.name,
      manufacturer: r.manufacturer || $localize`:@@shelfUnknown:Manufacturer not specified`,
    };
    const counts = holdings.get(info.manufacturer) ?? { collection: 0, duplicates: 0, archive: 0 };
    counts[r.section]++;
    holdings.set(info.manufacturer, counts);
    if (r.acquisition_type)
      record({
        ...info,
        date: r.date,
        incoming: true,
        purchase: r.acquisition_type === 'purchase',
        sale: false,
        label: methods[r.acquisition_type],
        amount: r.acquisition_type === 'purchase' ? r.price : null,
        currency: r.currency,
      });
    else unrecorded++;
    const d = r.departure;
    if (d)
      record({
        ...info,
        date: d.date,
        incoming: false,
        purchase: false,
        sale: d.kind === 'sale',
        label: departures[d.kind],
        amount: d.amount,
        currency: d.currency,
      });
  }
  events.sort(
    (a, b) =>
      (b.date?.start ?? '').localeCompare(a.date?.start ?? '') || a.name.localeCompare(b.name),
  );
  return {
    inventory,
    today,
    stock: period
      ? {
          opening: stockAt(rows, period.from, false, today),
          closing: stockAt(rows, period.to, true, today),
        }
      : null,
    holdings: [...holdings].sort(
      ([a, x], [b, y]) =>
        y.collection - x.collection || y.duplicates - x.duplicates || a.localeCompare(b),
    ),
    total,
    events,
    undated,
    partial,
    unrecorded,
    period,
    makers: [...makers].sort(
      ([a, x], [b, y]) => y.acquired - x.acquired || y.left - x.left || a.localeCompare(b),
    ),
    timeline: [...timeline].sort(([a], [b]) => b.localeCompare(a)),
  };
}
export type Ledger = ReturnType<typeof buildLedger>;
