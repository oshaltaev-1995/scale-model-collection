# Scale Model Collection — Domain Model

**Status:** Draft v1  
**Purpose:** Canonical domain language, relationships and invariants

## 1. Core Rule

The central entity is a **physical collectible owned by a user**, represented by `CollectionItem`.

A future shared catalogue is secondary.

```text
User
 └── Collection
      └── CollectionItem
```

A `CollectionItem` must remain fully functional with no catalogue relation.

## 2. Aggregate Overview

```mermaid
erDiagram
    USER ||--o{ COLLECTION : owns
    COLLECTION ||--o{ COLLECTION_ITEM : contains

    COLLECTION_ITEM ||--o{ MEDIA : has
    COLLECTION_ITEM ||--o{ VALUATION : has
    COLLECTION_ITEM ||--o{ ITEM_EVENT : has
    COLLECTION_ITEM ||--o| ACQUISITION : entered_by
    COLLECTION_ITEM ||--o| PACKAGING_RECORD : has
    COLLECTION_ITEM ||--o| DISPOSITION : leaves_by

    COLLECTION ||--o{ CHARACTERISTIC_DEFINITION : defines
    COLLECTION_ITEM ||--o{ CHARACTERISTIC_VALUE : has
    CHARACTERISTIC_DEFINITION ||--o{ CHARACTERISTIC_VALUE : typed_by

    USER ||--o{ WISHLIST_ITEM : wants
    USER ||--o{ SESSION : has
    USER ||--o{ AUDIT_EVENT : actor

    VEHICLE_PROTOTYPE ||--o{ CATALOG_RELEASE : future_has
    CATALOG_RELEASE o|--o{ COLLECTION_ITEM : optional_reference
    CATALOG_RELEASE o|--o{ WISHLIST_ITEM : optional_reference
```

`VehiclePrototype` and `CatalogRelease` are future entities and not required by MVP.

## 3. User

```text
id: UUID
email
password_hash
email_verified_at
preferred_locale
preferred_currency
status
created_at
updated_at
deleted_at
```

Status:

```text
pending_verification
active
disabled
```

Rules:

- normalised email unique;
- plaintext password never stored;
- billing is a separate future domain.

## 4. Collection

```text
id: UUID
owner_user_id
name
description
visibility
default_currency
created_at
updated_at
deleted_at
```

Visibility:

```text
private
unlisted   # future
public     # future
```

MVP default: `private`.

## 5. CollectionItem

One physical collectible.

```text
id: UUID
collection_id

name
vehicle_type
prototype_brand
prototype_model
model_manufacturer
model_number
article_number
series
scale_numerator
scale_denominator
colour
production_period_start
production_period_end
production_date_precision
production_date_display
condition
value_category
description
notes
lifecycle_status
created_at
updated_at
archived_at
deleted_at
```

Lifecycle:

```text
owned
sold
exchanged
gifted
lost
```

Rules:

- duplicate-looking items are allowed;
- `deleted` is not a lifecycle state;
- archive is an access/view concern represented by `archived_at`, not an ownership lifecycle state;
- any future catalogue relation is optional.

`catalog_release_id` is intentionally absent from the MVP entity and initial
migrations. A later catalogue migration may add an optional relationship without
changing the identity or ownership of the personal item.

## 6. Vehicle Type

Stable codes:

```text
car
truck
bus
motorcycle
train
tram
special_vehicle
other
```

## 7. Scale

Represent as validated numerator/denominator rather than fixed enum.

Examples:

```text
1:18
1:24
1:43
1:64
1:87
1:120
```

## 8. Historical Production Period

Use structured range + human-friendly display.

```text
start_date
end_date
precision
display_text
```

Precision:

```text
exact_day
month
year
range
approximate
unknown
```

Examples:

```text
июль 1978 г.
1978–1979 гг.
около 1988 г.
```

## 9. Acquisition

How item entered collection.

```text
id
collection_item_id
acquisition_type
acquired_at_start
acquired_at_end
date_precision
date_display
seller_name
source
price_amount
currency
notes
created_at
updated_at
```

Types:

```text
purchase
gift
exchange
inheritance
other
```

Seller/source/price are private by default.

## 10. PackagingRecord

MVP needs more than `has_box` because packaging may be acquired separately.

```text
id
collection_item_id
status
description
acquired_at_start
acquired_at_end
date_precision
date_display
seller_name
price_amount
currency
notes
created_at
updated_at
```

Status candidates:

```text
none
original
replacement
unknown
other
```

Future generalisation may become `ItemComponent` for box/insert/certificate/magazine/stand/accessories.

## 11. Valuation

```text
id
collection_item_id
amount
currency
valuation_date
source
notes
created_at
```

Rules:

- new valuation does not overwrite history;
- current value derived from latest valid valuation.

## 12. Disposition

Represents leaving active ownership.

```text
id
collection_item_id
disposition_type
disposed_at
amount
currency
counterparty
channel
notes
created_at
```

Types:

```text
sale
exchange
gift
lost
other
```

Every disposition command updates disposition + lifecycle + history in one transaction.

## 13. ItemEvent

Collector-facing timeline.

```text
id
collection_item_id
event_type
event_at
title
description
source_entity_type
source_entity_id
created_at
```

Candidate types:

```text
acquired
packaging_added
valuation_added
sold
exchanged
gifted
lost
note
custom
```

Derived events link to underlying source records.

Restoration, repair and dedicated condition-change workflows are not MVP; they
may be recorded as custom events until separately approved.

## 14. Media

```text
id
collection_item_id
storage_key
original_filename
mime_type
size_bytes
width
height
sort_order
is_primary
photo_type
processing_status
created_at
deleted_at
```

Photo types:

```text
general
front
rear
side
bottom
interior
packaging
marking
defect
other
```

Rules:

- max 10 active photos/item in MVP;
- binary files outside PostgreSQL;
- private by default;
- one active primary photo.

## 15. Custom Characteristics

```text
CharacteristicDefinition
- id
- collection_id
- name
- data_type
- settings_json
- sort_order
- is_active

CharacteristicValue
- id
- collection_item_id
- characteristic_definition_id
- typed value
```

Types:

```text
text
number
boolean
date
select
multi_select
```

Definition and item must belong to same collection.

## 16. WishlistItem

Desired but not owned.

```text
id
user_id
name
manufacturer
desired_variant
desired_condition
maximum_price
currency
priority
notes
status
created_at
updated_at
deleted_at
```

Candidate status:

```text
active
fulfilled
dismissed
```

Conversion to owned creates `CollectionItem` + `Acquisition` and links/marks wishlist fulfilled.

A future migration may add an optional catalogue relationship. No catalogue
table or foreign key is part of the MVP schema.

## 17. ImportJob

```text
id
user_id
collection_id
source_file_key
status
mapping_json
summary_json
error_report_key
created_at
started_at
completed_at
```

Status:

```text
uploaded
mapping_required
ready
processing
completed
failed
```

Preview before apply is mandatory.

## 18. ExportJob

```text
id
user_id
collection_id
format
status
storage_key
expires_at
created_at
completed_at
```

Initial formats: CSV, XLSX.

## 19. Session

Server-managed session.

```text
id
user_id
token_hash
created_at
last_seen_at
expires_at
revoked_at
user_agent_summary
```

Raw session token is not stored.

## 20. Verification / Reset Tokens

```text
id
user_id
token_hash
purpose
expires_at
used_at
created_at
```

Single-use, time-limited, stored securely.

## 21. AuditEvent

Technical/security audit, separate from collector timeline.

```text
id
actor_user_id
action
resource_type
resource_id
metadata_json
created_at
```

Never include secrets/tokens/passwords.

## 22. BackgroundJob

```text
id
type
payload_json
status
attempts
max_attempts
run_after
locked_at
lock_expires_at
locked_by
deduplication_key
last_error
created_at
completed_at
```

Statuses:

```text
pending
running
completed
dead
```

Minimum queue semantics:

- delivery is at least once, so handlers must be idempotent;
- enqueue in the same database transaction as the state change that requires the job;
- workers claim due jobs in a short transaction using row locking with
  `FOR UPDATE SKIP LOCKED`, set a worker-owned lease, and commit before executing;
- only the worker owning the unexpired lease may complete or reschedule the job;
- a retriable failure returns the job to `pending` with a later `run_after` and a
  sanitised `last_error`; exhausted attempts become `dead`;
- expired leases are reclaimable, and long jobs renew their leases;
- stable operation keys and database uniqueness prevent duplicate logical jobs
  where the workflow requires it.

PostgreSQL is sufficient for expected MVP volume because the queue shares the
application's transactional database, supports atomic enqueue, and adds no new
operational dependency. Reconsider a dedicated broker only after measurements
show database contention, queue-latency/throughput limits, or routing/fan-out
requirements that this design cannot meet.

Initial job types:

```text
send_email
process_image
import_collection
export_collection
```

Future:

```text
ai_analyse_media
catalog_extract_announcement
```

## 23. Future VehiclePrototype

Not MVP. Represents real vehicle: `VAZ-2108`, `GAZ-51`, etc.

## 24. Future CatalogRelease

Not MVP. Represents one commercial scale-model release.

Possible fields:

```text
id
vehicle_prototype_id
model_manufacturer
model_name
article_number
scale
series
release_date
material
production_quantity
reference_price
currency
description
status
```

CollectionItem and WishlistItem may optionally reference it.

## 25. Important Domain Operations

### Add valuation

```text
insert Valuation
insert derived ItemEvent
commit
```

### Sell item

```text
validate lifecycle == owned
insert Disposition(type=sale)
update lifecycle -> sold
insert derived ItemEvent
commit
```

### Exchange item

Same pattern with `exchange`.

### Convert wishlist to owned

```text
create CollectionItem
create Acquisition
mark/link WishlistItem fulfilled
create ItemEvent
commit
```

### Add separately acquired packaging

```text
create/update PackagingRecord
create ItemEvent
commit
```

## 26. Ownership Rules

Canonical chain:

```text
CollectionItem -> Collection -> owner_user_id
```

Every private read/mutation must scope through ownership or equivalent safe query.

UUID secrecy is not authorisation.

## 27. Domain Invariants

1. Every Collection belongs to exactly one User.
2. Every CollectionItem belongs to exactly one Collection.
3. CollectionItem can exist without catalogue link.
4. Max 10 active photos per item in MVP.
5. Only one active primary photo per item.
6. Money uses NUMERIC/DECIMAL semantics, never float.
7. Currency accompanies monetary records.
8. Sale/exchange/gift transitions are transactional.
9. Valuations preserve history.
10. Custom field definition and item belong to same collection.
11. Cross-user private data access is forbidden.
12. `deleted` is not a business lifecycle state.
13. AI output cannot become authoritative without a user-confirmed operation.

## 28. Open Domain Decisions

Owner decisions are maintained only in [`OPEN_QUESTIONS.md`](OPEN_QUESTIONS.md)
to avoid divergent TBD lists. Recommendations there are not final decisions and
the affected feature milestone remains gated until approval.
