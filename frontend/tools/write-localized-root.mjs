import { execFile } from 'node:child_process';
import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import { dirname, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

import { publicSiteMetadata, socialImageUrl } from './site-metadata.mjs';

const toolsDirectory = dirname(fileURLToPath(import.meta.url));
const projectDirectory = resolve(toolsDirectory, '..');
const localizedOutput = resolve(
  projectDirectory,
  process.argv[2] ?? 'dist/scale-model-collection/browser',
);
const output = resolve(localizedOutput, 'index.html');
const nativeBuild = localizedOutput.includes('scale-model-collection-native');
const execFileAsync = promisify(execFile);
const locales = ['en', 'ru'];

function escapeAttribute(value) {
  return value.replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;');
}

function withPublicMetadata(index, locale, page) {
  const metadata = publicSiteMetadata[locale][page];
  const canonical = `https://omaverstas.com${metadata.path}`;
  const alternateLocale = locale === 'ru' ? 'en_US' : 'ru_RU';
  const alternateLinks = locales.map(
    (language) =>
      `<link rel="alternate" hreflang="${language}" href="https://omaverstas.com${publicSiteMetadata[language][page].path}" />`,
  );
  if (page === 'site') {
    alternateLinks.push(
      '<link rel="alternate" hreflang="x-default" href="https://omaverstas.com/" />',
    );
  }
  const block = `
    <!-- oma-social-metadata:start -->
    <link rel="canonical" href="${canonical}" />
    ${alternateLinks.join('\n    ')}
    <meta property="og:title" content="${escapeAttribute(metadata.title)}" />
    <meta property="og:description" content="${escapeAttribute(metadata.description)}" />
    <meta property="og:image" content="${socialImageUrl}" />
    <meta property="og:image:secure_url" content="${socialImageUrl}" />
    <meta property="og:image:type" content="image/png" />
    <meta property="og:image:width" content="1672" />
    <meta property="og:image:height" content="941" />
    <meta property="og:image:alt" content="${escapeAttribute(metadata.imageAlt)}" />
    <meta property="og:type" content="website" />
    <meta property="og:url" content="${canonical}" />
    <meta property="og:site_name" content="OMA VERSTAS" />
    <meta property="og:locale" content="${metadata.locale}" />
    <meta property="og:locale:alternate" content="${alternateLocale}" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="${escapeAttribute(metadata.title)}" />
    <meta name="twitter:description" content="${escapeAttribute(metadata.description)}" />
    <meta name="twitter:image" content="${socialImageUrl}" />
    <meta name="twitter:image:alt" content="${escapeAttribute(metadata.imageAlt)}" />
    <!-- oma-social-metadata:end -->`;
  return index
    .replace(/<title>.*?<\/title>/su, `<title>${metadata.title}</title>`)
    .replace(
      /<meta\s+name="description"\s+content="[^"]*"\s*\/?>/su,
      `<meta name="description" content="${escapeAttribute(metadata.description)}" />`,
    )
    .replace(/\s*<!-- oma-social-metadata:start -->.*?<!-- oma-social-metadata:end -->/su, '')
    .replace('</head>', `${block}\n  </head>`);
}

for (const locale of locales) {
  const indexPath = resolve(localizedOutput, locale, 'index.html');
  const index = await readFile(indexPath, 'utf8');
  if (index.includes('data-beasties-media=') || /<link[^>]+media="print"/u.test(index)) {
    throw new Error(
      `${locale} production shell defers its main stylesheet through inline JavaScript; ` +
        'this is incompatible with the production script-src policy.',
    );
  }
  if (!nativeBuild) {
    const localizedIndex = withPublicMetadata(index, locale, 'site');
    await writeFile(indexPath, localizedIndex);
    for (const page of ['catalogue']) {
      const directory = resolve(localizedOutput, locale, page);
      await mkdir(directory, { recursive: true });
      await writeFile(resolve(directory, 'index.html'), withPublicMetadata(index, locale, page));
    }
    // Never serve the home canonical on a detail or private URL. Only the public
    // route shell is processed with SSI, and nginx provides the validated path.
    const shell = index
      .replace(/<title>.*?<\/title>/su, '')
      .replace(/<meta\s+name="description"\s+content="[^"]*"\s*\/?>/su, '')
      .replace(/\s*<!-- oma-social-metadata:start -->.*?<!-- oma-social-metadata:end -->/su, '');
    const hidden = `<title>${escapeAttribute(publicSiteMetadata[locale].site.title)}</title><meta name="robots" content="noindex" />`;
    const include =
      '<!--# block name="unavailable" -->' +
      hidden +
      '<!--# endblock -->' +
      '<!--# include virtual="/api/v1/seo/head$seo_page" stub="unavailable" -->';
    for (const [file, head] of [
      ['seo.html', include],
      ['private.html', hidden],
    ]) {
      await writeFile(
        resolve(localizedOutput, locale, file),
        shell.replace('</head>', head + '</head>'),
      );
    }
    // Angular generates ngsw.json before this metadata pass. Regenerate it so
    // the crawler-visible index remains a valid, cacheable offline shell.
    await execFileAsync(
      process.execPath,
      [
        resolve(projectDirectory, 'node_modules/@angular/service-worker/ngsw-config.js'),
        relative(projectDirectory, resolve(localizedOutput, locale)),
        'ngsw-config.json',
        `/${locale}/`,
      ],
      { cwd: projectDirectory },
    );
  }
}

await mkdir(dirname(output), { recursive: true });
await copyFile(resolve(toolsDirectory, 'locale-root.html'), output);
await copyFile(
  resolve(toolsDirectory, 'locale-root.js'),
  resolve(localizedOutput, 'locale-root.js'),
);
if (!nativeBuild) {
  for (const asset of ['favicon.ico', 'robots.txt', 'sitemap.xml']) {
    await copyFile(resolve(projectDirectory, 'public', asset), resolve(localizedOutput, asset));
  }
  const brandDirectory = resolve(localizedOutput, 'brand');
  await mkdir(brandDirectory, { recursive: true });
  await copyFile(
    resolve(projectDirectory, 'public/brand/oma-verstas-social-preview.png'),
    resolve(brandDirectory, 'oma-verstas-social-preview.png'),
  );
}
