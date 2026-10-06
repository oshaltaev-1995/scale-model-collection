# P7.7 — Production object storage

Research and offline verification: 2026-09-19 (Europe/Helsinki). P7.7 selects a **future
production target**, not an active service. No external provider account, production bucket,
production credential, or paid resource was created. Disposable local test state is separate.
P7.8 transactional email and P7.13 independent backup remain untouched.

## Roadmap authority and reconciliation

The [master roadmap](PLATFORM_MASTER_ROADMAP.md) says exactly:

> P7.7 — Production object storage
>
> Choose S3-compatible provider/geography.
>
> Configure:
>
> - private buckets;
> - lifecycle/versioning/protection;
> - CORS narrowly;
> - presigned URLs;
> - retention/purge behaviour;
> - backup/protection expectations.
>
> Validate HEIC/image pipeline against real storage.

| Requirement | Starting state | P7.7 result |
| --- | --- | --- |
| Provider/geography | Missing; P7.1 deliberately left external provider open | Yandex Object Storage, Russia (`ru-central1`) selected for future activation |
| Provider-neutral adapter and private keys | Complete | Preserved; no product-service vendor calls |
| Production endpoint/bucket/credentials | Partial environment contract; no real values | Explicit acceptance/activation contract, no live values |
| Presigned grants, image quarantine, deletion | Complete/partial tests | Existing behavior retained; real-S3 HEIC/security coverage added |
| Bucket CORS/protection/lifecycle | Local management only; production deferred | Narrow policy and retention decisions specified; provider application deferred |
| Independent object backup | Missing by design | Required handoff to P7.13; no false backup claim |

The selected provider's compatibility has **not** been asserted through its live endpoint. The
offline proof uses a real, disposable Garage 2.3 S3 server with Signature V4 and production
`S3ObjectStorage` adapter code, not a mock. A live-provider acceptance smoke remains an activation
gate when owner-authorized credentials exist.

## Provider/geography decision

P7.1/P7.2 approved private external S3-compatible bulk media but did not select a provider. The
owner's newer Russia/CIS-first and zero-spend-before-deployment constraints supersede the old
Finland-host planning assumption for *storage geography*, without changing the modular monolith or
provisioning a VPS. This is not a legal data-location determination.

| Candidate | Official evidence (accessed 2026-09-19) | Fit / limitation |
| --- | --- | --- |
| **Yandex Object Storage, Russia `ru-central1`** | [S3 API](https://yandex.cloud/en/docs/storage/s3/), [API methods](https://yandex.cloud/en/docs/storage/s3/api-ref/), [presigned POST forms](https://yandex.cloud/en/docs/storage/concepts/presigned-post-forms), [presigned URLs](https://yandex.cloud/en/docs/storage/concepts/pre-signed-urls), [lifecycle](https://yandex.cloud/en/docs/storage/concepts/lifecycles), [versioning](https://yandex.cloud/en/docs/storage/concepts/versioning), [bucket/CORS/privacy](https://yandex.cloud/en/docs/storage/concepts/bucket), [limits](https://yandex.cloud/en/docs/storage/concepts/limits), [pricing](https://yandex.cloud/en/docs/storage/pricing), [encryption](https://yandex.cloud/en/docs/storage/concepts/encryption) | SigV4, path-style, scoped presigning, private buckets, lifecycle/versioning/CORS; single-request upload limit exceeds app's 20 MiB. Standard storage has published monthly free usage allowances, but a billing account may still be required and usage beyond allowances is metered. KMS encryption is a separately billed/configured capability, not assumed active. |
| **Selectel S3, Russia** | [S3 API matrix](https://docs.selectel.ru/en/api/object-storage-s3/), [CORS](https://docs.selectel.ru/en/s3/buckets/cors/), [service/payment](https://docs.selectel.ru/en/s3/about/payment/) | Private/SigV4/presigned/versioned storage is plausible. Its S3 API matrix does not expose Bucket Lifecycle or Bucket Encryption, and its CORS documentation requires virtual-host addressing; these increase activation-specific work against today's path-style adapter. Pay-as-you-go balance activation is not justified now. |
| **Self-hosted Garage on an application host** | [Garage documentation](https://garagehq.deuxfleurs.fr/documentation/) and repository-local `compose.yaml`/`infra/garage.toml` | Proven S3 test target but same-host disk/failure domain, operations/upgrades, capacity and independent-backup burden. Nominal software cost does not remove those costs. Not selected for production. |

Yandex documents Standard-class copies across [three availability zones](https://yandex.cloud/en/docs/storage/concepts/storage-class), but this is provider durability rather than an independent backup. Its published billing includes stored bytes, operations and outgoing traffic; the 20-MiB app cap avoids multipart for normal media though the provider supports it. Selectel documents a Russia multi-zone `ru-6` pool, [metered egress/requests](https://docs.selectel.ru/en/s3/about/payment/), and service interruption/data-loss conditions on exhausted balance; those are relevant small-project operational costs, not merely a price difference. Its exact object-size/encryption-at-rest policy was not established sufficiently from the reviewed official S3 API matrix and must be rechecked if chosen as fallback. Self-hosting offers no provider-operated availability or at-rest encryption guarantee. No numeric SLA or legal compliance is inferred from geography or marketing claims.

**Decision:** select Yandex Object Storage in Russia, region `ru-central1`, as the target for
later owner-authorized activation. The active production provider is **NONE**. No billable service
was opened. Official prices, allowances, feature support and terms are point-in-time; recheck at
activation. If live-provider S3 contract or owner/provider terms fail, reopen selection rather
than coupling domain code to Yandex. The standard class and private bucket are the initial target;
other storage classes are not assumed equivalent for immediate media retrieval.

## Application and bucket contract

One dedicated production private bucket is sufficient. Proposed bucket identity is an
environment-specific, globally unique non-secret name chosen at activation (e.g.
`omaverstas-production-media-<opaque-suffix>`); staging/test/local use **different buckets and
credentials**, not shared mutable prefixes. Production runtime identity and validation remain
P7.3's `SMC_ENVIRONMENT=production`. Existing `SMC_S3_ENDPOINT_URL`,
`SMC_S3_PUBLIC_ENDPOINT_URL`, `SMC_S3_REGION`, `SMC_S3_BUCKET`, `SMC_S3_ACCESS_KEY`, and
`SMC_S3_SECRET_KEY` are explicit environment inputs. For the selected target, the future endpoint
must be provider HTTPS, region `ru-central1`, and the existing SigV4 **path-style** adapter is the
candidate addressing mode; confirm both server and browser presigned flows live before activation.
`SMC_S3_MANAGE_BUCKET=false` in staging/production. Local Garage is not a production default.
TLS certificate verification remains the SDK default; no insecure redirect/verification override
exists. The endpoint comes from trusted operator configuration, never a user URL, preserving the
storage SSRF boundary. There is no application-defined cross-host redirect handler; activation
must confirm presigned calls resolve directly to the selected trusted provider host, without
redirecting signed credentials to a different host. P7.9 owns delivery and rotation of real keys;
no secret belongs in source, Compose, the Angular bundle, object metadata, logs or documentation.
P7.9 now supplies the scoped API/worker file-backed delivery and rotation contract; it has not
activated or provisioned real Yandex credentials. See
[P7.9](PLATFORM_P7_9_PRODUCTION_SECRETS.md).

Runtime credentials must be scoped to this bucket and the minimum exact object actions required by
backend/worker: PutObject, GetObject/HeadObject and DeleteObject. Current startup also calls
`HeadBucket`; [AWS-compatible authorization](https://docs.aws.amazon.com/cli/latest/reference/s3api/head-bucket.html)
may require `s3:ListBucket` on **this bucket** for that check, even though normal media and cleanup
never enumerate objects. Confirm the selected provider's precise permission at activation; do not
grant `ListAllMyBuckets` or account-wide administration. P7.11 may replace the startup check with
a narrower readiness probe if supported. Operators separately manage bucket creation, policy, CORS,
lifecycle and encryption. A browser receives only a method/key/time-scoped signed URL or POST
policy, never a permanent key.
The provider's default restricted access is reinforced by **no anonymous read, list, write or
delete**, no public ACL, no static-website bucket and no public Catalogue-original shortcut.

| Prefix/class | Retention authority | Protection value |
| --- | --- | --- |
| `quarantine/`, `catalogue-media/quarantine/` | 24-hour application expiry/late-recreation sweep; provider prefix expiry safety net no earlier than 48 hours after creation | Unvalidated, transient |
| `originals/` | Media/Item lifecycle and durable purge job; account flow is future work | Irreplaceable user input; independently protect in P7.13 |
| `derivatives/` | Bound to original; cleanup on delete, partial failure/retry | Regenerable from original, but publication must stay authorized |
| `catalogue-media/originals/` | P3.6 rights, moderation and source lifecycle; no blanket provider expiry | May be irreplaceable rights/provenance input |
| `catalogue-media/derivatives/` | P3.6 published-media lifecycle | Regenerable when source and rights survive |
| `imports/` | Existing 7-day import expiry job; provider safety-net prefix expiry after 8 days | Transient private source, not a backup |
| `exports/` | Existing 24-hour export expiry job; provider safety-net prefix expiry after 48 hours | Transient private archive, potentially containing originals |

Generated Catalogue illustrations/media remain under the approved Catalogue-media lifecycle;
committed/source provenance may make some reconstructible, but do not assume all are. Keys are
server-generated opaque IDs and prefixes, not client paths, emails, handles or filenames. Original
filename is presentation metadata only. No price, seller, private note, email or other private
domain metadata is copied to S3 object metadata. DB state and exact-key operations remain
authorization truth; bucket listing and key knowledge grant no application access.

## Browser grants, CORS, and image safety

Current upload grant is a 300-second **presigned POST** with exact quarantine key and
`content-length-range` (1..20 MiB); current read grant is a 60-second exact-key GET. The API
authorizes owner/publication state before issuing either. Finalize verifies the exact object HEAD
before enqueueing worker processing. The worker retrieves the bytes, decodes/validates MIME,
dimensions, pixels and size (not merely filename/Content-Type), retains the exact validated
original, creates three WebP derivatives, and marks ready only after durable writes. HEIC support
uses the existing Pillow/HEIF decoder. Derivatives strip EXIF/private camera metadata; object
ETag is *not* treated as a content SHA-256. Current 20-MiB media grants need no multipart direct
upload, but the existing SDK-managed `put_path` for larger portable exports can use multipart.
The offline contract exercises a >8-MiB `put_path`/`download_to_path` byte-for-byte round trip
and an explicitly aborted incomplete upload; production lifecycle additionally aborts stranded
multipart uploads after one day. Current botocore's optional response-checksum validation
disagreed with Garage's returned CRC header on this multipart read and raised
`FlexibleChecksumError` despite the stored bytes matching. The adapter now uses the SDK's
documented `response_checksum_validation="when_required"` compatibility mode; **request**
checksums remain enabled, and tests independently compare exact bytes. This is not permission to
trust an ETag as SHA-256; the portable-export domain retains its separately computed SHA-256.
Recheck selected-provider checksum behavior in the live acceptance smoke.
[AWS SDK data-integrity setting](https://docs.aws.amazon.com/sdkref/latest/guide/feature-dataintegrity.html)
documents this mode.

The production bucket CORS contract allows origins `https://omaverstas.com` and, in the **separate
staging bucket only**, `https://staging.omaverstas.com`; no wildcard. The currently used direct
browser method set is `POST`, `GET`, `HEAD`, no browser `DELETE`. Allow only `Content-Type` upload
header and expose `ETag` only if needed by the client. No cookies/credentialed CORS to object
storage. The reviewed, non-applied [production CORS](../infra/s3/production-cors.json) and
[temporary-prefix lifecycle](../infra/s3/production-lifecycle.json) S3 API payloads make that
activation contract concrete. Apply and read back the provider's actual configuration only at
activation; Nginx CORS is not a substitute. Local/test bucket management now uses the same narrow
method/header policy with its own test origin. P7.5
suppresses request query strings in edge access logs; backend/worker must likewise never log signed
grant URLs, Authorization headers or secrets. Private objects receive no public immutable cache
policy, and safe download names must not become response-header injection.

The private bucket also stores approved Catalogue derivatives, but P3.6 publication/rights checks
still control their grants. Catalogue originals remain non-public. Large object bytes continue
direct-to-storage after application grant; no new media proxy/CDN is introduced.

## Lifecycle, privacy deletion, protection

Application jobs are authoritative for domain-sensitive deletion: recoverable Item deletion keeps
media during the 30-day recovery window; final Item purge and explicit Media deletion enqueue
durable exact-key cleanup. Repeated deletes/absent objects are safe; provider errors are retryable
rather than declaring purge complete. The 24-hour expiry job also sweeps late-recreated quarantine
bytes. There is **no current account-permanent-deletion endpoint**. If one is introduced, it must
inventory and durably purge all owner media/import/export keys before/alongside relational deletion;
DB cascade alone cannot remove object bytes. Do not claim that unimplemented account flow is safe.
Provider prefix lifecycle is a **later activation safety net** for clearly temporary objects, not
an early purge of canonical originals. It must be applied and verified against the selected
provider before live uploads. Failed/partial derivative writes are reconciled by existing retry
and cleanup paths; no incomplete set is published.

**Initial versioning decision: OFF.** Yandex documents that enabled versioning retains old bytes
and delete markers, incurs storage cost and cannot simply be returned to its never-enabled state.
This conflicts with uncomplicated permanent privacy deletion unless an all-versions purge and
retention policy are added. Neither regular user media nor temporary exports use Object Lock/WORM.
No code relies on object versions. If versioning is later approved, P7.13/P7.16 must provide a
tested all-versions/delete-marker purge and privacy retention policy first. Versioning OFF means
no undelete protection; provider durability is **not** independent backup. P7.13A now includes
irreplaceable originals, relevant Catalogue originals, current derivatives and PostgreSQL in an
encrypted coherent set and proves isolated restore. Its Garage destination was explicitly only an
off-host simulation; independent repository activation remains required. Reproducible derivatives
can be lower backup priority only when their source survives. Provider KMS server-side encryption is
supported but has separate key/cost/restore
considerations; activation must explicitly choose and test it. Do not falsely claim encryption at
rest is active now; HTTPS transport is mandatory in production.

The current startup `HeadBucket` fails startup if storage is unavailable; a later outage causes
upload/read failures while already-running non-media paths may remain usable. DB state must not
falsely mark undurable bytes ready. P7.11 must explicitly decide whether storage availability is
readiness-critical. Jobs retain retry/dead-state semantics; no P7.10 queue redesign is made.
Operational checks to hand to P7.12: bucket object count/bytes by prefix, storage errors and worker retries/dead jobs,
provider capacity/billing, direct-grant failures, and independent external uptime signal. Do not
mix host-disk budget with external media bytes or claim provider availability is HA for the app.

## Offline verification and activation boundary

The disposable test run uses a distinct Compose project, PostgreSQL database ending `_test`, and
S3 bucket ending `-test`; `isolated_database_url()` and `isolated_s3_bucket()` fail closed on manual
targets. `backend/tests/integration/test_private_media.py` now proves against HTTP/SigV4 Garage:
anonymous list/read/write/delete denial, signed POST size/key scope, signed GET scope/method/expiry,
HEAD/get/download/upload/delete, multipart completion/abort and large-file exact-byte retrieval,
JPEG and synthetic HEIC API→presigned POST→worker→three WebP derivatives→authorized read→purge,
plus malformed HEIC and PNG-as-HEIC rejection. Existing unit
and integration suites cover cross-owner grants, Catalogue/private separation, upload expiry,
late-recreated quarantine, storage retry, media ordering, exports and worker lifecycle. Garage
confirms the application S3 subset, **not** all Yandex-specific semantics.
`backend/tests/unit/test_storage_policy.py` keeps the non-applied CORS/lifecycle payloads narrow
and validates their shape against the installed S3 SDK service model without network access.

To reproduce locally without touching manual data, use the test-isolation variables in
`compose.automation.yaml` with a unique `-p` Compose project, `_test` DB and `-test` bucket; run
`alembic upgrade head` on that DB, then `SMC_RUN_DATABASE_TESTS=1 SMC_RUN_S3_TESTS=1 uv run pytest
tests/integration/test_private_media.py -k real_s3` with those endpoint/database settings. CI
runs the same real-S3 tests against its isolated Garage service. Stop and remove **only the named
disposable project and its volumes** after verifying the exact target; never use `down -v` on the
ordinary development Compose project. Manual baseline at this package start: 9 private Media,
27 private derivatives, 260 CatalogueMedia, 750 Catalogue derivatives; PostgreSQL database
31,504,063 bytes. A read-only list of the manual Garage bucket measured 1,415 objects and
1,094,223,067 object bytes; this is an aggregate only, not a dump of private keys or content.

When the owner later authorizes activation: verify provider account and Russia region/terms/cost;
create a unique private production bucket; confirm anonymous flags/ACL/policy deny read/list/write;
create bucket-scoped runtime identity and separate operator rights; deliver/rotate keys via P7.9;
apply narrow production CORS, temporary-prefix lifecycle and versioning-OFF policy; decide/test
KMS/encryption and its restore implications; configure HTTPS endpoint/region/bucket with certificate
verification; run anonymous and signed POST/GET scope/expiry tests plus HEIC/ordinary/malformed
worker tests against a **dedicated test prefix**; test deletion/purge and provider outage; inspect
object count/bytes and billing visibility; then implement P7.13 independent off-host protection
before depending on production user uploads. Do not empty a bucket or modify unrelated objects as
part of a smoke test. No such activation occurred in P7.7.

## Closure verification

On 2026-09-19 the focused real-S3 suite passed 5/5 against the isolated Garage server, including
HEIC, ordinary/malformed images, signed grants, private access, the >8-MiB multipart round trip
and abort, and late-recreated quarantine cleanup. The final full backend run passed **531 tests**
with two pre-existing opt-in Mailpit skips. Ruff format/check, strict MyPy, S3 policy SDK-shape
tests, and `pip-audit` passed. Frontend Prettier, lint, 249 unit tests, 1,804/1,804 EN/RU message
parity, localized build, 108/108 Playwright cases (including established responsive/Axe coverage),
and production npm audit passed. Both Compose definitions, local Markdown links and diff whitespace
passed. One Alembic head and `alembic check` remained clean at `20261003_0040`.

An earlier full backend run had one unrelated notification-email retry test fail transiently; that
test passed in isolation and on two subsequent full runs without weakening it. A reused disposable
Garage instance later returned an invalid-signature 403 before test setup; its named synthetic
project/volumes were recreated, and the focused S3 contract passed repeatedly and in the final
full run. The cause of that aged test-instance anomaly was not established; CI uses a fresh test
server. No live Yandex endpoint was tested. Manual PostgreSQL/media and Garage counts/bytes matched
before and after; only the named disposable P7.7 test volumes were deleted.

No database migration, public bucket, credentials, provider account, CDN, new queue, monitoring
stack, email integration or P7.8 work belongs to this package. Alembic remains `20261003_0040`.

## C2 export-artifact delta

Account Data Export bundles remain private `exports/...` objects with 24-hour expiry and are
regenerable, not durable recovery media. P7.13 inventory still includes durable Collection/
Catalogue originals and derivatives. Restored bytes cannot bypass owner/status/storage-key/expiry
authorization, and cleanup clears expired keys.
