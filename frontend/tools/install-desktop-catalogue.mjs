import { inspectPack } from './desktop-catalogue-pack.mjs';
import { mkdir, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';

const dir = process.env.OMA_CATALOGUE_DIR;
assert(dir, 'Set OMA_CATALOGUE_DIR to the reviewed local desktop catalogue.');
const destination = resolve('dist/scale-model-collection-native/browser/offline');
const { manifest, names, documents, hash, readAsset } = await inspectPack(dir);
for (const lang of ['ru', 'en']) {
  // A PDF signature in a bundled script can override its JavaScript content type in Tauri.
  const chunks = resolve(destination, '..', lang);
  // Both desktop locales share the verified, content-addressed copy.
  await rm(resolve(chunks, 'assets/saratov/packaging'), { recursive: true, force: true });
  for (const script of (await readdir(chunks)).filter((name) => name.endsWith('.js'))) {
    const data = await readFile(resolve(chunks, script));
    assert(!data.includes('%PDF-'), 'PDF signature in ' + script);
  }
}
await mkdir(destination, { recursive: true });
for (const name of names) {
  const bytes = await readAsset(name);
  assert.equal(hash(bytes), name.split('.')[0], name);
  await writeFile(resolve(destination, name), bytes);
}
for (const [name, bytes] of documents) await writeFile(resolve(destination, name), bytes);
await writeFile(
  resolve(destination, 'manifest.json'),
  JSON.stringify({ ...manifest, files: [...names].sort() }),
);
console.log(
  'Verified desktop catalogue',
  manifest.revision,
  manifest.items,
  'items,',
  names.size,
  'assets',
);
