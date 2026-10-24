import { access, readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

const project = resolve(import.meta.dirname, '..');
const pwa = resolve(project, 'dist/scale-model-collection/browser');
const native = resolve(project, 'dist/scale-model-collection-native/browser');

await access(resolve(pwa, 'en/ngsw.json'));
await access(resolve(pwa, 'ru/ngsw.json'));
await access(resolve(native, 'en/index.html'));
await access(resolve(native, 'ru/index.html'));

for (const locale of ['en', 'ru']) {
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
