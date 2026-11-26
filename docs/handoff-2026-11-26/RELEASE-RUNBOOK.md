# Release and rollback handoff

Read/recorded 26 November 2026 (Europe/Helsinki). This is an index to the preserved canonical runbooks, not a replacement for them. **No deployment, build, image publication, migration, backup job, CI rerun or full gate was executed for handoff.** A new chat must first complete read-only package acceptance.

## Authoritative originals and chronology

Read the exact preserved versions of:

1. `docs/SELECTEL_RELEASE_GATE.md` — approved alternate executor and its trust boundary.
2. `docs/DEPLOYMENT.md`, section11 — exact-SHA checks, component/deployment sequence; sections13/19/INFRA-2B for backup/security context.
3. `docs/PLATFORM_P7_18_DEPLOYMENT_ROLLBACK_PREPARATION.md`, normal procedure section7, failure tree section8, rollback sections9–10, media incident section11, retention section14.
4. `docs/PLATFORM_P7_14_MIGRATIONS_DEPLOY_SAFETY.md`, `docs/PLATFORM_P7_13_BACKUP_RESTORE_PREPARATION.md`, `docs/RELEASE_SECURITY_GATES.md` and P7.16 security hardening.

The original P7.18 preparation includes historical pre-activation phrases such as “no production host exists”/“builds but does not publish”. These are **historical package state**, not current blockers. The later approved rootless gate and 17 November deployed Pass2 report establish the subsequent process and release. Do not repeat one-time installation or recreate keys/runner just because an old section describes bootstrap.

Source refs: canonical runbooks were read from `$HOME/Code/scale-model-collection`; the 17 November release report was read from `codex/mila-ux-visual-system` at `774a5452cc09d2a3b69161aec2494c080d256a3e`. The package manifest preserves exact source bytes and SHA. Later fresh observations belong in PROJECT-STATE.md; a dated old PASS never proves a new candidate or today's runtime.

## Branch/candidate discipline — accepted decision

Prepare product/UI changes on the agreed thematic branch, preserving the existing `codex/mila-ux-visual-system` history. Integrate an accepted candidate to main normally. The release identity is the exact current full 40-character `origin/main` SHA, not a dirty tree, branch label, latest tag or another build's success. Do not disable protections, forge checks, force-push, rewrite authorship or merge just to evade a blocked gate. Documentation-only handoff stays separate from main/production.

Determine changed production components from the actual diff. Backend image also serves worker/migrator. If only frontend/edge changed and preflight proves API/schema compatibility, publish edge only and retain the accepted backend/worker digest. Record the actual mixed component revisions; selecting edge does not remove backend/frontend/foundation checks from the existing gate. Data-only catalogue editing is a separately authorized editorial flow, not a release or permission to edit production tables directly.

## CI availability observation

**CONFIRMED read-only on 26 November:** the latest eight GitHub Actions entries returned by `gh run list` are dated 16 November. Latest run 43876129939, source `864fb2e63d7c0a98410edaff4501d683d5e433ba`, completed failure after about 4 seconds. Its backend check annotation 133329541616 explicitly records that the job was not started because payments failed or the spending limit needed increasing. Snapshots are in `staging/github-actions-latest-runs-20261126.json` and `staging/github-actions-latest-failure-annotations-20261126.json` in the independent package.

This confirms the reason for that **historical** refusal. It does not establish current 26 November billing capacity; no new run/payment/account setting was attempted. Do not repeatedly dispatch without changed circumstances. Use the existing approved Selectel rootless gate when needed; report GitHub execution honestly rather than calling it green.

## Existing Selectel rootless gate

The protected operator wrapper is `/usr/local/sbin/omaverstas-release-gate`; repository `/var/lib/omaverstas-builder/repository`, evidence `/var/lib/omaverstas-builder/evidence`. A dedicated `omaverstas-builder` account uses its own rootless Docker. Preserve existing installation/access; verify the remaining access/resources when a real release is authorized. A read-only server probe on 26 November, 11:05:44 UTC confirmed this wrapper file, builder UID 1001 and the rootless Docker socket exist. It did not run the gate, authenticate GHCR, test repository credentials or audit all resource/group boundaries.

Its boundary: no sudo/docker/omaverstas membership, no rootful production Docker socket, secrets, PostgreSQL, containers/networks/volumes or production data. Read-only deploy key for source and separate GHCR package credential. It runs sequentially, one gate at a time, constrained to 200% CPU, 4 GiB MemoryHigh, 5 GiB MemoryMax, bounded tasks/low I/O; refuses below 4 GiB free RAM or 20 GiB disk or saturated host. Synthetic release-specific rootless Compose test resources only; forbidden privileged/host network/public port/unsafe mounts must fail before tests.

Future authorized invocation, copied from the canonical runbook:

```sh
release='<actual-full-current-origin-main-SHA>'
sudo /usr/local/sbin/omaverstas-release-gate \
  --repository /var/lib/omaverstas-builder/repository \
  --release "$release" \
  --evidence-root /var/lib/omaverstas-builder/evidence \
  --components backend,edge \
  --publish
```

Choose `edge`/`backend`/`backend,edge` by actual diff. Documentation/host-only changes use `--components none` and omit `--publish` when a release gate is otherwise required; this migration pass does not require launching one. Do not blindly run the installer from the bootstrap section.

The full standard gate includes secret/doc/Compose safety; backend formatting/lint/types/migration/full DB-S3/audits; frontend formatting/i18n/lint/unit/localized build/Playwright/production dependency audit; isolated P7.5/.6/.9/.11/.12/.13/.14/.18 foundation rehearsals. For each changed component it performs fresh linux/amd64 pull/no-cache build, SBOM+provenance, GHCR publication, immutable digest resolution and Trivy **0 Critical / 0 High**. Old-SHA evidence cannot replace a new candidate. Inspect exact failed checks and repair their cause rather than reducing coverage.

**Admission:** protected `gate.json` status pass, matching current main SHA, every required changed immutable digest, scanner and SBOM/provenance bindings. Gate publishes images and never deploys production. Copy only sanitized references into deployment evidence; never include tokens/provider responses/user records.

## Normal P7.18 deployment — summary, exact commands remain canonical

1. Verify candidate SHA/digests and independent release/image security evidence; acquire existing kernel-backed deployment lock.
2. Use exact immutable release checkout and reviewed config. Read actual database revision using migration-role credentials.
3. Produce/verify independent P7.13 backup and actual isolated restore evidence. Schema deployment requires backup ≤1 hour; code-only ≤24 hours. A coherent set includes the database and retained media, encryption/access and off-host proof. Do not prune the only known-good set.
4. Run strict P7.14 preflight. Inspect real migration path/risk/rollback class and required approvals. Skip migration only if preflight proves zero, not from a changelog.
5. Drain worker for backend/worker/schema changes; preserve queue/leases, never edit job rows. One migration runner only.
6. Replace backend and verify readiness; replace worker and verify heartbeat; validate edge nginx then replace it. Preserve production data and concurrent editorial publications.
7. Run bounded synthetic smoke for actual guest/auth/media/email routes, then monitor errors/5xx, queue leases/dead jobs, heartbeat, storage/email and resources. Record current/previous SHA, actual component digests, schema before/after, backup reference, phases/times, smoke and rollback boundary. Only then mark committed.

Stable Compose project is `omaverstas-production`. Canonical host locations: immutable checkout `/opt/omaverstas/releases/<SHA>/`; operator mirror `/opt/omaverstas/repository/`; non-secret env `/etc/omaverstas/env/production.env`; restricted secret files `/etc/omaverstas/secrets/`; protected records `/var/lib/omaverstas/deployments/`; backup state `/var/lib/omaverstas/backup/`; kernel lock `/run/lock/omaverstas/deploy.lock`. Credentials stay there, in existing SSH configuration/Keychain or their provider stores; do not copy auth stores into the handoff or invent replacement keys. Never remove a lock file to defeat a live holder.

## Rollback and media recovery

Code rollback requires explicit compatibility with the actual schema and current user writes. Restore the previous digest/config with readiness/worker/smoke; a healthy DB must not be restored merely because frontend/backend startup fails. Transactional migration failure is inspected, not blindly retried or downgraded. Destructive/nontransactional/incompatible changes require reviewed stop-write/recovery and coherent restore into explicitly empty replacement targets. Preserve erasure/privacy journal reconciliation and both known-good releases. Never overwrite a good backup with a failed restore attempt.

A missing/corrupt derivative is regenerated from the verified retained original using the existing idempotent media processor. A missing original requires the exact key/content/SHA from a verified coherent backup and transactional metadata reconciliation. Broad bucket loss uses the P7.13 incident procedure. Do not substitute a visually similar image or silently change UUID/media identity.

## Last accepted release — historical evidence, not a new gate

Report `docs/renovation-2026/reports/2026-11-17-RKN-OPEN-SHOWCASE-PASS2.md` records:

- Source/main `2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`, tree `7552d0e6d37944ce4c9d8d94fab1a561a49ef92e`, database head `20261117_0080`.
- Backend/worker/migrator `ghcr.io/oshaltaev-1995/oma-verstas-backend@sha256:d88af148b79df91f48630b5fbb5f9b73c4bf2a97320262cd55298358fdb5c9e8`.
- Edge `ghcr.io/oshaltaev-1995/oma-verstas-edge@sha256:4b912a47b71494aef32b9358bc84e37d52f7a9d6251542f4bde6b3a07183b397`.
- Exact-SHA Selectel gate 46/46 PASS, 7221.353 seconds; gate.json SHA `e6debaad23d2ac6caf878831f077f08b2aa4b3b0f34fb0ba82de132873e94952`; both immutable images Trivy 0 Critical / 0 High with SBOM/provenance.
- Verified independent Cloud.ru snapshot `2d87c89ed2fa7ef1e6c60ec07971f0b51c84931ec5f299aadf41a3512c51504a`, isolated 0079→0080 restore, strict preflight, 92-second cutover, real RU/EN registration/email/selected-photo smoke, 909-second healthy observation.
- Protected deployment record SHA `77bc429d49522c804f65afa03e5db8eb4faf4b7cda204155398cbb915f148f2a`.

The full report also retains bundle-size warnings, 10 Moderate dev-only npm findings, explicit test skips and unsupported devices; do not convert its accepted limits into a universal/current PASS. Earlier P7.18 text saying previous backend expects 0079 remains relevant to rollback of 0080: prefer closing new signup or catalogue_only for affected showcase over an automatic DB restore/downgrade after new accounts/data.

The report points to local sanitized evidence ZIPs under `artifacts/renovation-2026/RKN-OPEN-SHOWCASE-PASS2-20261117/`, while primary protected production evidence stays on the host. The handoff's material manifest records which exact originals/archives were independently preserved. A separate fresh read-only server probe at **26 November 2026, 11:05:44 UTC / 13:05:44 EET** confirmed that the running backend, worker and edge still use exactly these immutable image references and OCI revision `2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`, are healthy/running with zero restarts, and PostgreSQL is healthy. A SELECT of alembic_version by existing smc_migration credentials with PostgreSQL default_transaction_read_only=on returned the sole head `20261117_0080`. The current protected deployment record remains committed and its bytes hash to `77bc429d49522c804f65afa03e5db8eb4faf4b7cda204155398cbb915f148f2a`. Sanitized receipt: `staging/production-runtime-readback-20261126.json`; exact read-only probe is beside it. No record, container, row, volume, configuration or credential was changed. These facts are current runtime/schema observations, not a rerun of the November gate, backup, restore, functional smoke or observation campaign. The separate public GET also proves current ready/open-signup/public legal metadata (LEGAL-STATE.md).
