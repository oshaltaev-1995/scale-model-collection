import type {
  DispositionType,
  HistoricalDate,
  LifecycleStatus,
  ShelfDeparture,
} from './collection.service';
import type { LocalCollectionItem } from './local-collection.service';

type Row = Record<string, unknown>;
export const dispositionStatus: Record<DispositionType, LifecycleStatus> = {
  sale: 'sold',
  exchange: 'exchanged',
  gift: 'gifted',
  lost: 'lost',
  disposed: 'disposed',
  other: 'disposed',
};

function text(value: unknown): string | null {
  return value == null ? null : String(value);
}

function asDeparture(row: Row): ShelfDeparture {
  return {
    kind: row['kind'] as DispositionType,
    date: {
      start: text(row['occurred_start']),
      end: text(row['occurred_end']),
      precision: (row['occurred_precision'] ?? 'unknown') as HistoricalDate['precision'],
      display_text: text(row['occurred_display_text']),
    },
    amount: text(row['amount']),
    currency: text(row['currency']),
  };
}

// Older desktop libraries kept the departure only inside the editor's snapshot.
function legacyDeparture(item: LocalCollectionItem): ShelfDeparture | undefined {
  const snapshot = item.characteristics?.['oma.desktop.v2'];
  if (!snapshot) return;
  try {
    const departure: ShelfDeparture | undefined = JSON.parse(snapshot)?.history?.departure;
    if (departure?.date && dispositionStatus[departure.kind] === item.lifecycleStatus)
      return departure;
  } catch {
    // An unreadable snapshot must not hide a valid portable record.
  }
  return undefined;
}

export function localDeparture(item: LocalCollectionItem): ShelfDeparture | null {
  if (item.lifecycleStatus === 'owned') return null;
  const active = item.portableRecords?.Dispositions?.find((row) => row['voided_at'] == null);
  if (active && dispositionStatus[active['kind'] as DispositionType] === item.lifecycleStatus) {
    return asDeparture(active);
  }
  const old = legacyDeparture(item);
  if (old) return old;
  const kind = (Object.keys(dispositionStatus) as DispositionType[]).find(
    (k) => dispositionStatus[k] === item.lifecycleStatus,
  );
  if (!kind) return null;
  return {
    kind,
    date: { precision: 'unknown', start: null, end: null, display_text: null },
    amount: null,
    currency: null,
  };
}

// The website needs an active disposition to return a model from the archive.
// Preserve the full history, including voided rows and links between corrections.
export function recordsWithDisposition(
  item: LocalCollectionItem,
  edit?: ShelfDeparture | null,
): LocalCollectionItem['portableRecords'] {
  const records = item.portableRecords;
  const rows = records?.Dispositions ?? [];
  const active = rows.find((row) => row['voided_at'] == null);
  const next = item.lifecycleStatus === 'owned' ? null : (edit ?? localDeparture(item));
  if (!next && !active) return records;
  if (next && active && rows.filter((row) => row['voided_at'] == null).length === 1) {
    const current = comparableDeparture(asDeparture(active));
    if (Object.entries(comparableDeparture(next)).every(([key, value]) => current[key] === value))
      return records;
  }
  const history: Row[] = rows.map((row) =>
    row['voided_at'] != null
      ? row
      : {
          ...row,
          voided_at: item.updatedAt,
          updated_at: item.updatedAt,
          void_reason: next ? 'Corrected by the owner' : 'Returned from the archive by the owner',
        },
  );
  if (next) {
    history.push({
      ...active,
      ...nextRow(next),
      id: crypto.randomUUID(),
      collection_item_id: item.id,
      prior_holding_role: active?.['prior_holding_role'] ?? item.holdingRole,
      correction_of_id: active?.['id'] ?? null,
      voided_at: null,
      void_reason: null,
      created_at: item.updatedAt,
      updated_at: item.updatedAt,
    });
  }
  return { ...records, Dispositions: history };
}

// The editor strips trailing zeroes. A formatting change alone must not create
// a financial correction or round a value beyond Number.MAX_SAFE_INTEGER.
function comparableDeparture(departure: ShelfDeparture): Row {
  const row = nextRow(departure);
  if (typeof row['amount'] === 'string') {
    const [whole, fraction = ''] = row['amount'].split('.');
    row['amount'] = whole + '.' + fraction.padEnd(4, '0');
  }
  return row;
}

function nextRow(next: ShelfDeparture): Row {
  return {
    kind: next.kind,
    occurred_start: next.date.start,
    occurred_end: next.date.end,
    occurred_precision: next.date.precision,
    occurred_display_text: next.date.display_text,
    amount: next.kind === 'sale' ? next.amount : null,
    currency: next.kind === 'sale' && next.amount != null ? next.currency : null,
  };
}
