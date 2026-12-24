import { inspectDocument, verifyEdition } from './catalogue-channel';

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
  it('rejects unsigned releases', async () => {
    await expect(
      verifyEdition({ payload: JSON.stringify(edition), signature: '' }),
    ).rejects.toThrow();
  });
});
