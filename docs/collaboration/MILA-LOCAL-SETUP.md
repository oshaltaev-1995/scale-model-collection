# Mila’s local repository and workflow

Recorded on **26 November 2026**. Open this folder:

`/Users/olegshaltaev/Code/scale-model-collection-mila`

It is an independent clone of the shared repository, not a fork or another worktree of Oleg’s clone. `origin` remains `https://github.com/oshaltaev-1995/scale-model-collection.git` for fetch and push. The current clean checkout tracks `origin/codex/mila-ux-visual-system` at `774a5452cc09d2a3b69161aec2494c080d256a3e`.

At setup, `origin/main` was `2d7afe9a438d82ca4dfa04a5f419412d177c2cb1`. It is an ancestor of the existing UX/UI branch, which is four commits ahead and zero behind. No merge, rebase, force-push or historical author rewrite was performed to align them. Oleg’s existing folders and global Git identity/authorization were preserved.

## Author identity and push account

Only this clone’s local author configuration is changed:

```text
user.name  = Mila Shaltaeva
user.email = 215505267+mila-1995@users.noreply.github.com
```

The noreply address was read exactly from **mila-1995’s authenticated GitHub Email settings in Safari**. It was not constructed from the username. Git author identity is separate from the authenticated account performing a push. Repository collaborator permission was verified as **Write**.

The clone uses local credential-helper resets and an isolated GitHub CLI configuration. Both the generic and GitHub URL-specific helpers are explicitly configured **inside Mila’s clone**. The effective helper for the actual repository URL is:

```text
credential.https://github.com.helper = (empty local reset)
credential.https://github.com.helper = !env -u GH_TOKEN -u GITHUB_TOKEN GH_CONFIG_DIR=/Users/olegshaltaev/.config/gh-mila /opt/homebrew/bin/gh auth git-credential
```

The generic local helper reset is retained too. The explicit GitHub URL configuration makes the selected helper directly inspectable; authenticated account, repository-permission and remote checks verify the resulting access. No actual use of Oleg’s credentials in Mila’s clone was observed. Oleg’s existing local/global credential configuration is unchanged.

The new configuration directory is mode 0700. **Mila’s isolated CLI authorization is verified.** The Owner completed the device-flow authorization in Mila’s Safari session. `gh api user` returned `mila-1995`, user ID `215505267`; repository permissions returned pull=true, push=true, admin=false. Credentials are stored in macOS Keychain; no token was exported. Oleg’s default CLI account remains `oshaltaev-1995`. This administrative setup is current work authorized by Oleg, not evidence of earlier HTML/SCSS work by Mila.

## Reauthorization only if needed

The setup login is complete. If authorization expires or must be refreshed later, with Mila present restart the device flow in the same isolated configuration:

```sh
env -u GH_TOKEN -u GITHUB_TOKEN \
  GH_CONFIG_DIR=/Users/olegshaltaev/.config/gh-mila \
  gh auth login --hostname github.com --git-protocol https --web
```

Use the displayed device code in **Safari’s verified mila-1995 session**. If the default browser opens Oleg’s Chrome session, use the displayed GitHub device URL in Safari instead; verify the account before authorization. No browser cookies/passwords are extracted. The local helper is already configured; no global `gh auth setup-git` is needed.

Then verify without an empty commit:

```sh
cd /Users/olegshaltaev/Code/scale-model-collection-mila
git status --short --branch
git config --local --get user.name
git config --local --get user.email
git config --get-urlmatch credential.helper \
  https://github.com/oshaltaev-1995/scale-model-collection.git
env -u GH_TOKEN -u GITHUB_TOKEN \
  GH_CONFIG_DIR=/Users/olegshaltaev/.config/gh-mila \
  gh api user --jq .login
env -u GH_TOKEN -u GITHUB_TOKEN \
  GH_CONFIG_DIR=/Users/olegshaltaev/.config/gh-mila \
  gh api repos/oshaltaev-1995/scale-model-collection --jq .permissions.push
git ls-remote origin refs/heads/codex/mila-ux-visual-system
```

These checks passed during setup: the effective URL helper uses the isolated `gh-mila` configuration; the authenticated account is `mila-1995`; repository push permission is true; the private remote UX/UI ref is readable at `774a5452cc09d2a3b69161aec2494c080d256a3e`. A dry-run push to that same existing branch returned `Everything up-to-date`, with no remote change and no test commit. Non-secret verification facts are saved in `MILA-COLLABORATION-20261126/mila-git-auth-verification-v1.json`.

**Plain `gh` still defaults to Oleg’s normal CLI account.** For Mila’s GitHub CLI actions, always use the explicit isolated prefix below. The local Git credential helper handles `git` authentication separately; it does not change plain `gh` account selection.

## Start the first real task

[Issue #1 — Define the sitemap and guest/member flows](https://github.com/oshaltaev-1995/scale-model-collection/issues/1) is the first Ready task. After authentication and a clean-tree check, fetch and use the baseline agreed with Oleg:

```sh
git fetch origin
git status --short --branch
git switch -c mila/1-sitemap-user-flows origin/main
```

Create the branch inside Mila’s clone. Keep `codex/mila-ux-visual-system` as the preserved historical branch. If work is already in progress or refs differ from the agreed baseline, resolve that before switching; do not automatically merge/rebase just to remove divergence.

For a real finished slice, commit with its actual current author/date, mention `#1`, then:

```sh
git push --set-upstream origin mila/1-sitemap-user-flows
```

For that real completed slice, create the PR through Mila’s isolated CLI context and request Oleg’s review:

```sh
env -u GH_TOKEN -u GITHUB_TOKEN \
  GH_CONFIG_DIR=/Users/olegshaltaev/.config/gh-mila \
  gh pr create --repo oshaltaev-1995/scale-model-collection \
    --base main --head mila/1-sitemap-user-flows \
    --reviewer oshaltaev-1995
```

Enter an English title and body describing the concrete result/checks, link the issue and attach Figma/file links. Use `Refs #1` while review is open; use `Closes #1` only when that PR’s accepted result actually completes it. Oleg owns application integration, CI and deployment. Do not create empty commits or pre-create unused branches. The command above is the future task workflow; this setup does not create a PR or commit in Mila’s name.

The collaboration documents are prepared in Oleg’s separate `codex/mila-collaboration-setup-20261126` documentation branch for review. Mila’s clone remains on the original UX/UI branch until she begins a real task; no documentation merge into it was performed.

## Time and visual review

Use the existing [OMA VERSTAS — UX/UI project](https://app.clockify.me/projects/6afad0013a95b3f50fbd5a7e/edit#tasks), task **Sitemap & User Flows**, with `#1` or the issue URL in the description. Record actual work, not the estimate or the assistant’s runtime. Daily estimates use Timesheet and clearly say they are retrospective Owner estimates; no invented clock-in/out times are added.

Use the existing saved isolated stand when Oleg makes it available. Do not reset the manual development database or duplicate production data. This setup pass does not claim that a new local application stack was installed or started.
