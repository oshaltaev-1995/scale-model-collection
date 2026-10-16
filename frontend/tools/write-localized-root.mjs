import { copyFile, mkdir, readFile } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const toolsDirectory = dirname(fileURLToPath(import.meta.url));
const projectDirectory = resolve(toolsDirectory, '..');
const output = resolve(projectDirectory, 'dist/scale-model-collection/browser/index.html');
const localizedOutput = resolve(projectDirectory, 'dist/scale-model-collection/browser');

for (const locale of ['en', 'ru']) {
  const indexPath = resolve(localizedOutput, locale, 'index.html');
  const index = await readFile(indexPath, 'utf8');
  if (index.includes('data-beasties-media=') || /<link[^>]+media="print"/u.test(index)) {
    throw new Error(
      `${locale} production shell defers its main stylesheet through inline JavaScript; ` +
        'this is incompatible with the production script-src policy.',
    );
  }
}

await mkdir(dirname(output), { recursive: true });
await copyFile(resolve(toolsDirectory, 'locale-root.html'), output);
await copyFile(
  resolve(toolsDirectory, 'locale-root.js'),
  resolve(localizedOutput, 'locale-root.js'),
);
