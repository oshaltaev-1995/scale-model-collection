import { createHash } from 'node:crypto';
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';

const dir = process.env.OMA_CATALOGUE_DIR;
assert(dir, 'Set OMA_CATALOGUE_DIR to the reviewed local desktop catalogue.');
const destination = resolve('dist/scale-model-collection-native/browser/offline');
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
  // A PDF signature in a bundled script can override its JavaScript content type in Tauri.
  const chunks = resolve(destination, '..', lang);
  for (const script of (await readdir(chunks)).filter((name) => name.endsWith('.js'))) {
    const data = await readFile(resolve(chunks, script));
    assert(!data.includes('%PDF-'), 'PDF signature in ' + script);
  }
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
  documents.set(file, bytes);
}
assert.equal(names.size, manifest.assets);
await mkdir(destination, { recursive: true });
for (const name of names) {
  const bytes = await readFile(resolve(dir, name));
  assert.equal(hash(bytes), name.split('.')[0], name);
  await writeFile(resolve(destination, name), bytes);
}
for (const [name, bytes] of documents) await writeFile(resolve(destination, name), bytes);
await writeFile(resolve(destination, 'manifest.json'), JSON.stringify(manifest));
console.log(
  'Verified desktop catalogue',
  manifest.revision,
  manifest.items,
  'items,',
  names.size,
  'assets',
);
