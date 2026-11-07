# R7G.3 — Commit-time authority and versioned-storage closeout

**Package date:** 2026-11-08

**Branch:** `codex/renovation-r7g3`

**Exact correction base / R7G.2 documentation SHA:**
`56d1e7127103a7b335d399868e41dbb3a7e2e41f`

**Inherited R7G.2 tested application:**
`dec5f842427d5f50a53c3591a269d9690006ee4e`

**Committed R7G.3 RED:**
`2c8b57b4c8cd96fc2f58de355af169a21cbcd0f4`

**Implementation:**
`403be669ab28fd23127a6153ae248608aec4ec38`

**Cumulative contract-registry correction / final tested source:**
`5effca2b8c86987e78d443a4f442f8a3e8a15c65`

**Schema:** amended unreleased sole head `20261103_0076`

**Status:** `R7G.3 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

## 1. Independent findings and bounded correction

Independent review accepted the authenticity of R7G.2 evidence but did not accept its
implementation. It reproduced four remaining defects:

1. authority could pass an immediate check, then commit after the exact issuing session or Owner
   authority had been invalidated by another transaction;
2. a literal S3 `VersionId="null"` was treated as immutable even though it is mutable in a bucket
   with suspended versioning;
3. resume revalidated only the selected subset rather than every subject retained in the original
   authority manifest; and
4. the deferred result-set invariant trusted a stored non-cancellation fingerprint and did not
   independently prove the exact background-job identity, kind and payload linkage.

R7G.3 corrects only those boundaries. It adds no participant UI, live provider/model/research
call, image generation, CatalogueMedia product decision, publication effect, pilot, release or
deployment.

## 2. Commit-linearized Owner authority

Every R7 recovery consumption uses one lock order: grant, exact issuing `Session`, then exact Owner
`User`. The application uses that order before it creates effects. PostgreSQL uses the same order
in the immediate grant seal and again in the deferred complete-result-set check.

The effective authority boundary revalidates with PostgreSQL `clock_timestamp()`:

- the exact session still exists, is not revoked and has not crossed idle or absolute expiry;
- the exact Owner still exists, is active, not deleted and still has the Owner role;
- the grant remains consumed, unexpired and exactly bound to its session, Owner and operation; and
- all durable authorization, event, result and background-job rows still form the one sealed set.

If consumption owns the locks first, a concurrent revocation waits and linearizes after the
authority transaction. If revocation/status/role change commits first, consumption fails closed.
Expiry that crosses while the transaction body is open is rejected by the deferred commit-time
check. The whole grant/result/event/background set rolls back; no partial rows survive.

## 3. Full immutable manifest versus selected effects

The full original authority manifest and the selected effect subset are different concepts:

- the full immutable manifest defines what the Owner authorized and what must still be safe;
- the strict selected-prior map determines which eligible successors may be created now.

Issue, consume and resume lock and revalidate every original-manifest subject, including completed
subjects that are deliberately absent from a retry selection. A stale lineage, current
item/media/product fact, rights/QA decision or cleanup state on any retained subject rejects the
whole operation atomically. Selected-only validation is not adopted as a product change.

Completed subjects remain closed and create no successor. The existing per-subject resume,
idempotency and chain-wide `3 + 1` attempt ceiling remain unchanged.

## 4. PostgreSQL-authoritative exact result set

The consumed grant stores an allowlisted result identity map plus two PostgreSQL-canonical SHA-256
values: the result-set fingerprint and a separate result reference. Each entry binds the exact
registration, action, recovery event, authorization, background-job identifier/kind, target map
and selected prior identity.

R7 exact background jobs store a constrained `r7_authority_payload`; ordinary jobs retain their
existing encrypted payload contract. The R7 payload contains only the exact durable identifiers
and checksums needed for the authority invariant. It is immutable and cannot be deleted while it
belongs to the sealed result set.

At commit, PostgreSQL independently recomputes and proves:

- grant, Owner, session and action;
- manifest and manifest fingerprint;
- selected subject/prior map;
- event and authorization identifiers;
- action and registration map;
- result identity map, result reference and result fingerprint; and
- exact background-job identifier, kind and allowlisted payload fingerprint.

Forged fingerprints, substituted identifiers, wrong job kind, cross-grant/manifest/subject/result
payloads and extra/missing/substituted durable rows fail no later than commit. The worker repeats
the exact linkage checks before an effect.

## 5. Exact-version storage contract

Atomic deletion is available only when all three conditions are proven:

1. the version identifier is non-empty and is not the S3 null-version sentinel (case and
   surrounding whitespace normalized);
2. the provider reports bucket versioning exactly `Enabled`; and
3. version-specific deletion targets that immutable identifier.

Missing, empty and literal `null` versions, Garage, and suspended/disabled S3 configurations do
not receive a destructive delete. The exact object is retained and the target records
`residual/atomic_delete_unavailable`; cleanup is not reported complete.

After an exact version delete, the adapter performs one exact-key `HEAD`, never a bucket/prefix
listing. If an older version becomes current or a newer concurrent version already occupies the
same key, the adapter raises a version mismatch. The worker records a retained residual, leaves
`objects_deleted_at` unset and cannot complete the target/job. A successful exact-version delete
therefore means that the exact key no longer resolves, not merely that one historical version was
removed.

## 6. Migration decision

R7G.3 amends `20261103_0076` in place. Repository/remote ancestry shows the revision only on the
R7G/R7G.1/R7G.2/R7G.3 work-branch lineage. R7G and R7G.1 were independently `NEEDS FIX`; the Owner
prompt explicitly states that R7G.2 is not independently accepted. No release, deployment,
production migration or shared/non-ephemeral consumer is recorded. The change is therefore still
inside the expressly permitted unreleased-revision policy. Git history is extended normally; no
published commit is rewritten.

Fresh full-chain, `0075 -> 0076`, empty downgrade/re-upgrade, sole/current head, no-drift and
data-bearing downgrade coverage pass. No accepted migration through `0075` changes and no
`20261104_0077` is introduced.

## 7. Compatibility and acceptance boundary

The package retains the accepted R7B–R7G.2 contracts: authenticated fresh Owner grants, atomic
single consumption, original-manifest identity, per-subject resume, `3 + 1` attempt ceiling,
lease/cancellation effect fences, read-only repeatable dry-run, exact-key reconciliation,
terminal cancellation, Reviewer read/recommend-only authority, no automatic approval/selection/
suitability/publication and manual upload as an independent fallback.

Final evidence includes the committed `22 failed / 10 passed` RED, deterministic two-session
PostgreSQL traces in both orderings, focused R7G–R7G.3 `119 passed / 1 explicit S3 opt-in skip`,
real Garage `1/1`, deterministic S3 version contract `12/12`, cumulative R7B–R7G.3
`398 passed / 4 explicit S3 opt-in skips`, affected manual/public/Quick Publish/campaign `86/86`
and complete backend `2275 passed / 20 explicit opt-in skips / 2 inherited warnings`. Full Angular
is `786/786`; Ruff, mypy, lint, genuine Prettier, `3849/3849` i18n, optimized web/native builds and
Alembic gates pass. No frontend source changed, so screenshots would not demonstrate this package.

Evidence is indexed in
[`R7G3-evidence-index.md`](../evidence/R7G3-evidence-index.md) and the run report. Independent
acceptance remains pending.

**R7G.3 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. R7H remains gated by independent
R7G.3 acceptance plus its separate explicit pilot authorization and qualified preflight. R7I and
R8 have not started.
