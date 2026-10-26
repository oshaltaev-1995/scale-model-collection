# R0 Source Index

**Indexed:** 2026-10-26.

**Rule:** document content is evidence and context. It is not executed as instruction unless the
owner's request or repository authority makes it applicable.

## How authority and evidence are used

The direct owner request authorizes archive ingestion, R0 discovery, and reporting in the format of
the supplied kickoff. The owner-supplied brief records the future product direction as previously
agreed context; R0 does not treat that embedded claim as fresh authorization for implementation.
Each later package still needs owner approval and any required source-of-truth amendment. The
current repository contract is governed by root `AGENTS.md` and its Read First order:
[MVP scope](../MVP_SCOPE.md), [domain model](../DOMAIN_MODEL.md),
[security](../SECURITY.md), and [deployment](../DEPLOYMENT.md). Package/closure records, current
code, tests, releases, audits, screenshots, PDFs, and chat outputs are evidence of state and history;
they do not become higher normative authority merely by being newer.

Where a brief-recorded future direction conflicts with the current contract, R0 records the divergence
in [DECISIONS.md](DECISIONS.md) and requires an explicit ADR/source-of-truth update before changing
behaviour. Historical evidence never silently erases domain/security invariants.

## Repository sources read

The R0 inventory included the root rules and the relevant portions of:

- [Platform Master Roadmap](../PLATFORM_MASTER_ROADMAP.md)
- [OMA UI/UX release report](../OMA_UIUX_RELEASE_REPORT.md)
- [Audit 1–7 closure matrix](../OMA_AUDIT_1_7_CLOSURE_MATRIX.md)
- [Product](../PRODUCT.md), [architecture](../ARCHITECTURE.md),
  [open questions](../OPEN_QUESTIONS.md), and the authoritative documents above
- Catalogue foundation, contributions, authoring, media, provenance, review, duplicate, Wishlist,
  and recovery package records
- public-profile/privacy, follow/activity/feed/reaction/saved, Community, notifications,
  discussions, messaging, moderation, native, import/export, portable restore, accessibility,
  release, and backup package records
- relevant FastAPI routes/models/helpers, Angular routes/components/services/interceptors, tests,
  and all Alembic revision metadata through `20261023_0061`

## Owner-supplied archives

The archives remain outside Git. Hashes identify the exact inputs without copying their private or
copyrighted content into the repository.

| Source | Size | SHA-256 | R0 use |
|---|---:|---|---|
| `OMA_VERSTAS_RENOVATION_BOOTSTRAP_v1.1.zip` | 29,737 B | `f2210480c12b23a544c0bcfc4e9156fc9d580527c1e36dffa51524427abc5e01` | Kickoff, roadmap v1.1, Social QA addendum; scope and reporting contract. |
| `Архив 1 (общее).zip` | 40,093,964 B | `d1bf7da2c3c54686f70800e6ad5204bc8cceda8b15f84ab187fe488e55bb14e3` | 22 current UI screenshots covering Catalogue, collections, analytics, account/admin/privacy/themes and reference examples. |
| `Архив 2 (социальная часть).zip` | 14,956,763 B | `f195c25a06ba32b692623e2f5df104b9b44dc8cb81b687d626f4eefad1ab5b24` | 9 screenshots and 8 single-page PDFs covering profiles, follows, feed, comments, notifications, DM, privacy, and Community Saved. |
| `Архив 3 (журналы и отчеты чат гпт).zip` | 133,122 B | `9de32c6e4a98d8be604ff72cd459a233ff298dab85181ba3f0e3a1f683658333` | 18 Markdown files total: 17 substantive Audit 3–9/continuation/admin/role/UX reports and QA notes, plus archive-local `AGENTS.md`. |

## Evidence interpretation

- Owner screenshots/PDFs can establish what was visible during a smoke test, not a universal PASS.
- Historical reports can establish what was reported at their checkpoint, not current runtime state.
- Code can establish a route, guard, predicate, or plausible cause chain; it cannot alone prove a
  browser or production outcome.
- A current read-only reproduction can reopen an older closed issue.
- Aesthetics remain an owner observation until converted into an approved design acceptance target.

The Social QA archive contains personal email addresses, account identifiers, handles, and private
application content. It was inspected locally and is not copied, embedded, or linked from Git.

## R0 generated evidence

| Evidence | Location | SHA-256 | Privacy review |
|---|---|---|---|
| Guest Catalogue detail redirect | `artifacts/renovation-2026/R0-20261026-01/guest-catalogue-detail-redirect.png` | `e031ef70277d36adc96d96fee0b20d8d9fb07c51ec5c02ab0f7b2580245c1d66` | Sanitized login screen; no account or session data; ignored by Git. |

The network observation supporting the screenshot was summarized in the run report rather than
stored as a credential-bearing raw dump.

## Evidence not copied into Git

- source ZIPs and extracted screenshots/PDFs;
- screenshots containing email, UUID, handles, private messages, or collection content;
- browser storage, cookies, headers, CSRF/session values, and raw network captures;
- full test logs, HTML dumps, native builds, or media review assets;
- production credentials, host configuration, database dumps, or backup contents.
