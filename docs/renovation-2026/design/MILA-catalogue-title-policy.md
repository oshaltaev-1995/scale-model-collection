# Catalogue titles and publication continuity

The Russian issue identifies the DeAgostini model. Its visible title keeps the make, model,
variant, body and meaningful service or competition markings. Preserve original foreign names
such as Zastava 750 and IMS M461. Remove country and prototype years from the visible title.
Keep a materially distinguishing country in the description, for example the Cuban three-door
limousine. A journal cover showing a family does not establish which variant is in the package.
Check the issue contents or exact miniature before shortening such a title.

Updating visible names never rewrites the canonical source name or changes the record UUID,
publisher, series, issue, model identity or personal links. Search uses the canonical and visible
names plus distinct existing aliases. Add a legacy display name as an alias only if it is useful
and the existing names do not already cover it.

Prototype production years are optional display facts, separate from magazine release and from
an owned miniature's production history. Record a supplied year, validated range, or explicitly
approximate/open period only when supported. The Owner source field retains the original value
and the issue or other source. The public card renders only the period. Flag damaged ranges
and ambiguous variants for review. There is no automatic backfill.

Factory preparation carries the full canonical identity and exact modification along with
publisher, issue and verified technical facts. Use the established R7 subject fields and retain
years and source in the research packet when relevant. A shortened visible title is insufficient
as a research subject. The existing facts fingerprint and authoritative publication contract stay
in version 1.

## Title editing with a public image

The Owner PATCH takes the item lock and checks its version. It computes the change after
normalization. For a display title edit accompanied only by editorial changes, it inspects the
current independent publication using the same resolver as the public catalogue. If valid, the
transaction appends a version 1 checkpoint with the original published media, selection,
decision, review and derivative manifest and the new facts and readiness hashes. The item audit
event identifies both publication events and records the editorial reason. If B is selected
while A is public, the checkpoint continues A. Cohort publications without independent events
remain under their cohort rules.

With unchanged values a retry writes no event. A conflict leaves the whole edit unchanged. The
operation will not resurrect a revoked checkpoint or make a stale checkpoint visible by changing
its title back. Active Quick Publish or R7 work prevents a title or period operation until it
settles. A material model edit still goes through the existing fail-closed publication rules.

## Staged data changes and rollback

Use an observed exact UUID, fresh protected read and narrow edit with the returned lock version.
Compare both public locales and the exact media ID and derivative bytes before and after.
Stop the affected record on a version or publication conflict. Existing media and publication
history are not recreated, and retries use the observed desired values as the no-op check.

The migration from 0078 to 0079 adds two nullable fields and a shape check. It does not touch
existing publications or start a title change. The previous version 1 resolver can read the
continued checkpoints after reverting the schema. Before a rollback after period entry, export
the two new values keyed by Catalogue UUID and verify that backup. Downgrade of 0079 removes
these fields. Preserve and replay their values through fresh guarded PATCH after returning to
0079. The previous application does not display the new period field. Reverting images or
rewriting publication history is not part of the schema rollback.
