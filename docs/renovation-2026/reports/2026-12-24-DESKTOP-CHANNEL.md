# Offline catalogue channel v1 · 0.3.1

This is a local candidate. It does not activate a production endpoint. Version 0.3.0 introduced catalogue updates but lacked the guide route. Install 0.3.1 once to open the guides. Later changes to guide text, box variants and images can ship through this channel. The channel transports public data only. It cannot change the application, subscription, database schema, collections or photos.

## Packaging

The installer and publisher both verify the raw backend export, then attach the bilingual packaging data from the same checkout as the web release. Use the reviewed revision of `frontend/src/app/catalogue/catalogue-packaging-*.ts` and `frontend/public/assets/saratov/packaging` on the publishing host. Run the refresh after changing either of them, including when there was no database change. Never point the exporter at a directory already prepared for the client.

Each item carries its own localised chapters. A variant stores the illustrated side and window side as v1 image references. A missing side is null. A chapter without artwork has an empty variants array. The installer stores each distinct file once across languages. Both documents and all images are covered by the signed release. The reader checks that both languages bind the same sides to the same models before switching editions.

## Local macOS rehearsal on 24 December 2026

- The full snapshot contains 4,813 models, 4,808 covers, 61 guides, 228 executions and 697 illustrated colours. The 135 named packaging views share 132 distinct images, bringing the inventory to 5,640 assets. The release includes the full snapshot for a first launch without a connection.
- An isolated Tauri application on Apple Silicon used the 23 December snapshot without packaging. The check and download buttons fetched the signed 24 December release from a loopback server. Only two language documents and 132 new images were requested after the manifest. The test application and its store were separate from the installed application.
- After stopping the server and quitting the test application, both locales read the saved release with network requests blocked for the test. The executable hash stayed unchanged. All 132 images decoded. The 408 guide retained generation selection on return, and both single-sided silver 2110 designs opened. The test collection, item and seven photo records retained the same checksum.
- Browser tests of the desktop build covered the 61 guide links, packaging options and return paths in each language. WebKit and Chromium also exercised rejection of a bad signature, cancellation, a damaged download, retry, offline reload, no-op update, missing cached image, recovery and reset.
- The standalone app was installed over 0.3.0 with a profile backup. Search, guide navigation, zoom, turning the box and return to the 408 model were verified in the installed app. Checksums of both local library stores matched the backup after launch. A separate round trip in both languages preserved the 408 generation, the 1985 festival edition and its green shade.
- For this low-space Mac build the local staging project compiled the existing Rust entry point and library together into the executable, omitting unused library outputs. The standard desktop web build and production bundle identifier were retained. No test hooks or loopback endpoint were included in the installed app.
- Public hosting, signing for distribution and testing on physical Windows hardware remain separate release checks.

## Publication

On the authorised publisher set OMA_CATALOGUE_CHANNEL to the absolute directory served as /desktop-catalogue/v1/ on https://omaverstas.com. Set OMA_CATALOGUE_SIGNING_KEY to an absolute path outside any web root. Keep the P-256 private key with restricted permissions and an encrypted offline backup. Only the public key belongs in clients. Use Node 24, the installed backend environment, a read-only database role and read access to public catalogue media. Use the same publication settings as the public API.

Run `bash backend/scripts/refresh_desktop_catalogue.sh` after completed catalogue and media batches or periodically from a single job. On exit failure alert and retry. Never publish from partial preview storage. A stale .publishing lock after a killed job may be removed after checking the worker is gone. Keep staging files outside the served tree. The snapshot is consistent across RU and EN. The publisher checks coverage against the reviewed baseline and last release. Intentional reductions require review. Existing signed releases with unchanged document hashes are left alone.

Serve latest.json with Cache-Control no-store and the SHA-256 files as immutable over HTTPS. Allow GET without cookies with Access-Control-Allow-Origin * for public files, including WebView origins. Do not serve dotfiles, directory listings or temporary files. Retain prior content for in-flight downloads. Replace the signed pointer last. When correcting a bad release, publish a corrected snapshot with a higher serial. Changing the verification key or format needs a compatible app update.

## Client checks

Storage & backups → Offline catalogue. A manual check contacts only the catalogue endpoint. Confirmation downloads both language indexes and missing assets, validates hashes, image decoding and model links, then switches the active edition transactionally. Restart to use the new catalogue. Interrupted downloads reuse verified files. If loading fails the previous signed edition or original bundle is used. Reset returns to the included snapshot. The catalogue cache has a separate IndexedDB database.

In local Chromium and WebKit rehearsals, intercept the public endpoint with an isolated channel. Exercise unchanged, bad signature, corrupt asset, retry, relaunch offline, reset, and compare the personal collection before and after. Separately test an incomplete backend snapshot and unchanged export against a known pointer. Do not put keys, access URLs or data directories in source control.
