import { existsSync } from 'node:fs';
import { readFile, readdir } from 'node:fs/promises';
import { resolve } from 'node:path';

import { publicSiteMetadata, socialImageUrl } from './site-metadata.mjs';

const project = resolve(import.meta.dirname, '..');
const output = resolve(project, process.argv[2] ?? 'dist/scale-model-collection/browser');
const previewPages = [
  'apps',
  'community',
  'community-detail',
  'feed',
  'profile',
  'privacy',
  'moderation',
  'messages',
  'notifications',
  'notification-preferences',
  'saved',
  'public-profile',
  'public-collection',
  'public-item',
  'collector-directory',
  'followers',
  'following',
  'shared-resource',
];
for (const locale of ['en', 'ru']) {
  const files = await readdir(resolve(output, locale));
  const dynamic = await readFile(resolve(output, locale, 'seo.html'), 'utf8');
  const hidden = await readFile(resolve(output, locale, 'private.html'), 'utf8');
  for (const html of [dynamic, hidden]) {
    assert(!html.includes('rel="canonical"'), 'Route shells must not inherit the home canonical');
    assert(!html.includes('hreflang='), 'Only landing pages may set static language alternates');
    assert(
      html.includes('name="robots" content="noindex"'),
      'Missing private/unavailable fallback',
    );
  }
  assert(dynamic.includes('virtual="/api/v1/seo/head$seo_page"'), 'Missing head include');
  assert(!hidden.includes('<!--#'), 'Private URLs must never trigger SSI');
  for (const page of previewPages) {
    if (files.some((file) => file.startsWith(page + '-page-') && file.endsWith('.js'))) {
      throw new Error('Local-only page in release output: ' + page);
    }
  }
  if (!files.some((file) => file.startsWith('shelf-page-') && file.endsWith('.js'))) {
    throw new Error('Missing private collection page in ' + locale);
  }
}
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
  assert(
    !existsSync(resolve(output, locale, 'apps', 'index.html')),
    'Private web build exposes Apps',
  );
  for (const page of ['site', 'catalogue']) {
    const path = page === 'site' ? `${locale}/index.html` : `${locale}/${page}/index.html`;
    const html = await readFile(resolve(output, path), 'utf8');
    const expected = publicSiteMetadata[locale][page];
    assert(!html.includes('localhost'), `${path} contains a localhost reference`);
    assert(html.includes(`<title>${expected.title}</title>`), `${path} title is not localized`);
    assert(
      html.includes(`<link rel="canonical" href="https://omaverstas.com${expected.path}"`),
      `${path} canonical URL is missing`,
    );
    for (const language of ['en', 'ru']) {
      assert(
        html.includes(
          `<link rel="alternate" hreflang="${language}" href="https://omaverstas.com${publicSiteMetadata[language][page].path}"`,
        ),
        `${path} is missing the ${language} alternate URL`,
      );
    }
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
assert(root.includes(socialImageUrl), 'root metadata image is missing');
assert(root.includes('property="og:image:secure_url"'), 'root secure image metadata is missing');
assert(root.includes('itemtype="https://schema.org/WebSite"'), 'root site name markup is missing');
assert(root.includes('rel="icon" href="/favicon.ico"'), 'root favicon link is missing');
assert(
  root.includes('<script src="/locale-root.js" defer></script>'),
  'root locale bootstrap is not external',
);
const favicon = await readFile(resolve(output, 'favicon.ico'));
assert(
  favicon.equals(await readFile(resolve(output, 'en/favicon.ico'))),
  'root favicon differs from the current site icon',
);
const robots = await readFile(resolve(output, 'robots.txt'), 'utf8');
assert(
  robots.includes('Sitemap: https://omaverstas.com/sitemap.xml'),
  'robots.txt sitemap link is missing',
);
const sitemap = await readFile(resolve(output, 'sitemap.xml'), 'utf8');
for (const path of ['/', '/en/', '/ru/', '/en/catalogue', '/ru/catalogue']) {
  assert(
    sitemap.includes(`<loc>https://omaverstas.com${path}</loc>`),
    `sitemap is missing ${path}`,
  );
}

const png = await readFile(resolve(output, 'brand/oma-verstas-social-preview.png'));
assert(png.subarray(1, 4).toString() === 'PNG', 'social image is not a PNG');
assert(png.readUInt32BE(16) === 1672, 'social image width is not 1672 pixels');
assert(png.readUInt32BE(20) === 941, 'social image height is not 941 pixels');

console.log('Crawler-visible social metadata: PASS');
