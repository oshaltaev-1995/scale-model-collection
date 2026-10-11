# Scale Model Collection — Open Questions

## Status

This register contains only decisions that remain unresolved after the owner-decision reconciliation and completion of Phase 7 on 2026-08-23. Resolved questions are intentionally absent; Git history preserves the earlier options and rationale.

None of these questions blocked completed Phases 0–7. Production and public/commercial launch gates remain blocked where stated below.

## OQ-INF1 — Which production providers and physical placement will be used?

Platform P7.1 approved the logical modular-monolith topology in
`PLATFORM_P7_1_PRODUCTION_TOPOLOGY.md`. The unresolved choices below are physical/provider
implementation decisions; they do not reopen that logical boundary.

### Decisions still required

- existing VDSina VPS versus a dedicated VPS, after measuring the actual host;
- activation/contract acceptance of the P7.7-selected Yandex Object Storage `ru-central1`
  target (no account, bucket or credentials are active yet);
- encrypted off-server backup-storage provider;
- live activation of the owner-selected Yandex Cloud Postbox transactional adapter: authenticate
  `omaverstas.com`, publish the account-generated Easy DKIM plus reviewed SPF/DMARC records,
  install a dedicated worker-only static key via P7.9, and verify controlled delivery/error handling;
- live certificate issuance/renewal and deployment of the P7.5-selected Nginx edge (the proxy
  implementation itself is no longer open);
- provider geography;
- registration/control and live DNS for the P7.4-selected `omaverstas.com` domain; the public brand
  is OMA VERSTAS.

### Why it matters

These choices affect isolation, capacity, data location, recovery procedures, email deliverability, TLS/routing, cost, and operational ownership. Choosing without measurements or provider terms would create false certainty.

### Recommendation, not a decision

Before selecting physical placement and providers, measure the existing VDSina VPS and choose the
smallest placement that satisfies documented capacity, isolation, backup, and restore criteria.
Keep application interfaces provider-neutral. Do not add Redis, RabbitMQ, Kubernetes, or
microservices for MVP.

### Gate

This question does not block local Docker or the provider-neutral email/storage adapters. It blocks
final physical placement, provider-specific configuration, and external launch readiness.

## OQ-LEGAL1 — What final legal/privacy policy applies to public or commercial launch?

### Decisions still required

- final privacy notice and terms for the launch markets;
- controller/contact details and lawful-basis wording;
- retention/account-closure language, including the provisional 30-day recovery window;
- processor/subprocessor and international-transfer disclosures;
- cookie/session disclosure and any consent requirements;
- user-rights and deletion procedures;
- final shared Catalogue-media declaration/terms wording and intended reuse licence;
- evidence/attribution/takedown handling and whether approved own-work media survives account
  deletion or a later submitter withdrawal request;
- whether provider geography changes the required safeguards.

### Why it matters

The application stores account data, private collection records, images, provenance, and transactional email metadata. Generic templates do not establish that the actual product and providers comply with applicable law.

### Recommendation, not a decision

Run invite-only private beta under the documented operational controls. Obtain qualified legal/privacy review before public or commercial launch, after providers, geography, brand, and domain are selected.

### Gate

This does not block an invite-only private beta. It blocks public/commercial launch.

## OQ-DOM1 — How should an existing item move between collections?

### Decision recorded for future implementation

Collection categories and custom-characteristic definitions are scoped independently to each collection. Moving an existing physical item therefore needs an explicit policy for a source category and characteristic values that have no identical target definition.

Movement is same-owner only and keeps the existing physical-item identity. Initial safe behavior has
no automatic name-based mapping and no silent clearing. A move can proceed only when scoped
category/characteristic assignments are already compatible; incompatible metadata produces an
explicit conflict.

### Why it matters

Silently dropping, relabelling, or assigning values across unrelated collection taxonomies would corrupt collector data. Creating a new `CollectionItem` would also misrepresent the same physical ownership episode.

### Gate

The product decision is complete, but the move API/service/UI remain deferred. This does not block
current collection/Wishlist/import workflows or P2.3a closure. A later implementation must enforce
the conflict boundary server-side and must not infer compatibility from matching display labels.
