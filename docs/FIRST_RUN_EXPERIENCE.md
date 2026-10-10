# First-run experience

## Status and scope

The first-run experience is implemented as the product bridge between account activation and a
collector's first meaningful private Collection state. It introduces Collection and Catalogue as
one system, conditionally introduces currently enabled Community and Messaging/Exchange
capabilities, and finishes in the existing secure import or Quick Add flows. It adds no database
schema, analytics platform, import parser, feature flag, or deployment behavior.

Production Community and Messaging/Exchange remain independently disabled. Onboarding reads the
same runtime capability response as the application shell and therefore never advertises or links
to a capability that is off.

## Audit findings

- Registration atomically creates the user's localized private default Collection. Email
  verification is followed by sign-in; sign-in now lands on `/home` instead of dropping every user
  directly into Collection management.
- Before this package, a zero-item account saw a normal Collection workspace and generic zero
  search result. It had no product introduction or durable skip/reopen decision.
- The shortest manual path already required only Quick Add, an item name, and Save. No additional
  Collection creation is needed because the default Collection exists.
- Import already starts at `/transfers` and is a real private workflow rather than a decorative
  upload: source upload, safe parsing, sheet/header choice, explicit column mapping, frozen paged
  preview, approval and atomic exactly-once apply.
- Existing Collection, Catalogue, Saved, Following, Community, Messaging and Public Profile
  surfaces already distinguish useful empty/loading/failure states. The highest-value first-use gap
  was Home; it now offers the two real first actions instead of only saying that no items match.

## Eligibility and persistence

Automatic onboarding is evaluated only after an authenticated `/home` load successfully returns
the owner-scoped Collection summaries. It is eligible when all returned Collections report zero
current/duplicate items and this account has no local onboarding decision. A populated collector is
never automatically redirected. Automatic entry does not run from password reset, public/share
links, Community Post links, or other deep links.

State is a versioned, per-user browser preference under
`oma-verstas.onboarding.v1.<user-id>`. Locale and theme are deliberately absent from the value, so a
language/theme change cannot restart the experience. The stored outcomes are:

- `skipped`, only after the explicit Skip action;
- `manual`, only after the first Quick Add request succeeds;
- `import`, only after a reviewed import reaches `completed` with at least one applied row.

Opening, paging through, closing or revisiting onboarding never marks it complete. Storage failure
does not block application use. Account includes a permanent **Open introduction** action, including
after completion or skip.

## Sequence and capability awareness

The sequence is built from one ordered step model:

1. OMA VERSTAS — “Your collection, understood.”
2. Collection — the personal structured record.
3. Catalogue — shared reference knowledge behind a private physical item.
4. Community, only when `community_network_enabled=true`.
5. Exchange/direct contact, only when `messaging_exchange_enabled=true`.
6. Start — **START YOUR COLLECTION / НАЧАТЬ СВОЮ КОЛЛЕКЦИЮ**.

The final action reveals two large keyboard/touch-accessible choices. It does not create data:

- **Upload an existing collection / Загрузить существующую коллекцию** opens the existing private
  Import tab with onboarding context.
- **Create a collection from scratch / Создать коллекцию с нуля** opens Quick Add against the
  existing private default Collection.

No unavailable capability is described as “coming soon”; it is simply omitted. Enabling a runtime
capability later inserts its moment without another onboarding implementation.

## Import promise and control

The collector-facing promise is intentionally limited to the implemented contract:

- Excel `.xlsx` or UTF-8/UTF-8-BOM `.csv`, maximum 20 MiB;
- CSV delimiter auto-detection or explicit comma, semicolon or tab;
- at most 10,000 rows per sheet, 200 columns per sheet and the documented bounded XLSX envelope;
- one required mapped Item name, with every other source column explicitly mapped or ignored;
- source cells beside normalized results, paged without truncating the frozen preview;
- visible row warnings/errors, explicit category/custom characteristic/Tag decisions, and optional
  explicit skip-invalid-rows;
- no item creation before the exact preview hash is approved;
- one atomic application transaction and idempotent retry after commit;
- seven-day source/preview cleanup with no removal of applied canonical records.

Macros, external workbook relationships, malformed/ambiguous input, unsafe ZIP structures,
resource expansion, unsupported encodings and changed source hashes fail closed. Spreadsheet
formulas are located from OOXML and never executed or imported; embedded images are ignored. CSV
formula-looking text remains literal source text. Similar rows are not silently merged and a
re-applied identical source receives a visible warning rather than an invented deduplication rule.

The onboarding copy says deterministic “help structure,” never AI or automatic matching. The
human-readable export workbook is not described as a round-trip import template.

## First success and getting started

After the first successful manual item creation, the returned authoritative Item page displays a
restrained “Your collection has started” state, preserves private-by-default meaning and offers
Catalogue as a secondary action. After a first successful import, the completed immutable summary
adds the same transition and a direct link to the target Collection. Failed, cancelled, zero-row or
merely opened flows do not complete onboarding.

A persistent Getting Started checklist was evaluated and intentionally not added. The default
Collection, two direct start paths, first-success transition and Account reopen link already provide
the functional wayfinding needed for Closed Alpha. A checklist would introduce another persistent
preference and duplicate existing surface state before user evidence shows that it helps. There are
no points, badges, confetti or fake progress rewards.

## Empty-state principles

Home now recognizes a genuinely empty Collection and explains why the workspace is useful, with
direct **Add an item** and **Import existing collection** actions. Collection retains its existing
name-only Quick Add explanation. Import history remains secondary to the clearly labelled upload
form. Other audited surfaces preserve their domain-specific explanations and actions; disabled
Community or Messaging/Exchange navigation and tasks are not rendered.

An empty recommendation, follow, saved, message, Exchange or public projection never implies that
private ownership data is absent. Capability-off is distinct from loaded-zero.

## Theme, brand, mobile and accessibility

The experience uses the platform Light/Dark/System tokens and the approved runtime wordmark plus
primary-light/secondary-dark illustrations. It does not copy or alter another brand asset. Semantic
headings, text progress (“Step N of M”), an ordered progress list, keyboard buttons/links, visible
focus and focus movement to the new heading make the sequence understandable without color or dots.
Skip is always in the top bar. Decorative diagrams and artwork are hidden from assistive
technology; meaningful actions are text-labelled. Reduced motion is respected.

The layout is designed down to 320 px, uses `100dvh`, wraps Russian actions, keeps the action footer
in normal flow, and changes two-column moments/path cards to one column. It does not put the file
picker in a new modal; the existing mobile-safe Import workspace owns upload and keyboard behavior.

Automated coverage uses Chromium phone emulation plus Firefox and WebKit desktop engines. WebKit
automation is not claimed as physical Safari; a physical-device pass remains part of Closed Alpha
device acceptance.

## Privacy and deferred work

No onboarding analytics were added because the product has no general-purpose analytics event
pipeline for this purpose. The local state contains only outcome and timestamp, never Collection
contents or uploaded rows. The walkthrough creates nothing, publishes nothing and changes no
privacy setting.

Deferred: a cross-device onboarding preference, a Getting Started checklist, physical-device
Safari testing, new import formats/templates, AI import, new collectible domains and production
activation. These require evidence or a separate product package.
