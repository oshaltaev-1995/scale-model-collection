import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

import { publicSiteMetadata, socialImageUrl } from './site-metadata.mjs';

const project = resolve(import.meta.dirname, '..');
const output = resolve(project, process.argv[2] ?? 'dist/scale-model-collection/browser');
const requiredProperties = [
  'og:title',
  'og:description',
  'og:image',
  'og:image:secure_url',
  'og:image:width',
  'og:image:height',
  'og:image:alt',
  'og:type',
  'og:url',
  'og:site_name',
  'og:locale',
];
const requiredNames = [
  'description',
  'twitter:card',
  'twitter:title',
  'twitter:description',
  'twitter:image',
];

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function attribute(html, attributeName, key, contentName = 'content') {
  const escapedKey = key.replace(/[.*+?^${}()|[\]\\]/gu, '\\$&');
  const match = html.match(
    new RegExp(
      `<meta[^>]+${attributeName}="${escapedKey}"[^>]+${contentName}="([^"]+)"[^>]*>`,
      'u',
    ),
  );
  return match?.[1] ?? null;
}

for (const locale of ['en', 'ru']) {
  for (const page of ['site', 'apps']) {
    const path = page === 'site' ? `${locale}/index.html` : `${locale}/apps/index.html`;
    const html = await readFile(resolve(output, path), 'utf8');
    const expected = publicSiteMetadata[locale][page];
    assert(!html.includes('localhost'), `${path} contains a localhost reference`);
    assert(html.includes(`<title>${expected.title}</title>`), `${path} title is not localized`);
    assert(
      html.includes(`<link rel="canonical" href="https://omaverstas.com${expected.path}"`),
      `${path} canonical URL is missing`,
    );
    for (const property of requiredProperties) {
      assert(attribute(html, 'property', property), `${path} is missing ${property}`);
    }
    for (const name of requiredNames) {
      assert(attribute(html, 'name', name), `${path} is missing ${name}`);
    }
    assert(attribute(html, 'property', 'og:image') === socialImageUrl, `${path} image is unstable`);
    assert(
      attribute(html, 'property', 'og:image:secure_url') === socialImageUrl,
      `${path} secure image URL is unstable`,
    );
    assert(
      attribute(html, 'name', 'twitter:card') === 'summary_large_image',
      `${path} card type is wrong`,
    );
  }
}

const root = await readFile(resolve(output, 'index.html'), 'utf8');
assert(
  root.includes('https://omaverstas.com/brand/oma-verstas-social-preview.png'),
  'root metadata image is missing',
);
assert(root.includes('property="og:image:secure_url"'), 'root secure image metadata is missing');
assert(
  root.includes('<script src="/locale-root.js" defer></script>'),
  'root locale bootstrap is not external',
);

const png = await readFile(resolve(output, 'brand/oma-verstas-social-preview.png'));
assert(png.subarray(1, 4).toString() === 'PNG', 'social image is not a PNG');
assert(png.readUInt32BE(16) === 1672, 'social image width is not 1672 pixels');
assert(png.readUInt32BE(20) === 941, 'social image height is not 941 pixels');

console.log('Crawler-visible social metadata: PASS');
