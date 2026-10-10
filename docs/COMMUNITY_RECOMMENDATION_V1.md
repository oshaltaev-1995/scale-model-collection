# Community Recommendation v1

**Status:** COMMUNITY-4 implementation complete; production capability remains OFF

**Schema:** `20261010_0049`

**Ranker:** `for-you-v1`

**Historical note:** COMMUNITY-5 supersedes live For You delivery with `for-you-v2`. This document
remains the authoritative V1 base-ranking and Interest Graph record; feedback, impressions,
diversity, exploration, retention, and V2 cursor behavior are defined in
[`COMMUNITY_RECOMMENDATION_V2.md`](COMMUNITY_RECOMMENDATION_V2.md).

This document defines the first personalized `For You / Для вас` feed. It applies the neutral
boundary accepted in
[`PRE_COMMUNITY_DOMAIN_NEUTRALITY_AUDIT.md`](PRE_COMMUNITY_DOMAIN_NEUTRALITY_AUDIT.md). It does
not add onboarding, learned ranking, embeddings, vector infrastructure, impressions, negative
feedback, or diversity/exploration learning.

## Normalized interest graph

`InterestTerm(namespace, kind, stable_key)` is the domain-neutral vocabulary. Its identity is
unique and independent of translated display text. `PostInterestTerm` assigns versioned derived
terms to a Post. `UserInterestSignal` retains one derived row per user, term, and evidence source,
including an evidence count, internal bounded strength, and profile version. All three tables are
rebuildable; user-owned Collection and Post data never depends on them.

Community core does not import Catalogue fields. The current
`ScaleModelInterestExtractorV1` adapter receives typed Catalogue context and emits only normalized
terms. The deliberately small v1 taxonomy is:

| Namespace | Kind | Stable key |
| --- | --- | --- |
| `scale-model` | `manufacturer` | Catalogue manufacturer UUID |
| `scale-model` | `series` | Catalogue series UUID |
| `scale-model` | `scale` | canonical scale such as `1:43` |
| `vehicle` | `marque` | Catalogue prototype-brand UUID |
| `vehicle` | `model` | marque-scoped normalized prototype model |

The adapter owns that domain knowledge. A future collectible domain supplies its own extractor and
namespace/kinds without changing the InterestTerm schema, candidate contract, or ranker.

Post extraction uses structured links only. A direct Catalogue link resolves to its current
canonical item. A CollectionItem or Collection link contributes Catalogue terms only while the
linked object is currently public, owned/active, not archived/deleted, and backed by an active
author/profile. Private physical fields and personal media are never read into the graph. A linked
Collection is capped at its 32 most represented Catalogue identities. Body NLP is absent.

## User interest evidence and cold start

The private profile is rebuilt from current source rows. Source provenance is retained rather than
collapsed in storage:

| Source | Base strength | Meaning |
| --- | ---: | --- |
| `collection` | 5 | current owned, Catalogue-linked CollectionItems |
| `saved_post` | 4 | explicit private save of a structured Post |
| `reaction` | 2 | positive appreciation |
| `comment` | 2 | current authored comment/reply, counted once per term occurrence |
| `authored_post` | 1 | own structured Posts, intentionally weak |

Repeated evidence grows as `base × (1 + log2(count))`, avoiding linear self-reinforcement.
For You excludes the viewer's own Posts. Follow is a candidate/social feature rather than a
content InterestTerm.

This makes the Collection the primary cold-start source. A collector with Catalogue-linked owned
Items receives meaningful affinity on the first For You read without prior engagement. A user
without Collection evidence can receive social and recent candidates. A new user with neither
interests nor follows still receives recent eligible public Posts.

Post terms are reconciled in the Post create/link-update/delete/moderation lifecycle and again for
the bounded candidate window before ranking, so linked-object privacy changes fail closed. User
signals are refreshed deterministically at each For You request. This avoids fragile dual writes
for save/reaction/comment/Collection removal while making those changes effective on the next
read. `python -m scale_model_collection.community_interest_cli rebuild --yes` provides the
privileged batchable backfill/reconciliation path, with bounded batch size and Post/User resume
IDs. Repeating a batch is safe.

## Candidate and eligibility pipeline

For You follows this fixed sequence:

1. refresh the viewer's derived profile;
2. retrieve bounded candidate IDs from interest affinity (96), followed authors (64), and recent
   public Posts (96);
3. merge source evidence and deduplicate by Post UUID;
4. enforce current eligibility;
5. enrich the bounded set with features in set-wise queries;
6. rank with `ForYouRankerV1`;
7. hydrate through the existing Community Post projector.

The recent source is not called trending. It keeps unlinked Posts and new authors discoverable.
Only `PUBLIC` Posts enter global For You; Following remains the authoritative place for eligible
`FOLLOWERS` content. Eligibility removes own Posts, logical/moderation deletes, erased or inactive
authors/profiles, content newer than the cursor snapshot, and either-direction blocks. A score can
never override eligibility.

## Ranker v1

The centralized feature vector is domain-neutral:

- summed normalized interest strength, capped before scoring;
- 14-day exponential freshness half-life;
- followed-author boolean;
- bounded reaction/comment evidence;
- bounded structured-term richness.

The weights are affinity `5.0`, freshness `2.0`, social `0.8`, popularity `0.45`, and structured
richness `0.25`. Popularity caps reactions at 20 and comments at 8, weights a comment as 1.5 units,
then applies logarithmic saturation. It cannot overpower strong collector relevance. Older highly
relevant content remains eligible because freshness decays continuously rather than imposing a
hard cutoff. The ordering is deterministic for equal inputs: internal score descending, Post time
descending, UUID ascending. Scores and features never leave the backend.

The offline fixture harness proves collection-only cold start, marque/scale relevance, freshness,
bounded popularity, social contribution without social dominance, eligibility rejection, sparse
recent fallback, deterministic versioning, and cross-source deduplication.

## API and ranked pagination

`GET /api/v1/community/feed/for-you` is authenticated and returns the existing envelope:

```json
{"source":"for_you","items":[],"next_cursor":null}
```

It reuses the existing Post DTO. No term, feature, candidate source, explanation, or score is
returned.

The opaque ranked cursor is HMAC-authenticated with the existing server signing secret and bound
to the viewer. It contains only cursor format version, ranker version, a frozen UTC `as_of`, and
already delivered Post UUIDs. The signature rejects tampering. The frozen time gives stable
freshness and excludes newly created Posts during pagination; delivered identities prevent normal
cross-page duplicates. Current privacy/lifecycle is still rechecked on every page, so removals can
shorten a page. Cursor history is capped at 256 IDs. This bounded Closed Alpha design avoids
persistent feed materialization and deliberately does not promise an unbounded archive.

## Query and performance evidence

Candidate work is capped before ranking and all feature/hydration queries use sets. The synthetic
integration harness compares one recent candidate with a 96-Post candidate corpus and asserts that
SQL statement count does not grow per Post. On the isolated automation stack used for closure,
both cases used 30 statements; the cold one-Post request took 259.30 ms and the warm 96-candidate
request took 37.15 ms. An `EXPLAIN (ANALYZE, BUFFERS)` on the same 96-Post fixture reported 0.278 ms
for bounded recent retrieval and 0.096 ms for the empty affinity aggregation. PostgreSQL correctly
chose a tiny sequential scan for the 96-row/empty fixture and indexed primary-key joins for author
and profile; the plan never ranked beyond the bounded candidate set. This is Closed Alpha evidence,
not an internet-scale claim. It proves no obvious N+1 and no rank-all-Posts path, so Redis or
distributed ranking infrastructure is not required for v1.

The migration adds term/post and user/term indexes for the two candidate directions. Indexes are
limited to measured retrieval needs; source tables and Catalogue schema are unchanged.

## Privacy, export, and erasure

Interest profiles are private derived personal data. No public/profile API exposes them and normal
logs do not print them. Account Data Export 1.2 originally added source-attributed term identities,
evidence counts, and profile version under `community.recommendation_profile`; it deliberately
omits internal strength and ranker scores. User erasure cascades all `UserInterestSignal` rows.
Shared normalized term identities may remain only while referenced by other derived rows; they do
not identify a user by themselves.

`SMC_COMMUNITY_NETWORK_ENABLED=false` remains the fail-closed production state. The endpoint and
frontend entry remain gated by the existing Community flag. Messaging/Exchange remains
independently false.

## Frontend and future seams

Community home defaults to `For You`, with `Following` and the smaller chronological `Latest`
fallback still available. It uses the shared Post card and ordinary loading, empty, error,
pagination, interaction, responsive, localization, and accessibility behavior. The UI never shows
ranking explanations, scores, percentages, source labels, or algorithm language.

COMMUNITY-5 now attaches accurate telemetry only after the renderer confirms meaningful card
visibility and adds explicit feedback, fatigue, diversity, and bounded exploration. See
[`COMMUNITY_RECOMMENDATION_V2.md`](COMMUNITY_RECOMMENDATION_V2.md). Fine-grained dwell, learned
ranking, embeddings, vector storage, trending, groups, AI moderation, and onboarding remain
deferred.
