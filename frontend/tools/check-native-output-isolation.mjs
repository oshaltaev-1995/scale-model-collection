import { access, readFile, readdir } from 'node:fs/promises';
import { resolve } from 'node:path';

const project = resolve(import.meta.dirname, '..');
const dist = resolve(project, process.argv[2] ?? 'dist');
const pwa = resolve(dist, 'scale-model-collection/browser');
const native = resolve(dist, 'scale-model-collection-native/browser');
const staffPages = [
  'admin-page',
  'catalogue-archive-page',
  'catalogue-item-workspace-page',
  'catalogue-manage-page',
  'catalogue-logo-page',
  'duplicate-review-page',
  'media-review-page',
  'media-page',
];

await access(resolve(pwa, 'en/ngsw.json'));
await access(resolve(pwa, 'ru/ngsw.json'));
await access(resolve(native, 'en/index.html'));
await access(resolve(native, 'ru/index.html'));

for (const locale of ['en', 'ru']) {
  // The production configurations both use named chunks. Keep a positive web control.
  const webFiles = await readdir(resolve(pwa, locale));
  const nativeFiles = await readdir(resolve(native, locale));
  if ([...webFiles, ...nativeFiles].some((file) => file.startsWith('moderation-page-'))) {
    throw new Error('Local moderation must not ship in release clients.');
  }
  for (const page of staffPages) {
    const matches = (file) => file.startsWith(page + '-') && file.endsWith('.js');
    if (!webFiles.some(matches) || nativeFiles.some(matches)) {
      throw new Error(`Unexpected ${locale} administrative chunk boundary for ${page}.`);
    }
  }
  const nativeIndex = await readFile(resolve(native, locale, 'index.html'), 'utf8');
  if (!nativeIndex.includes('native-entry.js')) {
    throw new Error(`Native ${locale} bundle is missing the custom-protocol entry shim.`);
  }
  if (nativeIndex.includes('oma-social-metadata:start')) {
    throw new Error(`Native ${locale} bundle unexpectedly contains public crawler metadata.`);
  }
  if (nativeIndex.includes('ngsw-worker.js')) {
    throw new Error(`Native ${locale} bundle unexpectedly registers the Angular Service Worker.`);
  }
  try {
    await access(resolve(native, locale, 'ngsw.json'));
    throw new Error(`Native ${locale} bundle unexpectedly contains ngsw.json.`);
  } catch (error) {
    if (error instanceof Error && !('code' in error && error.code === 'ENOENT')) throw error;
  }
}

const nativeEntry = await readFile(resolve(native, 'en/native-entry.js'), 'utf8');
if (!nativeEntry.includes("location.hash.startsWith('#/')")) {
  throw new Error('Native entry shim must preserve hash routes across WebView restarts.');
}
if (nativeEntry.includes('`/${locale}/${route}')) {
  throw new Error('Native entry shim must not replace the physical localized entry path.');
}

console.log('PWA/native output isolation: PASS');
