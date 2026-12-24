import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
import { addPackaging } from './desktop-packaging.mjs';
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
        if ((k === 'url' || k === 'logo_url') && v) {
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
    ].sort();
    if (inventory) assert.deepEqual(binding, inventory);
    inventory = binding;
    documents.set(file, p);
  }
  assert.equal(names.size, manifest.assets);
  const extra = await addPackaging(documents, manifest, hash);
  for (const name of extra.keys()) names.add(name);
  manifest.assets = names.size;
  for (const [file, doc] of documents) {
    const bytes = Buffer.from(JSON.stringify(doc));
    documents.set(file, bytes);
    manifest.languages[file.slice(0, 2)] = hash(bytes);
  }
  const readAsset = async (name) => extra.get(name) ?? readFile(resolve(dir, name));
  return { manifest, names, documents, hash, readAsset };
}
