import { createHash, randomUUID } from 'node:crypto';
import { mkdir, writeFile } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { deflateSync } from 'node:zlib';

import { strToU8, zipSync } from 'fflate';

const output = resolve(process.argv[2] ?? '../artifacts/native/oma-native-acceptance-v1.3.zip');
const generatedAt = new Date().toISOString();
const collectionId = randomUUID();
const tableNames = [
  'Collections',
  'CollectionItems',
  'CatalogueReferences',
  'Tags',
  'ItemTags',
  'Categories',
  'CharacteristicDefinitions',
  'CharacteristicValues',
  'Acquisitions',
  'Packaging',
  'Valuations',
  'Dispositions',
  'CustomEvents',
  'CollectionItemExchangeOffers',
  'Media',
];
const tables = Object.fromEntries(tableNames.map((name) => [name, []]));
const files = {};
const photos = [];

tables.Collections.push({
  id: collectionId,
  name: 'Native acceptance — 30 models',
  description: 'Synthetic local-only acceptance collection. Safe to delete.',
  is_default: false,
  visibility: 'private',
  created_at: generatedAt,
  updated_at: generatedAt,
});

for (let index = 1; index <= 30; index += 1) {
  const itemId = randomUUID();
  const mediaId = randomUUID();
  const lifecycle = index === 29 ? 'sold' : index === 30 ? 'exchanged' : 'owned';
  const holdingRole = index % 10 === 0 ? 'duplicate' : 'collection';
  const currency = index % 3 === 0 ? 'EUR' : 'RUB';
  const price =
    index % 7 === 0 ? null : currency === 'EUR' ? `${20 + index}.50` : `${500 + index}.00`;
  const archivePath = `photos/${collectionId}/${itemId}/${mediaId}/native-${index}.png`;
  const photo = syntheticPng(index);
  files[archivePath] = photo;
  tables.CollectionItems.push({
    id: itemId,
    collection_id: collectionId,
    catalogue_item_id: null,
    category_id: null,
    name: `Synthetic model ${String(index).padStart(2, '0')}`,
    model_manufacturer: index % 2 === 0 ? 'Test Maker A' : 'Test Maker B',
    series: index <= 15 ? 'Native Series A' : 'Native Series B',
    scale: '1:43',
    condition: 'new',
    lifecycle_status: lifecycle,
    holding_role: holdingRole,
    private_notes: 'Generated for native persistence and ZIP acceptance only.',
    visibility: 'private',
    created_at: generatedAt,
    updated_at: generatedAt,
  });
  tables.Acquisitions.push({
    id: randomUUID(),
    collection_item_id: itemId,
    acquisition_type: 'purchase',
    date_start: `2026-${String(((index - 1) % 12) + 1).padStart(2, '0')}-15`,
    date_precision: 'exact_day',
    price,
    currency: price === null ? null : currency,
  });
  tables.Media.push({
    id: mediaId,
    collection_item_id: itemId,
    archive_path: archivePath,
    original_filename: `native-${index}.png`,
    declared_media_type: 'image/png',
    detected_media_type: 'image/png',
    byte_size: photo.byteLength,
    processing_status: 'ready',
    sort_order: 0,
    is_primary: true,
    created_at: generatedAt,
  });
  photos.push({
    media_id: mediaId,
    archive_path: archivePath,
    byte_size: photo.byteLength,
    sha256: sha256(photo),
  });
}

const data = {
  format: 'scale-model-collection-portable-data',
  version: '1.3',
  scope: 'collection',
  collection_id: collectionId,
  generated_at: generatedAt,
  tables,
};
files['data.json'] = strToU8(`${JSON.stringify(data)}\n`);
files['collection.xlsx'] = minimalWorkbook(tables.CollectionItems);

const fileIntegrity = Object.fromEntries(
  Object.entries(files).map(([path, body]) => [
    path,
    { byte_size: body.byteLength, sha256: sha256(body) },
  ]),
);
const manifest = {
  format: 'scale-model-collection-portable-export',
  version: '1.3',
  export_id: randomUUID(),
  scope: 'collection',
  collection_id: collectionId,
  snapshot_at: generatedAt,
  generated_at: generatedAt,
  canonical_data: 'data.json',
  convenience_workbook: 'collection.xlsx',
  files: ['manifest.json', ...Object.keys(files)],
  file_integrity: fileIntegrity,
  sheets: Object.fromEntries(Object.entries(tables).map(([name, rows]) => [name, rows.length])),
  tables: Object.fromEntries(Object.entries(tables).map(([name, rows]) => [name, rows.length])),
  photos,
};
files['manifest.json'] = strToU8(JSON.stringify(manifest, null, 2));

await mkdir(dirname(output), { recursive: true });
await writeFile(output, zipSync(files, { level: 6 }));
console.log(output);

function sha256(bytes) {
  return createHash('sha256').update(bytes).digest('hex');
}

function syntheticPng(index) {
  const width = 640;
  const height = 480;
  const scanlines = Buffer.alloc((width * 4 + 1) * height);
  const body = index % 2 === 0 ? [201, 93, 59] : [49, 95, 88];
  for (let y = 0; y < height; y += 1) {
    const row = y * (width * 4 + 1);
    scanlines[row] = 0;
    for (let x = 0; x < width; x += 1) {
      const offset = row + 1 + x * 4;
      const wheel =
        (x - 210) ** 2 + (y - 350) ** 2 < 52 ** 2 || (x - 430) ** 2 + (y - 350) ** 2 < 52 ** 2;
      const car = x >= 100 && x <= 540 && y >= 165 && y <= 335;
      const color = wheel ? [36, 38, 38] : car ? body : [243, 238, 226];
      scanlines[offset] = color[0];
      scanlines[offset + 1] = color[1];
      scanlines[offset + 2] = color[2];
      scanlines[offset + 3] = 255;
    }
  }
  const signature = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8;
  ihdr[9] = 6;
  return new Uint8Array(
    Buffer.concat([
      signature,
      pngChunk('IHDR', ihdr),
      pngChunk('IDAT', deflateSync(scanlines, { level: 9 })),
      pngChunk('IEND', Buffer.alloc(0)),
    ]),
  );
}

function pngChunk(type, body) {
  const name = Buffer.from(type, 'ascii');
  const result = Buffer.alloc(body.length + 12);
  result.writeUInt32BE(body.length, 0);
  name.copy(result, 4);
  body.copy(result, 8);
  result.writeUInt32BE(crc32(Buffer.concat([name, body])), body.length + 8);
  return result;
}

function crc32(body) {
  let crc = 0xffffffff;
  for (const byte of body) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit += 1) {
      crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
    }
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function minimalWorkbook(items) {
  const rows = [
    ['Name', 'Model manufacturer', 'Series', 'Scale', 'Lifecycle'],
    ...items.map((item) => [
      item.name,
      item.model_manufacturer,
      item.series,
      item.scale,
      item.lifecycle_status,
    ]),
  ]
    .map(
      (row, rowIndex) =>
        `<row r="${rowIndex + 1}">${row
          .map(
            (value, columnIndex) =>
              `<c r="${columnName(columnIndex)}${rowIndex + 1}" t="inlineStr"><is><t>${xmlEscape(String(value ?? ''))}</t></is></c>`,
          )
          .join('')}</row>`,
    )
    .join('');
  return zipSync({
    '[Content_Types].xml': strToU8(
      '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
    ),
    '_rels/.rels': strToU8(
      '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
    ),
    'xl/workbook.xml': strToU8(
      '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Collection" sheetId="1" r:id="rId1"/></sheets></workbook>',
    ),
    'xl/_rels/workbook.xml.rels': strToU8(
      '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
    ),
    'xl/worksheets/sheet1.xml': strToU8(
      `<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>${rows}</sheetData></worksheet>`,
    ),
  });
}

function columnName(index) {
  let value = index + 1;
  let name = '';
  while (value > 0) {
    value -= 1;
    name = String.fromCharCode(65 + (value % 26)) + name;
    value = Math.floor(value / 26);
  }
  return name;
}

function xmlEscape(value) {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&apos;');
}
