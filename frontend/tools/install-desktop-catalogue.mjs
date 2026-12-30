import { stagePack } from './desktop-catalogue-pack.mjs';
import { readFile, readdir, rm } from 'node:fs/promises';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';

const dir = process.env.OMA_CATALOGUE_DIR;
assert(dir, 'Set OMA_CATALOGUE_DIR to the reviewed local desktop catalogue.');
const destination = resolve('dist/scale-model-collection-native/browser/offline');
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
const manifest = await stagePack(dir, destination);
console.log(
  'Verified desktop catalogue',
  manifest.revision,
  manifest.items,
  'items,',
  manifest.assets,
  'assets',
);
