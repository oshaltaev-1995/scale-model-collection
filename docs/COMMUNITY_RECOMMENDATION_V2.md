# Community Recommendation v2

**Status:** COMMUNITY-5 implementation complete; production capability remains OFF

**Schema:** `20261010_0050`

**Ranker:** `for-you-v2`

This document defines the private feedback loop, rendered impressions, fatigue, diversity, and
bounded exploration layered over the COMMUNITY-4 candidate and Interest Graph foundation. The
objective is collector value and useful discovery, not time-on-site or raw engagement.

## Impression semantics

An API response is delivery, not an impression. The For You response includes one signed,
viewer-bound, 24-hour delivery token per returned Post. The shared card reports that token only
after at least 50% of the card has remained inside the viewport for one continuous second. Leaving
the threshold cancels the timer. Each component reports once; the page deduplicates tokens and
batches up to 48 acknowledgements after a 600 ms collection window.

`POST /api/v1/community/feed/impressions` verifies the signature, viewer, ranker version, age,
position, and current For You eligibility before inserting. The unique `(viewer_user_id,
delivery_id)` constraint makes browser retries and replay idempotent. A delivery token cannot be
used to report a private, blocked, hidden, suppressed, removed, or unrelated Post. No impression
is written during candidate retrieval, ranking, API serialization, server-side rendering, or
prefetch.

`PostImpression` stores only viewer, Post, opaque delivery UUID, `for_you`, ranker version,
delivered position, and observation time. It stores no score, feature vector, InterestTerm list,
continuous scroll trace, or provider/browser fingerprint. This proves meaningful presentation,
not human attention.

Continuous dwell and fine-grained attention telemetry are deliberately absent. Detail and linked
object opens remain ordinary navigation, not covert behavioral events. A future reviewed package
may add a small categorical action only if it has a clear product and privacy purpose.

## Explicit feedback

The recommended-card overflow menu contains three recommendation actions:

- **Not interested / Не интересно** creates a reversible `not_interested` Post preference. The
  Post is excluded and its current normalized terms provide bounded negative evidence for 180
  days.
- **Hide post / Скрыть публикацию** creates a reversible durable `hide` preference. That exact
  Post no longer enters For You. It does not alter the Interest Graph.
- **Don't recommend this collector / Не рекомендовать этого коллекционера** creates a reversible
  author recommendation suppression tied to stable PublicProfile identity.

There is no separate “Show less like this” action because it would overlap with Not interested in
this first contract. Post feedback has one unique row per viewer/Post and can be safely repeated or
changed. Undo deletes the preference and reloads For You from the server.

Author suppression affects only For You. Following, direct profile access, posts reached by URL,
messages, and UserBlock are unchanged. Recommendation preference, Report, and Block remain
semantically and visually separate. Feedback does not create a report, moderation evidence,
notification, or policy signal, and aggregate hides never remove content automatically.

## Signal policy

COMMUNITY-4 positive evidence remains authoritative: Collection ownership is durable and
strongest; saves are strong explicit evidence; reactions and comments are bounded positive
evidence; authored content is weak. Follow remains a social candidate/rank feature. COMMUNITY-5
adds only these private signals:

| Signal | Effect | Lifetime |
| --- | --- | --- |
| rendered impression | repeat and author-fatigue evidence | 90-day storage |
| recent same-Post impression | excludes repeat recommendation | 7-day window |
| older retained impression | bounded score penalty | 30-day lookback |
| `not_interested` | exclude exact Post and bounded matching-term penalty | preference until undo; term influence 180 days |
| `hide` | exclude exact Post | until undo or Post deletion |
| author suppression | exclude author from For You | until undo or profile deletion |

One accidental Not interested action therefore does not permanently poison interests. It neither
deletes positive Interest Graph sources nor changes Collection data. Internal weights remain
versioned code, not collector settings or API fields.

## ForYouRankerV2 pipeline

The stages remain explicit:

1. retrieve bounded affinity (96), social (64), and recent (96) candidates;
2. merge and deduplicate Post identities;
3. enforce PUBLIC audience, lifecycle/profile/account, block, Post preference, author preference,
   and feature-gate eligibility;
4. set-wise enrich the bounded set with V1 features, normalized terms, negative-term overlap,
   impressions, and author impression counts;
5. compute the unchanged relevance-first V1 base score;
6. apply feedback and fatigue penalties;
7. exclude Posts observed within seven days;
8. greedily rerank for author and InterestTerm variety;
9. insert a bounded deterministic exploration candidate;
10. hydrate the common Post DTO, deliver signed tokens, and wait for client acknowledgement.

Negative overlap subtracts `0.9` per matching term capped at three. Retained Post impressions
subtract `0.25` each capped at four; author impressions subtract `0.1` each capped at six. These
penalties are bounded and cannot erase durable interests.

The diversity stage is domain-neutral. Each already selected Post from the same author adds a
`0.75` marginal penalty. Repeated normalized terms add an averaged `0.35` penalty, capped per term.
This favors relevant alternatives without hard public quotas or eliminating strong interests.

Exploration candidates are recent PUBLIC Posts produced only by the recent source, not affinity or
social retrieval. With at least six results, one deterministically seed-ordered candidate may move
to zero-based position 5; subsequent opportunities are 12 positions apart. Exploration is thus at
most roughly one item per twelve and never occupies the first position merely by being exploratory.
It runs only after all ordinary eligibility and preference filters.

`ForYouRankerV2.rank_with_trace` supplies aggregate developer-only stage counts: input, seen
suppression, diversity reorder, and exploration promotion. It contains no Post IDs, terms, scores,
or profile. The privileged `smc-community-recommendation inspect --user-id ...` command returns
only aggregate impression/feedback/suppression counts, including distinct Posts in the active seen
window. Normal logs contain only aggregate purge counts.

## Cursor and API

V2 cursors are HMAC-authenticated and viewer-bound. They freeze UTC `as_of`, ranker version,
already delivered IDs, and a UUID exploration seed. The same snapshot and seed produce the same
ordering across pages; delivered IDs prevent ordinary duplicates. Current safety and explicit
preferences are still rechecked, so a removal can shorten a later page. A V1 cursor fails with the
neutral invalid-cursor response rather than being reinterpreted.

The response remains the common Post envelope with one additive opaque map:

```json
{"source":"for_you","items":[],"next_cursor":null,"impression_tokens":{}}
```

No score, feature, term, candidate source, diversity decision, or exploration label is returned.
Latest and Following return an empty token map and retain chronological behavior.

## Retention, export, and erasure

Rendered impressions expire after 90 days. The normal worker maintenance loop deletes at most 500
expired rows per pass using the viewer/time retention index. Explicit preferences are not removed
by telemetry purge. The CLI offers the same bounded maintenance operation for controlled operator
reconciliation.

Account Data Export is version `1.3`. It includes exact user-controlled Post and author
recommendation preferences. High-volume impressions are summarized as retained count,
first/last observation time, retention length, and `raw_events_included=false`; exporting every
delivery row would disclose low-value transient behavior and inflate the private archive without
improving user control. No internal scores or feature vectors are exported.

All three tables are private and have viewer `ON DELETE CASCADE`; Post/profile deletion also clears
now-meaningless rows. Permanent account erasure therefore removes impressions and preferences
without leaving a recommendation profile. No public API, profile, analytics event, notification,
or normal log exposes them. Backup and isolated restore naturally include the additive PostgreSQL
tables; no storage-provider contract changes.

## Performance and deferred boundary

All impression, negative-term, and author-fatigue enrichment is set-wise over the bounded
candidate IDs and bounded 30/180-day lookbacks. No query is issued per candidate, no Posts table is
ranked in full, and no cache, broker, event warehouse, or recommendation service is introduced.
Closure performance evidence is recorded with the same one-versus-96-candidate harness used by
COMMUNITY-4. On the isolated PostgreSQL automation stack, both the one-candidate and 96-candidate
requests used 33 SQL statements; measured request times were 143.65 ms and 73.26 ms respectively.
The stable statement count is the acceptance evidence for set-wise enrichment rather than an
internet-scale latency claim. COMMUNITY-4's V1 reference was 30 statements in both cases (259.30
ms cold and 37.15 ms warm), so V2 adds three bounded query groups without candidate-count growth.

Learned ranking, ML, embeddings, semantic NLP, vector search, trending, sophisticated exploration,
fine-grained dwell, recommendation feedback beyond these controls, groups/clubs, AI moderation,
and onboarding remain deferred to COMMUNITY-6+ or later evidence-driven work. Community and
Messaging/Exchange remain explicitly OFF in production.
