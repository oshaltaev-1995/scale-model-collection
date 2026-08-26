import { copyFile, mkdir } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const toolsDirectory = dirname(fileURLToPath(import.meta.url));
const projectDirectory = resolve(toolsDirectory, '..');
const output = resolve(projectDirectory, 'dist/scale-model-collection/browser/index.html');

await mkdir(dirname(output), { recursive: true });
await copyFile(resolve(toolsDirectory, 'locale-root.html'), output);
