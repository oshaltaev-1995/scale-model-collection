# Platform P3.2b — Initial Catalogue Source Adapters / Factual Datasets

## Closure status

P3.2b is closed. Six bounded live adapters were verified against their actual sources in an
isolated automation database on 2026-09-01. Five complete, conflict-free batches were explicitly
approved and applied to the local development Catalogue. The official `Автолегенды СССР. Лучшее`
page remains an incomplete staged batch because 42 of 133 issue cards expose no textual model name.
This is a documented source limitation, not an ingestion-framework failure. P3.2 Catalogue
ingestion is therefore closed; P3.3 matching has not started.

The subsequent intentional P3.2c Saratov evidence extension is documented separately in
`PLATFORM_P3_2C_SARATOV_CATALOGUE.md`; it does not rewrite these six adapters or their 990 applied
Items. Its later isolated closure verification passed and P3.2c is closed; the development database
intentionally remains at the original 990 until the explicit incomplete Saratov source operation is
run.

P3.2b adds no migration. Alembic remains `20260831_0015`.

## Source decisions and observed data

| Source key | Adapter / parser | Selected source | Why selected | Live result |
| --- | --- | --- | --- | --- |
| `deagostini.autolegends-ussr` | `coleccionescheveres.autolegends-ussr` / `coleccionescheveres-autolegends-ussr-1` | [Colecciones Chéveres historical index](https://coleccionescheveres.blogspot.com/2018/11/cars-cccp143-ru.html) | The official legacy page exposes issue/date cards but omits many textual release names. This independent historical index exposes a source-declared completed numbered run plus separately labelled specials. | COMPLETE: 310 records: main 1–283 with no gaps and 27 specials. |
| `deagostini.car-in-service` | `rudic.car-in-service` / `rudic-car-in-service-1` | [Rudic completed issue index](https://hobby.rudic.ru/page/avtomobil-na-sluzhbe) | No sufficiently complete official textual schedule survived. This independent specialist page labels the Series completed and exposes the terminal issue in its heading plus a contiguous textual release list. | COMPLETE: 80 records, issues 1–80, no gaps. |
| `deagostini.autolegends-trucks` | `rudiecast.deagostini-schedules` / `rudiecast-schedules-1` | [Diecast43 schedule on Rudiecast](https://rudiecast.wordpress.com/2017/04/05/grafik-avtolegendy-diecast43/) | The structured historical table contains actual releases beyond the early planned total. | COMPLETE: 56 records, issues 1–56, no gaps. |
| `deagostini.new-era` | `coleccionescheveres.new-era` / `coleccionescheveres-new-era-1` | [Colecciones Chéveres release index](https://coleccionescheveres.blogspot.com/2021/09/autolegends-nueva-era-143-deagostini.html) | The official New Era schedule has issue cards whose names are frequently only in cover images. The independent structured table states the reduced actual total and supplies issue, model, and date. | COMPLETE: 39 records, issues 1–39, no gaps. |
| `deagostini.autolegends-best` | `deagostini.best-schedule` / `deagostini-best-schedule-1` | [Official DeAgostini schedule](https://cars.deagostini.ru/ussr-best-grafik) | The official source is preferred and retained even though its current textual representation is incomplete. | INCOMPLETE: 90 usable records in the 1–145 range; 55 numbering gaps; 42 nameless cards; one exact duplicate card collapsed with a warning. All 90 remain staged. |
| `nash-avtoprom.catalogue` | `modelcarsheritage.initial-catalogues` / `modelcarsheritage-initial-1` | [Model Cars Heritage catalogue](https://www.modelcarsheritage.ru/model/nash-avtoprom.php) | This independent specialist catalogue exposes the underlying article, factual designation, explicit scale, safe detail link, and deterministic pagination. Retailer-derived inventory prefixes are not invented or stripped. | COMPLETE: 505 article-identified records across all discovered pages; no duplicate article identity. |

### Meaning of the NAP source count (2026-11-17 reconciliation)

`COMPLETE: 505` above means coverage of the discovered Model Cars Heritage article-identified
source rows. It does not certify 505 distinct manufactured releases, nor that every source code is
a verified manufacturer SKU. The [NAP identity audit](renovation-2026/reports/2026-11-17-NAP-IDENTITY-AUDIT.md)
reconciles all 505 retained source observations, separates possible duplicates from demonstrated
configuration differences, and records current display-name corrections. No merge is justified by
matching titles or an executable merge preview alone. The original import counts and observations
below remain historical records.

The original, Service, Trucks, and New Era choices are independent historical factual lists, not
collection-management products. Model Cars Heritage is a specialist model catalogue. Direct
competitor catalogues—including collection-management/catalogue platforms such as Моя Коллекция or
Редкограф—are not ingestion authorities and were not scraped or reproduced. A competitor may be
used only for high-level discovery or gap cross-checking; competitor-only facts remain unresolved
until independently verified.

## Factual extraction and minimization

All five publication adapters emit `CatalogueManufacturer = DeAgostini`, the exact Series name,
textual issue identity, factual release/model display name, Series-level `1:43`, source URL, and an
exact date only when the schedule provides one. The original adapter retains punctuation and dates,
and gives specials independent keys such as `special:police:1`; it never collides them with
`main:1`. The Service schedule supplies names and issues but no exact dates, so dates remain null.
Trucks preserves factual body/use text in the release name. New Era supplies exact schedule dates.
Best supplies dates where present but remains incomplete.

The Наш Автопром adapter emits `CatalogueManufacturer = Наш Автопром`, the source article as text,
the source display designation, explicit `1:43`, and a contained detail URL. Article letters,
Cyrillic, punctuation, and leading zeroes are preserved. Issue and Series remain null. Brand,
prototype model, aliases, and colour are left unresolved unless the source exposes them as a
separate unambiguous fact; the adapter does not perform automotive NLP or pixel inference.

Adapters do not retain articles, magazine prose, descriptions, scans, photographs, scripts, CSS,
or marketing bodies. Saved fixtures contain only the minimum headings, rows, and factual text
needed to test extraction. No downloaded site archive, image, database dump, or generated Catalogue
data is committed.

## Completeness and deterministic snapshot rules

Completeness comes from source structure, never a planned historical count hard-coded into the
parser:

- the original and New Era parsers read the source-declared actual terminal count and require the
  observed ordinary issue identities to be contiguous to it;
- Service reads the terminal issue from the page heading and also requires the source's “Series
  completed” marker;
- Trucks parses the actual selected completed table without an early-50 assumption;
- Model Cars Heritage follows every discovered allowlisted pagination link, fails on any required
  page failure, and builds one ordered manifest;
- Best explicitly remains incomplete even when it yields usable rows.

The manifest stores ordered page URL plus base64 page bytes in canonical JSON. Its SHA-256 therefore
accounts for page identity, ordering, and content, but not request completion timing. Exact duplicate
Best cards are deterministically collapsed and reported; materially different duplicate identities
still fail the P3.2a batch boundary.

## Fetch and security boundary

`BoundedHttpFetcher` is deliberately source-specific rather than a crawler. It requires HTTPS,
exact hostname, port 443/default, an adapter-owned path allowlist, and no username, password, query,
or fragment. Redirect history and the final target are revalidated, with at most three redirects.
It accepts HTML/XHTML only, caps a page at 2 MiB, caps a manifest at 10 MiB and 30 pages, uses fixed
connect/read timeouts, a project User-Agent, sequential low-concurrency requests, and no retries,
cookies, credentials, browser execution, or remote scripts. Safe detail links remain under the
selected catalogue host/path; unsafe links fall back to the observed page URL. Network and parser
failures surface only stable sanitized ingestion codes. No collector API exposes fetch, raw payload,
review, apply, or provenance authority.

## Operator workflow

All CLI output is JSON. Mutation commands require a durable operator reference.

```bash
# 1. idempotently create/reconcile the six stable logical Sources
docker compose exec backend uv run smc-catalogue source-bootstrap --operator ops/initial-catalogue

# 2. list Sources and request one durable ingestion
docker compose exec backend uv run smc-catalogue source-list
docker compose exec backend uv run smc-catalogue ingestion-request SOURCE_UUID \
  --request-key p3.2b:SOURCE_KEY:RUN_ID --operator ops/initial-catalogue

# 3. let the normal worker process the batch, then inspect it
docker compose exec backend uv run smc-catalogue batch-summary BATCH_UUID
docker compose exec backend uv run smc-catalogue record-list --batch-id BATCH_UUID --status invalid

# 4. preview clean-create eligibility; this does not mutate review state
docker compose exec backend uv run smc-catalogue bulk-approve-clean-creates BATCH_UUID \
  --operator ops/initial-catalogue

# 5. explicitly approve only complete, issue-free create candidates
docker compose exec backend uv run smc-catalogue bulk-approve-clean-creates BATCH_UUID \
  --operator ops/initial-catalogue --yes

# 6. apply each approved record in its own transaction
docker compose exec backend uv run smc-catalogue apply-approved BATCH_UUID \
  --operator ops/initial-catalogue

# 7. verify terminal counts and individual provenance
docker compose exec backend uv run smc-catalogue batch-summary BATCH_UUID
docker compose exec backend uv run smc-catalogue record-show RECORD_UUID
```

Bootstrap preserves `source_key` and Source ID, safely reconciles name/type/adapter/base URL/locale,
reenables the built-in Source, and is a no-op on a second identical run. Clean-create bulk review
requires a complete snapshot, `needs_review`, proposed `create`, no target, no normalization issue,
and exact required manufacturer/name/scale plus Series/issue or article identity. Updates, links,
conflicts, invalid rows, and incomplete snapshots are excluded with reason counts. Approval stores
the candidate hash and `clean-create-v1` policy. `apply-approved` retains the P3.2a per-record
transaction, conflict visibility, and idempotent retry semantics.

On later runs, stable source-record keys and SourceLinks allow unchanged rows to remain unchanged,
new rows to stage as creates, and factual changes to stage for explicit update/link review. A missing
row is only an absence observation after a later complete batch; it never deletes canonical data.

## Initial live verification and development apply

The isolated preview found zero invalid records, duplicate external identities, Catalogue conflicts,
or missing required identity fields in the five complete Sources. Best reported its explicit warning
and was ineligible for bulk approval. The one-time development import then produced:

- 990 applied CatalogueItems and 990 SourceLinks;
- 485 DeAgostini records across four applied Series and 505 Наш Автопром records;
- all 990 applied records linked to canonical scale `1:43`;
- all 505 Наш Автопром items with textual article and null issue;
- zero duplicate `(Source, source_record_key)` identities and zero apply failures;
- 90 Best records still `needs_review`, with no Best CatalogueItem created;
- 161 pre-existing personal CollectionItems left untouched.

The original total of 310 includes 283 numbered releases plus 27 independently keyed specials.
Five distinct DeAgostini Source/Series namespaces are preserved even though only four are currently
applied; Best will create its own fifth Series only after a complete factual name source is available
and explicitly reviewed.

## Known limitations

- The Best official page does not currently expose textual names for 42 cards. Image OCR is outside
  the factual/content-minimization boundary. Its 90 usable rows remain staged and must not be bulk
  approved from this incomplete snapshot.
- Service has no exact release dates in the selected complete specialist index. Dates remain null;
  another independent Source may be registered later rather than silently synthesizing provenance.
- Series-level `1:43` is factual collection metadata for the five publication adapters; it is not
  inferred from each row.
- Source availability and layouts can change. Normal CI uses only minimal fixtures; explicit live
  verification is an operator action.
- This package does not match or link private CollectionItems. That remains P3.3.

## Reviewed NAP addition — 2026-11-18

The original 505 MCH source rows remain the historical import population, not
proof of 505 distinct factory-certified editions. The subsequent nine-pair
investigation established one distinct pair and eight unresolved bridges;
it did not justify any merge.

Following the Owner's explicit production-data authorization, 43 sufficiently
confirmed missing NAP editions were added through the existing reviewed
ingestion services. The public population became 548. Two of the 57 candidates
already existed; 12 specific identity/colour/code conflicts remain HOLD. The
original 505 UUIDs, factual fields, provenance and personal links were retained.
The separate archived synthetic UAT record is excluded from both public counts.

The new source is `nap.curated-expansion-20261118`, with immutable per-record
identity and explicit review of all 43 creates, including eight NULL articles.
The 35 recorded codes are source-observed, not declared factory certification.
Production UUIDs, source observations and the bounded no-deployment contract are
retained in [the NAP expansion package](renovation-2026/packages/NAP-expansion-pairs-next50-20261118.md)
and [its factual data](renovation-2026/data/NAP-expansion-20261118/production-created43.json).
