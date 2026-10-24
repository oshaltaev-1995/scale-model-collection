import { spawn } from 'node:child_process';
import { cp, mkdir, mkdtemp, readdir, readFile, rm } from 'node:fs/promises';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const toolsDirectory = dirname(fileURLToPath(import.meta.url));
const projectDirectory = resolve(toolsDirectory, '..');
const outputDirectory = resolve(projectDirectory, 'dist/scale-model-collection/browser');
await mkdir(resolve(projectDirectory, 'dist'), { recursive: true });
const stagingRoot = await mkdtemp(resolve(projectDirectory, 'dist/.localized-low-memory-'));
const ng = resolve(projectDirectory, 'node_modules/.bin/ng');

function runBuild(locale, outputPath) {
  return new Promise((resolveBuild, rejectBuild) => {
    const child = spawn(
      ng,
      ['build', '--configuration', locale, '--base-href', '/', '--output-path', outputPath],
      {
        cwd: projectDirectory,
        env: process.env,
        stdio: 'inherit',
      },
    );
    child.once('error', rejectBuild);
    child.once('exit', (code, signal) => {
      if (code === 0) {
        resolveBuild();
        return;
      }
      rejectBuild(new Error(`Angular ${locale} build failed (${code ?? signal})`));
    });
  });
}

async function builtBrowserDirectory(outputPath, locale) {
  const candidates = [
    join(outputPath, 'browser', locale),
    join(outputPath, 'browser'),
    join(outputPath, locale),
    outputPath,
  ];
  for (const candidate of candidates) {
    try {
      await readFile(join(candidate, 'index.html'));
      return candidate;
    } catch {
      // Try the next Angular output layout.
    }
  }
  throw new Error(`Angular ${locale} build did not produce index.html`);
}

try {
  const builtLocales = [];
  for (const locale of ['en', 'ru']) {
    const localeOutput = join(stagingRoot, locale);
    console.log(`Building ${locale} bundle (sequential low-memory mode)`);
    await runBuild(locale, localeOutput);
    builtLocales.push([locale, await builtBrowserDirectory(localeOutput, locale)]);
  }

  await rm(outputDirectory, { force: true, recursive: true });
  await Promise.all(
    builtLocales.map(async ([locale, source]) => {
      const destination = join(outputDirectory, locale);
      await cp(source, destination, { recursive: true });
    }),
  );

  const locales = (await readdir(outputDirectory)).filter((entry) => ['en', 'ru'].includes(entry));
  if (locales.length !== 2) throw new Error('Low-memory build did not produce both locale bundles');
  await import('./write-localized-root.mjs');
  console.log(`Low-memory localized build ready: ${basename(outputDirectory)}/{en,ru}`);
} finally {
  await rm(stagingRoot, { force: true, recursive: true });
}
