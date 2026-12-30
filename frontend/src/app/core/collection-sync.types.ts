import type {
  CatalogueChoice,
  CollectionItem,
  CopyHistory,
  ItemUpdateInput,
  ShelfSection,
} from './collection.service';
import type { PhotoFramePosition } from './photo-position';

export interface SyncPhoto {
  id: string;
  filename: string;
  media_type: string;
  is_primary: boolean;
  byte_size: number;
  sort_order: number;
  sha256: string | null;
  frame?: PhotoFramePosition | null;
}

export type SyncItem = CollectionItem & {
  revision: string;
  created_at?: string;
  media: SyncPhoto[];
  media_pending?: boolean;
};

export interface SyncSnapshot {
  owner_id: string;
  collection_id: string;
  items: SyncItem[];
}

export interface SyncWrite {
  collection_id: string;
  client_request_id: string;
  id?: string;
  revision?: string;
  allow_relink?: boolean;
  deleted: boolean;
  item?: Partial<ItemUpdateInput> & {
    name: string;
    shelf_section: ShelfSection;
    copy_history: CopyHistory;
    catalogue_item_id: string | null;
    catalogue_selection?: CatalogueChoice;
  };
  media?: {
    id?: string;
    filename: string;
    media_type: string;
    is_primary: boolean;
    frame?: PhotoFramePosition | null;
    upload_id?: string;
  }[];
}

export interface SyncVersion {
  updatedAt: string;
  photoVersion?: string;
}

export interface SyncLink extends SyncVersion {
  id: string;
  revision: string;
  missing?: boolean;
}

// Retain the exact operation across a lost response. No tokens or image bodies go into this record.
export interface SyncPending extends SyncVersion {
  localId: string;
  body: SyncWrite;
}

export interface SyncBinding {
  ownerId: string;
  remoteId: string;
  enabled: boolean;
  lastSync?: string;
  pending?: SyncPending;
  // Only an explicit local purge can schedule a soft delete on the server.
  removed: Record<string, { localId: string; revision: string; acknowledged: boolean }>;
}
