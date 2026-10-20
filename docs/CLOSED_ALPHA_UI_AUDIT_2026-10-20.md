# Closed Alpha production UI audit correction checkpoint — 2026-10-20

## Scope

This bounded package addresses independent production findings OV-UI-01 through OV-UI-09 without
changing Catalogue identities, reviewer decisions, cohort publications, user media, messages, or
feature activation. Closed Alpha enforcement, Community, and Messaging/Exchange remain enabled.

| Finding | Established cause | Correction and regression evidence |
| --- | --- | --- |
| OV-UI-01 | Reviewer status totals were recomputed from the current 24-row browser page. | The API returns a whole-selection summary before the status filter and pagination; the UI labels selection scope, search semantics, filtered result count, and full-cohort publication separately. A 51-row/3-page DB test covers a partial final page and an unreviewed off-page row. |
| OV-UI-02 | Contacts retained the pre-mailbox activation copy. | RU/EN now expose `support@omaverstas.com`, the configured privacy mailbox, and the current admitted-participant social-feature status. |
| OV-UI-03 | Public and reviewer searches normalized punctuation differently. | Both use one search-only normalizer for case, supported dashes, whitespace, RU/source titles, aliases, issue, and article. UUID-set regression covers `ИЖ 2125`, `ИЖ-2125`, Unicode hyphen, `ИЖ Комби`, and `1500 Комби`. |
| OV-UI-04 | `/account` relied on a component redirect and could remain in bootstrap loading after a failed session probe. | The route uses the authenticated guard, preserves a safe return URL, distinguishes expected guest 401 from network/bootstrap failure, and offers retry without a timeout-based logout. |
| OV-UI-05 | A message references the original ExchangeOffer identity; withdrawal removes that offer and relisting creates a new one. | Unavailable historical context now says the attached offer is unavailable without claiming the collection item is gone or silently rebinding history. Available, unavailable, tombstone, block, and reload behavior remain covered. |
| OV-UI-06 | Comment templates displayed raw UTC strings; replies omitted time. | Comments and replies use the shared localized DatePipe while retaining the original UTC value in `datetime`. |
| OV-UI-07 | The observed label belonged to a superseded client bundle; the current route already uses text contributions. | Current CTA/legacy-route tests retain `/catalogue/media` → `/catalogue/contributions`; ordinary shared-media upload/finalize APIs remain forbidden and personal photos are untouched. |
| OV-UI-08 | Mobile CSS hid the selector label without leaving a visible state indicator. | The shared control displays a theme glyph, keeps an accessible select name and touch target, and is checked in guest and authenticated mobile navigation across themes. |
| OV-UI-09 | Focus restoration subscribed to a render-stability event that could already have occurred. | Restoration is scheduled for the next render frame, targets the previous card or a meaningful summary fallback, and does not steal focus from an active filter. Unit and browser tests assert `document.activeElement`. |

## Data and editorial boundaries

The private collection `1c77062d-06c2-48a3-98eb-2a617f0d2c31`, collection item
`40d20e87-6f0e-4b2e-8b00-22e0c02a1079`, its personal photograph/Catalogue link, and the two
`UI audit 2026-10-20` messages are preservation targets for deployment verification. A17 Exchange
state and all newer owner review decisions must be observed and restored, never reset from this
checkpoint.

`197 -1985`, `CTAPT`, and mixed symbol alphabets in article values are source-review candidates.
They are intentionally not auto-corrected or mass-normalized in this package.

This checkpoint closes the bounded technical UI findings only. It does not by itself close the
remaining P7 or RELEASE-LEGAL items and does not authorize new cohort publication or review
decisions.
