# Community Network final acceptance

**Package:** COMMUNITY-7

**Schema:** `20261010_0051`

**Runtime state:** `SMC_COMMUNITY_NETWORK_ENABLED=false`; `SMC_MESSAGING_EXCHANGE_ENABLED=false`

This document closes implementation acceptance for the Community Network. It does not authorize
production deployment, Closed Alpha activation, or either runtime feature gate.

## Trust and abuse pipeline

Authorship mutations follow one explicit sequence:

1. typed request/body/link validation;
2. the existing per-user serialized velocity and posting-restriction checks;
3. deterministic, domain-neutral submission assessment;
4. optional provider-neutral assessment;
5. `allow`, `review`, or `reject_obvious_spam`;
6. normal Post/comment persistence and existing privacy projection.

`community_trust.py` normalizes Unicode with NFKC, case-folding, and whitespace collapsing. Its
SHA-256 fingerprint is an ephemeral comparison/test value: no second plaintext body, fingerprint,
or content profile is persisted or logged. The baseline rejects an exact recent duplicate, an
unsafe `javascript:`, `vbscript:` or HTML data scheme, and excessive link floods. Lower-confidence
signals—bounded link density, punctuation-only low-information content, several highly similar
recent unlinked submissions, and five create/delete cycles in ten minutes—create an automated
review record but do not hide the content or penalize the account.

Similarity checks are author-local. Comments are additionally scoped to the same Post, and Posts
with typed collectible links are exempt from the textual similarity signal. Several releases from
one series, repeated manufacturer/scale vocabulary, and the same short appreciation on different
Posts therefore remain normal collector behavior. Cross-account similarity is deliberately not
used: without stronger evidence it would create false positives and unnecessary relationship
profiling.

The collector receives only a neutral rejection message. Logs contain event name, content kind,
and bounded rule category, never body, comment, interest profile, fingerprint, or secret.

## Automated moderation boundary

`ModerationAssessmentProvider` is a narrow optional interface. A provider may return only `allow`
or `review`; it cannot remove content, alter reach, sanction an account, or create a permanent ban.
Provider failure falls back to the deterministic decision and does not make an otherwise valid
submission unavailable. No provider is configured and no external AI dependency was added.

Migration 0051 marks every Community report as `user_report` or `automated`, stores one bounded
automated rule, prevents an automated record from carrying a reporter identity, and permits only
one open automated signal per target. The moderator queue shows the source and a human-readable
signal. It never shows recommendation preferences, interests, unrelated account data, or a raw
classifier payload. `no_action` leaves published content untouched; `content_removed` uses the
existing destructive tombstone/evidence policy. Both decisions are auditable with target, actor
category, outcome, timestamp, and bounded source/rule metadata.

COMMUNITY-7 does **not** use quarantine or hidden reach reduction. Review content stays subject to
the same PUBLIC/FOLLOWERS audience rules and the same For You eligibility as any normal Post until
a moderator explicitly removes it. This avoids a shadow disciplinary state and keeps moderation,
recommendation feedback, and ranking relevance separate. There is no autonomous permanent ban.

## Rate-limit reconciliation

The established limits remain unchanged because adversarial and idempotency coverage did not show
a justified usability/security reason to alter them:

| Operation | Limit |
| --- | --- |
| Post create | 10 / 10 minutes; 50 / day |
| Post edit | 30 / 10 minutes |
| Reaction and save changes | 60 / 10 minutes each |
| Comment create | 20 / 10 minutes; 100 / day |
| Comment edit/delete | 30 / 10 minutes |
| Content report | 10 / 10 minutes; 50 / day |

Rate rows are serialized on the User. Idempotent reaction/save retries and duplicate reports are
not double-charged. A failed transaction does not leave a phantom charged event. Successful
deletions add separate derived delete-loop evidence but deletion itself is never blocked by that
signal. Report flooding remains covered by the existing report quota.

## URL and media safety

Post and comment text remains Angular-escaped plain text; it is not converted into clickable HTML,
so deceptive anchor labels and unsafe URL navigation are absent. The submission boundary rejects
explicit executable schemes and bounds link floods. If external auto-linking is added later, it
requires a separate allowlist plus `noopener`/`noreferrer` review.

Post media retains the existing private-quarantine pipeline: four-image maximum, byte/count/pixel
and dimension limits, decoded signature/type verification, animation and decompression-bomb
defence, metadata-free derivatives, no SVG acceptance, mediated short-lived reads, and idempotent
object cleanup. COMMUNITY-7 does not weaken or bypass it.

## Privacy, export, retention, and erasure

| Category | Account Data Export | Erasure / retention |
| --- | --- | --- |
| Posts and comments | owned text and lifecycle metadata | identity anonymized; accepted public/follower lifecycle preserved |
| Post media | owned export manifest where eligible | known objects deleted through the established job boundary |
| Reactions and saves | requester-owned rows | user FK cascade |
| Submitted reports | reason/outcome only | reporter identity removed; retained safety evidence follows its deadline |
| Moderation evidence | intentionally excluded | body/media purged after 90 days unless a legal/safety hold applies |
| Interest Graph | normalized source-attributed terms/counts, no weights | derived rows cascade and rebuild from surviving source data only |
| Post/author recommendation preferences | exact private choices | cascade |
| Impressions | bounded aggregate summary, never raw rows | raw rows cascade; otherwise 90-day purge |
| Automated review state | intentionally excluded internal safety record | author/profile identity disappears; evidence follows 90-day purge; bounded rule/outcome remains as an audit record |
| Blocks/follows | governed by their existing export contract | both directions removed by existing erasure FKs/service |

Automated rules are not public profile or recommendation data. The 90-day purge clears copied body
and media evidence; the minimal rule/source/outcome may remain with the moderation record just as a
user-report reason/outcome does. No forbidden identity or Item/media snapshot is added. The
external post-erasure journal remains a separate production gate and is not claimed here.

## Feature lifecycle

The acceptance cycle is `OFF → ON → create data → OFF → ON`. OFF returns neutral route/API
behavior and hides navigation while preserving the additive schema and rows. Ungated lifecycle
workers may still execute retention, erasure, media cleanup, and recovery work. Reactivation reads
the same valid content; no rebuild or destructive conversion is required. Production examples and
Compose validation continue to require both Community and Messaging/Exchange explicitly `false`.

## Browser, responsive, theme, and accessibility matrix

The automated matrix uses Playwright Chromium, Firefox, and WebKit. WebKit automation is not a
claim of testing physical Safari. Representative journeys cover authenticated/public entry,
For You, Following, Latest, Post detail/comments/reporting, recommendation feedback, Public
Profile, Light/Dark/System persistence and OS changes, and the mobile drawer. Android-class
Chromium and iPhone-class WebKit projects cover 390px-class interaction; the Community suite also
checks 320, 390, 768, 1440, and 1920px overflow.

Serious/critical Axe checks, semantic tabs and menus, keyboard-operable native buttons/selects,
visible focus, dialog labels, touch targets, color-independent state, reduced-motion CSS, and
Light/Dark contrast are part of the automated and DOM acceptance. Physical-device testing remains
a Closed Alpha operator step:

- iOS Safari: open/close drawer, scroll For You and comments, compose with the software keyboard,
  operate feedback/report dialogs, inspect galleries and sticky header, and switch
  System/Light/Dark;
- Android Chrome: repeat the same journey, verify back navigation, keyboard resize, overflow menu,
  touch targets and gallery scrolling;
- on both: verify no horizontal page scroll, focus returns after dialogs/menus, system appearance
  changes are reflected, images are not filtered, and long EN/RU text wraps.

## Performance and operations

Candidate queries remain bounded before ranking, hydration remains set-wise, ranked pagination is
signed and bounded, impression acknowledgement is idempotent, and retention purges use bounded
batches. The existing 1-versus-6 Latest projection and 1-versus-96 For You fixtures assert no
per-card query growth and a sub-2.5-second local automation ceiling for a 48-card response.
The final isolated run held at 33 SQL statements for both one and 96 For You candidates; observed
request times were 58.52 ms and 61.52 ms respectively on the local automation stack.
Community report queue loading resolves targets, profiles, and evidence in set-wise queries; 0051
adds only two partial uniqueness indexes required by the automated open-review deduplication and
race contract. The existing queue indexes remain sufficient. No Redis, broker, rank-all scan, or
speculative index set is needed
for expected Closed Alpha scale.

Operational signals reuse structured application logging and the existing durable ledgers/jobs:
neutral submission rejection category, rate-limit events, automated/open report queue count,
ranking request failures, background-job failures, and impression/evidence purge failures. Routine
logs contain no body, comment, interest profile, moderation evidence, signed token, or secret.

## Security and acceptance boundary

Community authorization continues to re-evaluate owner, audience, profile/account, linked-object
privacy, and bidirectional blocks. Foreign IDs do not establish ownership. Signed cursors and
impression tokens are viewer-bound; replay is idempotent. Moderator endpoints require the narrow
moderator capability plus unsafe-method CSRF/origin controls. Stored text is rendered as text, and
media never exposes provider keys or public bucket URLs.

The final black-box set maps to collector scenarios: Collection-backed For You cold start;
Following visibility; Post/photo/Catalogue discussion; FOLLOWERS privacy; reaction/save/comment and
export; reversible feedback; bidirectional blocking; bounded spam handling; moderator dismissal or
removal; privacy-safe erasure; feature-gate cycling; and dark mobile use. The detailed package test
run is the release evidence; this document does not convert any remaining infrastructure gate into
a Community pass.

The bounded legacy phone regression finished 16/20. Catalogue, Collection management and Public
Profile journeys passed. Four pre-existing mocked auth/Item Detail cases reproduced the documented
session-loss/502 transition instability while waiting for Item actions or restored description;
the Community acceptance matrix remained 40/40 and no COMMUNITY-7 path participates in those
failures. This remains test-hardening work, not a waived Community regression.

## Deferred and production prerequisites

Onboarding is the next product package. Groups, hashtags, trending, video, live streaming, polls,
learned ranking, embeddings, vector storage, semantic censorship, external moderation vendors and
new collectible domains remain out of scope.

Before public production or Closed Alpha, the separate external erasure journal, backend/worker
image CVE gate, domain/DNS/TLS, Brevo, VPS deployment/cutover, provider operations, production
smoke/rollback and explicit feature-gate activation must independently pass. COMMUNITY-7 neither
deploys nor waives them.
