import { computed, inject, Injectable, signal } from '@angular/core';
import { of } from 'rxjs';
import {
  isLocalTrash,
  LocalCollection,
  LocalCollectionItem,
  LocalCollectionService,
} from '../core/local-collection.service';
import type { ShelfView } from '../core/collection.service';

const selection = 'oma-verstas.local-collection.selected';
export function sectionOfLocal(row: LocalCollectionItem): ShelfView {
  if (isLocalTrash(row)) return 'trash';
  if (row.lifecycleStatus !== 'owned') return 'archive';
  return row.holdingRole === 'duplicate' ? 'duplicates' : 'collection';
}

/** The offline UI only needs a library identity. There is no account, token or server session. */
@Injectable()
export class DesktopWorkspace {
  readonly storage = inject(LocalCollectionService);
  readonly libraries = signal<LocalCollection[]>([]);
  readonly active = signal('');
  readonly user = computed(() =>
    this.active() ? { id: this.active(), default_collection_id: this.active() } : null,
  );
  readonly ready = signal(false);
  readonly failed = signal(false);
  ensureInitialized() {
    return of(this.user());
  }
  async start() {
    this.failed.set(false);
    try {
      const load = async () => {
        const libraries = await this.storage.listCollections();
        if (!libraries.length)
          libraries.push(
            await this.storage.createCollection($localize`:@@shelfTitle:My collection`),
          );
        const selected = localStorage.getItem(selection);
        this.libraries.set(libraries);
        this.select(libraries.find((x) => x.id === selected)?.id ?? libraries[0].id);
      };
      if (navigator.locks) await navigator.locks.request('oma-desktop-library-selection', load);
      else await load();
      this.ready.set(true);
    } catch {
      this.failed.set(true);
    }
  }
  select(id: string) {
    if (!this.libraries().some((x) => x.id === id)) throw Error('LOCAL_COLLECTION_MISSING');
    localStorage.setItem(selection, id);
    this.active.set(id);
  }
  rows() {
    return this.storage.listItems(this.active());
  }
  async requireItem(id: string) {
    const item = await this.storage.getItem(id);
    if (!item || item.collectionId !== this.active()) throw Error('LOCAL_ITEM_SCOPE');
    return item;
  }
  favourites(): string[] {
    const raw = localStorage.getItem('oma-desktop-stars.' + this.active());
    if (!raw) return [];
    try {
      const saved: unknown = JSON.parse(raw);
      return Array.isArray(saved)
        ? [...new Set(saved.filter((x): x is string => typeof x === 'string' && !!x))]
        : [];
    } catch {
      // Keep browsing possible even if a legacy favourites list was truncated.
      // Reading the catalogue must never rewrite the damaged entry or the collection.
      return [];
    }
  }
  favourite(id: string, on: boolean) {
    const next = this.favourites().filter((x) => x !== id);
    if (on) next.unshift(id);
    localStorage.setItem('oma-desktop-stars.' + this.active(), JSON.stringify(next));
  }
}
