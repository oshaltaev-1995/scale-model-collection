# Scale Model Collection — Open Questions

## Status

This register contains only decisions that remain unresolved after the owner-decision reconciliation and completion of Phase 7 on 2026-08-23. Resolved questions are intentionally absent; Git history preserves the earlier options and rationale.

None of these questions blocked completed Phases 0–7. Production and public/commercial launch gates remain blocked where stated below.

## OQ-INF1 — Which production providers and topology will be used?

### Decisions still required

- existing VDSina VPS versus a dedicated VPS, after measuring the actual host;
- private S3-compatible object-storage provider;
- encrypted off-server backup-storage provider;
- final transactional-email provider and sending domain (Brevo is currently preferred);
- reverse proxy;
- provider geography;
- production brand/domain (`.com` remains the preferred commercial TLD).

### Why it matters

These choices affect isolation, capacity, data location, recovery procedures, email deliverability, TLS/routing, cost, and operational ownership. Choosing without measurements or provider terms would create false certainty.

### Recommendation, not a decision

Before selecting production topology, measure the existing VDSina VPS and choose the smallest topology that satisfies documented capacity, isolation, backup, and restore criteria. Keep application interfaces provider-neutral. Do not add Redis, RabbitMQ, Kubernetes, or microservices for MVP.

### Gate

This question does not block local Docker or the provider-neutral Phase 1 email adapter. It blocks final production topology, provider-specific configuration, and external launch readiness.

## OQ-LEGAL1 — What final legal/privacy policy applies to public or commercial launch?

### Decisions still required

- final privacy notice and terms for the launch markets;
- controller/contact details and lawful-basis wording;
- retention/account-closure language, including the provisional 30-day recovery window;
- processor/subprocessor and international-transfer disclosures;
- cookie/session disclosure and any consent requirements;
- user-rights and deletion procedures;
- whether provider geography changes the required safeguards.

### Why it matters

The application stores account data, private collection records, images, provenance, and transactional email metadata. Generic templates do not establish that the actual product and providers comply with applicable law.

### Recommendation, not a decision

Run invite-only private beta under the documented operational controls. Obtain qualified legal/privacy review before public or commercial launch, after providers, geography, brand, and domain are selected.

### Gate

This does not block an invite-only private beta. It blocks public/commercial launch.

## OQ-DOM1 — How should an existing item move between collections?

### Decisions still required

Collection categories and custom-characteristic definitions are scoped independently to each collection. Moving an existing physical item therefore needs an explicit policy for a source category and characteristic values that have no identical target definition.

Options include:

1. require the user to map or clear incompatible category/characteristic values before the move;
2. preserve unmatched values as a reviewed transfer snapshot until the user maps them;
3. allow only items without collection-scoped assignments to move initially.

### Why it matters

Silently dropping, relabelling, or assigning values across unrelated collection taxonomies would corrupt collector data. Creating a new `CollectionItem` would also misrepresent the same physical ownership episode.

### Recommendation, not a decision

Prefer an explicit preview that maps compatible definitions and requires confirmation for every unmatched value. Keep the same item and ownership episode. Do not infer compatibility from matching display labels alone.

### Gate

This does not block Phase 8 or existing collection/Wishlist/import workflows. It blocks a future cross-collection move feature and remains outside the implemented MVP flows until approved.
