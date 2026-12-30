// Reuse the reviewed, packaged edition. No catalogue or user data is fetched at build time.
import assert from 'node:assert/strict';
import { readFile, readdir, rm } from 'node:fs/promises';
import { resolve } from 'node:path';
import { stagePack } from './desktop-catalogue-pack.mjs';

const dir = process.env.OMA_CATALOGUE_DIR;
assert(dir, 'Set OMA_CATALOGUE_DIR to the reviewed offline pack with its manifest.');
const out = resolve('dist/scale-model-collection-native-mobile/browser');
const source = resolve(dir);
const db = resolve(out, 'offline');
const apple = process.env.TAURI_ENV_PLATFORM === 'ios' || process.argv.includes('--ios');
const images = apple ? resolve('src-tauri/gen/apple/assets/offline') : db;
assert(!source.startsWith(out + '/') && source !== images && !source.startsWith(images + '/'));
for (const lang of ['en', 'ru']) {
  for (const file of await readdir(resolve(out, lang))) {
    if (file.endsWith('.js')) assert(!(await readFile(resolve(out, lang, file))).includes('%PDF-'));
  }
  await rm(resolve(out, lang, 'assets/saratov/packaging'), { recursive: true, force: true });
}
// Xcode copies the generated assets folder intact. Keep the two JSONs and manifest
// embedded, without compiling hundreds of megabytes of images into the iOS binary.
const manifest = await stagePack(source, db, images);
console.log(
  'Verified mobile catalogue',
  manifest.revision,
  manifest.items,
  'items,',
  manifest.assets,
  'assets',
);
