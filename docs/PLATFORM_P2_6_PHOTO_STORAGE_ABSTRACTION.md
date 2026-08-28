# Platform P2.6 — Photo Storage Abstraction Completion

## Status and boundary

Complete on 2026-08-28. P2.6 reconciles and closes the existing provider-neutral private-media
storage lifecycle. It does not change the database schema, `ObjectStorage` protocol, logical key
layout, storage provider, API, Angular contract, gallery UX, portable-export format, or the frozen
Collector Cabinet visual system. P2.7 remains separate.

## Exact-byte retained originals

The media worker fetches the quarantine object once and treats the returned byte buffer as the
candidate original. That same buffer is fully decoded and validated, supplies derivative generation,
and is uploaded to `originals/{owner_id}/{media_id}/original`. The worker no longer provider-copies
the quarantine key after validation, so reuse of a still-valid signed POST cannot make the retained
original differ from the bytes that passed validation.

Original and derivative keys remain deterministic and overwrite-safe for retries. PostgreSQL marks
media ready only after the original and all three required derivatives have been written. A storage
failure leaves media non-ready and the durable job retry can converge on the same keys.

## Expired quarantine cleanup

`expire_media_upload` checks the authoritative upload-intent expiry and always deletes the exact
quarantine key after it is due:

- awaiting uploads and terminally failed processing retain the existing failure/partial-output
  cleanup behavior;
- ready media loses only quarantine and retains its original, derivatives, primary, order, type,
  and ready state;
- failed media loses late quarantine without reprocessing or changing its failure;
- logically deleted media loses late quarantine while `delete_media_objects` remains responsible
  for the retained original and derivatives.

Object deletion remains idempotent, so repeating the expiry handler is harmless. Recoverable
quarantined/processing work is still not raced: expiry waits until its processing job is terminal.

## Provider and contract impact

`ObjectStorage` remains the application boundary. Existing `get`, `put`, and `delete` capabilities
are sufficient; `copy` remains available for other provider-neutral operations. Logical keys remain:

- `quarantine/{owner}/{media}/upload`;
- `originals/{owner}/{media}/original`;
- `derivatives/{owner}/{media}/v1/{kind}.webp`.

No permanent URL, provider identifier, filesystem path, original filename, checksum, or
content-addressed value was added to persistence. Garage remains the local/CI S3-compatible contract
target rather than a production-provider decision.

## Verification boundary

Adversarial integration coverage replaces quarantine after the worker reads a valid image and
asserts that the retained original and derivatives still match the validated bytes. Separate ready,
failed, and logically deleted cases recreate quarantine after normal cleanup, run expiry twice, and
verify state-specific retained artifacts and durable deletion ownership.

Existing media validation, tenant isolation, real S3-compatible grants, retry/idempotency, item
purge, and portable-export-original coverage remain authoritative. No migration was created;
Alembic remains `20260828_0011`.

Persisted checksums, deduplication, bucket inventory reconciliation, production bucket policy,
public media, Catalogue images, Listing media, and the known mocked gallery-upload failure remain
deferred to their approved later packages.
