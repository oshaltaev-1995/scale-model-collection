# Pilot 1 Item Detail Redesign

> Historical implementation note: `PRODUCT_UX_SIMPLIFICATION.md` supersedes the permanent item tabs described below. Pilot 1's photo-first View/Edit, contextual-action, validation and media-management principles remain in force.

## Purpose

This focused pilot package makes Item Detail a collector-facing reading experience, fixes two reported pilot defects, and preserves the approved collection, lifecycle, history, and private-media semantics. It does not start Phase 8 or add domain scope.

## Pilot problems addressed

- Authenticated users could open guest authentication routes and see an inappropriate login or account-recovery form inside an authenticated shell.
- A valid-looking Overview edit could return HTTP 422 after Acquisition had already saved, leaving contradictory feedback.
- Item Detail opened as a long set of permanently editable administrative forms.
- Anchored headings exposed every section at once instead of switching content.
- Photo viewing was mixed with reorder, primary, type, and delete controls.
- Valuation, disposition, and custom-event entry forms were permanently visible.
- Common and specialist fields had equal visual weight, while Russian pilot screens retained English system labels.

## Authenticated auth-route behaviour

The auth session bootstrap and guest-route guard previously had no shared initialization boundary. Auth routes were static and could render before or independently of the authenticated session state.

Authentication initialization is now an idempotent shared operation. `/login`, `/register`, `/verify-email`, `/forgot-password`, and `/reset-password` use a guest-only guard that waits for initialization and redirects an authenticated user to `/home`. Session and CSRF checks are unchanged. Logged-out auth pages continue to use the unauthenticated shell, without protected navigation or Logout.

## HTTP 422 root cause and correction

The backend historical-date contract correctly requires canonical boundaries. In particular:

- `month` requires the first and last day of the selected month;
- `year` requires January 1 and December 31 of the selected year;
- a range requires both boundaries;
- approximate dates require collector-friendly display text.

The item form allowed a pilot to select `month` or `year` while sending a single raw date and a null end boundary. The backend therefore rejected the otherwise valid Overview update with 422. The client now converts the user's precision intent into canonical boundaries and performs local section validation before sending. Backend validation was not weakened.

Overview updates also use an explicit allowlist rather than serializing the loaded read model. Acquisition and Packaging remain separate API save boundaries with section-specific feedback, so saving one section cannot silently overwrite another.

## View and edit architecture

`/items/:itemId` opens in read-only View mode. Its desktop hero presents the primary private photo and nearby thumbnails beside the item's meaningful identity fields and compact actions. Blank optional labels are omitted.

`Edit` enters an explicit edit workspace. `Cancel` discards the draft without persistence. A successful basic-information save refreshes View mode. Acquisition and Packaging have clearly labelled independent save sections because they remain authoritative records with separate APIs.

Fields are grouped as follows:

- Basic information: name, manufacturer, model number, scale, colour, production date or period, article number, condition, collector category, description, and private notes.
- Additional fields (collapsed by default): prototype brand, prototype model, series, and vehicle type.

The optional advanced fields remain supported by the domain and transfer formats, but no longer dominate routine collection maintenance.

## Tabs and information hierarchy

The primary tabs are Overview, Characteristics, History, and Photos. They use tab roles, selection state, associated tab panels, visible focus, and Left/Right arrow navigation. Only the active panel is rendered. The selected tab is represented by a query parameter so the state remains linkable without creating separate routes.

Overview renders compact cards only for meaningful data, including production, Acquisition, current valuations, category, article number, and Packaging. Description and clearly differentiated Private notes appear only when present. Monetary values remain currency-labelled and are not combined.

Characteristics displays standard advanced information and custom characteristic name/value rows in View mode. Editing is explicit and empty characteristic actions are not shown as a permanent form.

History uses the existing assembled authoritative timeline: Acquisition, PackagingRecord, Valuation, Disposition, and CustomEvent. It does not introduce a competing history source.

## Contextual actions

The persistent actions are `Edit`, `Add event`, and an accessible overflow menu. The overflow contents depend on lifecycle, holding role, archive state, and soft-deletion state. Examples include moving an owned item between curated collection and duplicates, adding a valuation, recording a chosen disposition, archiving a former item, voiding a disposition, unarchiving, deleting an archived former item, or restoring a recently deleted item.

Disposition begins only after the collector chooses Sell, Exchange, Gift, or Mark lost. The responsive dialog then shows fields relevant to that disposition type. Valuation and CustomEvent entry use the same explicit contextual pattern. Existing backend rules remain authoritative.

## Photo viewing and management

The hero and Photos tab are clean galleries in normal View mode. Reorder, set-primary, photo-type, delete, and upload controls appear only after `Manage photos` is selected. Leaving management returns to the uncluttered gallery. Existing quota, private signed-access, derivative, and deletion behaviour is reused unchanged.

## Localisation

Touched Item Detail, photo, history, lifecycle, action, validation, authentication-route, navigation, and edit-mode system strings use the existing Angular localization architecture. Russian translations were added for the redesigned screen; user-entered item data is never translated.

## UI-reference concepts incorporated

The implementation follows the references' structural direction rather than copying generated decoration:

- retained left desktop navigation;
- large photo-first hero with an adjacent identity summary;
- compact contextual actions;
- restrained light surfaces, rounded containers, and clear whitespace;
- real tabs followed by concise information cards;
- deliberate mobile stacking of photo, summary, tabs, content, and actions.

No fictional reference fields, final brand system, logo, or marketing palette were adopted.

## Intentionally deferred

- Cross-collection item movement remains out of scope.
- No new media backend capability, analytics domain, import/export architecture, or domain field was introduced.
- Production provider choices and final branding remain open.
- Phase 8, catalogue, AI, billing, marketplace, community, public profiles, and public media remain outside this package.
