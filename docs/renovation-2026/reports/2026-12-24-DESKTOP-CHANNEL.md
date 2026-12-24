# Offline catalogue channel v1 · 0.3.0

This is a local candidate. It does not activate a production endpoint. Updating the program from 0.2.x is required once. The channel transports public data only. It cannot change the application, subscription, database schema, collections or photos.

## Publication

On the authorised publisher set OMA_CATALOGUE_CHANNEL to the absolute directory served as /desktop-catalogue/v1/ on https://omaverstas.com. Set OMA_CATALOGUE_SIGNING_KEY to an absolute path outside any web root. Keep the P-256 private key with restricted permissions and an encrypted offline backup. Only the public key belongs in clients. Use Node 24, the installed backend environment, a read-only database role and read access to public catalogue media. Use the same publication settings as the public API.

Run `bash backend/scripts/refresh_desktop_catalogue.sh` after completed catalogue and media batches or periodically from a single job. On exit failure alert and retry. Never publish from partial preview storage. A stale .publishing lock after a killed job may be removed after checking the worker is gone. Keep staging files outside the served tree. The snapshot is consistent across RU and EN. The publisher checks coverage against the reviewed baseline and last release. Intentional reductions require review. Existing signed releases with unchanged document hashes are left alone.

Serve latest.json with Cache-Control no-store and the SHA-256 files as immutable over HTTPS. Allow GET without cookies with Access-Control-Allow-Origin * for public files, including WebView origins. Do not serve dotfiles, directory listings or temporary files. Retain prior content for in-flight downloads. Replace the signed pointer last. When correcting a bad release, publish a corrected snapshot with a higher serial. Changing the verification key or format needs a compatible app update.

## Client checks

Storage & backups → Offline catalogue. A manual check contacts only the catalogue endpoint. Confirmation downloads both language indexes and missing assets, validates hashes, image decoding and model links, then switches the active edition transactionally. Restart to use the new catalogue. Interrupted downloads reuse verified files. If loading fails the previous signed edition or original bundle is used. Reset returns to the included snapshot. The catalogue cache has a separate IndexedDB database.

In local Chromium and WebKit rehearsals, intercept the public endpoint with an isolated channel. Exercise unchanged, bad signature, corrupt asset, retry, relaunch offline, reset, and compare the personal collection before and after. Separately test an incomplete backend snapshot and unchanged export against a known pointer. Do not put keys, access URLs or data directories in source control.
