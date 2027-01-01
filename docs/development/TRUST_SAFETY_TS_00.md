# Trust & Safety 1.0 · TS-00 · Baseline

Reference date 2027-01-01. Source revision `c90f8a9d566108f683b06ecc0ba2b5f032e5d547`.
This snapshot records existing behaviour. It changes no product code, migrations,
permissions, release configuration, provider or data retention period.

## Scope and ownership

Ownership below identifies the code responsible for a surface. It does not assign
a human reviewer. Paths are relative to [the application](../../backend/src/scale_model_collection/)
and [Angular](../../frontend/src/app/).

| Boundary | Backend entry points | Client area |
| --- | --- | --- |
| Identity and preferences | `api/account_settings.py`, `api/public_profiles.py`, `api/privacy.py` | `account/`, `profile/`, `privacy/` |
| Personal text, photos, data portability | `api/collections.py`, `api/media.py`, `api/transfers.py`, `api/native_sync.py` | `shelf/`, `transfers/`, `core/` |
| Shared views and exchange | `api/public_collection_views.py`, `api/share_links.py`, `api/exchange_offers.py` | `public-collections/`, `share/` |
| Posts, discussions and distribution | `api/community_posts.py`, `api/community_interactions.py`, `api/comments.py`, `api/community_feeds.py` | `community/`, `feed/`, `notifications/` |
| Conversations and contact preferences | `api/direct_messaging.py`, `messaging.py` | `messages/`, `privacy/` |
| Reports and review | `api/moderation.py`, `api/community_moderation.py`, `api/moderation_appeals.py` | `moderation/`, `ui/` |
| Catalogue contributions and editorial assets | `api/catalogue_contributions.py`, `api/catalogue_media.py` | `catalogue/` |
| Background lifecycle | `worker.py`, `jobs.py`, `account_data_export.py`, `account_erasure.py` | Account and export status |

The [domain](../DOMAIN_MODEL.md), [architecture](../ARCHITECTURE.md),
[security](../SECURITY.md) and [operational](../DEPLOYMENT.md) contracts remain in force.
The owner review copy holds the source inventory, evidence and open decisions.

## Repeatable check

Use a clean checkout with the locked development dependencies already installed.
Run from `backend/` with no `.env` file and no inherited `SMC_*` environment variables.

```sh
.venv/bin/python -B -m pytest -p no:cacheprovider -q tests/unit/test_ts00_baseline.py tests/unit/test_feature_gate.py tests/unit/test_config.py
```

The [eight new cases](../../backend/tests/unit/test_ts00_baseline.py) exercise the
existing public capability response and configuration validation in process.
They use synthetic settings, a stub database and an unavailable object store.
The focused run passed 96 cases including earlier tests. This run overlaps the baseline.

The original snapshot was checked with Python 3.14.0, PostgreSQL 18.6, Garage 2.3.0,
Node 24.19.0 and Angular 22.2.1. The selected suites passed 296 backend unit,
308 backend integration and 260 Angular tests. One more integration test requires
the separate Compose Mailpit runner and was skipped. The database and bucket were
disposable automation resources. The migration chain applied to an empty test database
and Alembic reported no additional operations.

These are functional regression checks. They do not measure classification accuracy,
establish legal compliance or approve rollout. Further work requires owner review.
