# R8B3.1 technical acceptance preflight for frozen RC1

Candidate: `081f41ea33e1694366652384b61279c0e219fff6`.

This is an executable plan, not a release authorization. No production, registry, `origin/main`,
tag, deployment or publishing workflow was changed or invoked by R8B3.1.

## 1. Source and migration boundary

The RC manifest records the additive chain
`20261031_0071 -> 20261101_0072 -> 20261102_0073 -> 20261103_0074 ->
20261103_0075 -> 20261103_0076 -> 20261108_0077`. Repository evidence therefore supports a
rehearsal from **0071** through the sole head **0077**. It does **not** prove that any deployed
database currently is on 0071. Technical acceptance must first acquire and verify a backup and
read the restored `alembic_version`; an unknown or unsupported source revision is a fail-closed
stop, not permission to stamp or skip revisions.

Observed read-only refs during R8B3.1:

- RC1 branch/upstream: exact and clean at `081f41e...`;
- `origin/main`: `50f2fc47a70e6d120cf1e1fbf0e34a85a6f425f1`;
- merge-base: the same `50f2fc4...`;
- sole repository migration head: `20261108_0077` (inherited frozen manifest plus unchanged tree).

## 2. Isolated destinations and restore verification

Use a unique Compose project and exact package-owned resources:

- PostgreSQL source-restore rehearsal database `smc_p713_source_test` and empty target
  `smc_p713_restore_test`;
- Garage source, backup and restore services/buckets owned by that project;
- unique loopback ports and file-backed synthetic secrets;
- no production URL, credentials, bucket, Docker context or user data.

The existing executable contracts are:

```sh
# Fully isolated encrypted backup/restore and application/media smoke.
python3 scripts/p7_13_backup_restore_smoke.py

# Local INFRA-2B 0077 restore with destination isolation and historical 0076→0077 path.
python3 scripts/infra2b_local_restore_drill.py
```

Before running, review effective Compose interpolation and Docker endpoint exactly as required by
the accepted R7H.4/R7H.5 guards. The local drill itself pins the local restic repository/region,
database hosts/names and local build path. Do not pass `PGHOSTADDR`, `PGSERVICE`,
`PGSERVICEFILE`, an unverified Docker context or Buildx builder.

Acceptance must prove, on the restored target:

1. backup integrity/freshness and the exact source revision;
2. fresh empty-target restore, then `alembic current` exactly `20261108_0077`;
3. application and worker start with restored data;
4. authenticated private Collection/item read and private-media derivative access;
5. Catalogue media remains unpublished unless its existing publication contract permits it;
6. object count/checksum and DB↔storage reconciliation, including missing/orphan detection;
7. R7 sealed-packet trigger/function/constraint behavior and the separate historical
   0076→0077 rehearsal;
8. exact cleanup of the project containers, volumes, network and test objects.

The backend fixtures `scripts/p7_13_fixture.py` and `scripts/infra2b_r7_restore_fixture.py` are
verification internals. The second refuses any host/database except the exact source/restore test
pair. They are not generic production operators.

## 3. Candidate builds and technical gates

Run from a detached checkout of the exact approved candidate with frozen lockfiles:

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

Keep optimization and all budgets enabled. Archive raw logs, browser JSON, migration output,
dependency reports, build artifacts, SBOM/provenance, exact source SHA and cleanup evidence.
Native build output is not native-device acceptance.

## 4. Twenty-three npm advisories

RC1 retains the previously registered **23** advisories: **1 low, 18 moderate, 4 high**. Resolve
them as a review queue, not with `npm audit fix --force`:

1. Reproduce from the frozen lockfile with `npm ci`, then capture `npm audit --json` and the
   separately relevant `npm audit --omit=dev --json` (registry/network read; archive raw JSON).
2. Group by root package, transitive path, production versus build/test surface and affected
   feature. Deduplicate advisories that share one dependency path.
3. Triage the four High advisories first, then production Moderate, development/build Moderate,
   and Low. Record exploit prerequisites, reachability in the shipped web/native artifacts and
   upstream fixed version.
4. Prefer the narrowest non-breaking direct/transitive update. Never suppress an advisory solely
   to meet a count and never silently accept an override with a broader runtime range.
5. Any `package.json` or lockfile change creates a **new candidate SHA**. Re-run the complete
   frontend unit/lint/format/i18n, optimized web/native, Playwright, audit, SBOM/provenance and
   relevant security/browser gates on that candidate.
6. Residual advisories require an Owner-visible risk record with package/path, runtime exposure,
   compensating control, expiry/review date and independent acceptance. High production exposure
   without an accepted mitigation blocks closed deployment.

The repository's Selectel gate currently runs `npm audit --omit=dev --audit-level=high`; this is a
release floor, not a substitute for disposing all 23 recorded rows.

## 5. Commands with external consequences or ref requirements

| Command / step                                                     | Boundary                                                                                                                    |
| ------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------- |
| `git fetch origin --prune`                                         | Network read and remote-ref update; no product deployment.                                                                  |
| `npm audit*`, image/base pulls, Trivy DB update                    | External registry/network reads; record exact time/source.                                                                  |
| `scripts/selectel_release_gate.py`                                 | Requires the release SHA to equal current `origin/main`; refuses this work branch. It builds in a rootless isolated daemon. |
| release gate with `--components backend,edge --publish`            | **External effect:** pushes immutable images to GHCR and requires registry credentials. Separately authorized only.         |
| `docker buildx ... --push`, `imagetools inspect`                   | Registry publication/read; separately authorized.                                                                           |
| `infra/production/install-selectel-release-builder.sh`             | Host/user/systemd installation with `sudo`; not a local acceptance command.                                                 |
| merge, tag, PR, protected-branch push                              | Repository/release-state change; not authorized here.                                                                       |
| production backup, migration, digest deployment, smoke or rollback | Production side effects; require explicit environment/Owner authorization and a protected operator record.                  |

The existing release gate selects only the exact current `origin/main`, publishes every changed
component it scans, resolves immutable digests and requires zero Critical/High image findings.
Consequently, it cannot be used against RC1 until an independently accepted candidate is
explicitly integrated to `origin/main` and publication is separately authorized.

## 6. Decision gates before a closed deployment

1. independently accept R8B3.1 and decide the confirmed guest-drawer contrast defect;
2. accept or replace the exact web candidate after any fix/advisory remediation;
3. pass the isolated backup/restore/migration/media checks above on that exact SHA;
4. finish the 23-advisory disposition and immutable image/SBOM/provenance/scan gate;
5. separately authorize `origin/main` integration, registry publication and closed deployment;
6. take and verify the protected environment backup, deploy digest-pinned images, run bounded
   closed-environment smoke, and keep the tested rollback point available.

Production facts (deployed SHA/revision, backup freshness, storage capabilities, secrets, flags,
capacity and DNS) remain `NOT TESTED` in R8B3.1.
