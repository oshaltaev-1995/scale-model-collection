# Legal/contact state and the RKN follow-up

Recorded/read 26 November 2026, Europe/Helsinki. This is a project-state record, not a new legal interpretation or an outgoing communication.

## Public implementation and metadata — confirmed

Existing RU/EN routes are `/ru/terms` / `/en/terms`, `/ru/privacy-policy` / `/en/privacy-policy`, `/ru/contacts` / `/en/contacts`, and community-guidelines routes. Source: UX branch `774a5452cc09d2a3b69161aec2494c080d256a3e`, `frontend/src/app/legal/legal-page.html`, `legal-page.ts`, `frontend/src/app/app.routes.ts`, `frontend/src/locale/messages.xlf` and `messages.ru.xlf`, plus `backend/src/scale_model_collection/legal.py` and `api/legal.py`. Preserve the exact files and existing legal receipts; do not rewrite old acceptance history as a side effect of a handoff or wording edit.

The source names the individual operator **the individual operator named in the public legal page**, says Russian is authoritative, and links registration **10-26-011557**, Order No. 249 of11 November 2026: https://pd.rkn.gov.ru/operators-registry/operators-list/?id=10-26-011557 . The public contact UI includes `support@omaverstas.com`; the runtime privacy contact is `privacy@omaverstas.com`. Do not publish a residential address or copy private correspondence into Git.

A fresh unauthenticated GET at **26 November 2026,10:59:02UTC /12:59:02EET** returned200 from https://omaverstas.com/api/v1/legal/configuration :

| Field                          | Actual returned value      |
| ------------------------------ | -------------------------- |
| operator_name                  | public individual operator |
| terms_version                  | 2026-11-17                 |
| privacy_policy_version         | 2026-11-17                 |
| public_profile_consent_version | 2026-10-17                 |
| privacy_contact_email          | privacy@omaverstas.com     |
| rkn_notification_status        | registry_included          |
| registration_invite_only       | false                      |

The same read-only observation returned200/status ready from `/health/ready`. Source receipt: package `staging/public-legal-health-readback-20261126.json`, to be retained by the package manifest. It confirms public metadata and current open-signup flag, not independent registry inspection, email deliverability, full policy content in the live browser or general legal compliance. A separate authorized read-only server receipt later confirmed runtime image revisions/digests and schema; see RELEASE-RUNBOOK.md and PROJECT-STATE.md. No account was created, consent accepted or live email sent for this handoff.

The public policy source says production application is on Selectel, ordinary media on Yandex Object Storage, independent backups/immutable erasure journal on Cloud.ru, transactional email via Mailganer, Cloudflare authoritative DNS only, and GitHub/GHCR for code/deployment artifacts rather than ordinary user records. These are implemented public statements and historical deployment evidence; changes must be reconciled with actual infrastructure before future edits.

## Owner-provided RKN letter — preserve the attribution

**OWNER-REPORTED / REQUIRES ORIGINAL VERIFICATION:** the handoff instruction supplies this information: RKN response dated **26 November 2026,No. 6047-02/10** confirms registration **10-26-011557** under Order No. 249 dated 11 November 2026. Changing database addresses requires an amendment notification. The wording about a Yandex Cloud address is ambiguous and needs clarification.

The original signed/scanned document was **not located** in this agent's bounded filename search of Desktop and Documents/ChatGPT to depth 3 for РКН/rkn/6047/legal/notification/personal-data names. That search is not a claim that no copy exists anywhere. This record is based on the Owner's excerpt; the letter itself has not been read or legally interpreted. The pasted source instruction is a critical private handoff material. If the parent inventory finds the original, preserve it privately and add its original path, size and SHA to the manifest; only then mark the actual document inspected.

Next responsible person: **Oleg/Owner** supplies/verifies the original and clarifies the exact database-address wording before preparing any amendment. Do not send an inquiry/notification, alter registry data or infer that an infrastructure move has already been declared. Do not invent a postal address, cloud datacentre address, letter body, legal deadline or interpretation absent from the actual document.

## Privacy decisions that survive redesign

A public profile is not automatic consent to publish personal collections or old galleries. New/old collections default catalogue_only. Explicit selected-photo controls and current owner/profile/legal/collection/item/media checks remain. Do not expose purchases, seller details, private notes/documents, EXIF/GPS, original filenames or private original URLs. A photo selected for a public non-archived collection/item is the limited exception, not a new broad default.

The active guest-photo route is a same-origin authorization proxy with `Cache-Control: private, no-store, max-age=0`, checking rights on each request rather than issuing a permanent public S3 URL. Revocation stops new allowed delivery but cannot erase bytes already saved by a visitor. Existing share links preserve their old limited projection and receive no personal photos from a shared DTO. Owner-only media and collection/original-photo export stay owner-only. These boundaries are confirmed in source and 17 November reports; they must not be simplified away by a new shell or Figma flow.

Watermarks and separate image/photo download/save actions were explicitly cancelled in the accepted Pass1.1version 3 instruction; existing browser saving and own export stay. A historical corner-mark proposal remains deferred and is not authorization. Do not reintroduce a central watermark. Existing user-supplied signatures are not to be removed. See PRODUCT-DIRECTION.md for exact decision/source distinctions.

## Open items

- Obtain and privately preserve the actual 26 November RKN letter, if available; preserve Owner attribution until then.
- Clarify the Yandex Cloud address wording and the exact amendment scope using the real letter; Owner action, no correspondence sent in this pass.
- Verify any future policy/infra changes against versioned acceptance/dissemination consent and actual infrastructure. Do not silently rewrite receipts or turn technical hosting statements into unverified compliance claims.
- Preserve the November public legal versions/registration facts when adjusting future design. A new consent version requires an actual justified change, not merely renaming or relocating UI.
