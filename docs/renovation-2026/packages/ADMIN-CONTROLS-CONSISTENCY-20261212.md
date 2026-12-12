# Administration controls consistency

Owner-authorized local visual sweep, 12 December 2026. Author attribution: Oleg Shaltaev.

Inventory all Owner entry points and nested administration states: Management (users, invitations, audit), community moderation, manufacturer/series metadata and logo editors, model metadata/media/confirmation/history, contextual catalogue controls and retained compatibility routes. Use one shared navy/cream, 48px pill-button and form-control style; destructive actions use red. Preserve meaningful icon/card/dropzone shapes and informative source links.

Existing compatibility routes remain absent from primary navigation. Their controls and public shell may be aligned without reviving the removed technical menu or adding factory features. Preserve route authorization, handlers, CSRF, optimistic locks, upload/rights/publication semantics and all actual data. No production deployment or backend changes. Keep local ordinary/Admin accounts and the signed-in Admin browser session.

Reuse existing regression suites; do not add tests that merely mirror CSS. Validate both locales, real nested editor/admin views at desktop/mobile sizes, low-memory localized build and CSS budgets. Mirror only allowlisted frontend into the educational repo. Commit/push normally with Oleg attribution.
