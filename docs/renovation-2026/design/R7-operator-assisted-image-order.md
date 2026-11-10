# R7 operator-assisted image order

This runbook describes one exact, text-only `interactive_file_v1` order. It is not a batch, a
provider integration, an automatic publication route or a substitute for the normal manual upload
workflow.

## Preconditions

- use an isolated non-production PostgreSQL/object-storage environment unless a later production
  operation is separately authorized;
- use one active, unmerged CatalogueItem and a current Owner session belonging to the exact
  `authorized_owner_user_id`;
- verify the subject facts and the lawful evidence mode; unknown or forbidden rights stop the job;
- use visual-standard version/checksum emitted by `smc-r7-order`;
- prepare one strict request JSON with a new UUID `request_id`, exact item/Owner/session IDs, the
  bounded subject-facts allowlist, provider/model metadata and instructions;
- never put credentials, private collection media or personal data into the provider bundle.

## 1. Prepare the exact durable handoff

```bash
cd backend
uv run smc-r7-order \
  --request /absolute/path/order-request.json \
  --apply \
  --confirm 'PREPARE EXACT R7 ORDER'
```

Record the returned request, job, subject, packet, attempt and handoff IDs plus packet and visual
standard checksums. An exact replay is idempotent. A changed request, stale item fact, expired or
revoked session, non-Owner actor or unavailable item fails closed.

## 2. Export and acknowledge the sanitized bundle

Use the exact IDs from step 1 for every command:

```bash
uv run smc-r7-handoff export \
  --job-id "$JOB_ID" --attempt-id "$ATTEMPT_ID" --handoff-id "$HANDOFF_ID" \
  --output /absolute/path/provider-bundle.json \
  --apply --confirm 'EXECUTE EXACT R7 HANDOFF'

uv run smc-r7-handoff acknowledge \
  --job-id "$JOB_ID" --attempt-id "$ATTEMPT_ID" --handoff-id "$HANDOFF_ID" \
  --apply --confirm 'EXECUTE EXACT R7 HANDOFF'
```

Inspect the exported checksum and bounded output constraints before sending it across the explicit
interactive boundary. The backend does not call an image provider.

## 3. External render and local inspection

The operator creates at most the separately authorized number of attempts. Preserve each original
file and SHA-256. Verify exact 1536×1024 opaque PNG, content, background, complete framing and the
recorded provider/model/version. Any correction is a new retained result; never overwrite the
prior attempt or invent a rights/QA outcome.

## 4. Ingress the exact file

```bash
uv run smc-r7-handoff ingress \
  --job-id "$JOB_ID" --attempt-id "$ATTEMPT_ID" --handoff-id "$HANDOFF_ID" \
  --input /absolute/path/result.png \
  --media-type image/png \
  --provider-result-reference "$OPAQUE_PROVIDER_REFERENCE" \
  --idempotency-key "$INGRESS_IDEMPOTENCY_UUID" \
  --apply --confirm 'EXECUTE EXACT R7 HANDOFF'

uv run smc-r7-handoff status \
  --job-id "$JOB_ID" --attempt-id "$ATTEMPT_ID" --handoff-id "$HANDOFF_ID"
```

Run the ordinary worker until the exact result is durably processed. A damaged file, changed
packet, deadline/cancellation conflict or checksum mismatch must stop here.

## 5. QA and candidate registration

Record separate technical and factual/visual QA against the exact result and current subject facts.
Only after both are eligible, construct the allowlisted registration request and make its
short-lived receipt available through the command's documented secret environment boundary:

```bash
uv run smc-r7-register-candidate \
  --request /absolute/path/registration-request.json \
  --apply --confirm 'REGISTER EXACT R7 CANDIDATE'
```

Run the normal Catalogue media worker. Verify the exact registered media has real derivatives and
remains only a pending-review candidate. Registration is never approval, selection, suitability or
publication.

## 6. Human review and ordinary publication boundaries

1. Reviewer reads the protected candidate and records only a recommendation.
2. The exact authorized Owner separately approves or rejects the candidate.
3. Owner selection, suitability and item publication use the ordinary Catalogue endpoints and
   their own current-facts/readiness checks.
4. Verify the public DTO and derivative without a private session.

Reviewer, bounded service, worker and provider cannot perform Owner decisions. Manual upload stays
available and goes through the same CatalogueMedia review/publication boundary.

## 7. Replay, cleanup and retained evidence

- replay the original order request to prove exact idempotency before product effects; after item
  facts change, stale replay is expected to fail closed rather than expand authority;
- keep job/subject/packet/attempt/handoff/result/QA/registration/recommendation/decision IDs and
  checksums;
- remove only exact fixture rows and object keys owned by the isolated run;
- never use bucket/prefix deletion;
- preserve intentionally retained attempt/audit history according to the R7 contract;
- record every `FAIL`, residual and unavailable cleanup target.
