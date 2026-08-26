# English/Russian localisation repair

## Outcome and boundary

English and Russian are complete Angular application locales in normal Docker development,
isolated browser automation, and production output. Both use the same logical routes under
`/en/` and `/ru/`. This package changes presentation and locale preference wiring only; it does
not change collection, lifecycle, Wishlist, history, media, transfer, analytics, or security
semantics and does not begin Phase 8.

## Root cause

The Angular source locale was EN, the RU catalogue covered every extracted message, and
production `ng build --localize` already produced correct `/en/` and `/ru/` trees. The failure
was the serving and navigation model:

- normal Docker ran only the English `ng serve` at `/`;
- the visible RU link opened `/ru/` on that English server;
- the English router treated `ru` as an unknown application route and returned English login;
- E2E masked the mismatch by serving EN and RU at different ports and at each origin root;
- `User.preferred_locale` existed, but the switch neither updated it nor used it for navigation;
- local verification/reset links used router-root paths instead of the locale mounts.

The catalogue was therefore not the primary defect. Compile-time and runtime route assumptions
were inconsistent.

## Locale and serving architecture

Angular native compile-time localisation remains the mechanism. One small project-owned local
gateway starts a watched two-locale Angular build, serves the emitted immutable trees, and proxies
same-origin API/health requests:

```text
http://localhost:4200/       locale chooser
http://localhost:4200/en/    English Angular tree
http://localhost:4200/ru/    Russian Angular tree
http://localhost:4200/api/   FastAPI proxy
```

Deep application paths and refreshes fall back to the correct locale's `index.html`; asset paths
remain locale scoped. Switching language replaces only the locale prefix, retaining the item
UUID, logical route, query parameters, and fragment.

`ng build --localize` continues to emit `browser/en/` and `browser/ru/`. The build also places a
small locale chooser at `browser/index.html`. A future production reverse proxy serves those
artifacts and routes `/api` to FastAPI; no provider, domain, or Phase 8 topology is selected here.

## Preference and root selection

The source of truth for an authenticated preference remains `User.preferred_locale`. An explicit
authenticated switch updates it through the CSRF/origin-protected `PATCH /api/v1/auth/me/locale`
endpoint and writes the non-sensitive `smc-locale` cookie. Anonymous switching writes only that
cookie.

The root chooser applies this deterministic order:

1. authenticated `/auth/me` preference;
2. valid `smc-locale` cookie;
3. supported browser language;
4. English.

It does not use geography. Login remains in the locale explicitly used on the auth page and
synchronises a differing account preference. Logout and guest/authenticated redirects use
Angular-relative routes, so the current locale base is preserved.

## Auth links and transactional email

Verification and reset jobs still use the durable encrypted job boundary and account locale.
Local SMTP and Brevo adapters already provide locale-specific content. Local/automation settings
now generate `/en/verify-email`, `/ru/verify-email`, `/en/reset-password`, or
`/ru/reset-password` links on the functioning same-origin locale gateway. Token lifetime,
single-use, rate-limit, and session-revocation controls are unchanged.

## Display localisation

System labels use stable Angular message IDs and the RU XLF catalogue. Stable API/database codes
remain unchanged. Known lifecycle, holding, condition, acquisition, disposition, priority,
timeline, transfer, and error codes are mapped to localized display text; an unknown code uses a
safe localized fallback instead of being exposed as ordinary UI.

The shared display formatter:

- presents structured exact/month/year/range dates through `en-GB` or `ru-RU` formatting;
- preserves collector-entered approximate `display_text` exactly;
- formats money using locale-aware grouping, retains non-zero fractions up to stored precision,
  removes meaningless trailing zeroes such as `.0000`, and keeps the currency code;
- never formats IDs, article/model numbers, or arbitrary user text as numbers.

Different currencies remain separate and no conversion is performed.

## Terminology

| Concept | English | Russian |
|---|---|---|
| Collection | Collection | Коллекция |
| Duplicate | Duplicate | Дубликат |
| Former items | Former items | Выбывшие модели |
| Archive | Archive | Архив |
| Wishlist | Wishlist | Список желаний |
| Acquisition | Acquisition | Приобретение |
| Disposition | Disposition | Выбытие |
| Valuation | Valuation | Оценка |
| Packaging | Packaging | Упаковка |
| Characteristics | Characteristics | Характеристики |
| Private notes | Private notes | Личные заметки |

User-entered/imported collection names, item identity, seller/source, descriptions, private notes,
categories, and custom characteristics are never translated or mutated when locale changes.

## Completeness and tests

`npm run i18n:check` verifies one-to-one EN/RU catalogue IDs, non-empty RU targets, explicit
catalogue coverage for stable custom IDs, unmarked visible template text, and unmarked visible
accessibility attributes. Production builds validate both locale bundles.

Focused unit, integration, and Playwright coverage verifies locale URLs and preference updates,
CSRF protection, route/query/item-ID preservation, deep-link refresh, user-data preservation,
localized shells/routes/dialogs/codes, money/date formatting, responsive RU layout, and EN/RU
Mailpit verification/reset links. Visual-review screenshots are generated only from isolated
synthetic/mocked data under `artifacts/ui-review/localization-repair/` and are not committed.
