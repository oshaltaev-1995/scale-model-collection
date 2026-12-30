import { LedgerEntry, CopyHistory } from '../core/collection.service';
import { historyDraft, historyChanges, validHistory } from './copy-history';
import { currencyRows } from './report-view';
import { buildLedger, decimal, units } from './shelf-ledger';

function copy(overrides: Partial<LedgerEntry> = {}): LedgerEntry {
  return {
    id: '1',
    name: '426',
    manufacturer: 'Saratov',
    section: 'archive',
    acquisition_type: 'purchase',
    date: { precision: 'exact_day', start: '1975-08-03', end: null, display_text: null },
    price: '15.5000',
    currency: 'SUR',
    departure: {
      kind: 'sale',
      date: { precision: 'exact_day', start: '2025-11-01', end: null, display_text: null },
      amount: '84.3500',
      currency: 'EUR',
    },
    ...overrides,
  };
}
describe('Collection activity', () => {
  it('counts both sides once on their own dates including range endpoints', () => {
    const all = buildLedger([copy()], null);
    expect(all.total).toMatchObject({ acquired: 1, bought: 1, sold: 1, left: 1 });
    expect(all.total.money.get('SUR')).toEqual({ spent: 155000n, received: 0n, transactions: 1 });
    expect(all.total.money.get('EUR')).toEqual({ spent: 0n, received: 843500n, transactions: 1 });
    const old = buildLedger([copy()], { from: '1950-01-01', to: '1975-08-03' });
    expect(old.total).toMatchObject({ bought: 1, sold: 0 });
    expect(old.timeline[0][0]).toBe('1975');
    const recent = buildLedger([copy()], { from: '2025-11-01', to: '2025-11-01' });
    expect(recent.total).toMatchObject({ bought: 0, sold: 1 });
    expect(recent.timeline[0][0]).toBe('2025-11');
  });
  it('counts physical duplicates, gifts, missing dates and zero prices separately', () => {
    const records = [
      copy({ section: 'duplicates', date: null, departure: null, price: '0' }),
      copy({
        id: '2',
        section: 'collection',
        acquisition_type: 'gift',
        price: null,
        currency: null,
        departure: null,
      }),
      copy({
        id: '3',
        section: 'collection',
        acquisition_type: null,
        date: null,
        price: null,
        currency: null,
        departure: null,
      }),
    ];
    const all = buildLedger(records, null);
    expect(all.total).toMatchObject({ acquired: 2, bought: 1, sold: 0, left: 0, missingPrices: 0 });
    expect(all.undated).toBe(1);
    expect(all.unrecorded).toBe(1);
    expect(all.inventory).toEqual({ collection: 2, duplicates: 1, archive: 0 });
    expect(buildLedger(records, { from: '1975-01-01', to: '1975-12-31' }).total.bought).toBe(0);
  });
  it('does not convert ambiguous dates or round large amounts', () => {
    const dates = {
      precision: 'year' as const,
      start: '1975-01-01',
      end: '1975-12-31',
      display_text: null,
    };
    expect(
      buildLedger([copy({ date: dates })], { from: '1975-05-01', to: '1975-12-31' }).partial,
    ).toBe(1);
    expect(decimal(units('9999999999999999.9999') + units('0.0001'))).toBe(
      '10000000000000000.0000',
    );
    expect(decimal(units('0.1') - units('0.3000'))).toBe('-0.2000');
  });
  it('preserves historical date precision, seller and notes on a price correction', () => {
    const old: CopyHistory = {
      acquisition: {
        acquisition_type: 'purchase',
        date: { precision: 'year', start: '1975-01-01', end: '1975-12-31', display_text: null },
        price: '10.0000',
        currency: 'RUB',
        seller_name: 'Seller',
        source: null,
        notes: 'Private',
      },
    };
    const form = historyDraft(old);
    expect(historyChanges(form, false, old)).toBeUndefined();
    form.price = '10,50';
    expect(historyChanges(form, false, old)?.acquisition).toEqual({
      ...old.acquisition,
      price: '10.50',
    });
    form.price = '-1';
    expect(validHistory(form, false)).toBe(false);
    form.price = '10,00001';
    expect(validHistory(form, false)).toBe(false);
  });
  it('does not turn a box into a purchase or a simple departure into a sale', () => {
    const draft = historyDraft();
    draft.packaging = 'Sleeve';
    expect(historyChanges(draft, false)).toEqual({ packaging: 'Sleeve' });
    draft.kind = 'exchange';
    draft.proceeds = '15';
    expect(historyChanges(draft, true)?.departure).toMatchObject({
      kind: 'exchange',
      amount: null,
      currency: null,
    });
  });
});

describe('Ledger precision and financial scope', () => {
  const full = { from: '1976-01-01', to: '1976-12-31' };
  const feb = { from: '1976-02-01', to: '1976-02-29' };
  const annual = copy({
    date: { precision: 'year', start: full.from, end: full.to, display_text: null },
    departure: null,
  });
  const monthly = copy({
    date: { precision: 'month', start: feb.from, end: feb.to, display_text: null },
    departure: null,
  });
  const exact = copy({
    date: { precision: 'exact_day', start: feb.to, end: null, display_text: null },
    departure: null,
  });
  const rows = [annual, monthly, exact];
  it('counts year-only copies once without putting them into January', () => {
    const report = buildLedger(rows, full);
    expect(report.total.bought).toBe(3);
    expect(report.timeline.map(([name, t]) => [name, t.bought])).toEqual([
      ['1976-02', 2],
      ['1976', 1],
    ]);
    expect(buildLedger(rows, null).timeline.map(([name, t]) => [name, t.bought])).toEqual([
      ['1976', 3],
    ]);
    expect(report.total.money.get('SUR')?.spent).toBe(465000n);
  });
  it('omits ambiguous events from sub-period totals while reporting their count', () => {
    const month = buildLedger(rows, feb);
    expect(month.total.bought).toBe(2);
    expect(month.partial).toBe(1);
    const day = buildLedger(rows, { from: feb.to, to: feb.to });
    expect(day.total.bought).toBe(1);
    expect(day.partial).toBe(2);
    expect(day.total.money.get('SUR')?.spent).toBe(155000n);
    const outside = buildLedger(rows, { from: '1977-01-01', to: '1977-12-31' });
    expect(outside.partial).toBe(0);
    expect(outside.total.money.size).toBe(0);
  });
  it('counts recorded current-year and current-month events for year to date', () => {
    const today = '1976-02-05';
    const partial = buildLedger(rows, { from: full.from, to: today }, today);
    expect(partial.total.bought).toBe(2);
    expect(partial.partial).toBe(0);
    expect(buildLedger(rows, { from: feb.from, to: today }, today).total.bought).toBe(1);
  });
  it('counts a former gift as an acquisition, never as spending, even with a recorded value', () => {
    const data = buildLedger([copy({ acquisition_type: 'gift' })], null);
    expect(data.total).toMatchObject({ acquired: 1, bought: 0, left: 1, sold: 1 });
    expect(data.total.money.has('SUR')).toBe(false);
    expect(data.total.money.get('EUR')?.received).toBe(843500n);
    expect(data.events.find((e) => e.incoming)?.amount).toBeNull();
  });
  it('does not silently assign a legacy estimate to a strict month', () => {
    const uncertain = copy({
      date: {
        precision: 'approximate',
        start: '1976-02-10',
        end: null,
        display_text: 'around February',
      },
      departure: null,
    });
    expect(buildLedger([uncertain], full).timeline[0][0]).toBe('');
  });
});

describe('Inventory on the two sides of a reporting period', () => {
  const year = { from: '2025-01-01', to: '2025-12-31' };
  const today = '2026-03-02';
  const date = (start: string) => ({
    start,
    end: null,
    display_text: null,
    precision: 'exact_day' as const,
  });
  const held = (start: string) =>
    copy({ section: 'collection', date: date(start), departure: null });
  const sold = (start: string, end: string) =>
    copy({
      date: date(start),
      departure: {
        kind: 'sale',
        date: date(end),
        amount: '5',
        currency: 'EUR',
      },
    });
  const qty = (min: number, max = min) => ({ min, max });
  it('uses the instant before the first day and after the last, counting archived copies until departure', () => {
    const rows = [
      { ...held('1987-01-04'), section: 'duplicates' as const },
      held(year.from),
      held(year.to),
      held('2026-01-01'),
      sold('2024-12-31', year.from),
      sold(year.to, year.to),
      sold('2020-01-01', '2026-02-01'),
      sold('2019-01-01', '2024-12-31'),
    ];
    const report = buildLedger(rows, year, today);
    expect(report.stock).toEqual({ opening: qty(3), closing: qty(4) });
    expect(report.total).toMatchObject({ acquired: 3, left: 2 });
    const day = buildLedger(rows, { from: year.to, to: year.to }, today);
    expect(day.stock).toEqual({ opening: qty(3), closing: qty(4) });
    expect(day.total).toMatchObject({ acquired: 2, left: 1 });
    expect(buildLedger(rows, null, today).stock).toBeNull();
  });
  it('shows stock even with no events in the period and does not invent a future count', () => {
    const rows = [held('2024-01-01')];
    const report = buildLedger(rows, year, today);
    expect(report.events).toHaveLength(0);
    expect(report.stock).toEqual({ opening: qty(1), closing: qty(1) });
    expect(
      buildLedger(rows, { from: year.from, to: '2027-01-01' }, today).stock?.closing,
    ).toBeNull();
  });
  it('keeps one possible copy per undated card and counts current holdings without requiring a price or a date', () => {
    const rows = [
      copy({
        section: 'collection',
        acquisition_type: null,
        date: null,
        price: null,
        currency: null,
        departure: null,
      }),
      copy({ section: 'duplicates', date: null, departure: null }),
      copy({ date: null }),
      copy({
        departure: {
          kind: 'gift',
          amount: null,
          currency: null,
          date: { start: null, end: null, precision: 'unknown', display_text: null },
        },
      }),
    ];
    const report = buildLedger(rows, year, today);
    expect(report.stock).toEqual({ opening: qty(0, 4), closing: qty(0, 3) });
    expect(report.unrecorded).toBe(1);
    expect(report.total).toMatchObject({ acquired: 0, sold: 1 });
    expect(buildLedger(rows, { ...year, to: today }, today).stock?.closing).toEqual(qty(2));
    expect(buildLedger(rows, null, today).total.bought).toBe(3);
  });
  it('counts year-only acquisitions and month-only departures exactly outside their date windows', () => {
    const rows = [
      copy({
        date: { precision: 'year', start: year.from, end: year.to, display_text: null },
        section: 'collection',
        departure: null,
      }),
      copy({
        departure: {
          kind: 'sale',
          amount: null,
          currency: null,
          date: {
            precision: 'month',
            start: '2025-03-01',
            end: '2025-03-31',
            display_text: null,
          },
        },
      }),
    ];
    expect(buildLedger(rows, year, today).stock).toEqual({ opening: qty(1), closing: qty(1) });
    expect(buildLedger(rows, { from: '2025-03-01', to: '2025-03-20' }, today).stock).toEqual({
      opening: qty(1, 2),
      closing: qty(0, 2),
    });
    expect(buildLedger(rows, { from: '2025-03-31', to: '2025-03-31' }, today).stock).toEqual({
      opening: qty(0, 2),
      closing: qty(0, 1),
    });
  });
  it('keeps missing prices out of money totals, without mixing currencies or losing copies', () => {
    const item = held(year.to);
    const rows = [
      { ...item, price: '1200', currency: 'RUB' },
      { ...item, price: '9.95', currency: 'USD' },
      { ...item, price: '15.1234', currency: 'EUR' },
      { ...item, price: null, currency: null },
      { ...item, acquisition_type: 'gift' as const },
      sold('2024-01-01', year.to),
    ];
    const report = buildLedger(rows, year, today);
    expect(report.stock).toEqual({ opening: qty(1), closing: qty(5) });
    expect(report.total).toMatchObject({ acquired: 5, bought: 4, sold: 1, missingPrices: 1 });
    expect(currencyRows(report.total).map(([code]) => code)).toEqual(['EUR', 'RUB', 'USD']);
    expect(report.total.money).toEqual(
      new Map([
        ['RUB', { spent: 12000000n, received: 0n, transactions: 1 }],
        ['USD', { spent: 99500n, received: 0n, transactions: 1 }],
        ['EUR', { spent: 151234n, received: 50000n, transactions: 2 }],
      ]),
    );
  });
});
