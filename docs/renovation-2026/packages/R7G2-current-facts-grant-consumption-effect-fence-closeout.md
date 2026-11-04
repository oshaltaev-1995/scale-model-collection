# R7G.2 — Current facts, grant consumption and effect-fence closeout

**Package date:** 2026-11-04

**Branch:** `codex/renovation-r7g2`

**Exact correction base / R7G.1 documentation SHA:**
`2a7e73b5bb44f085cad9c50c8779e8b4e61f084c`

**R7G.1 tested source:** `c2520df1d95274cc4b3f330c32312183caf6d7a8`

**Application/schema checkpoint:** `bae5a99588f164b7a96770a74b8db44e96decd69`

**Committed R7G.2 RED:** `9ad5bbc81bac9b4e729399b3879cdbb7a744dd2f`

**Implementation:** `942d1698273a5d32b3d6b5643d47b79a4fdba453`

**Mechanical inherited formatting correction:**
`f5ebd8063c96eca3f44c33e9feac4f4a64ef0904`

**Final tested application/schema source:**
`dec5f842427d5f50a53c3591a269d9690006ee4e`

**Schema:** amended unreleased sole head `20261103_0076`

**Status:** `R7G.2 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE`

## 1. Independent finding and bounded correction

Independent review marked R7G.1 `NEEDS FIX`. The review retained its protected Owner endpoint,
per-subject lineage, attempt ceiling, exact target inventory, read-only dry-run and product-effect
fences, but demonstrated nine remaining defects:

1. resume and extension could authorize stale current facts;
2. direct SQL did not independently reject a revoked/expired issuing session at consumption;
3. executable authorizations could be committed while their grant was still `issued`;
4. lease/deadline decisions depended on an application clock;
5. an expired or session-invalid unconsumed grant could not be replaced without changing the
   operation identity;
6. Garage conditional self-copy followed by unconditional delete had a post-copy race;
7. a first new cancellation could be authorized after terminalization;
8. the implementation required a trimmed resume manifest rather than retaining the original
   immutable operation manifest; and
9. the R7G.1 report incorrectly called Prettier successful although its archived log was incomplete
   and the actual final command failed on three inherited files.

R7G.2 corrects only those boundaries. It adds no participant UI, live provider/model/research
call, media candidate, product decision, publication effect, pilot, release or deployment.

## 2. Current-facts authority

Grant issuance and consumption lock the exact subject graph in deterministic order and recompute
the current item, merge/deletion state, job, subject identity, candidate registration, packet and
packet references, current rights, legal blockers, complete technical/factual QA, exact external
result, CatalogueMedia ownership and current product effects. The submitted sealed manifest and
exact prior event must match those facts.

A mismatch in any one subject rejects the entire submitted request before a new grant, actor,
authorization, successor event, target or background job is committed. A multi-subject request is
therefore atomic. An exact target that is already absent remains an idempotent recovery outcome;
absence alone does not erase immutable target authority or make a changed graph eligible.

The worker repeats the same safety-critical current-graph validation immediately before each
physical effect while holding the relevant grant, authorization, job, item, registration, media
and target locks. Product effects, a moved/merged item, changed media ownership or an ineligible
registration fail closed.

## 3. Original-manifest resume and grant lifecycle

Resume and `extended_attempt` retain the original manifest version, subject order, operation
idempotency key and manifest fingerprint. A separate strict
`candidate_registration_id -> prior_event_id` selection map controls successor creation:

- completed subjects remain in the immutable manifest but create no successor;
- only explicitly selected cancelled, partial or eligible failed subjects create successors;
- the prior event must itself carry the exact original request fingerprint;
- one prior has at most one successor, and exact replay returns that successor;
- adding, trimming or semantically reordering the manifest conflicts;
- unrelated job/subject/registration/prior mappings conflict; and
- selected eligible subjects can be resumed independently in later exact requests.

Operation identity and grant-issuance identity are separate. The first exact issuance request is
stable. An expired or session-invalid unconsumed grant remains immutable and unusable, while a
fresh Owner-authenticated issuance nonce may create a new short-lived grant for the unchanged
operation. The replacement retains explicit lineage through the same operation manifest and does
not reopen consumed work. Concurrent exact retries converge without widening authority.

## 4. Atomic consumption and PostgreSQL time

The application consumes the grant and seals its result fingerprint before it inserts the exact
authorization/event/background set. A deferred PostgreSQL constraint requires that the consumed
grant have the complete exact set at commit; partial multi-subject consumption rolls back.

PostgreSQL independently checks the current Owner role/status/deletion state, exact issuing
session, session revocation and idle/absolute expiry, grant expiry/state, action, job, manifest,
event map, target map, Owner actor and authorization/result parity. An authorization referencing
an `issued` grant or a forged/partial set is rejected even through direct SQL.

The worker locks the exact consumed grant before initial execution, target inspection, physical
effect and finalization. It rechecks action, Owner, original manifest, event, authorization,
background-job and result-set parity each time. It cannot execute a partial or forged consumption.

Security-relevant decisions use PostgreSQL `clock_timestamp()` through the shared database-clock
helper. This includes session/grant validity, grant expiry calculation, lease validity, operation
deadline, final pre-effect decision and recovery transition timestamps. Host/container clock skew
cannot carry an expired lease across the storage-effect boundary.

## 5. Storage effect and truthful residuals

The storage linearization point is the provider's atomic deletion of the exact immutable version
that was inspected, after all database authority/time checks and while the database ownership
locks remain held.

Garage 2.3 does not expose a usable version identifier. Its conditional self-copy followed by an
unconditional `DeleteObject` is not an atomic conditional delete: a replacement can arrive between
the two calls and be removed by the final delete. R7G.2 removes that unsafe fallback.

- A versioned provider may delete the exact `VersionId`; a newer current version is not targeted.
- A provider without an exact-version delete, including the tested Garage surface, fails closed
  with target outcome `residual/atomic_delete_unavailable`.
- The current object remains present and requires bounded manual recovery; the event cannot claim
  cleanup success.
- Exact-key ownership, no prefix/bucket discovery in the application path, no neighbour deletion
  and immutable recovery evidence remain unchanged.

This is intentionally less automatic than R7G.1 and is the safe release contract until a complete
exclusive-writer protocol or provider-native atomic primitive is separately implemented and
proven.

## 6. Cancellation and terminal failure

Exact historical cancellation replay is authenticated and resolved before the current mutation
gate; it returns the same authorization even after later terminalization. A first new cancellation
is valid only while the event is `planned` or `executing`. New cancellation against `completed`,
`partial`, `failed` or `cancelled` work conflicts and creates no actor, grant or authorization.
PostgreSQL enforces the same event-state rule.

If the worker encounters a terminal pre-effect authority/storage failure while the event is still
`planned`, it may record the truthful `planned -> failed` compensation outcome and residual count.
The specialized compensation transition validator permits only that bounded outcome; all other
immutable facts and FSM restrictions remain intact.

## 7. Schema and compatibility

Migration `20261103_0076` remained present only on unaccepted R7G/R7G.1/R7G.2 branches. Git remote
and ancestry inspection found no shared/non-ephemeral consumer, so R7G.2 amends it in place through
normal new commits without rewriting published Git history. No accepted migration through `0075`
changes and no new migration is introduced.

Fresh full-chain upgrade, `0075 -> 0076`, empty `0076 -> 0075 -> 0076`, sole/current head,
autogenerate drift and six data-bearing refusal shapes pass. The downgrade restores the prior
shared state-transition validator. The package still does not claim protection against schema
owner, disabled triggers or `TRUNCATE`, nor a separately proven least-privilege runtime DB role.

## 8. Prettier correction and acceptance boundary

R7G.1's Prettier evidence was false: the real command failed for exactly three inherited files and
the archived log stopped before a result. R7G.2 records that overclaim without editing the
historical report, formats only those three files in a separate mechanical commit and proves the
real final command exits zero. No UI behavior, text, localization or stylesheet changes are made;
therefore screenshots would not demonstrate this package.

Final evidence includes the committed `34 failed` RED, the separate real Garage post-copy RED,
focused `72 passed / 1 explicit S3 opt-in skip` plus `2/2` real Garage tests, cumulative R7B–R7G.2
`355/355`, affected manual/public/Quick Publish/campaign `86/86`, and full backend
`2246 passed / 2 opt-in Mailpit skips / 2 inherited warnings`. Full Angular is `786/786`; Ruff,
mypy, lint, actual Prettier, `3849/3849` i18n, optimized web/native builds, Alembic, Markdown links,
secret hygiene and cumulative diff checks pass.

Evidence is indexed in
[`R7G2-evidence-index.md`](../evidence/R7G2-evidence-index.md) and the run report. Independent
acceptance remains pending.

**R7G.2 LOCAL PASS — CANDIDATE FOR INDEPENDENT ACCEPTANCE**

Production remains unchanged — `NOT TESTED / NOT DEPLOYED`. R7H remains gated by independent
R7G.2 acceptance, a separate explicit at-most-10-subject pilot authorization, exact synthetic
allowlist, eligible rights with no open legal-review case, approved provider/DPA/retention/privacy
terms, isolated credentials/storage and an exact zero-residual cleanup plan.
