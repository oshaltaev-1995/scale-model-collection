# Catalogue media workspace

| Current entry | Authoritative records | Access and actions | Destination |
| --- | --- | --- | --- |
| Models | Catalogue item, media selection, suitability, public resolver, batch readiness | Reviewer reads, Owner decides suitability and authorizes batch publication | Review queue by model |
| Needs attention | Candidate-level media audit and server-derived reason codes | Owner/Reviewer inspect and open exact candidate | Review queue, Needs attention lens |
| Prepared candidates | R7 registration, exact review target, recommendation and Owner decision | Reviewer can recommend when allowed; exact authorized Owner can decide; Catalogue selection and publication remain separate | Review queue, Prepared candidates lens |
| Images | Global current and historical CatalogueMedia plus exact relationship projections | Owner/Reviewer inspect allowed derivatives and go to the model workspace | Images, all available records |
| Your submissions | Current account's submitter-owned CatalogueMedia | Existing Owner route and account boundary; existing submission, withdrawal and Owner work | Images, My submissions |
| History | Immutable moderation, assessment, publication and automation sources | Owner/Reviewer read; preserved event and candidate-specific links | History, latest records first |

Work queue membership operates on the server before the count and page are produced.
The existing illustration list accepts an additive `open_work_only` query. The model
queue excludes releases whose current public checkpoint validates and have no distinct
unfinished candidate. The exact public relation uses the same PostgreSQL expression as
the media audit. An eligible replacement is a distinct exact candidate that is newer
than the file currently public or is actively selected. The newest eligible replacement
drives the row, even when a later alternative has already been rejected or withdrawn.
An editorial continuation of the same publication cannot hide replacement work because
the comparison uses the file's creation time. The rendered task count is the filtered
SQL total. The broader readiness summary remains available under its Catalogue summary.
An explicit Published filter keeps the previously supported read-only scope available.
The library can display completed, historical, withdrawn and incomplete submissions.

Manufacturer and series labels use saved names in the active locale where recorded and
fall back to the source label. The underlying source title, media and Catalogue identities,
rights, relationship status and publication events keep their existing data contracts.

The six interrupted retry records identified in the AUTOLEGENDS-SOC-51-100 transfer audit
are issues 205, 244, 245, 246, 247 and 249. They had no registered checksum, completion or
publication and were at the upload step. The expiry worker owns leased upload cleanup.
It checks the exact media and owner, expected expiry and PostgreSQL time, deletes exact
keys and retains a failed history row with an upload-expired reason. The submitter-owned
withdraw command can close an active upload and enqueue exact-key cleanup while retaining
the row and audit record. These are existing lifecycle paths, with no production mutation
authorized for this pass.
