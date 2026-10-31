# R4D Public Exchange Action Acceptance — run report

**Run date:** 2026-10-31 (Europe/Helsinki)

**Verdict:** local `PASS`; subsequently independently accepted with cumulative functional R4 at
`701539cda981590eddb3ebdd98bae2eda6a4211f`

**Branch/base:** `codex/renovation-r4d` from independently accepted R4C
`303b49c173827c82e49a71768d500624ade48543`

**Tested application/harness:** `c71a37f2176db2819eb21fc4da7d4195eef82ba7`

**Schema:** unchanged sole/current Alembic head `20261030_0069`; no drift

**Production:** unchanged, `NOT TESTED`, `NOT DEPLOYED`

## Result

R4D reproduces and closes the current eligibility mismatch identified by independent source review.
An authenticated collector without an active public profile previously received
`proposal_state=available` and a Profile **Propose exchange** button even though direct messaging
rejected the send. The red integration test and real browser both reproduced this on the required
base.

The smallest correction makes the public offer projection check the viewer's existing active
profile/current-consent contract set-wise before advertising an action. It does not hide the public
offer, expose a reason, widen sending rights or replace send-time validation.

The complete current acceptance contract and role matrix are in
[R4D package](../packages/R4D-public-exchange-action-acceptance.md) and
[R4 lifecycle/removal contracts](../design/R4-lifecycle-removal-contracts.md).

## Executed evidence

| Command/scope                                                                         | Result                                                         |
| ------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| exact-base `test_proposal_state_is_viewer_specific_symmetric_and_does_not_hide_offer` | red `1 failed`; green `1 passed`                               |
| exact-base real no-profile browser boundary                                           | red `1 passed / 1 failed`; misleading CTA captured             |
| `test_public_exchange.py test_exchange_offers.py test_direct_messaging_api.py`        | `20 passed`                                                    |
| five focused Angular spec files                                                       | `38 passed`, `5` files                                         |
| R4D real PostgreSQL/FastAPI/Angular browser journey                                   | `4 passed`                                                     |
| Ruff format/check + strict mypy                                                       | pass; mypy `177` source files                                  |
| Angular lint                                                                          | pass                                                           |
| localization parity                                                                   | `3,697 EN / 3,697 RU`                                          |
| Alembic heads/current/check                                                           | `20261030_0069`; no drift                                      |
| exact fixture cleanup                                                                 | all targeted database residual counts `0`; storage objects `0` |
| isolated stack stop                                                                   | automation containers and package volumes removed              |

The real browser used actual PostgreSQL, FastAPI, the localized optimized Angular output, Garage,
worker and Mailpit. Successful Exchange/profile/messaging responses were not intercepted or mocked.
No Garage object or external message was created. Controlled state changes used only fixture-owned
accounts and the real owner/block/messaging APIs.

Because no frontend application/template/style/translation file changed, full Angular `683/683`
and optimized web/native builds are inherited unchanged at
`28f01906769a52f584df429f52300e00bc7c16cd` and were not rerun. Existing mocked component tests are
supporting evidence only, distinct from the real journey.

## Journey assertions

- owner UI stores one offer and preserves exact item owner, Collection, lifecycle and visibility;
- eligible visitor sees the direct public-item action in `/u/:handle/items/:publicItemId`;
- cancel creates no conversation/message and restores focus;
- one explicit send creates exactly one contextual message for the exact recipient/offer;
- Profile and Catalogue actions resolve the same item and cancel without sending;
- Guest/self/no-profile/blocked states expose no misleading action while the readable offer remains;
- withdrawal between open and Send produces `409 EXCHANGE_CONTEXT_UNAVAILABLE`, keeps the draft and
  creates no second message;
- capability-disabled behavior remains covered by the focused Exchange service regression.

## Evidence paths

- directory: `artifacts/renovation-2026/R4D-20261031-01/`
- red/green and gate logs: `logs/`
- browser JSON: `metadata/playwright-results.json`
- baseline/final originals: `browser/baseline/` and `browser/final/`
- screenshot/payload manifests and exact cleanup: included in the final evidence ZIP

Five final originals and one baseline original were inspected at source resolution. The final set
covers 1440/390/320 CSS px, RU/EN and Light/Dark. No horizontal page overflow was detected. The
existing narrow Profile card remains visually dense and is left to R6 because R4D changes no UI.

## Limitations and stop

The historical private screenshot, exact route, actor and state remain unavailable; R4D does not
claim to reproduce them. It proves the explicitly defined current public-item workflow. No real
account, Catalogue record, item, storage object or production system was accessed.

The current `AUD9-012` acceptance criteria are satisfied locally; R4D and cumulative R4 closure
remain pending independent review. No R5/R6/R7/R8 work, transfer engine, PR, merge, release or
deployment was started.

## Post-report acceptance clarification

Independent repository/source review subsequently accepted R4D and cumulative functional R4 at
`701539cda981590eddb3ebdd98bae2eda6a4211f`. It reviewed the implementation/test/harness source but
did not rerun the stack or inspect the evidence ZIP, raw logs or original screenshots. The counts
in this report therefore remain supplied execution results rather than independently re-executed
ones.

The real harness demonstrates focus restoration after cancelling the composer, not Tab/Enter
activation of the CTA. The exact Exchange-context policy is also covered by the backend regression;
the browser compares returned context with message history. The fixture's constant
`private_sentinel_exposed` flag is not an independent privacy check. Cleanup residual zero is
attributed to the recorded residual-query output rather than intended-target counts returned by the
cleanup helper.

The original private screenshot/route/actor/state remains unavailable. Production remains
unchanged, `NOT TESTED` and `NOT DEPLOYED`.
