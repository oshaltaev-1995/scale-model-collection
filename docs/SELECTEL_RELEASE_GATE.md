# Selectel rootless release gate

**Status:** approved zero-recurring-cost alternative to GitHub-hosted execution.

This gate preserves the ability to validate and publish OMA VERSTAS releases while GitHub-hosted
Actions minutes are unavailable. It does not weaken P7.16 or P7.18 and does not turn the production
database into a test target. GitHub remains the private source of truth and GHCR remains the image
registry.

## Trust boundary

The existing Selectel server may provide CPU, memory and disk, but the gate runs as the dedicated
`omaverstas-builder` user under a separate rootless Docker daemon. That user:

- has no `sudo`, `docker` or `omaverstas` group membership;
- cannot read `/etc/omaverstas`, production secrets, releases, deployment evidence or the rootful
  Docker socket;
- cannot see production containers, networks, volumes or PostgreSQL;
- receives only a read-only repository deploy key and a dedicated GHCR package credential;
- is constrained to 200% CPU, 4-GiB `MemoryHigh`, 5-GiB `MemoryMax`, bounded tasks and low I/O
  weight;
- runs one gate at a time and refuses less than 4 GiB available RAM or a saturated host;
- before checkout or builds, asks the configured local rootless daemon for its storage location
  and requires 32 GiB free on the checkout, evidence and Docker filesystems. It keeps the existing
  20 GiB floor at each subsequent stage.

All test credentials, databases, buckets and mail sinks are synthetic and live in release-specific
rootless Compose resources. Bind mounts must remain read-only and under the detached release
checkout. Host networking, public port binding, privileged containers, added capabilities and
devices fail validation before tests start.

This is intentionally not a generic GitHub self-hosted runner. Repository workflows never receive
the production Docker socket or a persistent process with access to production secrets.

## Gate contents

For the exact current `origin/main` commit, the gate runs sequentially:

1. secret hygiene, documentation links and Compose rendering/safety validation;
2. backend format, lint, type, migration, full database/S3 test and dependency-audit checks;
3. frontend format, i18n, lint, unit, localized build, Playwright and production-dependency audit.
   After the isolated API and worker are ready, the gate seeds the guarded R1B Catalogue fixture,
   enables its live Playwright case in that invocation, and removes the fixture before teardown;
4. the P7.5, P7.6, P7.9, P7.11, P7.12, P7.13, P7.14 and P7.18 isolated foundation rehearsals;
5. for each changed production component, a fresh `linux/amd64` `--pull --no-cache` build with
   provenance and SBOM, publication to GHCR, immutable-digest resolution and a Trivy scan requiring
   zero Critical and zero High findings.

`none`, `backend`, `edge` or `backend,edge` is selected explicitly. A component build is never
accepted without publication because the scan must bind to the immutable registry digest.

The protected builder-only `gate.json` contains the release, safe step results, immutable image
references and zero-Critical/High result. Scanner JSON and registry manifest evidence remain beside
it. The primary log records each stage duration and the 25 slowest integration test phases
(setup, test body or teardown) above 0.1 seconds. No credential, production response or user data
belongs in this evidence.

The accepted 16 November 2026 run took 86m 36s. Its primary log shows that the integration tests
accounted for about 52 minutes, backend unit tests for about 23 seconds, and Playwright for about
7m 30s. The preceding attempt reported 21,011,443,712 bytes free after the edge build, below the
20 GiB floor. The new 12 GiB starting reserve is an allowance for growth during isolation,
container builds and scanning. The before-stage floors still detect unexpectedly high growth.
The test image build, frontend verification and the fresh immutable production image build have
different outputs. Preserve each. Use the setup/teardown profile to decide where a follow-up
change to integration fixtures would save time. The gate still runs every required check
sequentially, with no results carried forward from an earlier run.

## One-time installation

From an exact reviewed release staged on the production host:

```bash
sudo infra/production/install-selectel-release-builder.sh
```

Add `/var/lib/omaverstas-builder/.ssh/id_ed25519_github.pub` to the private repository as a
**read-only deploy key**. Clone only through the pinned GitHub ED25519 host key:

```bash
sudo -u omaverstas-builder env \
  HOME=/var/lib/omaverstas-builder \
  GIT_SSH_COMMAND='ssh -F /var/lib/omaverstas-builder/.ssh/config' \
  git clone git@github.com:oshaltaev-1995/scale-model-collection.git \
  /var/lib/omaverstas-builder/repository
```

Install a separate GHCR credential with only the package scope needed to publish these two private
images. Pipe it directly to the rootless Docker login and never place it in chat, arguments, Git or
deployment evidence. The root-owned production pull credential remains separate and read-only.

## Invocation

The operator selects the exact current `origin/main` SHA and changed components:

```bash
release='<40-character-origin-main-sha>'
sudo /usr/local/sbin/omaverstas-release-gate \
  --repository /var/lib/omaverstas-builder/repository \
  --release "$release" \
  --evidence-root /var/lib/omaverstas-builder/evidence \
  --components backend,edge \
  --publish
```

Documentation/host-only changes use `--components none` and omit `--publish`. Any failed step leaves
the candidate undeployable. Do not repeatedly push to trigger unavailable GitHub-hosted capacity.

For the public showcase rollout to `20261117_0080`, P7.18 rehearses against
`487a1844369e9a122a0a660b8ab49a3fceacddea`, the prior deployed backend and worker source at
`20261116_0079`. The previous edge checkout is a separate identity in this mixed deployment.
The historical bootstrap pin predates the legal configuration endpoint used by the smoke.

## Deployment handoff

The gate publishes images but never changes production. The normal root-owned P7.18 operator then:

1. verifies `gate.json` is `pass`, names the exact commit and contains the required changed-component
   digest(s);
2. copies only sanitized gate/image references into the protected deployment record;
3. takes and verifies the required independent backup;
4. runs migration preflight, deploys digest-pinned images, performs bounded smoke and records the
   rollback boundary.

Production feature flags, data, services and credentials are not visible to the build gate. A
future dedicated runner can replace this same-host executor without changing release semantics.
