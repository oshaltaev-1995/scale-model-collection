import { DisplayFormatService } from '../core/display-format.service';
import { Ledger, StockCount, Totals, decimal } from './shelf-ledger';
import { sectionTitles, sectionLabels } from './shelf-sections';

export const reportTitle = $localize`:@@ledgerTitle:Collection analytics`;
export const allTime = $localize`:@@ledgerAll:All time`;
export const acquired = $localize`:@@ledgerIn:Acquired`;
export const bought = $localize`:@@ledgerBought:Purchased`;
export const left = $localize`:@@ledgerOut:Departures`;
export const sold = $localize`:@@ledgerSold:Sold`;
export const spent = $localize`:@@ledgerSpent:Spent`;
export const received = $localize`:@@ledgerIncome:Sale proceeds`;
const unassigned = $localize`:@@ledgerUndated:No single period`;
export interface ReportBlock {
  title: string;
  columns: string[];
  rows: string[][];
  widths: number[];
  numeric: number;
}
// Lead with the most used currencies, without comparing amounts across currencies.
export function currencyRows(totals: Totals) {
  return [...totals.money].sort(
    ([a, x], [b, y]) => y.transactions - x.transactions || a.localeCompare(b),
  );
}
export function reportView(data: Ledger, format: DisplayFormatService, language: 'ru' | 'en') {
  const { total: t, inventory: i, period } = data;
  const monthly = period && period.from.slice(0, 4) === period.to.slice(0, 4);
  const date = (iso: string) =>
    new Date(iso + 'T12:00:00').toLocaleDateString(language === 'ru' ? 'ru-RU' : 'en-GB');
  const range = period ? date(period.from) + ' – ' + date(period.to) : allTime;
  const cards: [string, number][] = [
    [acquired, t.acquired],
    [bought, t.bought],
    [left, t.left],
    [sold, t.sold],
  ];
  const stock = [
    $localize`:@@ledgerNow:Today` + ' · ' + sectionTitles.collection + ' · ' + i.collection,
    sectionTitles.duplicates + ' · ' + i.duplicates,
    sectionTitles.archive + ' · ' + i.archive,
  ];
  const balance = t.acquired - t.left;
  const signed = (balance > 0 ? '+' : '') + String(balance);
  const count = (value: StockCount | null) =>
    !value ? '—' : value.min === value.max ? String(value.min) : value.min + '–' + value.max;
  const bounds = data.stock;
  const rangeShown = bounds && [bounds.opening, bounds.closing].some((v) => v && v.min !== v.max);
  const positions =
    period && bounds
      ? {
          columns: [
            {
              label: $localize`:@@ledgerOpening:Start of` + ' ' + date(period.from),
              value: count(bounds.opening),
            },
            { label: $localize`:@@ledgerNetCopies:Acquired − departed`, value: signed },
            {
              label: $localize`:@@ledgerClosing:End of` + ' ' + date(period.to),
              value: count(bounds.closing),
            },
          ],
          scope: $localize`:@@ledgerCopies:Models including duplicates`,
          hint: rangeShown
            ? $localize`:@@ledgerBounds:Incomplete dates give a range of possible counts. The change uses only events in this period.`
            : '',
        }
      : null;
  const notes: string[] = [];
  if (bounds && !bounds.closing)
    notes.push($localize`:@@ledgerFuture:Counts for future dates are unavailable.`);
  if (data.unrecorded)
    notes.push(
      $localize`:@@ledgerNotRecorded:Copies without acquisition details` + ' · ' + data.unrecorded,
    );
  if (data.undated)
    notes.push(
      (period
        ? $localize`:@@ledgerExcluded:Undated events excluded`
        : $localize`:@@ledgerIncluded:Undated events included`) +
        ' · ' +
        data.undated,
    );
  if (data.partial)
    notes.push(
      $localize`:@@ledgerPartial:Events spanning the date boundary excluded` + ' · ' + data.partial,
    );
  if (t.missingPrices)
    notes.push(
      $localize`:@@ledgerMissing:Purchases or sales without a price` + ' · ' + t.missingPrices,
    );
  const blocks: ReportBlock[] = [];
  const money = (n: bigint, c: string) => format.money(decimal(n), c);
  const cash: ReportBlock = {
    title: $localize`:@@ledgerMoney:Cash flow`,
    columns: [spent, received, $localize`:@@ledgerNet:Net spending`],
    numeric: 0,
    widths: [0.33, 0.33, 0.34],
    rows: currencyRows(t).map(([c, m]) => [
      money(m.spent, c),
      money(m.received, c),
      money(m.spent - m.received, c),
    ]),
  };
  if (cash.rows.length) blocks.push(cash);
  const leaders = data.makers
    .filter(([, v]) => v.acquired > 0)
    .map(([maker, v]) => ({ maker, count: v.acquired }));
  if (leaders.length > 6) {
    const rest = leaders.splice(5);
    leaders.push({
      maker: $localize`:@@ledgerOtherMakers:Other manufacturers`,
      count: rest.reduce((n, item) => n + item.count, 0),
    });
  }
  function breakdown(title: string, key: string, groups: [string, Totals][], timeline = false) {
    if (!groups.length) return;
    const rows: string[][] = [];
    for (const [name, v] of groups) {
      const label = !timeline
        ? name
        : monthly && name.length === 4
          ? $localize`:@@ledgerMonthUnknown:Month unknown`
          : format.period(name) || unassigned;
      const values = [label, String(v.acquired), String(v.bought), String(v.left), String(v.sold)];
      if (!v.money.size) rows.push([...values, '—', '—']);
      let first = true;
      for (const [c, m] of currencyRows(v)) {
        rows.push([
          ...(first ? values : [label, '', '', '', '']),
          money(m.spent, c),
          money(m.received, c),
        ]);
        first = false;
      }
    }
    blocks.push({
      title,
      columns: [key, acquired, bought, left, sold, spent, received],
      widths: [0.244, 0.105, 0.09, 0.086, 0.093, 0.191, 0.191],
      numeric: 1,
      rows,
    });
  }
  breakdown(
    $localize`:@@ledgerTime:Activity over time`,
    $localize`:@@ledgerPeriod:Period`,
    data.timeline,
    true,
  );
  breakdown(
    $localize`:@@ledgerMakers:By manufacturer`,
    $localize`:@@ledgerMaker:Manufacturer`,
    data.makers,
  );
  if (data.holdings.length)
    blocks.push({
      title: $localize`:@@ledgerStock:Current holdings by manufacturer`,
      columns: [
        $localize`:@@ledgerMaker:Manufacturer`,
        sectionLabels.collection,
        sectionLabels.duplicates,
        sectionLabels.archive,
      ],
      numeric: 1,
      widths: [0.43, 0.2, 0.19, 0.18],
      rows: data.holdings.map(([maker, counts]) => [
        maker,
        String(counts.collection),
        String(counts.duplicates),
        String(counts.archive),
      ]),
    });
  if (data.events.length)
    blocks.push({
      title: $localize`:@@ledgerRecords:Transaction history`,
      columns: [
        $localize`:@@ledgerDate:Date`,
        $localize`:@@ledgerModel:Model`,
        $localize`:@@ledgerAction:Event`,
        $localize`:@@ledgerAmount:Amount`,
      ],
      widths: [0.2, 0.37, 0.21, 0.22],
      numeric: 3,
      rows: data.events.map((m) => [
        m.date?.precision === 'exact_day' && m.date.start
          ? date(m.date.start)
          : format.historicalDate(m.date),
        m.name + ' · ' + m.manufacturer,
        m.label,
        format.money(m.amount, m.currency) || '—',
      ]),
    });
  return {
    cards,
    stock,
    notes,
    range,
    blocks,
    empty: !data.events.length,
    summary: {
      cash,
      leaders,
      signed,
      positions,
      acquired: t.acquired,
      asOf: date(data.today),
      language,
    },
  };
}
export type ReportView = ReturnType<typeof reportView>;
