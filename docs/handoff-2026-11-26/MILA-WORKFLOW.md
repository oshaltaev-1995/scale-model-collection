# Mila workflow — reuse the completed setup

Recorded/read 26 November 2026, Europe/Helsinki. **CONFIRMED:** the organizational setup exists. Do not clone again, recreate its issues/tasks/time, rewrite history or repeat the earlier setup under Mila's name.

## Mandatory source ref

The authoritative setup is branch `codex/mila-collaboration-setup-20261126`, commit **`a969f767ed002ac3af734c9b733a63c330484592`**, containing:

- `docs/collaboration/README.md`
- `docs/collaboration/MILA-LOCAL-SETUP.md`
- `docs/collaboration/NOVEMBER-2026-RETROSPECTIVE.md`
- `docs/collaboration/GITHUB-CLOCKIFY-MAP.md`

At the setup baseline these files were absent from both main (`2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`) and `codex/mila-ux-visual-system` (`774a5452cc09d2a3b69161aec2494c080d256a3e`). A new chat reading main alone must not infer missing setup. Read the preserved exact ref/bundle and copied documents in the handoff materials. The local documentation worktree is `$HOME/Code/scale-model-collection-collaboration-20261126`; its availability is supplementary to the independent package.

## Identity and authorization

Mila opens `$HOME/Code/scale-model-collection-mila`, an independent shared-repository clone, not a fork. Its clean setup checkout tracks existing `origin/codex/mila-ux-visual-system`; it was four commits ahead of main and zero behind. No alignment merge/rebase was performed.

Local author: **Mila Shaltaeva**, `215505267+mila-1995@users.noreply.github.com`. This exact address was read from authenticated Mila GitHub Email settings. Git author identity and the account used for push are separate. The isolated device login was completed by the Owner in Mila's Safari session, and `gh api user` returned `mila-1995`/ID `215505267`; repository pull/push true, admin false. A read of the existing ref and a no-change dry-run push passed, with no empty test commit. Oleg's normal identity/auth stayed unchanged. Credentials remain in macOS Keychain and must not be exported into this package.

The clone's local generic and GitHub-URL helpers are reset and use:

```text
!env -u GH_TOKEN -u GITHUB_TOKEN GH_CONFIG_DIR=$HOME/.config/gh-mila /opt/homebrew/bin/gh auth git-credential
```

**Plain `gh` may still be Oleg, even from Mila's folder.** Use the explicit isolated context for Mila CLI operations:

```sh
env -u GH_TOKEN -u GITHUB_TOKEN \
  GH_CONFIG_DIR=$HOME/.config/gh-mila \
  gh api user --jq .login
```

Git remote remains `https://github.com/oshaltaev-1995/scale-model-collection.git`. Local `git` uses its configured helper; it does not change global `gh` selection. No cookies/passwords were taken from Safari. Do not change Oleg's global Git or default CLI account. Reauthorize through the standard device flow only if actually required; see the exact local-setup guide.

## Board, issues and Clockify — already saved

Board: https://github.com/users/oshaltaev-1995/projects/1 . Name **OMA VERSTAS — UX/UI & Frontend**. Status order: Backlog, Ready, In Progress, In Review, Done. Verified setup count: 12/1/0/8/0. Oleg Admin and Mila Write on the private board; repository collaborator Write was independently checked. Auto-add targets open issues from this repository assigned to mila-1995.

All 21 English issues are assigned to mila-1995 and open. Future issues #1–13: sitemap/flows; style guide; Figma Home/navigation; catalogue/manufacturer/series; model details; wishlist/collection; account/auth; clickable prototype; shared HTML/SCSS; catalogue/model templates; personal/auth templates; responsive/accessibility review; final docs/demo. Retrospectives #14–21 cover confirmed implementation sources plus Owner-reported participation, with separate review acceptance still open.

Milestones (no invented deadlines): [Design Foundation](https://github.com/oshaltaev-1995/scale-model-collection/milestone/1), [Figma Design](https://github.com/oshaltaev-1995/scale-model-collection/milestone/2), [HTML/CSS & Validation](https://github.com/oshaltaev-1995/scale-model-collection/milestone/3).

Clockify workspace **OMA VERSTAS**, ID `64f03db0794d12640b3ab4c6`; existing project **OMA VERSTAS — UX/UI**, ID `6afad0013a95b3f50fbd5a7e`: https://app.clockify.me/projects/6afad0013a95b3f50fbd5a7e/edit#tasks . Eight existing task IDs were retained and renamed in English; six missing directions added. All 14 tasks belong to Mila user `6afacca36d196c44b3a8dd19`. No matching second Web-projekti — OAMK2026 project was found in that workspace; do not create one merely because it was mentioned earlier.

| Work date Helsinki | Duration | Entry ID                   |
| ------------------ | -------- | -------------------------- |
| 1 November 2026    | 3h       | `6b0802d2b5ecb0df9f18014f` |
| 2 November 2026    | 2h       | `6b08039bb5ecb0df9f1a15c6` |
| 3 November 2026    | 4h       | `6b0804cbb5ecb0df9f1d2056` |

Total **9h / 32,400s**, saved/verified 26 November from Mila's Timesheet session, linked to [#21](https://github.com/oshaltaev-1995/scale-model-collection/issues/21). Descriptions explicitly say “Retrospective entry. Duration estimated by the project owner.” Clockify's generated clock-in/out values are system defaults, not observed work times. Baseline November Mila report was empty; three distinct final IDs were read back. Do not add 9h again. Other November durations remain **Time pending**; no December worked-time entry was created. Full task-ID/issue map is in the preserved GITHUB-CLOCKIFY-MAP.md. The Owner independently checked the published tasks/board/time and supplied a confirming review before this migration.

## Start the first task

First Ready task: [#1 — Define the sitemap and guest/member flows](https://github.com/oshaltaev-1995/scale-model-collection/issues/1). After checking clean state and identity, create one thematic branch from the base agreed with Oleg, e.g. `mila/1-sitemap-user-flows` from `origin/main`. Keep the historical UX/UI branch. Make a real small change, link the issue with Refs/Closes as appropriate, push normally and open an English PR using the isolated Mila CLI prefix; request Oleg's review. Link Figma/files, acceptance checks and the issue in Clockify **Sitemap & User Flows** actual work entries. Do not precreate empty branches or commits.

Mila owns UX/UI, Figma and HTML/SCSS, not TypeScript/API/backend/integration. Oleg reviews/integrates/releases. A static prototype must not duplicate Angular business logic; .ts inline-template extraction requires Oleg integration. The current setup/documentation was performed on Oleg's instruction with real current authorship and is not historical coding by Mila.

## Homepage clarification and unresolved evidence

The Owner explicitly authorized adding homepage HTML/SCSS to [#9](https://github.com/oshaltaev-1995/scale-model-collection/issues/9): “Implement the homepage HTML/SCSS from the approved Figma design, including responsive layouts and guest/member states.” **CONFIRMED on 26 November:** the parent operator updated the expected result, Scope and Acceptance criteria and read the issue back from GitHub as Oleg. It stays open, assigned to mila-1995 in milestone 3; other fields are preserved. This is an actual small planning change, not a new completed implementation or worked-time entry. The verification receipt is `private/github-issue9-change.json` in this package. No Clockify time was changed.

The old eleven implementation commits are already on main; nine contain mixed UI/technical work. Their Git author/committer remain Oleg. Owner-reported Mila UX/UI discussion/review and independent HTML/SCSS contribution are documented separately. **Branch in use by 15 November 2026; exact creation date not verified.** Original reflog observation is not a server creation event. Exact personal review dates/completion, further hours, original PR associations, and authoritative course/GitLab/report/demo requirements remain unverified. Do not invent them or close reviews merely because implementation exists.

Evidence sources: completed setup four Markdown files at exact ref; canonical `artifacts/renovation-2026/MILA-COLLABORATION-20261126/completion-v1.json`, `mila-git-auth-verification-v1.json`, `clockify-postcheck-v1.json`, and final GitHub/Clockify snapshots. These are dated facts, not a fresh re-login or new time-entry operation by this handoff.
