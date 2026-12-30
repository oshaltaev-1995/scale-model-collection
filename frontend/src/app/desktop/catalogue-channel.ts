import { Injectable, signal } from '@angular/core';
import { catalogueKey } from './catalogue-key';
import { illustrationPairs, isCatalogueAssetKey } from './catalogue-images';

const root = 'https://omaverstas.com/desktop-catalogue/v1/';
const pattern = /^[0-9a-f]{64}\.(webp|jpg|png)$/;
const prefix = '../offline/';
const languages = ['ru', 'en'] as const;
type Lang = (typeof languages)[number];
interface Envelope {
  payload: string;
  signature: string;
}
interface Edition {
  version: number;
  serial: number;
  revision: string;
  items: number;
  packagingGuides?: number;
  packagingImages?: number;
  illustrationRenditions?: boolean;
  languages: Record<Lang, string>;
  sizes: Record<string, number>;
}
interface State {
  active?: Envelope;
  previous?: Envelope;
  highest?: number;
}
interface Plan {
  edition: Edition;
  envelope: Envelope;
  files: string[];
  bytes: number;
}
const utf8 = new TextEncoder();
const parse = (data: ArrayBuffer) =>
  JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(data));
async function digest(data: ArrayBuffer) {
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', data)), (v) =>
    v.toString(16).padStart(2, '0'),
  ).join('');
}
function ensure(ok: unknown): asserts ok {
  if (!ok) throw Error('INVALID_CATALOGUE');
}
export async function verifyEdition(
  envelope: Envelope,
  jwk: JsonWebKey = catalogueKey,
): Promise<Edition> {
  const alg = { name: 'ECDSA', namedCurve: 'P-256', hash: 'SHA-256' };
  const key = await crypto.subtle.importKey('jwk', jwk, alg, false, ['verify']);
  const signature = Uint8Array.from(atob(envelope.signature), (c) => c.charCodeAt(0));
  ensure(await crypto.subtle.verify(alg, key, signature, utf8.encode(envelope.payload)));
  const e: Edition = JSON.parse(envelope.payload);
  ensure(
    e.version === 1 &&
      Number.isSafeInteger(e.serial) &&
      e.serial > 0 &&
      /^\d{4}-\d{2}-\d{2}$/.test(e.revision),
  );
  ensure(Number.isSafeInteger(e.items) && e.items > 0 && e.items <= 100000);
  const docs = languages.map((lang) => e.languages[lang] + '.json');
  for (const name of docs) ensure(/^[a-f0-9]{64}\.json$/.test(name) && e.sizes[name]);
  let total = 0;
  for (const [file, n] of Object.entries(e.sizes)) {
    ensure(
      (docs.includes(file) || pattern.test(file)) &&
        Number.isSafeInteger(n) &&
        n > 0 &&
        n <= (docs.includes(file) ? 64 : 16) * 1024 * 1024,
    );
    total += n;
  }
  ensure(total < 2 * 1024 ** 3 && Object.keys(e.sizes).length <= 50000);
  return e;
}

// Resolve cached card and zoom assets independently. The packaging gallery
// expects plain URLs and an empty string for a missing face.
export function galleryDocument(data: ArrayBuffer, urls?: Map<string, string>) {
  return JSON.parse(new TextDecoder().decode(data), (key, value) => {
    if (isCatalogueAssetKey(key) && typeof value === 'string') {
      return urls?.get(value.slice(prefix.length)) ?? value;
    }
    if (key === 'packaging' && value) {
      // Older signed packs carry the former generic heading. Keep editorial titles intact.
      if (value.title === 'Упаковка' || value.title === 'Packaging') {
        value.title = $localize`:@@guidePackagingVariants:Packaging variants`;
      }
      for (const box of value.editions) {
        for (const pair of box.variants) {
          pair.art = pair.art?.url ?? '';
          pair.window = pair.window?.url ?? '';
        }
      }
    }
    return value;
  });
}

export function inspectDocument(data: ArrayBuffer, edition: Edition) {
  const doc = parse(data);
  const ids = new Set<string>();
  const images = new Set<string>();
  const bindings: string[] = [];
  const faces = new Set<string>();
  const face = (image: { url: string } | null) => {
    if (image === null) return '';
    ensure(typeof image?.url === 'string' && image.url.length);
    faces.add(image.url);
    return image.url;
  };
  const walk = (value: unknown) => {
    if (!value || typeof value !== 'object') return;
    for (const [key, x] of Object.entries(value)) {
      if (isCatalogueAssetKey(key) && x) {
        ensure(typeof x === 'string' && x.startsWith(prefix));
        const name = x.slice(prefix.length);
        ensure(pattern.test(name) && edition.sizes[name]);
        images.add(name);
      }
      walk(x);
    }
  };
  ensure(
    Array.isArray(doc.items) &&
      doc.items.length === edition.items &&
      doc.overview?.item_count === edition.items,
  );
  for (const key of ['manufacturers', 'groups', 'factories', 'series'])
    ensure(Array.isArray(doc[key]));
  for (const item of doc.items) {
    ensure(
      item.id &&
        item.name &&
        item.manufacturer?.name &&
        Array.isArray(item.aliases) &&
        !ids.has(item.id),
    );
    ids.add(item.id);
    if (item.packaging != null) {
      const guide = item.packaging;
      ensure(item.guide && Array.isArray(guide.editions) && guide.editions.length);
      for (const key of [
        'title',
        'contents',
        'reduce',
        'note',
        'closingTitle',
        'closing',
        'artCaption',
        'variantLabel',
        'enlarge',
        'close',
        'turn',
      ]) {
        ensure(typeof guide[key] === 'string');
      }
      const boxes = [];
      for (const box of guide.editions) {
        ensure(Array.isArray(box.variants));
        for (const key of ['title', 'period', 'text', 'windowCaption'])
          ensure(typeof box[key] === 'string');
        const pairs = [];
        for (const pair of box.variants) {
          ensure(typeof pair.label === 'string' && (pair.art || pair.window));
          pairs.push([face(pair.art), face(pair.window)]);
        }
        boxes.push(pairs);
      }
      bindings.push(JSON.stringify([item.id, boxes]));
    }
  }
  ensure(bindings.length === (edition.packagingGuides ?? 0));
  ensure(faces.size === (edition.packagingImages ?? 0));
  for (const [id, rows] of Object.entries(doc.executions)) {
    ensure(ids.has(id) && Array.isArray(rows));
    for (const row of rows) {
      ensure(row.catalogue_item_id === id && Array.isArray(row.colours));
      for (const shade of row.colours) ensure(shade.execution_id === row.id);
    }
  }
  walk(doc);
  return {
    ids: Array.from(ids).sort().join(','),
    images,
    bindings: JSON.stringify([bindings.sort(), illustrationPairs(doc)]),
  };
}

function request<T>(value: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    value.onsuccess = () => resolve(value.result);
    value.onerror = () => reject(value.error);
  });
}
function commit(tx: IDBTransaction) {
  return new Promise<void>((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onabort = () => reject(tx.error ?? Error('CATALOGUE_CONFLICT'));
  });
}

class ChannelUnavailable extends Error {}

function failurePhase(error: unknown, signal: AbortSignal) {
  if (signal.aborted) return signal.reason?.name === 'TimeoutError' ? 'offline' : 'idle';
  return error instanceof ChannelUnavailable ? 'offline' : 'failed';
}

function deadline(controller: AbortController, milliseconds: number) {
  return setTimeout(
    () => controller.abort(new DOMException('Timed out', 'TimeoutError')),
    milliseconds,
  );
}

async function download(name: string, limit: number, signal: AbortSignal) {
  try {
    return await readDownload(name, limit, signal);
  } catch (error) {
    // Limit network errors to fetch and its response stream. Decoding,
    // validation and storage failures must stay visible as failed updates.
    if (error instanceof TypeError) throw new ChannelUnavailable();
    throw error;
  }
}

async function readDownload(name: string, limit: number, signal: AbortSignal) {
  const res = await fetch(root + name, {
    signal,
    credentials: 'omit',
    cache: 'no-store',
    redirect: 'error',
    referrerPolicy: 'no-referrer',
  });
  if (!res.ok || !res.body) throw new ChannelUnavailable();
  const reader = res.body.getReader();
  const parts: Uint8Array[] = [];
  let size = 0;
  while (true) {
    const chunk = await reader.read();
    if (chunk.done) break;
    size += chunk.value.byteLength;
    if (size > limit) {
      await reader.cancel();
      throw Error('CATALOGUE_LIMIT');
    }
    parts.push(chunk.value);
  }
  const bytes = new Uint8Array(size);
  let offset = 0;
  for (const p of parts) {
    bytes.set(p, offset);
    offset += p.length;
  }
  return bytes.buffer;
}
@Injectable({ providedIn: 'root' })
export class CatalogueChannel {
  readonly phase = signal<
    | 'idle'
    | 'checking'
    | 'available'
    | 'current'
    | 'downloading'
    | 'ready'
    | 'failed'
    | 'fallback'
    | 'offline'
  >('idle');
  readonly plan = signal<Plan | null>(null);
  readonly progress = signal(0);
  readonly current = signal<{ revision: string; items: number; serial?: number } | null>(null);
  readonly custom = signal(false);
  private db?: Promise<IDBDatabase>;
  private controller?: AbortController;
  private bundled?: Promise<{
    revision: string;
    items: number;
    packagingGuides?: number;
    packagingImages?: number;
    illustrationRenditions?: boolean;
    languages: Record<Lang, string>;
    files: string[];
  }>;
  private readonly urls = new Map<string, string>();
  private database() {
    return (this.db ??= requestOpen().catch((e) => {
      this.db = undefined;
      throw e;
    }));
  }
  private async get<T>(name: string) {
    const db = await this.database();
    return request<T | undefined>(db.transaction('cache').objectStore('cache').get(name));
  }
  private async state() {
    return (await this.get<State>('state')) ?? {};
  }
  private async swap(before: State, after: State) {
    const db = await this.database();
    const tx = db.transaction('cache', 'readwrite');
    const store = tx.objectStore('cache');
    const read = store.get('state');
    read.onsuccess = () => {
      if (JSON.stringify(read.result ?? {}) !== JSON.stringify(before)) tx.abort();
      else store.put(after, 'state');
    };
    await commit(tx);
  }
  private local() {
    return (this.bundled ??= fetch(new URL('../offline/manifest.json', document.baseURI), {
      credentials: 'omit',
    })
      .then(async (r) => {
        ensure(r.ok);
        return r.json();
      })
      .catch((e) => {
        this.bundled = undefined;
        throw e;
      }));
  }
  private async embedded(lang: Lang) {
    const meta = await this.local();
    const res = await fetch(new URL(prefix + lang + '.json', document.baseURI), {
      credentials: 'omit',
    });
    const bytes = await res.arrayBuffer();
    ensure(res.ok && (await digest(bytes)) === meta.languages[lang]);
    this.current.set(meta);
    this.custom.set(false);
    return galleryDocument(bytes);
  }
  async load(lang: Lang) {
    const meta = await this.local();
    try {
      const state = await this.state();
      const embedded = new Set(meta.files);
      for (const signed of [state.active, state.previous]) {
        if (!signed) continue;
        try {
          const e = await verifyEdition(signed);
          if (e.revision < meta.revision || !coversBundledAssets(e, meta)) continue;
          const bytes = await this.get<ArrayBuffer>(e.languages[lang] + '.json');
          ensure(bytes && (await digest(bytes)) === e.languages[lang]);
          const { images } = inspectDocument(bytes, e);
          for (const name of images) {
            if (embedded.has(name) || this.urls.has(name)) continue;
            const data = await this.get<ArrayBuffer>(name);
            ensure(data && (await digest(data)) === name.slice(0, 64));
            const type = name.endsWith('.webp')
              ? 'image/webp'
              : name.endsWith('.png')
                ? 'image/png'
                : 'image/jpeg';
            this.urls.set(name, URL.createObjectURL(new Blob([data], { type })));
          }
          this.current.set(e);
          this.custom.set(true);
          return galleryDocument(bytes, this.urls);
        } catch {
          this.phase.set('fallback');
        }
      }
    } catch {
      this.phase.set('fallback');
    }
    return this.embedded(lang);
  }
  async check() {
    if (this.controller) return;
    const controller = (this.controller = new AbortController());
    const timer = deadline(controller, 20_000);
    this.phase.set('checking');
    this.plan.set(null);
    try {
      const local = await this.local();
      const envelope: Envelope = parse(
        await download('latest.json', 6 * 1024 ** 2, controller.signal),
      );
      const e = await verifyEdition(envelope);
      const state = await this.state();
      controller.signal.throwIfAborted();
      if (
        e.revision < local.revision ||
        !coversBundledAssets(e, local) ||
        e.serial < (state.highest ?? 0)
      )
        throw Error('CATALOGUE_ROLLBACK');
      if (
        (state.active?.payload === envelope.payload && this.custom()) ||
        (languages.every((l) => e.languages[l] === local.languages[l]) && !state.active)
      ) {
        this.phase.set('current');
        return;
      }
      const present = new Set(local.files);
      const files = Object.keys(e.sizes).filter((name) => !present.has(name));
      this.plan.set({
        edition: e,
        envelope,
        files,
        bytes: files.reduce((n, name) => n + e.sizes[name], 0),
      });
      this.phase.set('available');
    } catch (error) {
      this.phase.set(failurePhase(error, controller.signal));
    } finally {
      clearTimeout(timer);
      this.controller = undefined;
    }
  }
  cancel() {
    this.controller?.abort();
  }
  async retry() {
    if (this.controller || this.phase() !== 'offline') return;
    const accepted = this.plan();
    await this.check();
    if (!accepted) return;
    if (this.phase() === 'offline') {
      this.plan.set(accepted);
      return;
    }
    // A changed edition (and its download size) needs a fresh confirmation.
    if (this.plan()?.envelope.payload === accepted.envelope.payload) await this.install();
  }
  async install() {
    const plan = this.plan();
    if (!plan || this.controller) return;
    const controller = (this.controller = new AbortController());
    const { edition: e, files, envelope } = plan;
    this.phase.set('downloading');
    this.progress.set(0);
    try {
      const before = await this.state();
      ensure(e.serial >= (before.highest ?? 0));
      const db = await this.database();
      let count = 0;
      const fetchOne = async (name: string) => {
        controller.signal.throwIfAborted();
        const hash = name.slice(0, 64);
        const cached = await this.get<ArrayBuffer>(name);
        if (cached && (await digest(cached)) === hash) {
          controller.signal.throwIfAborted();
          this.progress.set(++count);
          return cached;
        }
        const timer = deadline(controller, 60_000);
        try {
          const bytes = await download(name, e.sizes[name], controller.signal);
          ensure(bytes.byteLength === e.sizes[name] && (await digest(bytes)) === hash);
          if (pattern.test(name)) {
            const image = await createImageBitmap(new Blob([bytes]));
            ensure(image.width > 0 && image.height > 0);
            image.close();
          }
          const tx = db.transaction('cache', 'readwrite');
          tx.objectStore('cache').put(bytes, name);
          await commit(tx);
          controller.signal.throwIfAborted();
          this.progress.set(++count);
          return bytes;
        } finally {
          clearTimeout(timer);
        }
      };
      let first: string | undefined;
      const required = new Set<string>();
      for (const lang of languages) {
        const { ids, images, bindings } = inspectDocument(
          await fetchOne(e.languages[lang] + '.json'),
          e,
        );
        const inventory = JSON.stringify([ids, bindings]);
        ensure(!first || first === inventory);
        first = inventory;
        for (const name of images) required.add(name);
      }
      const queue = files.filter((name) => pattern.test(name));
      ensure(queue.every((n) => required.has(n)));
      let next = 0;
      await Promise.all(
        Array.from({ length: 4 }, async () => {
          while (next < queue.length) await fetchOne(queue[next++]);
        }),
      );
      controller.signal.throwIfAborted();
      await this.swap(before, { active: envelope, previous: before.active, highest: e.serial });
      this.phase.set('ready');
      this.plan.set(null);
    } catch (error) {
      const phase = failurePhase(error, controller.signal);
      controller.abort();
      this.phase.set(phase);
    } finally {
      this.controller = undefined;
    }
  }
  async reset() {
    if (this.controller) return;
    try {
      const before = await this.state();
      await this.swap(before, { highest: before.highest });
      this.phase.set('ready');
    } catch {
      this.phase.set('failed');
    }
  }
}
function coversBundledAssets(
  edition: Edition,
  local: Pick<Edition, 'packagingGuides' | 'packagingImages' | 'illustrationRenditions'>,
) {
  return (
    (!local.illustrationRenditions || edition.illustrationRenditions === true) &&
    (edition.packagingGuides ?? 0) >= (local.packagingGuides ?? 0) &&
    (edition.packagingImages ?? 0) >= (local.packagingImages ?? 0)
  );
}
function requestOpen() {
  return new Promise<IDBDatabase>((resolve, reject) => {
    const db = indexedDB.open('oma-verstas-catalogue', 1);
    db.onupgradeneeded = () => db.result.createObjectStore('cache');
    db.onsuccess = () => {
      db.result.onversionchange = () => db.result.close();
      resolve(db.result);
    };
    db.onerror = () => reject(db.error);
    db.onblocked = () => reject(Error('CATALOGUE_BUSY'));
  });
}
