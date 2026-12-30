import { createHash } from 'node:crypto';
import {
  constants,
  copyFile,
  mkdir,
  readFile,
  readdir,
  realpath,
  rm,
  writeFile,
} from 'node:fs/promises';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
import { addPackaging } from './desktop-packaging.mjs';
import { illustrationPairs, isCatalogueAssetKey } from '../src/app/desktop/catalogue-images.ts';

export async function inspectPack(dir) {
  const hash = (data) => createHash('sha256').update(data).digest('hex');
  const manifest = JSON.parse(await readFile(resolve(dir, 'manifest.json'), 'utf8'));
  assert.equal(manifest.version, 1);
  assert(manifest.items > 0 && manifest.covers > 0 && manifest.assets > 0);
  const names = new Set();
  const documents = new Map();
  let inventory;
  function check(value) {
    if (typeof value === 'string') {
      assert(
        !/X-Amz-(Signature|Credential)|\/api\/v1\/preview\/|^file:|^blob:/i.test(value),
        'Ephemeral URL in pack',
      );
    } else if (value && typeof value === 'object') {
      for (const [k, v] of Object.entries(value)) {
        if (isCatalogueAssetKey(k) && v) {
          assert.match(v, /^\.\.\/offline\/[a-f0-9]{64}\.(webp|png|jpg)$/);
          names.add(v.slice('../offline/'.length));
        }
        assert(
          ![
            'storage_key',
            'private_notes',
            'user_id',
            'url_expires_at',
            'owner_id',
            'seller_name',
            'password',
          ].includes(k),
        );
        check(v);
      }
    }
  }
  for (const lang of ['ru', 'en']) {
    const file = lang + '.json';
    const bytes = await readFile(resolve(dir, file));
    assert.equal(hash(bytes), manifest.languages[lang]);
    const p = JSON.parse(bytes.toString('utf8'));
    check(p);
    const ids = new Set(p.items.map((r) => r.id));
    assert.equal(ids.size, manifest.items);
    assert.equal(p.items.length, ids.size);
    assert.equal(p.overview.item_count, ids.size);
    assert.equal(p.items.filter((r) => r.primary_image).length, manifest.covers);
    assert.equal(p.items.filter((r) => r.guide).length, manifest.guides);
    const executions = Object.values(p.executions).flat();
    const colours = executions.flatMap((e) => e.colours);
    assert.equal(executions.length, manifest.executions);
    assert.equal(colours.length, manifest.colours);
    assert.equal(colours.filter((c) => c.image).length, manifest.illustratedColours);
    for (const [id, rows] of Object.entries(p.executions)) {
      assert(ids.has(id));
      for (const row of rows) {
        assert.equal(row.catalogue_item_id, id);
        for (const c of row.colours) assert.equal(c.execution_id, row.id);
      }
    }
    const binding = [
      ...p.items.map((r) => [r.id, r.primary_image?.url]),
      ...colours.map((c) => [c.id, c.image?.url]),
      ...illustrationPairs(p),
    ].sort();
    if (manifest.files) {
      // Reviewed, assembled editions already carry their historical packaging.
      // Re-projecting from today's guide could replace a previously verified face.
      const guides = p.items.filter((item) => item.packaging);
      assert.equal(guides.length, manifest.packagingGuides);
      const faces = new Set();
      for (const item of guides) {
        const boxes = item.packaging.editions.map((box) =>
          box.variants.map(({ art, window }) => {
            assert(art?.url || window?.url);
            if (art) faces.add(art.url);
            if (window) faces.add(window.url);
            return [art?.url, window?.url];
          }),
        );
        binding.push([item.id, boxes]);
      }
      assert.equal(faces.size, manifest.packagingImages);
    }
    if (inventory) assert.deepEqual(binding, inventory);
    inventory = binding;
    documents.set(file, p);
  }
  assert.equal(names.size, manifest.assets);
  if (manifest.files) assert.deepEqual([...names].sort(), [...manifest.files].sort());
  const extra = manifest.files ? new Map() : await addPackaging(documents, manifest, hash);
  for (const name of extra.keys()) names.add(name);
  manifest.assets = names.size;
  manifest.illustrationRenditions = true;
  for (const [file, doc] of documents) {
    const bytes = Buffer.from(JSON.stringify(doc));
    documents.set(file, bytes);
    manifest.languages[file.slice(0, 2)] = hash(bytes);
  }
  const readAsset = async (name) => extra.get(name) ?? readFile(resolve(dir, name));
  const stageAsset = async (name, to) => {
    // macOS can clone a reviewed file into multiple targets without hard-linking
    // the source to a build directory that may later be overwritten.
    if (extra.has(name)) await writeFile(to, extra.get(name), { flag: 'wx' });
    else
      await copyFile(resolve(dir, name), to, constants.COPYFILE_FICLONE | constants.COPYFILE_EXCL);
    assert.equal(hash(await readFile(to)), name.split('.')[0], name);
  };
  return { manifest, names, documents, hash, readAsset, stageAsset };
}

// Only content-addressed generated files are managed here. In particular,
// incremental builds must not leave the old large illustrations in the app.
export async function stagePack(dir, indexes, images = indexes) {
  const source = await realpath(dir);
  const { manifest, names, documents, stageAsset } = await inspectPack(source);
  for (const target of new Set([indexes, images])) {
    await mkdir(target, { recursive: true });
    const path = await realpath(target);
    assert(source !== path && !source.startsWith(path + '/') && !path.startsWith(source + '/'));
    for (const old of await readdir(target)) {
      if (/^[0-9a-f]{64}\.(webp|jpg|png)$/.test(old)) {
        await rm(resolve(target, old));
      }
    }
  }
  for (const name of names) await stageAsset(name, resolve(images, name));
  for (const [file, bytes] of documents) await writeFile(resolve(indexes, file), bytes);
  await writeFile(
    resolve(indexes, 'manifest.json'),
    JSON.stringify({ ...manifest, files: [...names].sort() }),
  );
  return manifest;
}
