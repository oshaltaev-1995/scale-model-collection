# Scale Model Collection — Open Questions

## Status

This register contains only decisions that remain unresolved after the owner-decision reconciliation of 2026-08-21. Resolved questions are intentionally absent; Git history preserves the earlier options and rationale.

None of these questions blocks local Phase 0 foundation work in principle. Phase 0 remains paused until the product owner reviews and accepts the reconciled documentation set. Production and public/commercial launch gates remain blocked where stated below.

## OQ-UX1 — Should a disposition automatically archive an item?

### Why it matters

Sale, exchange, gift, or loss ends current ownership, while archive only controls normal visibility. Automatically combining them is convenient but may hide a record before the user has finished documenting it.

### Options

1. Automatically archive after every successful disposition.
2. Keep the item active and offer a prominent archive action.
3. Ask during disposition, with a remembered user preference.

### Recommendation, not a decision

**Recommend Option 2 for MVP.** Keep disposition and archive semantically independent, then suggest archive after completion. This is predictable and avoids a hidden preference system. Owner approval is still required before the disposition UX is implemented.

## OQ-TAX1 — Which controlled taxonomies ship in MVP?

### Why it matters

Condition and value/rarity category are optional, but search, import, and analytics need a clear policy for vocabulary matching. The reference dataset suggests a small specialist value-category vocabulary without proving it is universal.

### Options

1. Ship small product-owned enums for condition and value/rarity category.
2. Use user-defined text for both.
3. Use a small controlled condition vocabulary and user-defined value/rarity categories.

### Recommendation, not a decision

**Recommend Option 3.** Condition benefits from stable filters; rarity/value language varies more by collecting community. Unknown import terms should remain reviewable and must never be silently coerced. Owner approval is required before final schema constraints and import mappings.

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

Measure the existing VDSina VPS during Phase 0, then select the smallest topology that satisfies documented capacity, isolation, backup, and restore criteria. Keep application interfaces provider-neutral. Do not add Redis, RabbitMQ, Kubernetes, or microservices for MVP.

### Gate

This question does not block local Docker work. It blocks final production topology, provider-specific configuration, and external launch readiness.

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
