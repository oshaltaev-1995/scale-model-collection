# Isolated local administration preview

The optional local review API at `http://127.0.0.1:18139` uses the dedicated
`smc_account_ui_visual_test` database on port 55439 and its existing automation Garage
bucket. It is not the manual development database or the production backend.

When `SMC_ISOLATED_ACCOUNT_PROXY_TARGET=http://127.0.0.1:18139` is configured, the
loopback frontend sends both public Catalogue reads and Catalogue authoring, media,
logo and `/admin` requests to that API. Authentication, CSRF, Owner/Admin checks,
optimistic locking, upload signing and publication remain the real backend operations.
The ordinary review account stays separate from the synthetic administrator.

The local fixture helpers and credentials are ignored under `work/admin-ui-20261212/`.
Credentials are mode 0600; never copy them, session cookies, signed URLs or storage
capabilities into evidence or a public snapshot. The existing ordinary account's
credentials remain in their original ignored account-preview directory.

## Metadata and images

The fixture contains all 4,057 published base UUIDs from an anonymous, fixed-origin
public API snapshot, their RU/EN names, manufacturers, series, brands and scale.
Existing rows are retained. The known NAP canonical identity and the 54 published
Saratov group memberships are preserved so the backend's real navigation predicates
continue to work. This is a local metadata seed, not a backup or a production import:
source-review history and historical media approvals are not fabricated.

Original published artwork is a read-only visual fallback fetched through the anonymous
public bridge. Local metadata always comes from the isolated database. A local image
publication or revocation suppresses that fallback, and image-significant changes to a
seed record also suppress its old artwork. A new approved local upload takes precedence.
Local logo history similarly prevents an explicitly disabled logo from reappearing via
fallback. No authenticated headers are sent to the public bridge.

Five factory production listings present only in the reviewed navigation preview are not
invented as approved SourceRecords in this database. Consequently its factory section
currently contains 76 distinct base items and 10 nonempty manufacturers, compared with
81 and 11 in the anonymous presentation bridge. The global base total remains 4,057.
Importing those five reviewed source relationships is a separate task.

## Private storage and CSP

The ignored ASGI adapter exchanges only exact backend-issued Garage URLs for short-lived,
opaque, method-bound same-origin capabilities. It accepts the fixed test bucket and
Catalogue logo/media prefixes only. Upload policies and signatures still bind the real
quarantine object; the real worker processes it and the real Quick Publish workflow
performs approval, selection, suitability and publication. The relay forwards no incoming
cookies, authorization or origin, follows no redirects and bounds bodies and token counts.
Production CSP is unchanged. Existing `/api/v1/preview/media/` and `/preview/logos/` assets
continue through the anonymous bridge.

## Local validation and restart

Run from the repository root, with the existing isolated services already available:

```sh
python3 work/admin-ui-20261212/launch_admin_visual.py
python3 work/admin-ui-20261212/launch_frontend.py
PYTHONPATH=backend/src:work/admin-ui-20261212 backend/.venv/bin/python -m unittest work/admin-ui-20261212/test_admin_visual_app.py -v
node --test frontend/tools/isolated-account-proxy.test.mjs
```

The launchers verify the exact loopback process and target before restarting it. They do
not reset the database or existing account sessions. Do not rerun an account bootstrap or
recapture `baseline-image-facts.json` after editing seeded records.

`verify_admin_visual.py` exercises synthetic-only create/edit/refetch, a draft logo upload,
real media processing and publication, then archives only its QA records. `verify_proxy.py`
checks the same-origin frontend proxy, real Admin endpoints and issued storage reads.
These scripts create local audit history; they are not production smoke tests. Their
privacy-safe receipts are `http-qa.json`, `proxy-http-qa.json` and
`isolated-local-admin-validation.json` in the ignored fixture directory.
