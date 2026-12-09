# Local public catalogue preview

The redesign can be viewed against the current public production catalogue without importing
production data into any development database. The temporary development adapter is
`scripts/dev/catalogue_preview.py`. It listens only on `127.0.0.1:28100` and is intended for the
localized frontend at `http://127.0.0.1:24300/ru/` or `/en/`.

```sh
python3 scripts/dev/catalogue_preview.py --port 28100
SMC_LOCALIZED_HOST=127.0.0.1 SMC_LOCALIZED_PORT=24300 SMC_BACKEND_PROXY_TARGET=http://127.0.0.1:28100 npm --prefix frontend start
```

Use the existing localized build/watch workflow if the frontend is already running. The adapter
requires only Python's standard library. Stop it with Ctrl+C, or terminate its recorded PID when
started in the background. Restarting clears all media grants and cached image bytes.

For a lightweight review stand, build once with `npm --prefix frontend run build`, then start
the frontend with `SMC_LOCALIZED_WATCH=false` and the same host/port/proxy variables. This keeps
the ready RU/EN build available without an Angular watcher. Refresh the browser after rebuilding.

Every catalogue API request fetches current public data anonymously from `https://omaverstas.com`.
Language follows the frontend and public API contract: the normalized `X-OMA-Locale` header is
limited to `ru` or `en`, with English as the anonymous fallback. `Accept-Language` does not replace
this explicit bundle locale.
Only the explicit public catalogue lists, overview, and UUID detail routes are permitted. All write
methods and private/account routes are blocked; `/api/v1/auth/me` returns anonymous 401. Messaging
and community capabilities are disabled. Incoming cookies, authorization and other client headers
are never forwarded. No database or media bucket is opened or changed. This adapter cannot preview
login, saving favourites, personal collections, authoring, or the new backend's actual ranking.

The local `/api/v1/catalogue/discovery` response combines live public manufacturers and 12 curated
public item UUIDs. Its `selection` is always `curated`; it is an editorial preview, not measured
production favourites popularity. IDs are documented in the ignored research report
`work/mila-redesign-20261209/featured-models-research.json`. Optionally pass `--curated-research`
with that file to load its IDs explicitly.

Images and logos receive opaque local media paths, allowing the existing same-origin content
security policy. The adapter accepts image URLs only from its own public API responses, with the
exact production Yandex Storage host, bucket and catalogue derivative/logo prefixes. Remote
redirects are forbidden. Signed URLs remain in memory; they are neither logged nor written to disk.
Image bytes are cached in bounded process memory, and uncached grants older than 45 seconds refresh
from the public API before fetching. Upstream forbidden/expired grants trigger one refresh. No
persistent photo copies are created.

Security checks run without live services:

```sh
python3 -B -m unittest discover -s scripts/dev -p 'test_catalogue_preview.py' -v
```
