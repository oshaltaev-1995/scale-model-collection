# Mila account, favourites and Saratov presentation

Owner-authorized scope, 11 December 2026: reproduce the finished Figma favourites/account screens locally, retain genuine wishlist operations, implement private name, verified email and password changes, refresh footer/legal presentation and registration feedback. New commits credit Mila's reviewed design and Codex-assisted implementation. No published history is rewritten.

Milestones:

1. Audit 54 Saratov base covers against supplied source hashes. Publish only reviewed replacements/technical normalization through the existing media workflow, preserving UUIDs and history. No new colour-selection features. Owner separately authorized this production-only media update; the later instruction chooses a black base ZIL-117.
2. Apply footer, legal, hero and typography updates using supplied photographs and current Figma. Retain versioned legal acceptance and truthful contact/error states.
3. Implement private account commands with existing cookie/CSRF/origin controls, verified email ownership and session revocation. Deletion remains a recoverable 30-day request, followed by the existing reviewed erasure workflow.
4. Connect account/favourites in a loopback-only review environment with an isolated `*_test` database and `*-test` bucket. Public production catalogue reads remain anonymous; all account writes route to the fixed isolated API, never production.
5. Run focused regressions, migration/security review, both locales, builds and responsive visual checks. Commit/push the private branch and mirror only the allowlisted frontend into Mila's educational repository.

Boundaries: no production account migration/deploy, no real-account credential QA, no automatic final erasure, no social-feature expansion. Original photos, archives, signed URLs and private working evidence remain outside public source exports. Figma names are design references, not authority to change authentication or retention rules.
