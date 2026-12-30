import { spawn } from 'node:child_process';
import { createReadStream } from 'node:fs';
import { readFile, stat } from 'node:fs/promises';
import { createServer, request as httpRequest } from 'node:http';
import { dirname, extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  isolatedAccountTarget,
  originFormUrl,
  usesIsolatedAccountApi,
} from './isolated-account-proxy.mjs';

const toolsDirectory = dirname(fileURLToPath(import.meta.url));
const projectDirectory = resolve(toolsDirectory, '..');
const communityPreview = process.argv.includes('--community');
const outputDirectory = resolve(
  projectDirectory,
  communityPreview ? 'dist/community/browser' : 'dist/scale-model-collection/browser',
);
const host = process.env['SMC_LOCALIZED_HOST'] ?? (communityPreview ? '127.0.0.1' : '0.0.0.0');
const port = Number(process.env['SMC_LOCALIZED_PORT'] ?? (communityPreview ? '24324' : '4200'));
const watch = process.env['SMC_LOCALIZED_WATCH'] !== 'false';
const backend = new URL(process.env['SMC_BACKEND_PROXY_TARGET'] ?? 'http://localhost:8000');
const accountBackend = isolatedAccountTarget(process.env['SMC_ISOLATED_ACCOUNT_PROXY_TARGET']);
const disableServiceWorker =
  communityPreview || process.env['SMC_LOCALIZED_DISABLE_SERVICE_WORKER'] === 'true';
if (
  communityPreview &&
  (!['127.0.0.1', 'localhost'].includes(host) ||
    !['127.0.0.1', 'localhost', '[::1]'].includes(backend.hostname))
) {
  throw new Error('The local community preview requires a loopback frontend and API');
}
if (accountBackend && !['127.0.0.1', 'localhost'].includes(host)) {
  throw new Error('Isolated account review requires a loopback frontend host');
}
const rootDocument = resolve(toolsDirectory, 'locale-root.html');
const rootScript = resolve(toolsDirectory, 'locale-root.js');
const rootAssets = new Set(['/favicon.ico', '/robots.txt', '/sitemap.xml']);
const securityHeaders = await readFile(
  resolve(projectDirectory, '..', 'infra', 'proxy', 'security-headers.conf'),
  'utf8',
);
const contentSecurityPolicy = securityHeaders.match(
  /add_header Content-Security-Policy "([^"]+)" always;/u,
)?.[1];
if (!contentSecurityPolicy) {
  throw new Error('Production Content-Security-Policy header is missing or malformed.');
}
const mimeTypes = {
  '.css': 'text/css; charset=utf-8',
  '.html': 'text/html; charset=utf-8',
  '.ico': 'image/x-icon',
  '.jpg': 'image/jpeg',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.map': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.txt': 'text/plain; charset=utf-8',
  '.webmanifest': 'application/manifest+json; charset=utf-8',
  '.webp': 'image/webp',
  '.woff2': 'font/woff2',
  '.xml': 'application/xml; charset=utf-8',
};

function proxy(req, res) {
  const target = accountBackend && usesIsolatedAccountApi(req.url) ? accountBackend : backend;
  const upstream = httpRequest(
    originFormUrl(req.url ?? '/', target.origin),
    { method: req.method, headers: { ...req.headers, host: target.host } },
    (response) => {
      res.writeHead(response.statusCode ?? 502, response.headers);
      response.pipe(res);
    },
  );
  upstream.on('error', () => {
    if (!res.headersSent) res.writeHead(502, { 'content-type': 'text/plain; charset=utf-8' });
    res.end('Backend unavailable');
  });
  req.pipe(upstream);
}

async function existingFile(path) {
  try {
    return (await stat(path)).isFile();
  } catch {
    return false;
  }
}

function serveFile(res, path, { productionCsp = false } = {}) {
  res.writeHead(200, {
    'cache-control': 'no-store',
    'content-type': mimeTypes[extname(path)] ?? 'application/octet-stream',
    ...(productionCsp && extname(path) === '.html'
      ? { 'content-security-policy': contentSecurityPolicy }
      : {}),
  });
  createReadStream(path).pipe(res);
}

const server = createServer(async (req, res) => {
  let url;
  try {
    url = originFormUrl(req.url ?? '/', 'http://localhost');
  } catch {
    res.writeHead(400, { 'content-type': 'text/plain; charset=utf-8' });
    res.end('Invalid request path');
    return;
  }
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/health')) {
    proxy(req, res);
    return;
  }
  if (url.pathname === '/') {
    res.writeHead(200, {
      'cache-control': 'no-store',
      'content-security-policy': contentSecurityPolicy,
      'content-type': 'text/html; charset=utf-8',
    });
    res.end(await readFile(rootDocument));
    return;
  }
  if (url.pathname === '/locale-root.js') {
    serveFile(res, rootScript);
    return;
  }
  if (rootAssets.has(url.pathname)) {
    serveFile(res, resolve(projectDirectory, 'public', url.pathname.slice(1)));
    return;
  }
  if (url.pathname === '/en' || url.pathname === '/ru') {
    res.writeHead(308, { location: `${url.pathname}/${url.search}` });
    res.end();
    return;
  }
  const match = url.pathname.match(/^\/(en|ru)(?:\/(.*))?$/u);
  if (!match) {
    res.writeHead(302, { location: '/' });
    res.end();
    return;
  }
  const locale = match[1];
  const relative = decodeURIComponent(match[2] ?? '');
  if (disableServiceWorker && relative === 'ngsw.json') {
    res.writeHead(404, { 'cache-control': 'no-store' });
    res.end();
    return;
  }
  if (disableServiceWorker && relative === 'ngsw-worker.js') {
    // Angular's official recovery worker retires an older cached local application.
    serveFile(
      res,
      resolve(projectDirectory, 'node_modules/@angular/service-worker/safety-worker.js'),
    );
    return;
  }
  const localeDirectory = resolve(outputDirectory, locale);
  const requested = resolve(localeDirectory, relative || 'index.html');
  const requestedIndex = resolve(requested, 'index.html');
  const safe = requested === localeDirectory || requested.startsWith(`${localeDirectory}${sep}`);
  const candidate =
    safe && (await existingFile(requested))
      ? requested
      : safe && (await existingFile(requestedIndex))
        ? requestedIndex
        : resolve(localeDirectory, 'index.html');
  if (!(await existingFile(candidate))) {
    res.writeHead(503, { 'content-type': 'text/plain; charset=utf-8', 'retry-after': '1' });
    res.end('Localized frontend is building');
    return;
  }
  serveFile(res, candidate, { productionCsp: req.headers['x-smc-production-csp'] === '1' });
});

const angular = watch
  ? spawn(
      resolve(projectDirectory, 'node_modules/.bin/ng'),
      [
        'build',
        '--watch',
        '--configuration',
        communityPreview ? 'development,community' : 'development',
        '--localize',
        '--poll',
        '1000',
      ],
      { cwd: projectDirectory, env: process.env, stdio: 'inherit' },
    )
  : null;

angular?.on('exit', (code) => {
  if (code && code !== 0) process.exitCode = code;
  server.close();
});

server.listen(port, host, () => {
  console.log(`Localized frontend: http://${host}:${port}/en/ and /ru/`);
});

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => {
    angular?.kill(signal);
    server.close(() => process.exit(0));
  });
}
