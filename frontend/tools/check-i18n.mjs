import { parseTemplate } from '@angular/compiler';
import { readFile, readdir } from 'node:fs/promises';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const toolsDirectory = dirname(fileURLToPath(import.meta.url));
const projectDirectory = resolve(toolsDirectory, '..');
const appDirectory = resolve(projectDirectory, 'src/app');
const sourceCatalog = resolve(projectDirectory, 'src/locale/messages.xlf');
const russianCatalog = resolve(projectDirectory, 'src/locale/messages.ru.xlf');

function units(xml) {
  return new Map(
    [...xml.matchAll(/<trans-unit\s+id="([^"]+)"[\s\S]*?<\/trans-unit>/gu)].map((match) => [
      match[1],
      match[0],
    ]),
  );
}

async function sourceFiles(directory, suffix) {
  const result = [];
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const path = join(directory, entry.name);
    if (entry.isDirectory()) result.push(...(await sourceFiles(path, suffix)));
    else if (entry.name.endsWith(suffix)) result.push(path);
  }
  return result;
}

function visit(node, inheritedI18n, file, errors, seen) {
  if (!node || typeof node !== 'object' || seen.has(node)) return;
  seen.add(node);
  const localized =
    inheritedI18n ||
    Boolean(node.i18n) ||
    Boolean(node.attributes?.some((attribute) => attribute.name === 'lang'));
  if (node.constructor?.name === 'Text') {
    const value = String(node.value ?? '')
      .replace(/\s+/gu, ' ')
      .trim();
    if (!localized && /[A-Za-zА-Яа-яЁё]{2}/u.test(value)) {
      errors.push(`${file}:${node.sourceSpan?.start?.line + 1}: unmarked visible text: ${value}`);
    }
  }
  for (const attribute of node.attributes ?? []) {
    if (
      ['alt', 'aria-label', 'placeholder', 'title'].includes(attribute.name) &&
      /[A-Za-zА-Яа-яЁё]{2}/u.test(attribute.value ?? '') &&
      !attribute.i18n
    ) {
      errors.push(
        `${file}:${attribute.sourceSpan?.start?.line + 1}: unmarked ${attribute.name}: ${attribute.value}`,
      );
    }
  }
  for (const value of Object.values(node)) {
    if (Array.isArray(value)) {
      for (const child of value) {
        if (child?.sourceSpan) visit(child, localized, file, errors, seen);
      }
    } else if (value?.sourceSpan) {
      visit(value, localized, file, errors, seen);
    }
  }
}

const [sourceXml, russianXml] = await Promise.all([
  readFile(sourceCatalog, 'utf8'),
  readFile(russianCatalog, 'utf8'),
]);
const source = units(sourceXml);
const russian = units(russianXml);
const errors = [];

for (const id of source.keys()) {
  const unit = russian.get(id);
  if (!unit) errors.push(`Russian catalog missing: ${id}`);
  else if (!/<target\b[^>]*>[\s\S]*?\S[\s\S]*?<\/target>/u.test(unit)) {
    errors.push(`Russian translation empty: ${id}`);
  }
}
for (const id of russian.keys()) if (!source.has(id)) errors.push(`stale Russian message: ${id}`);

for (const path of await sourceFiles(appDirectory, '.html')) {
  const template = await readFile(path, 'utf8');
  for (const match of template.matchAll(/i18n(?:-[\w-]+)?="@@([^"|:]+)[^"]*"/gu)) {
    if (!source.has(match[1])) errors.push(`${path}: source catalog missing: ${match[1]}`);
  }
  const parsed = parseTemplate(template, path, { preserveWhitespaces: false });
  for (const error of parsed.errors ?? []) errors.push(`${basename(path)}: ${error}`);
  for (const node of parsed.nodes) visit(node, false, path, errors, new WeakSet());
}

for (const path of await sourceFiles(appDirectory, '.ts')) {
  const typescript = await readFile(path, 'utf8');
  for (const match of typescript.matchAll(/\$localize`[^`]*?@@([^:`]+):/gu)) {
    if (!source.has(match[1])) errors.push(`${path}: source catalog missing: ${match[1]}`);
  }
}

if (errors.length) {
  console.error(errors.join('\n'));
  process.exitCode = 1;
} else {
  console.log(`i18n complete: ${source.size} EN messages and ${russian.size} RU translations`);
}
