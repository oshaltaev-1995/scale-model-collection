import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { registerHooks } from 'node:module';

// Node's TS loader needs an explicit extension for the one relative import in the
// Angular data module. Limit resolution to that edge and remove the hook immediately.
async function loadGuide() {
  const entry = new URL('../src/app/catalogue/catalogue-packaging-data.ts', import.meta.url);
  const hook = registerHooks({
    resolve(specifier, context, next) {
      return next(
        context.parentURL === entry.href && specifier === './catalogue-packaging-series'
          ? specifier + '.ts'
          : specifier,
        context,
      );
    },
  });
  try {
    return await import(entry.href);
  } finally {
    hook.deregister();
  }
}

export async function addPackaging(documents, manifest, hash) {
  const { packagingFor } = await loadGuide();
  const assets = new Map();
  const urls = new Map();
  async function face(path) {
    if (path === '') return null;
    assert.match(path, /^assets\/saratov\/packaging\/[\w-]+\.webp$/);
    if (!urls.has(path)) {
      const bytes = await readFile(new URL('../public/' + path, import.meta.url));
      assert.equal(bytes.toString('ascii', 0, 4), 'RIFF');
      assert.equal(bytes.toString('ascii', 8, 12), 'WEBP');
      const name = hash(bytes) + '.webp';
      assets.set(name, bytes);
      urls.set(path, '../offline/' + name);
    }
    // Keep the v1 image envelope so earlier readers can still validate and cache a release.
    return { url: urls.get(path) };
  }

  let first;
  for (const [file, doc] of documents) {
    const bindings = new Map();
    for (const item of doc.items) {
      assert(!('packaging' in item), 'Expected a raw catalogue export');
      const guide = packagingFor(item.id, file === 'ru.json');
      if (!guide) continue;
      assert(item.guide, 'Packaging without guide for ' + item.id);
      for (const box of guide.editions) {
        for (const pair of box.variants) {
          assert(pair.art || pair.window);
          pair.art = await face(pair.art);
          pair.window = await face(pair.window);
        }
      }
      item.packaging = guide;
      bindings.set(
        item.id,
        guide.editions.map((box) => box.variants.map(({ art, window }) => [art, window])),
      );
    }
    if (first) assert.deepEqual(bindings, first, 'Different packaging in ru and en');
    first = bindings;
  }
  manifest.packagingGuides = first.size;
  manifest.packagingImages = assets.size;
  assert(
    first.size >= 61 && urls.size >= 135 && assets.size >= 132,
    'Incomplete Saratov packaging ' + [first.size, urls.size, assets.size].join(','),
  );
  return assets;
}
