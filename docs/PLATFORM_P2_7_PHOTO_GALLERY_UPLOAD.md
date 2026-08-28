# Platform P2.7 — Photo Gallery / Upload Completion

## Status and boundary

Complete on 2026-08-28. P2.7 closes the existing private `CollectionItem` gallery and upload UX for
alpha. It is a frontend-only completion: no backend endpoint, API representation, database schema,
Alembic revision, `ObjectStorage` behavior, worker lifecycle, logical key, or frozen Collector
Cabinet visual language changed. P2.6 storage semantics remain authoritative, and private ownership
photos remain separate from future public or Catalogue media.

## Gallery state and recovery

Item identity and history remain usable while media loads or fails. The hero distinguishes initial
loading from a successful empty list, and a list/poll error remains scoped to the gallery with an
explicit retry. A ready thumbnail or detail image that fails requests one fresh short-lived read
grant for that media/derivative. A second failure stops recovery and shows a neutral unavailable
fallback; storage keys and provider detail never enter the UI.

Unsettled media polling has one generation at a time and uses delays of 1.5, 2.5, 4, 6, 8, and 10
seconds. If the backend still reports an unsettled state after that interval, polling stops without
inventing failure and offers manual status refresh. READY and FAILED remain backend authoritative.

## Upload and management commands

The native multi-file flow remains serial: upload intent, direct private upload, idempotent
finalisation, durable processing, and gallery refresh. A stopped batch reports the filename plus
completed and not-uploaded counts; prior successes remain visible and the input resets for same-file
selection. If storage upload succeeded but finalisation was interrupted, the retained
`awaiting_upload` media row exposes Retry finalization using the same media ID. It does not create a
second intent or upload the file again. Terminal codes use safe localized messages and leave remove
or re-upload available.

Primary selection, reorder, type update, finalisation retry, and delete now guard affected pending
operations and reconcile with authoritative server results. Failed reorder/type/primary commands
reload authoritative media. Successful logical delete refreshes immediately; focus moves to the next
photo's first action, then the previous photo, then the stable dialog control. Quota presentation is
recomputed from returned media states and server quota conflicts remain authoritative.

## Accessibility, responsive behavior, and localization

Selected thumbnails expose `aria-pressed`. Scoped progress/success uses `role="status"`, failures use
`role="alert"`, affected controls expose pending/disabled state, and the existing dialog focus trap,
Escape behavior, and trigger focus return remain intact. Photo actions and selectors have an
effective 44 by 44 pixel minimum; the existing two-column phone manager reduces to one column below
400 pixels and retains the bottom-sheet presentation without horizontal overflow. EN and RU
catalogues cover loading, unavailable, bounded processing, retry, partial batches, and Make primary.

This does not claim the broader P2.13 application-wide accessibility/responsive pass.

## Verification and deferrals

Focused unit coverage exercises loading/empty/error/retry, upload success and partial failure,
finalisation recovery, terminal failures, bounded polling, authoritative primary/order/type/delete
behavior, delete focus, one-shot grant recovery, live-region semantics, and quota. The repaired
mocked Playwright scenario uses Acquisition `null`, Packaging `[]`, explicit Collection context,
unexpected runtime-error capture, upload/processing/ready/type/primary/delete interactions, selected
thumbnail semantics, 44-pixel controls, and narrow-phone overflow checks.

Caption is intentionally deferred: no evidenced alpha workflow justifies new persistence, API, and
export meaning beyond photo type, order, primary state, and private original filename. Persisted
checksum and duplicate detection are also deferred; duplicates are removable and do not corrupt
data. Public photos, Catalogue images, drag-and-drop, photo search, and P2.8 are not part of P2.7.
P7 owns production storage operations.
