# Platform P2.2 — Collection Management UI

## Outcome

Platform P2.2 is complete on top of the frozen Collector Cabinet baseline. The package closes the
remaining collection-management interaction gaps without changing the Collection domain, API,
database schema, slug behavior, or item architecture.

## Completed behavior

- Collection creation accepts the existing optional description contract, enforces the backend
  name and description limits, prevents duplicate submission, supports cancel/reset, focuses the
  name field on open, and selects the authoritative created record after reload.
- Collection details use drafts initialized from the selected authoritative record. Save maps an
  empty description to `null`; cancel discards edits; selection changes and successful saves reload
  authoritative values.
- Create, update, default, archive, restore, and delete operations expose one component-local pending
  state, disable conflicting actions, clear stale feedback, announce progress/results, and restore
  controls after success or failure.
- The actual active default is shown with localized text. The UI never invents a fallback default,
  reports malformed default state, and clears that warning after authoritative repair.
- Archive/default/delete conflicts use stable backend error codes. Permanent-delete confirmation
  does not claim that emptiness is already known.
- Archived collections remain visible for owner management and history, while the shared active
  target helper continues to exclude them from Quick Add, import, Wishlist conversion, and other
  inbound-target selectors.
- Editing a Wishlist record whose saved target is archived or unavailable starts with an undecided
  target and an explanation. The persisted record is unchanged until the user submits the edit.
- New state, error, help, and accessibility strings are complete in EN and RU. Toggle controls expose
  `aria-expanded` and `aria-controls`; progress and results use live status semantics.

## Verification boundary

Focused component tests cover default selection and malformed-state repair, all Collection mutation
states, authoritative edit drafts, archive/restore/delete behavior, active-target separation,
initial loading, and the archived Wishlist preference. A stateful mocked Playwright workflow covers
the complete Collection management path at desktop and the localized keyboard/mobile boundary at a
Pixel 7 viewport, including horizontal-overflow checks.

No backend file or API contract changed, and no Alembic migration was created.
