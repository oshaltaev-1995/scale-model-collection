import { IDBFactory } from 'fake-indexeddb';
import {
  CatalogueChannel,
  galleryDocument,
  inspectDocument,
  verifyEdition,
} from './catalogue-channel';

describe('Offline catalogue editions', () => {
  const name = 'a'.repeat(64) + '.webp';
  const edition = {
    version: 1,
    serial: 100,
    revision: '2026-12-24',
    items: 1,
    languages: { ru: 'b'.repeat(64), en: 'c'.repeat(64) },
    sizes: { [name]: 1 },
  };
  const item = {
    id: 'one',
    name: 'Model',
    manufacturer: { name: 'Factory' },
    aliases: [],
    cover: { url: '../offline/' + name },
  };
  const doc = {
    items: [item],
    overview: { item_count: 1 },
    manufacturers: [],
    groups: [],
    factories: [],
    series: [],
    executions: {},
  };
  const data = (params: object) =>
    new TextEncoder().encode(JSON.stringify({ ...doc, ...params })).buffer;
  it('updates legacy package headings at display time without changing the saved document', () => {
    for (const title of ['Packaging', 'Упаковка', 'Factory gift boxes']) {
      const bytes = data({ items: [{ packaging: { title, editions: [] } }] });
      const expected = title === 'Factory gift boxes' ? title : 'Packaging variants';
      expect(galleryDocument(bytes).items[0].packaging.title).toBe(expected);
      expect(JSON.parse(new TextDecoder().decode(bytes)).items[0].packaging.title).toBe(title);
    }
  });
  it('resolves both cover and colour enlargements and keeps their bindings distinct', () => {
    const zoom = '1'.repeat(64) + '.webp';
    const other = '2'.repeat(64) + '.webp';
    const cover = {
      content_kind: 'prototype_illustration',
      width: 900,
      height: 600,
      url: item.cover.url,
      zoom_url: '../offline/' + zoom,
    };
    const colour = { ...cover, zoom_url: '../offline/' + other };
    const snapshot = (image: object) =>
      data({
        items: [{ ...item, primary_image: cover }],
        executions: {
          one: [
            {
              id: 'release',
              catalogue_item_id: 'one',
              colours: [{ id: 'blue', execution_id: 'release', image }],
            },
          ],
        },
      });
    const release = {
      ...edition,
      illustrationRenditions: true,
      sizes: { ...edition.sizes, [zoom]: 1, [other]: 1 },
    };
    const bytes = snapshot(colour);
    const checked = inspectDocument(bytes, release);
    expect(checked.images).toEqual(new Set([name, zoom, other]));
    expect(checked.bindings).not.toBe(inspectDocument(snapshot(cover), release).bindings);
    const loaded = galleryDocument(
      bytes,
      new Map([
        [name, 'blob:clean'],
        [zoom, 'blob:zoom'],
        [other, 'blob:other'],
      ]),
    );
    expect(loaded.items[0].primary_image.url).toBe('blob:clean');
    expect(loaded.items[0].primary_image.zoom_url).toBe('blob:zoom');
    expect(loaded.executions.one[0].colours[0].image.zoom_url).toBe('blob:other');
    expect(galleryDocument(bytes).items[0].primary_image.zoom_url).toBe(cover.zoom_url);
    for (const invalid of [
      { zoom_url: null },
      { zoom_url: cover.url },
      { zoom_url: 'https://example.org/a.webp' },
      { zoom_url: '../offline/' + '3'.repeat(64) + '.webp' },
      { width: 1536 },
      { content_kind: 'photograph' },
    ]) {
      expect(() => inspectDocument(snapshot({ ...colour, ...invalid }), release)).toThrow();
    }
  });
  it('accepts self-contained images and rejects foreign images and dangling links', () => {
    expect(inspectDocument(data({}), edition).images.has(name)).toBe(true);
    for (const url of [
      'https://example.org/a.png',
      '../offline/../' + name,
      '../offline/' + 'd'.repeat(64) + '.jpg',
    ])
      expect(() =>
        inspectDocument(data({ items: [{ ...item, cover: { url } }] }), edition),
      ).toThrow();
    expect(() => inspectDocument(data({ executions: { unknown: [] } }), edition)).toThrow();
    expect(() =>
      inspectDocument(data({ items: [item, item], overview: { item_count: 2 } }), {
        ...edition,
        items: 2,
      }),
    ).toThrow();
  });
  it('checks one-sided, shared and text-only packaging against the signed inventory', () => {
    const boxName = 'f'.repeat(64) + '.webp';
    const window = { url: '../offline/' + boxName };
    const release = {
      ...edition,
      packagingGuides: 1,
      packagingImages: 1,
      sizes: { ...edition.sizes, [boxName]: 12 },
    };
    const chapter = { title: 'Box', period: '', text: '', windowCaption: 'Front', variants: [] };
    const pack = (variants: unknown[], guide: object | null = {}) =>
      data({
        items: [
          {
            ...item,
            guide,
            packaging: {
              title: 'Packaging',
              contents: '',
              note: '',
              reduce: '',
              closing: '',
              closingTitle: '',
              artCaption: '',
              variantLabel: '',
              enlarge: '',
              close: '',
              turn: '',
              editions: [chapter, { ...chapter, variants }],
            },
          },
        ],
      });
    const pair = { label: '', art: null, window };
    const checked = inspectDocument(pack([pair, pair]), release);
    expect(checked.images).toEqual(new Set([name, boxName]));
    expect(checked.bindings).not.toBe(inspectDocument(pack([pair]), release).bindings);
    expect(() => inspectDocument(pack([pair], null), release)).toThrow();
    expect(() => inspectDocument(data({}), release)).toThrow();
    for (const invalid of [
      null,
      window.url,
      {},
      { url: 'https://example.org/a.webp' },
      { url: '../offline/' + '0'.repeat(64) + '.webp' },
    ]) {
      expect(() => inspectDocument(pack([{ ...pair, window: invalid }]), release)).toThrow();
    }
  });
  it('rejects unsigned releases', async () => {
    await expect(
      verifyEdition({ payload: JSON.stringify(edition), signature: '' }),
    ).rejects.toThrow();
  });
});

describe('Interrupted offline catalogue updates', () => {
  let channel: CatalogueChannel;
  const stuck = (signal: AbortSignal) =>
    new Promise<Response>((_, reject) => {
      signal.addEventListener('abort', () => reject(signal.reason), { once: true });
    });

  beforeEach(() => {
    vi.stubGlobal('indexedDB', new IDBFactory());
    channel = new CatalogueChannel();
    // Start just after the offer. No fixture document can be activated.
    const languages = { ru: 'b'.repeat(64), en: 'c'.repeat(64) };
    const files = Object.values(languages).map((hash) => hash + '.json');
    channel.plan.set({
      edition: {
        version: 1,
        serial: 2,
        revision: '2026-12-24',
        items: 1,
        languages,
        sizes: { [files[0]]: 1, [files[1]]: 1 },
      },
      envelope: { payload: 'offered', signature: '' },
      files,
      bytes: 2,
    });
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('distinguishes a timed-out file from a user cancellation', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    let start!: () => void;
    const started = new Promise<void>((resolve) => {
      start = resolve;
    });
    vi.stubGlobal('fetch', (_url: string, init: RequestInit) => {
      start();
      return stuck(init.signal!);
    });
    const download = channel.install();
    await started;
    await vi.advanceTimersByTimeAsync(60_001);
    await download;
    expect(channel.phase()).toBe('offline');
    expect(channel.progress()).toBe(0);
    expect(channel.plan()).not.toBeNull();
  });

  it('does not present a cancelled check as an unavailable service', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValueOnce(Response.json({}))
        .mockImplementationOnce((_url: string, init: RequestInit) => {
          const pending = stuck(init.signal!);
          channel.cancel();
          return pending;
        }),
    );
    await channel.check();
    expect(channel.phase()).toBe('idle');
    expect(channel.plan()).toBeNull();
  });

  it('reports an interrupted response separately from damaged bytes', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockRejectedValueOnce(new TypeError('Connection interrupted'))
        .mockResolvedValueOnce(new Response('x')),
    );
    await channel.install();
    expect(channel.phase()).toBe('offline');
    await channel.install();
    expect(channel.phase()).toBe('failed');
    expect(channel.progress()).toBe(0);
  });

  it('resumes only the approved edition after repeated network interruptions', async () => {
    const offer = channel.plan()!;
    channel.phase.set('offline');
    const install = vi.spyOn(channel, 'install').mockResolvedValue();
    vi.spyOn(channel, 'check')
      .mockImplementationOnce(async () => {
        channel.plan.set(null);
        channel.phase.set('offline');
      })
      .mockImplementationOnce(async () => {
        channel.plan.set({ ...offer });
        channel.phase.set('available');
      });
    await channel.retry();
    expect(install).not.toHaveBeenCalled();
    await channel.retry();
    expect(install).toHaveBeenCalledTimes(1);
  });

  it('requires confirmation if the verified offer changed while offline', async () => {
    const offer = channel.plan()!;
    channel.phase.set('offline');
    const install = vi.spyOn(channel, 'install').mockResolvedValue();
    vi.spyOn(channel, 'check').mockImplementation(async () => {
      channel.plan.set({ ...offer, envelope: { payload: 'newer', signature: '' } });
      channel.phase.set('available');
    });
    await channel.retry();
    expect(channel.phase()).toBe('available');
    expect(install).not.toHaveBeenCalled();
  });
});
