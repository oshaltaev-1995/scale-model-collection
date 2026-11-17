# Closed Alpha legal minimum

**Package date:** 2026-11-10
**Status at the package date:** legal minimum deployed for controlled Closed Alpha; Community and Messaging/Exchange
are active only for invited participants. Broader external-use jurisdiction and qualified-review
questions remain unresolved. The separately owner-approved voluntary project-support channel is
governed by `SUPPORT_PROJECT_CHANNEL_PREFLIGHT.md` and does not change that status.
**Authoritative language:** Russian

**2026-11-17 candidate:** Terms and Privacy Policy advance to version `2026-11-17`. Current
acceptances are append-only alongside earlier receipts. The version of the separate,
optional public-profile dissemination consent remains `2026-10-17`. The open-registration
candidate provides a separate admission switch for later activation under the deployment
runbook.

## Product boundary

OMA VERSTAS is a collector platform operated by the individual Шалтаев Олег Алексеевич. It provides
accounts, personal collections and photographs, a reference Catalogue, deliberately public
profiles and collections, Community content, following, Feed and notifications, direct messaging,
moderation/reporting, and non-binding exchange interest. It is not a marketplace, payment
processor, escrow service, delivery provider, appraiser or transaction guarantor.

The public legal routes are `/terms`, `/privacy-policy`, `/community-guidelines` and `/contacts`.
They are available before authentication in both localized builds. The authenticated `/privacy`
route remains the separate product control surface.

## Actual processing and provider inventory

| Function                   | Current production component | Boundary represented publicly                                 |
| -------------------------- | ---------------------------- | ------------------------------------------------------------- |
| Application and PostgreSQL | Selectel VPS                 | Primary application/account processing                        |
| Production media           | Yandex Object Storage        | Private object storage with controlled delivery               |
| Independent backup         | Cloud.ru                     | Encrypted recovery copies under the configured lifecycle      |
| Erasure journal            | Cloud.ru                     | Immutable mandate/evidence used for restore reconciliation    |
| Transactional email        | Mailganer                    | Outbound verification, recovery and product notifications     |
| DNS                        | Cloudflare                   | Authoritative DNS only; application proxying is not claimed   |
| Source/release artifacts   | GitHub and GHCR              | Code and immutable images, not the ordinary user-record store |

No third-party advertising or analytics tracker is declared by the current browser implementation.
Essential cookies support the server session and CSRF boundary. The application also uses local
storage for locale, theme and onboarding choices; bounded session storage for return navigation;
IndexedDB plus OPFS (or an IndexedDB byte fallback) for device-local Collections and photos; and a
service-worker cache for application files. These facts do not justify a cosmetic tracking banner,
but they are now described expressly in the public policy.

Community `For You` is a separate first-party profiling operation: the server derives private
interest signals from collection and Community activity, ranks eligible Posts, records a meaningful
render only after the client acknowledgement, and retains impression rows for 90 days. Interest
signals and rank features are not public profile fields and are included in account export/erasure
according to the implemented contracts.

## Territorial-scope assessment recorded on 2026-11-10

Owner-supplied facts, recorded on 2026-11-10: the operator is permanently based in Russia, manages
the project from Russia, aims the service at a Russian audience, and expects use by people in the EU
to be incidental. Repository/runtime inspection found no EU establishment or EU-targeted promotion.
An EN interface, multiple currencies and worldwide technical availability are relevant indicators
but do not, without more, establish an intentional offer to people in the EU.

The assessment follows the EDPB's
[Guidelines 3/2018 on GDPR Article 3](https://www.edpb.europa.eu/documents/guideline/guidelines-32018-on-the-territorial-scope-of-the-gdpr-article-3-version-adopted_en):

1. **Article 3(1), establishment:** not established on the verified Owner facts. This conclusion
   depends on the absence of a stable EU arrangement involved in the processing.
2. **Article 3(2)(a), offering goods or services:** not established on the verified product and
   promotion facts. Mere accessibility and language support are not treated as sufficient.
3. **Article 3(2)(b), monitoring:** a concrete applicability risk exists. `For You` intentionally
   reuses collection and Community behaviour to infer preferences and personalize ranking. The EDPB
   states that monitoring does not require an intention to target the EU; it requires an EU-located
   person's behaviour in the EU plus a specific collection/reuse purpose such as behavioural
   analysis or profiling. Therefore this processing may fall within Article 3(2)(b) for an incidental
   user while that user is in the EU.

This repository assessment is not qualified legal advice. Before enabling `For You` for a person
known to be in the EU, qualified review must determine the applicable GDPR obligations and an
operational boundary (including any Article 27 representative analysis). The current default-false
Community capability remains the available fail-closed product boundary; the assessment does not
claim that ordinary account processing is brought into GDPR scope merely because the site can be
opened from the EU.

## Acceptance and dissemination model

- Registration requires two separate, unchecked actions: acceptance of the current Terms and
  acknowledgement of the current Privacy Policy. Both document versions and timestamps are stored
  as append-only evidence with the account creation transaction.
- Existing accounts are not silently backfilled. Their Account page requires the same two current,
  unchecked actions before Closed Alpha social operations are authorized.
- Acceptance of Terms is not represented as consent to publish a profile.
- Creating or reactivating a public profile requires a separate unchecked, versioned consent that
  names exactly the populated profile fields made available to an unlimited audience.
- Adding a new optional public field requires a new grant. Revocation is append-only, immediately
  makes the profile inactive, and a later reactivation requires a new grant.
- The consent migration conservatively makes legacy active profiles inactive without deleting any
  profile data; their owners can publish again only by recording the current field-specific grant.
- Public profiles and collection visibility remain opt-in and private-by-default controls remain
  independent.

## Verified Russian-law inputs

The implementation was checked against the current text of Federal Law No. 152-FZ, including:

- [Article 18.1](https://www.consultant.ru/document/cons_doc_LAW_61801/eeeebe22bf738fd65bb66b95cc278911ae2525ee/):
  publication and unrestricted access to the operator's processing policy and
  implemented protection information;
- [Article 6](https://www.consultant.ru/document/cons_doc_LAW_61801/315f051396c88f1e4f827ba3f2ae313d999a1873/):
  processing necessary to conclude or perform an agreement at the data subject's
  initiative, without using that basis to silently authorize public dissemination;
- [Article 9](https://www.consultant.ru/document/Cons_doc_LAW_61801/6c94959bc017ac80140621762d2ac59f6006b08c/):
  consent must be specific, informed, conscious and unambiguous, and the operator must
  be able to prove receipt;
- [Article 10.1](https://www.consultant.ru/document/cons_doc_LAW_61801/591acc70f577873c1ee54765eda110b7a0271eaf/):
  dissemination consent is separate from other consents, must let the data subject
  choose categories/conditions, and can be withdrawn;
- [Article 18(5)](https://www.consultant.ru/document/Cons_doc_LAW_61801/cbf4e15b7c330f9372e876cdf2bc928bad7950ef/):
  collection of Russian citizens' personal data using databases located in Russia;
- [Article 12](https://www.consultant.ru/document/cons_doc_LAW_61801/e4ebbe1780de623c7cf32a59ca82a7bb523a25dd/):
  separate cross-border-transfer conditions and notification duties when an actual
  foreign flow exists;
- [Roskomnadzor Order No. 18 of 24 February 2021](https://www.consultant.ru/document/cons_doc_LAW_382687/37752db178121f5758180844db843703ca3f46e5/):
  requirements for the content of a dissemination
  consent.

Repository documentation records legal inputs and implementation decisions; it does not declare
regulatory approval or replace qualified advice.

## Retention represented by the implementation

Only periods already enforced by the product are stated publicly: 24-hour email verification,
60-minute password reset, 24-hour generated exports, 30-day account-deletion recovery, the normal
90-day moderation-evidence lifecycle unless a documented hold applies, and configured backup
expiry followed by restore-time erasure reconciliation. No unsupported general retention period is
invented.

## Open operator/legal decisions

1. The Roskomnadzor notification was submitted through ESIA on 2026-10-13. The later
   registry inclusion for Шалтаев Олег Алексеевич is recorded under No. 10-26-011557,
   Order No. 249 of 11 November 2026, based on Owner-supplied evidence.
   [Public operator registry record](https://pd.rkn.gov.ru/operators-registry/operators-list/?id=10-26-011557)
2. `support@omaverstas.com` is operational, with `privacy@omaverstas.com` delivered into the same
   monitored mailbox. Inbound SMTP, IMAPS, authenticated submission through the dedicated
   Mailganer relay and independent mailbox backup have been verified. Mailganer remains the
   outbound relay and transactional provider, not the inbound mailbox host.
3. No residential address is published. The Owner's current operator-location facts are recorded in
   the territorial-scope assessment above. The concrete `For You` monitoring issue still requires
   qualified review before that operation is enabled for a person known to be in the EU.
4. No `.fi` alpha mailbox is in scope. The controlled alpha matrix is the permanent Owner/Admin,
   one Moderator + Catalogue Reviewer, two ordinary users and an anonymous guest. Exact invitee
   addresses remain an operator input and are never inferred from similar account names.
5. Controlled social activation is operational for the owner-controlled account matrix. P7.19,
   P7.20 and RELEASE-LEGAL remain open because this functional evidence is not qualified legal
   approval and the Finland/Russia jurisdiction review remains unresolved.
6. A public RU/EN project-support information page and an owner-approved Ozon voluntary-support
   channel are published in production. The supplied QR decodes exactly to the
   supplied URL; Ozon's official material explicitly describes this product for tips, collections
   and donations. The owner reports qualified Russian-law advice to activate the no-consideration
   channel. Exact evidence and the fail-closed activation/rollback procedure are documented in
   [`SUPPORT_PROJECT_CHANNEL_PREFLIGHT.md`](SUPPORT_PROJECT_CHANNEL_PREFLIGHT.md). This does not
   turn OMA VERSTAS into a marketplace or payment processor and is not a general approval for
   commercial receipts.

## Activation and rollback contract

The production environment installer accepts social activation only through
`--activate-closed-alpha-social` together with `--privacy-contact-email` for a verified inbound
mailbox. Preflight requires both social flags to change together, keeps
`SMC_CLOSED_ALPHA_ENFORCED=true`, and rejects activation without the contact. The OFF rollback is a
reviewed environment rotation without the activation option, followed by replacement of only the
API/worker runtime under the existing P7.18 runbook; it does not delete accounts or content.
