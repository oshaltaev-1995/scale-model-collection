# Renovation RC1 accumulated candidate manifest

**Prepared:** 2026-11-08

**Candidate branch:** `codex/renovation-rc1`

**Frozen accepted R7 code:** `f6427647fd2ba5d1819e0942fedbdba1319895c6`

**Accepted R7I documentation:** `aaff1ec9009895071d2b46d8847833de68233568`

**Sole schema head:** `20261108_0077`

**State:** `RC1 PREPARED AND FROZEN — READY FOR SEPARATELY AUTHORIZED R8`

The final RC-PREP documentation commit is recorded outside its own commit in the run report
handoff and Git remote state. This manifest freezes a review input; it is not a merge, tag, image,
release, migration or deployment authorization.

## 1. Repository lineage and exact candidate content

| Boundary                                     | Exact value                                | Meaning                                                                              |
| -------------------------------------------- | ------------------------------------------ | ------------------------------------------------------------------------------------ |
| `origin/main` observed during preparation    | `50f2fc47a70e6d120cf1e1fbf0e34a85a6f425f1` | Repository ref only; not a claim about deployed production.                          |
| merge-base of `origin/main` and accepted R7I | `50f2fc47a70e6d120cf1e1fbf0e34a85a6f425f1` | `origin/main` is an ancestor of accepted R7I.                                        |
| accepted frozen R7 source                    | `f6427647fd2ba5d1819e0942fedbdba1319895c6` | Independently accepted cumulative R7 code/schema/tooling checkpoint.                 |
| accepted R7I closeout                        | `aaff1ec9009895071d2b46d8847833de68233568` | Independently accepted cumulative R7 evidence/documentation closeout.                |
| fresh R7 pilot harness                       | `95886331ab1d408ef11c1193f1c3821b120cd0c7` | P1–P8 synthetic harness over R7H.1 application/schema.                               |
| A-before-B/browser harness                   | `659ccc7b9ea7a52b72f629493999616f48c0578d` | R7H.3 chronology, roles, strict schema and restore acceptance source.                |
| final local-restore tooling source           | `eaee99d3f1d4ebe9c0b9dab9d0bffb7e0f808dc0` | R7H.5 database/build-destination isolation source.                                   |
| RC branch base                               | `aaff1ec9009895071d2b46d8847833de68233568` | Branch created directly; no merge, rebase or cherry-pick.                            |
| RC-PREP delta                                | documentation only                         | No product, backend, schema, migration, dependency, lockfile or raster/media change. |

The candidate consists of the complete tree at accepted R7I plus the RC-PREP documentation commit.
The diff from frozen R7 code to accepted R7I contains only Renovation documentation. The RC-PREP
diff is constrained to this manifest, its run report and current Renovation status/decision/matrix
records. The historical `docs/UNIFIED_RELEASE_CANDIDATE_RC1.md` describes a different 2026-10-24
candidate and remains unchanged historical evidence.

The existing Selectel release gate is intentionally **not** run against this branch: its contract
requires an exact `origin/main` source and can publish images. A future merge, tag, image build,
registry operation or production gate needs separate Owner authorization.

## 2. Accepted R0–R7 and UX lineage

Every listed checkpoint is a direct ancestor of the frozen RC source. Earlier local `PASS` and
independent `NEEDS FIX` records remain historical; the table uses the accepted corrective or
cumulative checkpoint.

| Stage                                 | Accepted final checkpoint included in RC1                                                               | Evidence included by reference                                                                                                                   | Material changes after acceptance                                                                        | Known residual carried to R8                                                                                         |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| R0 discovery                          | `b2a152d57c55a2ee0af258193c7f6f762b748a28`                                                              | R0 source map, backlog and decision baseline                                                                                                     | Later stages implemented the mapped work without rewriting the R0 historical record.                     | Production facts recorded as unknown remain unverified.                                                              |
| R1 safety/public entry                | R1A `685582b...`; R1B `2808de2...`; R1C `9d91ef5...`; R1D `428cda5...`                                  | role/privacy/publication-consent and guest/navigation package evidence                                                                           | Later accepted packages are descendants and retain server-side role/privacy boundaries.                  | Candidate-wide role/privacy replay belongs to R8 Phase B.                                                            |
| R2 Catalogue administration           | cumulative `0ed81f5664c197c67a7f59f31a6ca457ec846c86`                                                   | R2 media/publication, Quick Publish, batch, merge, timeline and audit reports                                                                    | R7 adds a bounded candidate source but converges on the same CatalogueMedia review/publication boundary. | Real Catalogue data and production publication remain untested and disabled.                                         |
| R3 personal collection                | cumulative `a413214f18c47896f735bf104e9297cb99889d2d`                                                   | photo priority/fallback, continuity, Navigator and Analytics evidence                                                                            | R4–R7 do not authorize public personal media or change local/offline separation.                         | Physical/native-device behavior and final candidate recovery journeys remain R8 work.                                |
| R4 lifecycle/removal                  | cumulative `701539cda981590eddb3ebdd98bae2eda6a4211f`                                                   | lifecycle, recoverable removal, Portable safety and Exchange eligibility evidence                                                                | Later social/design/R7 work retains lifecycle and deletion-generation contracts.                         | Production retention/purge state is not inspected.                                                                   |
| R5 social/discovery/Saved             | cumulative `36bbf17834489b68d2270ee81c961235d5fb6ade`                                                   | Saved, Directory, Followers/message policy and journey evidence                                                                                  | R6 changes presentation; R7 does not broaden social capability or public visibility.                     | Candidate-wide multi-account journeys and feature-flag matrix remain R8 work.                                        |
| R6 design/accessibility               | application `38f0cf375333045a8d97cb54d44546ca22a42671`; docs `64e208acbaf1091ae143f901251096dc058ca6cd` | shared design/accessibility contract and cumulative R6 ledger                                                                                    | R7 adds bounded review/recovery surfaces and later evidence; it does not redesign the shared shell.      | Actual zoom, physical devices and assistive technology were not tested.                                              |
| R7 controlled media recovery          | code `f6427647fd2ba5d1819e0942fedbdba1319895c6`; R7I docs `aaff1ec9009895071d2b46d8847833de68233568`    | [R7I matrix](../design/R7I-cumulative-acceptance-matrix.md), [R7I evidence index](../evidence/R7I-evidence-index.md), pilot/restore/role ledgers | No product/schema/dependency change after frozen acceptance; RC-PREP is docs only.                       | Live provider/legal decisions, production restore and real versioned storage remain outside the acceptance evidence. |
| R2B.2B visual polish                  | `8b06547fcf2f6bd3b49e7b3c8f973d928edc0245`                                                              | candidate-first workspace, compact mobile state and completed-state evidence                                                                     | Included in cumulative R2 and later R6 presentation acceptance.                                          | Recheck exact RC at R8 viewports; no claim of all global aesthetic backlog closed.                                   |
| R2B.2C human-friendly polish          | `c2acc82f2a4ccd5bcbae011a453f8db2cbdf6a1f`                                                              | simple Quick Publish surface, accessible help and rights presentation evidence                                                                   | Included in cumulative R2; R7 preserves manual/Quick Publish fallback.                                   | Human operator usability and real rights decisions remain separate.                                                  |
| R6 cumulative UX/accessibility polish | `38f0cf375333045a8d97cb54d44546ca22a42671` / `64e208acbaf1091ae143f901251096dc058ca6cd`                 | RU/EN, themes, responsive, keyboard/focus and browser evidence                                                                                   | R7-specific surfaces have their own targeted browser evidence.                                           | Physical Safari/iOS, native runtime and real AT stay R8/Owner-device work.                                           |

## 3. R7 acceptance reconciliation

Cumulative R7 and R7I are independently accepted for this preparation input at frozen code
`f6427647fd2ba5d1819e0942fedbdba1319895c6` and closing documentation
`aaff1ec9009895071d2b46d8847833de68233568`.

Two current-ledger corrections are part of RC-PREP:

1. R7G.4 was **not** the final recovery/schema boundary. R7H.1 subsequently added versioned packet
   evidence modes, changed recovery fingerprints/eligibility and introduced additive migration
   `20261108_0077`. The fresh R7H compatibility run and R7H.3 full backend run apply to the frozen
   source; no later responsible domain/schema change exists before `f642764...`.
2. The manual/public/Quick Publish/batch/campaign `77 passed` result originates in the fresh R7H
   rerun and was retained/repeated by R7H.2. R7H.3 separately records `81 passed` focused
   candidate/review/evidence tests, full backend `2337 passed / 2 expected skips`, and the A-before-B
   chronology/role/browser evidence. The R7G.3 archive's `77/77` is a payload-manifest count, not
   that compatibility test count.

The underlying raw logs, ZIPs, manifests, historical local verdicts and `NEEDS FIX` records are not
altered.

Primary links:

- [R6 shared design/accessibility baseline](../design/R6-shared-design-accessibility-contract.md)
- [R7 controlled-media-recovery contract](../design/R7-controlled-media-recovery-contract.md)
- [R7I cumulative matrix](../design/R7I-cumulative-acceptance-matrix.md)
- [R7H rerun evidence](../evidence/R7H-rerun-evidence-index.md)
- [R7H.3 restore/A-before-B/roles evidence](../evidence/R7H3-evidence-index.md)
- [R7H.5 local isolation evidence](../evidence/R7H5-evidence-index.md)
- [R7I archive/checksum ledger](../evidence/R7I-evidence-index.md)
- [ADR-R7-001](../adr/ADR-R7-001-controlled-media-recovery-foundation.md)

## 4. Schema, dependencies and reproducible future gates

The sole migration chain after the accepted R6 head is:

`20261031_0071 -> 20261101_0072 -> 20261102_0073 -> 20261103_0074 -> 20261103_0075 -> 20261103_0076 -> 20261108_0077`.

RC-PREP observed `alembic heads` as exactly `20261108_0077 (head)`. It did not connect to a
database, apply a migration or infer the revision of any deployed environment.

| Lockfile                        | SHA-256 at freeze                                                  |
| ------------------------------- | ------------------------------------------------------------------ |
| `backend/uv.lock`               | `9443e5b0f570d4d13cdd1f7d17356fad0b334a7612739d8547e7fbb7e4ad637b` |
| `frontend/package-lock.json`    | `bf2f25a89195e37cda7aa8f56e4795f51b4d727ae532267c1ae587adfb07c0de` |
| `frontend/src-tauri/Cargo.lock` | `c996dfcf16cf34dfd30959fda57933158b9876e077aa00dc0648f84277a7c5a7` |

The only backend project-metadata change relative to `origin/main` is the three internal R7 CLI
entry points. Dependency versions and lockfiles are unchanged by R7/RC-PREP.

These are future R8 preparation commands, **not commands executed by RC-PREP**:

```sh
cd backend
uv sync --frozen --group dev
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest
uv run alembic heads

cd ../frontend
npm ci
npm run format:check
npm run lint
npm run i18n:check
npm test
npm run build
npm run build:native
npm run test:e2e
```

R8 must choose its isolated PostgreSQL/storage/mail/worker/browser harness explicitly and record
the exact additional environment-specific commands. It must not feed this working branch into the
existing exact-`origin/main` release gate.

## 5. Allowed run mode and disabled capabilities

RC1 is prepared only for closed, invitation-only acceptance. Repository production/staging
examples set:

- `SMC_CLOSED_ALPHA_ENFORCED=true`;
- `SMC_COMMUNITY_NETWORK_ENABLED=false`;
- `SMC_MESSAGING_EXCHANGE_ENABLED=false`.

Invitation eligibility is the existing Owner-managed `ClosedAlphaInvitation` allowlist plus the
existing Owner-admin participant boundary. R8 may exercise ON/OFF feature behavior only in its
separately authorized synthetic environment; it must not change the frozen default or infer a
deployed flag value. No production secret may be read. Test secrets and allowlists must be
package-owned, synthetic and supplied through the existing file-backed secret contract where a
deployed-shaped configuration is required.

R7's first-release provider allowlist remains `interactive_file_v1` plus test-only
`deterministic_stub_v1`. No live generator, research endpoint, provider credential or autonomous
publication is enabled. Manual CatalogueMedia upload, Quick Publish and selective batch
publication remain independent fallbacks.

This manifest does **not** know or claim the actual production SHA, database revision, feature
flags, image digests, backup state or provider configuration.

## 6. Separately authorized R8 plan

R8 has not started. It is prepared as two ordered phases against the immutable RC SHA.

### Phase A — traceability and authority

1. Freeze and verify the exact RC SHA, migration graph and lockfile hashes.
2. Trace every approved R0–R7 requirement, corrective finding and Owner decision to current code,
   tests/evidence and an explicit residual.
3. Reconcile Guest, Ordinary, Reviewer, Owner, bounded service and worker permissions; privacy,
   rights/provenance and publication boundaries; manual fallback and feature flags.
4. Confirm every prior `NEEDS FIX` is followed by its accepted corrective checkpoint and that no
   later diff invalidates it.
5. Stop before Phase B if traceability, authority, migration or evidence applicability is
   incomplete.

### Phase B — integrated platform acceptance

Exercise the exact RC through real isolated services and supported clients: public Catalogue,
authentication/invitations, personal and local/offline collections, photo fallback/recovery,
Navigator/Analytics, lifecycle/removal/Portable, Saved/social/messaging policy, Owner Catalogue
administration, R7 review/recovery, route/history/reload/error recovery, RU/EN, Light/Dark,
responsive widths, keyboard/focus/accessibility, footer/legal/privacy/support, migrations,
backup/restore and documented rollback behavior.

The R7 operator path must be human-operated in the acceptance record:

1. create an exact synthetic eligible R7 handoff in the isolated environment;
2. export its sanitized packet with `uv run smc-r7-handoff export` and the exact IDs plus
   `--apply --confirm 'EXECUTE EXACT R7 HANDOFF'`;
3. hand the file to the approved interactive operator boundary without a live generator;
4. return one synthetic raster through `uv run smc-r7-handoff ingress` with exact IDs,
   media type, provider-result reference and idempotency key;
5. follow status/worker/QA/registration/recommendation using protected interfaces;
6. prove the resulting candidate is not selected, suitable or published, and that the prior public
   image remains unchanged.

P6 is automated synthetic contract evidence and is **not** treated as prior human usability
acceptance.

## 7. R8/Owner/environment decisions still required

- Cloud.ru/production backup, restore, migration, rollback and smoke: separate environment and
  production authorization; disabled in RC-PREP.
- Real immutable-version object storage cleanup: provider capability and exact-version
  postcondition campaign; Garage remains fail-closed where immutability is unprovable.
- Live provider/research/model and provider outage/terms: separate technical, privacy and Owner
  authorization; no call is needed for RC1 acceptance.
- Unknown/forbidden rights and transformation cases: qualified legal review; tests cannot approve
  them.
- Physical Safari/iPhone/touch, native runtime, actual zoom and VoiceOver/NVDA: device/AT access and
  Owner acceptance.
- Broad social activation, public launch, merge, tag, registry publication, production migration,
  release and deployment: separate Owner decisions after R8.

## 8. Freeze rule

After the final documentation commit and normal push, RC1 is immutable. Any product, backend,
frontend, schema, migration, dependency, lockfile, test harness or operational-tool change creates
a new candidate identity and requires a documented applicability decision; it cannot be folded
silently into this RC.

**R8 NOT STARTED. Production NOT TESTED / NOT DEPLOYED.**
