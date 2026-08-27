# Pilot 2 — App-wide UX system and visual consistency

> Historical implementation note: `PRODUCT_UX_SIMPLIFICATION.md` replaces the compact per-tab Item Detail navigation with one unified collector-facing record. The shared shell, tokens, mobile navigation and component principles in this document remain current.

## Outcome

Pilot 2 applies the successful Pilot 1 collector-facing direction across the authenticated application without changing approved domain rules. The application now shares a restrained navy-and-light visual system, clearer action hierarchy, progressive disclosure, and mobile layouts designed independently from desktop layouts.

This package does not start Phase 8 and does not add product fields, cross-collection item movement, catalogue, AI, billing, marketplace, community, public profiles, or native-mobile scope.

## Shared design principles

- Read and browse before editing.
- Keep photos and meaningful collection information ahead of controls.
- Reveal forms and secondary operations on demand.
- Give each local context one clear primary action where practical.
- Preserve backend validation and show actionable failures near the affected work.
- Treat private information as private, not as an error state.
- Keep RU and EN system strings in the established Angular localisation pipeline.
- Preserve keyboard, focus, and touch access while reducing visible control density.

## Shared components and tokens

The project-owned SCSS system now provides shared colour, spacing, radius, border, shadow, content-width, control-height, focus-ring, and breakpoint tokens. Repeated page headers, eyebrows, surfaces, tabs, empty states, form controls, button variants, and feedback treatments use the same visual vocabulary.

The new `DialogFocusDirective` provides a small shared focus-management primitive for modal, drawer, and menu-like dialog surfaces. It moves focus into the opened surface, traps keyboard focus, supports Escape through the owning component, and restores focus to the trigger.

Large route styles remain page-scoped but are built through the global Angular style pipeline. This keeps production builds within the existing component stylesheet budgets without raising or suppressing warnings.

## Desktop shell

The persistent left sidebar remains the single desktop navigation model. Its width, active state, navigation spacing, type, language controls, and account/logout placement are consistent across authenticated routes. Content routes share a bounded workspace with stable horizontal rhythm at 1440 px and 1920 px.

Unauthenticated routes continue to use the separate lightweight auth shell. Existing authenticated-user redirects away from auth routes are unchanged.

## Mobile navigation

The previous dense wrapped navigation is replaced by one compact sticky application header and a Menu button. The button opens an accessible right-side drawer containing all major destinations, Account, language switching, and Logout. The drawer has a labelled dialog role, visible close action, Escape handling, focus containment, and focus restoration.

Desktop navigation is not forced onto narrow screens, and no hover interaction is required.

## Item Detail refinements

Pilot 1 remains authoritative for Item Detail. Overview retains the large photo-first hero, thumbnail strip, identity summary, View mode, contextual actions, and clear private-notes treatment.

Characteristics, History, and Photos now use a compact item context header with thumbnail, name, lifecycle/holding state, Edit, and overflow actions. The full hero is no longer repeated above every tab. On mobile, tabs use a keyboard-compatible horizontal scroller so the active destination remains tappable without a cramped 2×2 layout. Thumbnail scrolling uses intentional spacing and snap behaviour rather than accidental clipping.

Contextual lifecycle, valuation, history, archive, and media operations continue to call the existing APIs and preserve their existing state rules.

## Edit-mode restructuring

General item editing now presents Basic information first. Description and private notes, Additional fields, Acquisition, Packaging, and Characteristics use progressive disclosure. Separately persisted sections are labelled as such, keeping save boundaries honest without redesigning backend aggregates.

Valuation, disposition, history-event creation, and photo management remain outside general editing. The compact header does not repeat an Edit action while already editing. Save, Cancel, validation, and transient success patterns remain consistent with Pilot 1.

## Collections

The Collections workspace now groups collection selection and collection-level actions separately from lifecycle/holding tabs and search/sort/view controls. The current collection and role counts remain explicit. Quick Add stays prominent without competing with every other control.

Desktop retains its bounded table. Narrow screens use identity-first item cards with photo, name, manufacturer/model, scale, condition or lifecycle context, and a compact overflow action. Permanent wide action columns are not carried onto mobile. Gallery cards show only useful identity and state information and use existing primary photos when present.

Cross-collection item movement remains deliberately deferred.

## Home

Home remains operational rather than becoming a second analytics screen. Quick Add, Wishlist entry, default-collection context, global personal search, and recent results use the shared hierarchy and card treatments.

## Wishlist

Wishlist now uses the shared page header, tabs, filters, buttons, cards, badges, and dialog treatment. Wanted-model identity and priority are primary; collection target and optional maximum price remain readable without dominating.

Active entries expose Acquired — convert as the prominent operation. Edit, Dismiss, Reactivate, and Remove appear contextually or in the accessible overflow menu. Mobile cards no longer render a grid of equally prominent action buttons. Fulfilment and dismissal semantics are unchanged.

## Analytics

Analytics retains its Phase 7 query and currency semantics. Scope controls, state summary, composition, valuation, category, and Wishlist sections now share the application surfaces and spacing.

The seven collection-state cards use an auto-fitting grid; an odd final card balances the narrow two-column layout. Secondary analytics sections are accessible disclosure groups, open by default, so mobile users may reduce page fatigue without hiding the state summary. No horizontal charts or new aggregate model were introduced.

## Import and export

Import and export retain immutable preview, mapping, exactly-once application, private-object, and durable-job semantics. The workspace uses shared page headers, tabs, cards, form controls, buttons, status treatments, and errors. The file chooser now matches project controls while retaining its native accessible file input behaviour. The mapping workflow intentionally remains denser than everyday collection screens.

## Account and security

Account is grouped into Profile, Default collection, and Security surfaces. It shows user-facing locale and currency information without exposing technical session internals. The page now exposes the existing server-supported “Log out all devices” recovery action; it does not add a new backend capability.

## Localisation

New navigation, disclosure, Wishlist action, account, and security strings are present in both EN and RU XLF files. Existing user-entered collection, item, history, and Wishlist data remain untranslated. EN and RU production builds validate the touched message catalogue.

## Accessibility

- The application drawer and contextual dialogs manage initial focus, Tab containment, Escape, and trigger-focus restoration.
- Tabs retain real tab semantics and keyboard behaviour.
- Overflow actions use labelled native controls and preserve the important primary action outside the menu.
- Navigation uses semantic landmarks and current-page state.
- Focus rings, labels, validation associations, touch targets, and non-colour state labels remain visible.
- Native controls are styled without replacing their semantics.

This is an accessibility hardening pass, not a claim of certification.

## Visual review

The final headless Playwright review used a safe synthetic account with multiple collections, five curated items, a duplicate, former and archived items, active/fulfilled/dismissed Wishlist states, valuation/history data, private photos, analytics data, and a portable-export job. No private reference-workbook values were used.

Screens were reviewed at 1440×1000, 1920×1080, and the project Pixel 7 profile. The final capture found no document-level horizontal overflow. The review corrected:

- the mobile item action menu being too aggressively hidden in compact mode;
- an unstyled native-looking import file chooser;
- inconsistent navigation-link decoration;
- sticky-header placement in full-page capture output.

Final screenshots are generated locally under `artifacts/ui-review/pilot2/`. The directory is intentionally ignored and screenshot artifacts are not committed.

## Deliberately deferred

- Phase 8 deployment and provider selection;
- final brand, logo, commercial colour system, and domain;
- cross-collection item movement and collection-scoped metadata-transfer policy;
- new collection-item fields or catalogue persistence;
- new analytics domains or backend aggregates;
- AI, billing, marketplace, community, public profiles, and native applications;
- broader account settings beyond current implemented profile/default/security capabilities.
