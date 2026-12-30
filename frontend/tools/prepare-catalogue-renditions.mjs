// Upgrade an already reviewed offline edition without re-exporting the catalogue.
// map.json keys are source WebP filenames; each value is { url, zoom_url } with
// two SHA-256 WebP filenames produced by the catalogue illustration processor.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { existsSync } from 'node:fs';
import { constants, copyFile, mkdtemp, readFile, rename, rm, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { inspectPack } from './desktop-catalogue-pack.mjs';

const hash = (bytes) => createHash('sha256').update(bytes).digest('hex');
const webp = /^[a-f0-9]{64}\.webp$/;
const prefix = '../offline/';

// The reviewed illustrations use ordinary single-frame lossy WebP. Reject
// different inputs instead of copying a mismatched (or original) picture.
function checkSize(bytes, width, height) {
  assert.equal(bytes.toString('ascii', 0, 4), 'RIFF');
  assert.equal(bytes.toString('ascii', 8, 16), 'WEBPVP8 ');
  assert.equal(bytes.readUInt16LE(26) & 0x3fff, width);
  assert.equal(bytes.readUInt16LE(28) & 0x3fff, height);
}

export async function prepareCatalogue(source, images, destination, revision) {
  const manifest = JSON.parse(await readFile(resolve(source, 'manifest.json'), 'utf8'));
  assert.equal(manifest.version, 1);
  assert(!manifest.illustrationRenditions, 'Already processed');
  assert.match(revision, /^\d{4}-\d{2}-\d{2}$/);
  assert(revision >= manifest.revision, 'Older catalogue');
  const map = JSON.parse(await readFile(resolve(images, 'map.json'), 'utf8'));
  const files = new Set(manifest.files);
  assert.equal(files.size, manifest.assets);
  const old = new Set();
  const cards = new Set();
  const zooms = new Set();
  const replace = (image) => {
    if (image?.content_kind !== 'prototype_illustration') return;
    assert(!image.zoom_url && image.url.startsWith(prefix));
    const name = image.url.slice(prefix.length);
    assert(files.has(name) && webp.test(name) && map[name], 'Missing illustration ' + name);
    const { url, zoom_url } = map[name];
    assert.match(url, webp);
    assert.match(zoom_url, webp);
    assert(!files.has(zoom_url) && !files.has(url), 'Unchanged original');
    old.add(name);
    cards.add(url);
    zooms.add(zoom_url);
    Object.assign(image, {
      url: prefix + url,
      zoom_url: prefix + zoom_url,
      width: 900,
      height: 600,
    });
  };
  assert(!existsSync(destination), 'Choose a new pack directory');
  const temp = await mkdtemp(destination + '.staging-');
  try {
    for (const lang of ['ru', 'en']) {
      const file = lang + '.json';
      const before = await readFile(resolve(source, file));
      assert.equal(hash(before), manifest.languages[lang]);
      const doc = JSON.parse(before);
      for (const item of doc.items) replace(item.primary_image);
      for (const execution of Object.values(doc.executions).flat()) {
        for (const colour of execution.colours) replace(colour.image);
      }
      const bytes = Buffer.from(JSON.stringify(doc));
      manifest.languages[lang] = hash(bytes);
      await writeFile(resolve(temp, file), bytes);
    }
    assert(old.size > 0);
    const keep = files.difference(old);
    manifest.files = [...keep.union(cards).union(zooms)].sort();
    manifest.assets = manifest.files.length;
    manifest.illustrationRenditions = true;
    manifest.revision = revision;
    await writeFile(resolve(temp, 'manifest.json'), JSON.stringify(manifest));
    await inspectPack(temp);
    for (const name of files.union(cards).union(zooms)) {
      assert.match(name, /^[a-f0-9]{64}\.(webp|jpg|png)$/);
      const from = resolve(files.has(name) ? source : images, name);
      const bytes = await readFile(from);
      assert.equal(hash(bytes), name.slice(0, 64), name);
      if (old.has(name)) continue;
      if (cards.has(name)) checkSize(bytes, 900, 600);
      if (zooms.has(name)) checkSize(bytes, 1200, 800);
      await copyFile(
        from,
        resolve(temp, name),
        constants.COPYFILE_FICLONE | constants.COPYFILE_EXCL,
      );
    }
    await rename(temp, destination);
    return { originals: old.size, clean: cards.size, zoom: zooms.size, unchanged: keep.size };
  } catch (error) {
    await rm(temp, { force: true, recursive: true });
    throw error;
  }
}

if (import.meta.main) {
  const [, , source, images, destination, revision] = process.argv;
  assert(
    source && images && destination && revision,
    'Expected source, renditions, new pack and YYYY-MM-DD',
  );
  console.log(
    await prepareCatalogue(resolve(source), resolve(images), resolve(destination), revision),
  );
}
