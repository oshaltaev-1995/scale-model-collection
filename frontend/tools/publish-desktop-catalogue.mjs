// Run only on an authorised publishing host. No private key or storage credentials in the client.
import { createPrivateKey, createPublicKey, sign, verify } from 'node:crypto';
import { mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';
import { inspectPack } from './desktop-catalogue-pack.mjs';
import { catalogueKey } from '../src/app/desktop/catalogue-key.ts';

const {
  OMA_CATALOGUE_DIR: source,
  OMA_CATALOGUE_CHANNEL: dir,
  OMA_CATALOGUE_SIGNING_KEY: keyPath,
} = process.env;
assert(source && dir && keyPath && resolve(source) !== resolve(dir));
assert(!resolve(keyPath).startsWith(resolve(dir) + '/'));
const key = createPrivateKey(await readFile(keyPath));
const pub = createPublicKey({ key: catalogueKey, format: 'jwk' });
assert(createPublicKey(key).equals(pub), 'Wrong catalogue signing key');
const { manifest, names, documents, hash, readAsset } = await inspectPack(source);
// The first channel release must also cover the reference installation.
// Refuse a partial preview database or a drop in coverage without a separate review.
assert(
  manifest.items >= 4813 && manifest.covers >= 4808 && manifest.illustratedColours >= 697,
  'Incomplete public snapshot',
);
const serial = Number(process.env.OMA_CATALOGUE_SERIAL ?? Date.now());
assert(Number.isSafeInteger(serial) && serial > 0);
assert(/^\d{4}-\d{2}-\d{2}$/.test(manifest.revision));
await mkdir(dir, { recursive: true });
const latest = resolve(dir, 'latest.json');
const readLatest = async () =>
  readFile(latest, 'utf8').catch((error) => {
    if (error.code === 'ENOENT') return '';
    throw error;
  });
const prior = await readLatest();
if (prior) {
  const envelope = JSON.parse(prior);
  assert(
    verify(
      'sha256',
      Buffer.from(envelope.payload),
      { key: pub, dsaEncoding: 'ieee-p1363' },
      Buffer.from(envelope.signature, 'base64'),
    ),
  );
  const previous = JSON.parse(envelope.payload);
  for (const field of [
    'items',
    'covers',
    'illustratedColours',
    'guides',
    'packagingGuides',
    'packagingImages',
  ]) {
    assert(
      manifest[field] >= (previous[field] ?? 0),
      'Review reduction of ' + field + ' before publication',
    );
  }
  assert(serial > previous.serial && manifest.revision >= previous.revision, 'Older catalogue');
  if (['ru', 'en'].every((l) => previous.languages[l] === manifest.languages[l])) {
    console.log('The published catalogue is unchanged.');
    process.exit(0);
  }
}
const sizes = {};
async function put(name, bytes) {
  const target = resolve(dir, name);
  assert.equal(hash(bytes), name.split('.')[0]);
  assert(bytes.length > 0 && bytes.length <= (name.endsWith('.json') ? 64 : 16) * 1024 ** 2);
  sizes[name] = bytes.length;
  try {
    await writeFile(target, bytes, { flag: 'wx', mode: 0o644 });
  } catch (e) {
    if (e.code !== 'EEXIST') throw e;
  }
  assert.equal(hash(await readFile(target)), name.split('.')[0]);
}
for (const name of [...names].sort()) await put(name, await readAsset(name));
for (const lang of ['ru', 'en'])
  await put(manifest.languages[lang] + '.json', documents.get(lang + '.json'));
assert(
  Object.keys(sizes).length <= 50000 &&
    Object.values(sizes).reduce((a, b) => a + b, 0) < 2 * 1024 ** 3,
);
const payload = JSON.stringify({ ...manifest, serial, sizes });
const signature = sign('sha256', Buffer.from(payload), { key, dsaEncoding: 'ieee-p1363' }).toString(
  'base64',
);
const tmp = latest + '.' + process.pid + '.tmp';
await writeFile(tmp, JSON.stringify({ payload, signature }), { flag: 'wx', mode: 0o644 });
assert.equal(await readLatest(), prior, 'Another publication took place');
await rename(tmp, latest);
console.log(
  'Published signed catalogue',
  serial,
  manifest.revision,
  manifest.items,
  manifest.assets,
);
