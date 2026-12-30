import { snapshot, snapshotKey } from '../desktop/collection';
import type { ItemUpdateInput } from './collection.service';
import type { SyncItem, SyncVersion, SyncWrite } from './collection-sync.types';
import type { LocalCollectionItem } from './local-collection.service';
import { isLocalTrash } from './local-collection.service';
import { recordsWithDisposition } from './local-dispositions';

// Sync only owner-editable fields. Do not copy URLs, sharing settings, or arbitrary
// portable data into an API write. Local IDs are independent of server IDs.
export function outgoingItem(row: LocalCollectionItem): NonNullable<SyncWrite['item']> {
  const { fields, selection, history } = snapshot(row);
  // A pre-sync archive without acquisition details is not an instruction to
  // remove a website record. Preserve a deliberate clear in the current editor.
  if (
    history?.acquisition === null &&
    (!row.characteristics?.[snapshotKey] || (!row.sync && row.portableSource))
  )
    delete history.acquisition;
  return {
    name: row.name,
    model_manufacturer: row.modelManufacturer || null,
    issue_number: row.issueNumber || null,
    series: row.series || null,
    scale: row.scale || null,
    private_notes: row.notes || null,
    condition: row.condition as ItemUpdateInput['condition'],
    vehicle_type: fields?.vehicle_type,
    prototype_brand: fields?.prototype_brand,
    prototype_model: fields?.prototype_model,
    model_number: fields?.model_number,
    article_number: fields?.article_number,
    colour: fields?.colour ?? row.characteristics['colour'] ?? null,
    colour_hex: fields?.colour_hex,
    production_date: fields?.production_date,
    description: fields?.description,
    shelf_section:
      row.lifecycleStatus !== 'owned'
        ? 'archive'
        : row.holdingRole === 'duplicate'
          ? 'duplicates'
          : 'collection',
    copy_history: history ?? {},
    catalogue_item_id: row.catalogueItemId,
    catalogue_selection:
      row.catalogueItemId && selection && (selection.generation_key || selection.execution_id)
        ? {
            generation_key: selection.generation_key,
            execution_id: selection.execution_id,
            colour_id: selection.colour_id,
            media_id: selection.media_id,
          }
        : undefined,
  };
}

export function unchanged(left: SyncVersion | undefined, right: SyncVersion | undefined) {
  return left?.updatedAt === right?.updatedAt && left?.photoVersion === right?.photoVersion;
}

export function changedAt(row: SyncVersion) {
  return row.photoVersion && row.photoVersion > row.updatedAt ? row.photoVersion : row.updatedAt;
}

function nextStamp(previous?: LocalCollectionItem) {
  return new Date(
    Math.max(Date.now(), previous ? Date.parse(changedAt(previous)) + 1 : 0),
  ).toISOString();
}

export function incomingItem(
  remote: SyncItem,
  collectionId: string,
  previous?: LocalCollectionItem,
): LocalCollectionItem & { sync: NonNullable<LocalCollectionItem['sync']> } {
  const {
    name,
    vehicle_type,
    prototype_brand,
    prototype_model,
    model_manufacturer,
    model_number,
    issue_number,
    article_number,
    series,
    scale,
    colour,
    colour_hex,
    production_date,
    condition,
    category_id,
    description,
    private_notes,
  } = remote;
  const fields: ItemUpdateInput = {
    name,
    vehicle_type,
    prototype_brand,
    prototype_model,
    model_manufacturer,
    model_number,
    issue_number,
    article_number,
    series,
    scale,
    colour,
    colour_hex,
    production_date,
    condition,
    category_id,
    description,
    private_notes,
  };
  const history = remote.copy_history ?? {};
  const acquisition = history.acquisition;
  const characteristics = {
    ...previous?.characteristics,
    [snapshotKey]: JSON.stringify({
      fields,
      history,
      selection: remote.catalogue_selection,
      factory: remote.catalogue_factory,
      group: remote.catalogue_section_key,
    }),
  } as Record<string, string>;
  if (remote.deleted_at) {
    characteristics['oma.deletedAt'] = remote.deleted_at;
    characteristics['oma.deletionId'] = remote.deletion_generation_id ?? crypto.randomUUID();
  } else {
    delete characteristics['oma.deletedAt'];
    delete characteristics['oma.deletionId'];
  }
  if (colour) characteristics['colour'] = colour;
  else delete characteristics['colour'];

  const updatedAt = nextStamp(previous);
  const local = {
    ...previous,
    id: previous?.id ?? crypto.randomUUID(),
    collectionId,
    createdAt: previous?.createdAt ?? remote.created_at ?? remote.updated_at,
    updatedAt,
    photoVersion: undefined,
    catalogueItemId: remote.catalogue_item_id,
    catalogueReference:
      previous?.catalogueItemId === remote.catalogue_item_id
        ? previous?.catalogueReference
        : undefined,
    name,
    modelManufacturer: model_manufacturer ?? '',
    condition: condition ?? 'unknown',
    scale: scale ?? '',
    series: series ?? '',
    issueNumber: issue_number ?? '',
    notes: private_notes ?? '',
    price: acquisition?.price ?? null,
    currency: acquisition?.currency ?? null,
    acquisitionDate: acquisition?.date?.start ?? null,
    lifecycleStatus: remote.lifecycle_status,
    archivedAt: remote.archived_at,
    holdingRole: remote.holding_role,
    characteristics,
    sync: { id: remote.id, revision: remote.revision, updatedAt },
    portableRecords: { ...previous?.portableRecords },
  };
  if (acquisition) {
    const old = local.portableRecords.Acquisitions?.[0];
    const { date, ...other } = acquisition;
    local.portableRecords.Acquisitions = [
      {
        ...old,
        ...other,
        id: old?.['id'] ?? crypto.randomUUID(),
        collection_item_id: local.id,
        date_start: date?.start ?? null,
        date_end: date?.end ?? null,
        date_precision: date?.precision ?? 'unknown',
        date_display_text: date?.display_text ?? null,
      },
    ];
  } else delete local.portableRecords.Acquisitions;
  return { ...local, portableRecords: recordsWithDisposition(local, history.departure) };
}

// A missing server row is never interpreted as an automatic order to erase local data.
// Even after explicit confirmation it goes into local trash and remains recoverable.
export function missingItem(row: LocalCollectionItem) {
  if (!row.sync) throw new Error('SYNC_STALE');
  const updatedAt = nextStamp(row);
  return {
    ...row,
    updatedAt,
    sync: { ...row.sync, missing: true, updatedAt, photoVersion: row.photoVersion },
    characteristics: isLocalTrash(row)
      ? row.characteristics
      : {
          ...row.characteristics,
          'oma.deletedAt': updatedAt,
          'oma.deletionId': crypto.randomUUID(),
        },
  };
}
