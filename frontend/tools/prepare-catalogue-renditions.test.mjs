import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, mkdtemp, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { inspectPack, stagePack } from './desktop-catalogue-pack.mjs';
import { prepareCatalogue } from './prepare-catalogue-renditions.mjs';

const hash = (bytes) => createHash('sha256').update(bytes).digest('hex');
const day = '2026-12-30';
const prefix = '../offline/';

// Only the dimensions and digest are interpreted by the packer.
async function fixture(t) {
  const root = await mkdtemp(join(tmpdir(), 'oma-pairs-'));
  t.after(() => rm(root, { recursive: true, force: true }));
  const source = join(root, 'source');
  const images = join(root, 'images');
  const pack = join(root, 'pack');
  await mkdir(source);
  await mkdir(images);
  async function header(dir, width, tag) {
    const bytes = Buffer.alloc(32);
    bytes.write('RIFF');
    bytes.write('WEBPVP8 ', 8);
    bytes.writeUInt16LE(width, 26);
    bytes.writeUInt16LE((width * 2) / 3, 28);
    bytes[30] = tag;
    const file = hash(bytes) + '.webp';
    await writeFile(join(dir, file), bytes);
    return file;
  }
  const old = await header(source, 1536, 1);
  const own = await header(source, 1536, 2);
  const small = await header(images, 900, 1);
  const large = await header(images, 1200, 1);
  const photo = { content_kind: 'photograph', url: prefix + own };
  const art = {
    content_kind: 'prototype_illustration',
    url: prefix + old,
    width: 1536,
    height: 1024,
  };
  const doc = {
    overview: { item_count: 2 },
    items: [
      { id: 'a', primary_image: art },
      { id: 'b', primary_image: photo },
    ],
    executions: {
      a: [
        {
          catalogue_item_id: 'a',
          id: 'red',
          colours: [{ id: 'red-1', execution_id: 'red', image: art }],
        },
      ],
    },
  };
  const languages = {};
  for (const lang of ['en', 'ru']) {
    const bytes = JSON.stringify({ ...doc, lang });
    languages[lang] = hash(bytes);
    await writeFile(join(source, lang + '.json'), bytes);
  }
  await writeFile(
    join(source, 'manifest.json'),
    JSON.stringify({
      version: 1,
      revision: day,
      assets: 2,
      items: 2,
      covers: 2,
      guides: 0,
      executions: 1,
      colours: 1,
      illustratedColours: 1,
      packagingGuides: 0,
      packagingImages: 0,
      files: [old, own],
      languages,
    }),
  );
  const map = (url, zoom_url) =>
    writeFile(join(images, 'map.json'), JSON.stringify({ [old]: { url, zoom_url } }));
  await map(small, large);
  return { root, source, images, pack, old, own, small, large, map, photo };
}

test('packs only the reviewed pair per illustration, including colour choices', async (t) => {
  const { root, source, images, pack, old, own, small, large, photo } = await fixture(t);
  await assert.rejects(inspectPack(source), /INVALID_CATALOGUE_RENDITIONS/);
  assert.deepEqual(await prepareCatalogue(source, images, pack, day), {
    originals: 1,
    clean: 1,
    zoom: 1,
    unchanged: 1,
  });
  const { documents, names } = await inspectPack(pack);
  assert.deepEqual(names, new Set([small, large, own]));
  for (const bytes of documents.values()) {
    const doc = JSON.parse(bytes);
    assert.deepEqual(doc.items[1].primary_image, photo);
    assert.equal(doc.items[0].primary_image.url, prefix + small);
    assert.equal(doc.items[0].primary_image.zoom_url, prefix + large);
    assert.deepEqual(doc.executions.a[0].colours[0].image, doc.items[0].primary_image);
  }
  const index = join(root, 'index');
  const ios = join(root, 'ios');
  await mkdir(index);
  await writeFile(join(index, old), 'stale original');
  await stagePack(pack, index);
  assert(!(await readdir(index)).includes(old));
  await stagePack(pack, index, ios);
  assert.deepEqual(new Set(await readdir(ios)), names);
  assert.deepEqual((await readdir(index)).sort(), ['en.json', 'manifest.json', 'ru.json']);
  assert.deepEqual(await readFile(join(ios, own)), await readFile(join(source, own)));
  await assert.rejects(prepareCatalogue(source, images, pack, day), /new pack directory/);
});

test('rejects original, swapped, or corrupted files before publishing a pack', async (t) => {
  const { root, source, images, pack, old, small, large, map } = await fixture(t);
  await map(small, old);
  await assert.rejects(prepareCatalogue(source, images, pack, day), /Unchanged original/);
  await map(large, small);
  await assert.rejects(prepareCatalogue(source, images, pack, day), /1200 !== 900/);
  await map(small, large);
  await writeFile(join(images, large), 'corrupt');
  await assert.rejects(prepareCatalogue(source, images, pack, day));
  assert.deepEqual((await readdir(root)).sort(), ['images', 'source']);
});
