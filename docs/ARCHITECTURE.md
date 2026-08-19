# Scale Model Collection — Architecture

**Repository:** `scale-model-collection`  
**Document:** `docs/ARCHITECTURE.md`  
**Architecture version:** `v1.1`  
**Status:** Draft for product/architecture approval  
**Implementation status:** Not started  
**Primary market:** Russia / CIS  
**Languages:** Russian + English from day one  
**Preferred public domain:** `.com`

## Document Authority

This document integrates the product, domain, security and deployment drafts.
When details differ, `MVP_SCOPE.md` owns delivery scope, `DOMAIN_MODEL.md` owns
domain names and invariants, `SECURITY.md` owns security controls, and
`DEPLOYMENT.md` owns operational requirements. Unresolved decisions are tracked
only in `OPEN_QUESTIONS.md`; its recommendations are not approved decisions.

Future catalogue, AI, billing, public-collection, marketplace and community
sections are non-normative context. They do not authorise MVP schemas, modules,
interfaces, dependencies or navigation.

---

## 1. Purpose

`Scale Model Collection` is a web application for collectors of scale models of vehicles: cars, trucks, buses, motorcycles, trains, trams and similar transport models in any scale.

The product is not primarily a global catalogue. Its core purpose is to provide a flexible, reliable and detailed **digital home for a personal collection**, where every physical collectible can have its own photographs, characteristics, provenance, packaging, acquisition history, valuation history, notes and lifecycle.

The primary product promise is:

> **Digitize your collection.**

The core design principle is:

> **The application adapts to the collector's collection; the collector should not have to adapt the collection to a rigid catalogue.**

The initial audience is mainly collectors from Russia and the CIS, including Russian-speaking collectors abroad. The product must nevertheless be technically and linguistically ready for wider international use.

---

## 2. Product Boundaries

### In scope

The initial domain is limited to **scale models of transport**, for example:

- passenger cars;
- trucks;
- buses;
- motorcycles;
- trains;
- trams;
- special vehicles;
- other transport-related scale models.

Any scale is allowed.

### Explicitly out of scope for the initial product

The architecture does not currently target:

- watches;
- coins;
- stamps;
- art;
- general antiques;
- unrelated collectibles.

The system should not be over-generalised for domains the product team does not understand yet.

---

## 3. Product Principles

### 3.1 Physical item first

The central object is the user's **physical collectible item**.

Several items may represent the same model or catalogue release.

```text
VAZ-2108
├── red item
├── blue item
└── another red item with different condition/history
```

These are three separate `CollectionItem` records.

### 3.2 Catalogue must never block the user

A future global catalogue may assist data entry, but the application must never require an item to exist in that catalogue before it can be added to a personal collection.

A user must always be able to create an item manually.

### 3.3 Structured core + flexible characteristics

The application provides standard fields useful to most collectors while allowing specialised collectors to add their own characteristics.

Common fields may include:

- item name;
- prototype;
- model manufacturer;
- model number;
- scale;
- colour;
- production period;
- article number;
- condition;
- packaging;
- acquisition data;
- valuation;
- notes.

Specialised characteristics may include:

- base type;
- wheel type;
- interior colour;
- mould variation;
- decal type;
- casting detail;
- marking;
- factory variation.

Specialised requirements must not require a database migration every time a niche collector needs one more field.

### 3.4 History is preserved

Important history must not be overwritten.

Examples:

- acquisition;
- separate packaging acquisition;
- restoration;
- condition change;
- valuation;
- sale;
- exchange;
- gift.

A new valuation creates a new historical record.

A sold item remains in the system.

### 3.5 User data belongs to the user

Users must be able to export their collection.

The platform must avoid deliberate data lock-in.

### 3.6 Private by default

Collections are private by default.

Sensitive information such as the following must never become public automatically:

- purchase prices;
- seller details;
- private notes;
- private photos;
- transaction history;
- valuation history.

### 3.7 Mobile access is a first-class requirement

Deep collection management may be desktop-first, but the web application must be fully usable on a phone from the MVP:

- browse collection;
- search;
- open item cards;
- add/edit basic item data;
- add photos from the phone;
- access wishlist;
- record an acquisition or sale.

A native mobile app is not required for MVP.

### 3.8 MVP without architectural dead ends

The MVP should remain operationally simple while keeping clear extension points for:

- PWA/offline capabilities;
- global catalogue;
- AI-assisted identification;
- public collections;
- subscription billing;
- marketplace;
- community/social features;
- native mobile apps.

---

## 4. Architecture Style

The MVP uses a **modular monolith**.

It does **not** use microservices.

Reasons:

- simpler deployment;
- simpler transactions;
- easier testing;
- lower VPS requirements;
- easier debugging;
- lower maintenance cost;
- appropriate for early micro-SaaS scale.

Logical module boundaries must still be explicit so that individual modules can be extracted later if real scale justifies it.

---

## 5. High-Level Architecture

```mermaid
flowchart TB

    USER[Desktop / Mobile Browser]

    DNS[DNS + HTTPS]
    PROXY[Reverse Proxy]

    FRONTEND[Angular SPA<br/>RU + EN<br/>Responsive]
    API[FastAPI API<br/>Modular Monolith]
    WORKER[Background Worker]

    DB[(PostgreSQL)]
    STORAGE[(S3-compatible<br/>Private Object Storage)]
    EMAIL[Transactional Email Provider<br/>Brevo preferred]

    AI[AI Provider Adapter<br/>Future]
    BILLING[Billing Provider<br/>Future]

    USER --> DNS
    DNS --> PROXY

    PROXY --> FRONTEND
    PROXY --> API

    FRONTEND --> API

    API --> DB
    API --> STORAGE

    WORKER --> DB
    WORKER --> STORAGE
    WORKER --> EMAIL

    WORKER -. future .-> AI
    API -. future .-> BILLING
```

---

## 6. Deployment Topology

Preferred production topology:

```text
brand.com
    └── public marketing / landing page

app.brand.com
    ├── Angular SPA
    └── /api/v1/* -> FastAPI
```

For the MVP, the API should preferably remain on the same origin as the application:

```text
https://app.brand.com/api/v1/
```

Advantages:

- simpler cookie authentication;
- fewer CORS issues;
- simpler deployment;
- simpler frontend configuration.

A dedicated API host such as `api.brand.com` may be introduced later if mobile/public APIs justify it.

---

## 7. Domain and Brand Strategy

Preferred top-level domain:

```text
.com
```

Reasons:

- RU + EN support;
- primarily Russia/CIS, but not Russia-only;
- product developed and operated internationally;
- future international expansion remains possible;
- avoids unnecessary dependency on one country-specific identity.

Final brand name and domain are still:

```text
TBD
```

The repository name does not need to match the final commercial brand.

---

## 8. Repository

Private GitHub monorepository:

```text
scale-model-collection
```

Recommended structure:

```text
scale-model-collection/
│
├── backend/
├── frontend/
├── infra/
├── scripts/
├── docs/
│   ├── ARCHITECTURE.md
│   ├── PRODUCT.md
│   ├── DOMAIN_MODEL.md
│   ├── MVP_SCOPE.md
│   ├── SECURITY.md
│   └── DEPLOYMENT.md
│
├── .github/
│   └── workflows/
│
├── README.md
└── .gitignore
```

Implementation must not begin before the architecture, domain model and MVP scope are approved.

---

## 9. Frontend

### Technology

```text
Angular
TypeScript
```

Use the stable Angular version selected at project bootstrap.

The frontend is a responsive Single Page Application.

### Main frontend responsibilities

- authentication UI;
- collection navigation;
- gallery view;
- table view;
- item card;
- search/filter/sort;
- acquisition/sale workflows;
- photo management;
- wishlist;
- import/export;
- analytics;
- profile/settings;
- RU/EN localisation;
- responsive mobile layout.

---

## 10. Internationalisation

Supported locales from the first implementation:

```text
ru
en
```

The database stores stable codes, not translated labels.

Example:

```text
owned
sold
purchase
exchange
```

The UI translates them.

Do not store application states like:

```text
"В коллекции"
"Продан"
```

as database values.

User-entered content is not automatically translated.

Example:

```text
"Редкое раннее днище"
```

remains exactly as entered.

### User profile

```text
preferred_locale
preferred_currency
```

User choice overrides automatic locale detection.

---

## 11. Responsive and Mobile Strategy

### MVP

Responsive web is required.

Desktop:

- full left navigation;
- dense table view;
- large item detail layout;
- bulk operations where appropriate.

Mobile:

- compact navigation;
- full item browsing;
- quick search;
- quick edit;
- camera/photo upload;
- wishlist;
- acquisition/sale entry.

### Post-MVP

Potential PWA capabilities:

- installable app icon;
- offline shell;
- cached recent collection data;
- deferred sync;
- limited offline edits.

Native iOS/Android apps are not part of MVP.

---

## 12. Main Product Areas

Expected MVP navigation:

```text
Dashboard

My Collection
├── Gallery
└── Table

Wishlist

Analytics

Import / Export

Profile

Settings
```

Potential future areas:

```text
Global Catalogue
Public Collections
Marketplace
Community
Notifications
```

---

## 13. Collection Item Page

The item detail page is a core product screen.

Recommended desktop structure:

```text
LEFT APP NAVIGATION

┌──────────────────────────────────────────────────────────┐
│ Main photo + thumbnails │ Item identity / summary       │
│                         │                               │
│                         │ Name                          │
│                         │ Manufacturer                  │
│                         │ Number                        │
│                         │ Colour                        │
│                         │ Scale                         │
│                         │ Condition                     │
│                         │ Status                        │
└──────────────────────────────────────────────────────────┘

Overview | Characteristics | History | Photos | Notes

┌────────────┐ ┌────────────┐ ┌────────────┐
│ Production │ │ Acquisition│ │ Seller     │
└────────────┘ └────────────┘ └────────────┘

┌────────────┐ ┌────────────┐ ┌────────────┐
│ Buy price  │ │ Valuation  │ │ Category   │
└────────────┘ └────────────┘ └────────────┘

┌────────────┐ ┌────────────┐ ┌────────────┐
│ Article    │ │ Hist. price│ │ Packaging  │
└────────────┘ └────────────┘ └────────────┘

┌──────────────────────────────────────────────────────────┐
│ Description and notes                                    │
└──────────────────────────────────────────────────────────┘
```

The UI should remain restrained.

Fields should be included because collectors benefit from them, not because the schema technically can store them.

---

## 14. UI Actions Must Map to Domain Operations

Buttons must never be decorative placeholders.

### Edit item

Updates the current item state and records relevant audit metadata.

### Add valuation

Creates a new `Valuation` record.

Does not overwrite the previous valuation.

### Add event

Creates a new item history event.

### Mark as sold

Runs a transactional sale workflow:

```text
Create Disposition(type=sale)
    ↓
Update item lifecycle
    ↓
Create history event
    ↓
Commit transaction
```

If any required step fails, the transaction rolls back.

### Add to wishlist

Applies to a `WishlistItem`, not to an already-owned `CollectionItem`.

---

## 15. Core Ownership Model

```text
User
 └── Collection
      └── CollectionItem
           ├── Photos
           ├── Characteristics
           ├── Packaging
           ├── Acquisition
           ├── Valuations
           ├── Events
           └── Notes
```

---

## 16. User

Conceptual fields:

```text
id
email
password_hash
email_verified_at
preferred_locale
preferred_currency
status
created_at
updated_at
```

Possible statuses:

```text
pending_verification
active
disabled
```

Subscription data must not be embedded throughout the user model.

Billing will later be a separate domain.

---

## 17. Collection

A user may eventually maintain several collections.

Conceptual fields:

```text
id
owner_user_id
name
description
visibility
default_currency
created_at
updated_at
```

Initial visibility:

```text
private
```

Future:

```text
unlisted
public
```

---

## 18. Collection Item

`CollectionItem` represents one physical collectible.

Conceptual fields:

```text
id
collection_id

name
vehicle_type

prototype_brand
prototype_model

model_manufacturer
model_number
article_number
series

scale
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
```

A `CollectionItem` is fully independent. The MVP schema contains no catalogue
table or catalogue foreign key; an optional relationship can be introduced by a
future additive migration.

---

## 19. Vehicle Type

Initial stable codes:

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

UI labels are translated.

---

## 20. Scale

Scale is not hardcoded to `1:43`.

Examples:

```text
1:18
1:24
1:43
1:64
1:87
1:120
```

Recommended internal representation:

```text
scale_numerator
scale_denominator
```

or equivalent validated structure.

---

## 21. Production Date / Period

Historical model production information is often approximate.

Examples:

```text
1978
July 1978
1978-1979
approximately 1988
1992-1993
unknown
```

Do not reduce this to one SQL `DATE`.

Recommended representation:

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

The same strategy may be reused for other historical dates when needed.

---

## 22. Custom Characteristics

Different collector niches need different fields.

Use:

```text
CharacteristicDefinition
├── id
├── collection_id
├── name
├── data_type
└── settings

CharacteristicValue
├── collection_item_id
├── characteristic_definition_id
└── value
```

Possible types:

```text
text
number
boolean
date
select
multi_select
```

Examples:

```text
Bottom type
Wheel type
Interior colour
Mould variation
Decal type
Marking
```

Standard fields remain standard. Custom fields supplement them.

---

## 23. Acquisition

Conceptual structure:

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
```

Types:

```text
purchase
gift
exchange
inheritance
other
```

---

## 24. Money

Money must not use floating-point storage.

Use:

```text
NUMERIC / DECIMAL
```

with a currency code:

```text
RUB
EUR
USD
...
```

Historical manufacturer/retail prices are conceptually different from modern transactions and may initially remain structured descriptive text.

---

## 25. Valuation

Valuation is historical.

Conceptual fields:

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

Current valuation is derived from the latest valid valuation.

Old valuations remain queryable.

---

## 26. Packaging / Completeness

Do not permanently reduce packaging to:

```text
has_box = true
```

A collectible may contain:

- box;
- insert;
- certificate;
- magazine;
- stand;
- documentation;
- accessories.

For MVP, use the canonical zero-or-one `PackagingRecord` described in
`DOMAIN_MODEL.md`:

```text
status
description
optional acquisition date/precision
optional seller
optional price/currency
notes
```

Whether MVP needs more than one packaging record remains an owner decision. The
architecture may later generalise this record into richer item components.

---

## 27. Lifecycle

Possible item states:

```text
owned
sold
exchanged
gifted
lost
```

`deleted` is not a lifecycle state.

Deletion is a separate operation.

Archiving is also separate and is represented by `archived_at`.

A sold item stays in history.

---

## 28. Events / Timeline

Important changes are represented as events.

Possible types:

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

The MVP has no dedicated restoration, repair or condition-change workflow; those
may be custom events. Additional stable event types require owner approval.

Some events are created automatically by domain operations.

Example:

```text
Sale operation
    ↓
Disposition(type=sale)
    ↓
Lifecycle = sold
    ↓
History event = sold
```

All related changes must be transactional.

---

## 29. Sale

Selling an item must not delete it.

Expected flow:

```text
1. Create Disposition(type=sale)
2. Store date
3. Store sale amount if supplied
4. Store currency
5. Store buyer/channel if supplied
6. Set lifecycle = sold
7. Create history event
8. Commit
```

A failure rolls back the entire operation.

---

## 30. Exchange

Exchange is separate from sale.

Future detailed model may include:

```text
item_given
item_received
cash_adjustment
counterparty
date
notes
```

MVP may initially support a simplified exchange workflow.

---

## 31. Wishlist

Wishlist entries are not owned collection items.

Conceptual model:

```text
WishlistItem
├── user_id
├── name
├── manufacturer
├── desired_variant
├── desired_condition
├── maximum_price
├── currency
├── priority
├── notes
```

A wishlist item may be converted into a `CollectionItem` when acquired.

The future catalogue relationship is added only with the post-MVP catalogue
module; it is not an MVP schema placeholder.

---

## 32. Photos

Initial limit:

```text
up to 10 photos per collection item
```

Conceptual media record:

```text
id
collection_item_id
storage_key
original_filename
mime_type
size
width
height
sort_order
is_primary
photo_type
created_at
```

Possible `photo_type`:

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

Photo type is optional.

---

## 33. Photo Privacy

Cloud storage does not imply publication.

Default rule:

> **All user photos are private unless the user explicitly publishes them.**

Private photos must not have uncontrolled permanent public URLs.

The application should use internal object keys and controlled access mechanisms.

---

## 34. Media Storage

Binary images must not be stored inside PostgreSQL.

Use:

```text
S3-compatible object storage
```

Possible providers to evaluate:

```text
Cloudflare R2
Backblaze B2
Wasabi
MinIO
other compatible provider
```

Final provider:

```text
TBD
```

Example internal key:

```text
users/{user_id}/collections/{collection_id}/items/{item_id}/{uuid}.jpg
```

Provider-specific URLs must not become permanent domain data.

---

## 35. Image Processing

Target flow:

```text
Browser
  ↓
Upload permission / API coordination
  ↓
Object Storage
  ↓
Media record
  ↓
Background Worker
  ↓
Validation / metadata / thumbnails
```

Web thumbnails should be generated instead of serving full-size originals everywhere.

---

## 36. Local-Only Photos

Some collectors may prefer photos to remain only on their own device.

This is **not MVP**.

Potential future feature:

```text
storage_mode:
    cloud
    local
```

A real local-only implementation would require:

- PWA;
- IndexedDB or equivalent local storage;
- offline media lifecycle;
- sync/conflict logic;
- clear backup warnings;
- behaviour across multiple devices.

This should not complicate the MVP.

The MVP media strategy remains:

```text
private cloud storage
```

---

## 37. Search

Initial search across the user's collection should include:

```text
name
model number
article number
manufacturer
colour
notes
```

Custom characteristics may be indexed where practical.

Filters may include:

```text
manufacturer
scale
vehicle type
colour
production period
condition
lifecycle
category
packaging
```

---

## 38. Collection Views

Two first-class views:

### Gallery

Visual browsing.

Typical card:

```text
photo
name
manufacturer
number
scale
status
```

### Table

Dense collector-oriented view.

Must support:

```text
search
sort
filter
column selection
```

The table view is a core product feature, not an admin fallback.

---

## 39. Import

Spreadsheet import is a major adoption feature.

Many collectors already have long-lived Excel files.

Expected workflow:

```text
Upload file
   ↓
Analyse columns
   ↓
Map spreadsheet fields
   ↓
Preview
   ↓
Validation
   ↓
Import
   ↓
Import report
```

The application must never write arbitrary imported data directly without preview/validation.

---

## 40. Export

Initial formats:

```text
CSV
XLSX
```

Potential future formats:

```text
JSON
PDF catalogue
ZIP with media
```

Export is part of the product's trust model.

---

## 41. Analytics

MVP analytics should be useful but restrained.

Potential metrics:

```text
number of collection items
items acquired by year
items sold by year
manufacturer distribution
scale distribution
production-period distribution
lifecycle distribution
valuation history
```

Financial analytics are private by default.

Derived analytics must come from canonical domain data, not manually maintained totals.

---

## 42. Future Global Catalogue

Global catalogue is **not MVP**. MVP must keep personal items independent and
leave room for an additive relationship migration; the catalogue itself will
still require post-MVP product and architecture design.

Future model:

```text
VehiclePrototype
      │
      └── CatalogRelease
             │
             ├── WishlistItem
             └── CollectionItem
```

### VehiclePrototype

Represents the real transport prototype.

Example:

```text
GAZ-51
VAZ-2108
Moskvich-412
```

### CatalogRelease

Represents a specific scale-model release:

```text
manufacturer
article number
scale
release date
material
series
recommended price
production info
photos
```

A `CollectionItem` may optionally reference a `CatalogRelease`.

That reference is never mandatory.

---

## 43. Future Catalogue Announcements

Structured model announcements may later become catalogue entries.

Potential future flow:

```text
Source announcement
     ↓
Parser / AI extraction
     ↓
Draft CatalogRelease
     ↓
Admin confirmation
     ↓
Published catalogue release
```

External source parsing (VK, Telegram, manufacturer sites, etc.) is not part of MVP.

---

## 44. Catalogue → Wishlist → Collection

Future desired product flow:

```text
New CatalogRelease
      ↓
Add to Wishlist
      ↓
User acquires item
      ↓
Convert to CollectionItem
```

This creates a useful recurring reason for collectors to return to the service.

---

## 45. Backend

Technology:

```text
Python
FastAPI
SQLAlchemy
Alembic
Pydantic
PostgreSQL
```

API style:

```text
REST
JSON
/api/v1/
```

Example routes:

```text
/api/v1/auth/
/api/v1/users/
/api/v1/collections/
/api/v1/items/
/api/v1/media/
/api/v1/events/
/api/v1/valuations/
/api/v1/wishlist/
/api/v1/imports/
/api/v1/exports/
```

---

## 46. Backend Modules

Initial logical modules:

```text
auth
users
collections
collection_items
characteristics
media
acquisitions
valuations
events
wishlist
import_export
analytics
jobs
audit
```

Future modules:

```text
catalog
billing
public_profiles
marketplace
community
ai
notifications
```

Modules should communicate through application/domain services rather than reaching directly into another module's internal persistence details.

---

## 47. Authentication

Authentication is owned by the FastAPI application.

A transactional email service does not own user identity.

Preferred auth model:

```text
application-managed users
+
server-managed sessions
+
Secure HttpOnly cookies
```

Avoid storing authentication credentials in browser `localStorage`.

---

## 48. Password Security

Preferred password hashing:

```text
Argon2id
```

Plaintext passwords must never be stored or logged.

---

## 49. Sessions

Required capabilities:

```text
login
logout
logout all devices
session expiration
session revocation
disabled-account handling
```

Production cookie configuration must include:

```text
HttpOnly
Secure
SameSite
```

CSRF protection must match the final cookie/session strategy.

---

## 50. Registration Flow

```text
Email + password submitted
        ↓
Pending account created
        ↓
Verification token created
        ↓
Durable email job created
        ↓
Transactional email sent
        ↓
User verifies
        ↓
Account becomes active
```

Verification tokens must be:

```text
single-use
time-limited
stored securely
```

---

## 51. Password Reset

Expected flow:

```text
Reset request
    ↓
Generic response
    ↓
Single-use token
    ↓
Transactional email
    ↓
New password
    ↓
Appropriate sessions revoked
```

The API should avoid revealing whether a particular email exists.

---

## 52. Transactional Email

Preferred initial provider:

```text
Brevo
```

Use cases:

```text
email verification
password reset
important account notifications
```

Provider must sit behind an abstraction:

```text
EmailService
 ├── send_verification()
 ├── send_password_reset()
 └── send_account_notification()
```

Example provider:

```text
BrevoEmailProvider
```

The implementation must permit another provider later.

---

## 53. Background Jobs

Durable background processing is required for:

```text
email
image processing
imports
exports
future AI
```

Avoid Redis/RabbitMQ in MVP unless actual load requires them.

Recommended initial solution:

```text
PostgreSQL-backed durable job queue
+
separate worker container
```

Conceptual job fields:

```text
id
type
payload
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

MVP delivery is at least once. A worker claims due rows in a short transaction
with `FOR UPDATE SKIP LOCKED`, records an expiring worker-owned lease and attempt,
then commits before executing. Success/failure updates must match the lease
owner. Retriable failures return to `pending` with backoff; exhausted attempts
become `dead`; expired leases are reclaimable. Handlers and external-provider
calls require stable idempotency keys because a crash can cause redelivery.

---

## 54. Retry Policy

Background jobs must support controlled retries.

Example:

```text
attempt 1 -> 5 minutes
attempt 2 -> 30 minutes
attempt 3 -> 2 hours
```

Permanent failures remain inspectable.

---

## 55. Multi-Tenant Security

Every private domain object must be scoped to its owner.

A user must never obtain another user's item by manually changing an ID.

Conceptual authorisation check:

```text
collection_item.collection.owner_user_id == current_user.id
```

Security tests must explicitly attempt cross-user access.

---

## 56. External Identifiers

Prefer non-sequential public resource identifiers.

Possible approach:

```text
UUID
```

Identifier obscurity is never a replacement for authorisation.

---

## 57. Authorisation Roles

Initial roles:

```text
user
admin
```

Future:

```text
moderator
support
```

Admin access must remain separate from normal ownership logic.

---

## 58. Audit Log

Important operations should be auditable.

Examples:

```text
account disabled
item deleted
email changed
admin action
critical data reset
future subscription changes
```

Record:

```text
actor
action
resource
timestamp
metadata
```

Never store passwords, session tokens or reset tokens in audit metadata.

---

## 59. Controlled Deletion

User-facing destructive operations should generally use controlled deletion.

Possible pattern:

```text
deleted_at
```

Permanent deletion may happen later after a retention period.

Exact legal/data-retention policy must be defined before public launch.

---

## 60. API Security

Production API requirements:

```text
HTTPS only
strict validation
rate limiting
secure headers
request-size limits
file-type validation
authentication throttling
CORS restrictions
CSRF protection where applicable
```

---

## 61. File Upload Security

All uploads are untrusted.

Validate:

```text
declared MIME type
actual file format
maximum file size
pixel dimensions
allowed extensions
```

Use generated storage keys.

Never trust user filenames as storage paths.

---

## 62. Secrets

Never commit:

```text
database passwords
email API keys
session secrets
S3 keys
deployment secrets
future billing secrets
```

Local development may use:

```text
.env
```

Real `.env` files must be ignored by Git.

---

## 63. Database

Primary database:

```text
PostgreSQL
```

Migrations:

```text
Alembic
```

Every schema change must have a migration.

Manual production schema editing is prohibited.

---

## 64. Transactions

Related state changes must be transactional.

Example sale:

```text
BEGIN

insert disposition
update item
insert event

COMMIT
```

Failure:

```text
ROLLBACK
```

The system must never end in an impossible partial state.

---

## 65. Database Constraints

Important invariants should also be enforced in the database where appropriate:

```text
NOT NULL
foreign keys
unique constraints
check constraints
```

Application validation is not a replacement for data integrity.

---

## 66. Pagination

Collection endpoints must not return unlimited datasets.

Example:

```text
GET /api/v1/items?page=1&page_size=50
```

Maximum page size must be bounded.

---

## 67. Indexing

Indexes should follow real query patterns.

Likely initial indexes:

```text
collection_id
owner_user_id
lifecycle_status
manufacturer
model_number
created_at
production period
```

Do not add speculative indexes everywhere.

---

## 68. Performance Strategy

Optimisation order:

```text
correct SQL
indexes
pagination
image optimisation
response-size control
background jobs
profiling
```

Distributed caching is not an MVP requirement.

Redis is introduced only when measured need exists.

---

## 69. Docker

Initial production containers:

```text
reverse-proxy
frontend
backend
worker
postgres
```

External services:

```text
object storage
transactional email
DNS
off-server backup storage
```

No Kubernetes for MVP.

---

## 70. Reverse Proxy

Responsibilities:

```text
TLS termination
routing
compression
security headers
request-size limits
access logs
```

Possible technology:

```text
Caddy
Nginx
Traefik
```

Final choice:

```text
TBD
```

---

## 71. Docker Networking

Only required public ports should be exposed.

Expected public exposure:

```text
80
443
```

PostgreSQL must not be exposed publicly.

Preferred topology:

```text
Internet
   │
Reverse Proxy
   │
Backend / Frontend
   │
Private Docker Network
   │
PostgreSQL
```

---

## 72. Environments

Three logical environments:

```text
local
staging
production
```

### Local

Developer machine.

### Staging

Used for:

- production-like testing;
- migration testing;
- release candidates;
- pre-release smoke tests.

It does not need to run 24/7 initially.

### Production

Live user data.

Production data is never reused for normal development.

---

## 73. CI/CD

Target flow:

```text
Developer
   ↓
GitHub
   ↓
Pull Request / main
   ↓
CI
   ├── backend tests
   ├── frontend tests
   ├── lint
   └── build
   ↓
Versioned Docker images
   ↓
Container registry
   ↓
VPS deployment
   ↓
Alembic migration
   ↓
Health checks
```

---

## 74. Image Versioning

Production must deploy immutable versioned images.

Example:

```text
backend:1.2.0
frontend:1.2.0
```

or commit SHA.

Do not rely only on:

```text
latest
```

Previous working versions must remain available for rollback.

---

## 75. Migration Strategy

Preferred deployment sequence:

```text
pre-deploy safety check
       ↓
database backup / recovery point
       ↓
migration
       ↓
new containers
       ↓
health checks
       ↓
smoke test
```

Potentially destructive migrations require explicit review.

---

## 76. Health Checks

Backend endpoints:

```text
GET /health/live
GET /health/ready
```

Meaning:

```text
live  = process is running
ready = service can accept normal requests
```

Readiness may verify required dependencies.

---

## 77. Logging

Prefer structured logs.

Example fields:

```text
timestamp
level
service
request_id
route
duration
error_code
user_id where appropriate
```

Never log:

```text
passwords
session tokens
reset tokens
email API secrets
S3 secrets
future payment credentials
```

---

## 78. Request Correlation

Each request should receive a correlation/request ID.

It should propagate through:

```text
reverse proxy
backend
worker jobs when related
logs
```

---

## 79. Monitoring

Before public launch, monitor at minimum:

```text
site availability
API availability
CPU
memory
disk
database health
backup success
worker failures
```

Tooling:

```text
TBD
```

Possible simple starting point:

```text
Uptime Kuma
system metrics
structured application logs
```

Avoid building a heavy observability stack before actual need.

---

## 80. Backups

Backups are mandatory before public launch.

Minimum database target:

```text
automated PostgreSQL backup
off-server copy
retention policy
restore testing
```

Possible initial retention:

```text
7 daily
4 weekly
several monthly
```

Exact retention depends on storage cost and operational needs.

---

## 81. Restore Tests

A backup is not considered reliable until it has been restored.

Periodic procedure:

```text
download backup
    ↓
create isolated database
    ↓
restore
    ↓
run integrity checks
    ↓
record result
```

---

## 82. Object Storage Protection

Depending on provider, evaluate:

```text
versioning
retention
replication
backup
```

Exact solution:

```text
TBD
```

---

## 83. MVP Scope

### Account

```text
registration
email verification
login
logout
password reset
profile
language preference
currency preference
```

### Collection

```text
create collection
view collection
edit collection
gallery view
table view
responsive mobile access
```

### Collection Item

```text
create
edit
view
archive
controlled delete
```

### Media

```text
upload photos
up to 10 photos per item
select primary photo
reorder photos
delete photo
private by default
```

### Item data

```text
standard characteristics
custom characteristics
notes
packaging
condition
production period
```

### History

```text
acquisition
packaging
valuation
sale
exchange
gift
lost
custom events
```

### Wishlist

```text
create
edit
dismiss
convert to owned item
```

### Search

```text
search
filter
sort
```

### Import / Export

```text
Excel import
CSV/XLSX export
```

### Analytics

```text
basic collection statistics
basic acquisition/sale statistics
valuation history/statistics
```

---

## 84. Explicitly NOT MVP

The following must not expand the first implementation:

```text
AI model recognition
automatic model identification
billing
paid subscriptions
marketplace
collector-to-collector payments
community chat
social network
comments
likes
user messaging
global model catalogue
automatic VK/Telegram parsing
native mobile apps
full offline mode
local-only media mode
visual drag-and-drop cabinet
advanced public APIs
automatic price scraping
```

---

## 85. Post-MVP Priorities

Likely post-MVP directions:

```text
PWA / limited offline mode
global catalogue
catalogue releases
catalogue announcements
subscriptions to manufacturers/models
public collection showcase
advanced analytics
local-only privacy media mode
billing
```

Exact order depends on product validation.

---

## 86. Future AI Architecture

AI is an assistance layer, never the owner of collection data.

Future flow:

```text
Photo
  ↓
Media Service
  ↓
AI Job
  ↓
AI Provider Adapter
  ↓
Structured suggestions
  ↓
User confirmation
  ↓
Collection Item update
```

Possible AI capabilities:

```text
model suggestion
manufacturer suggestion
colour detection
OCR from packaging/base
article number extraction
photo categorisation
similar-item search
description draft
condition hints
catalogue draft extraction
```

AI suggestions must never silently overwrite authoritative user data.

---

## 87. AI Provider Abstraction

Do not hardwire the domain layer to one vendor.

Example:

```text
AIRecognitionService
    ├── OpenAIProvider
    ├── LocalModelProvider
    └── FutureProvider
```

Domain code receives structured results rather than vendor-specific response formats.

---

## 88. Future Billing Architecture

Billing is not MVP.

Expected future concepts:

```text
free plan
paid plan
subscription status
storage limits
item limits
feature limits
billing events
```

Use centralised entitlements.

Avoid scattered logic such as:

```text
if user.is_paid:
```

Preferred future pattern:

```text
EntitlementService.can_create_item(user)
EntitlementService.can_upload_more_photos(user)
EntitlementService.can_use_ai(user)
```

---

## 89. Future Public Collections

Potential visibility:

```text
private
unlisted
public
```

Public collections must never automatically reveal:

```text
purchase price
seller
private notes
private financial history
private photo metadata
```

Publication should use explicit field-level privacy rules.

---

## 90. Future Community

Community is intentionally deferred.

Possible future features:

```text
follow collector
follow collection
public showcase
favourites
discussion
```

Chat/messaging requires moderation, abuse controls and support processes and should not be introduced casually.

---

## 91. Future Marketplace

Marketplace is a separate product layer.

Possible relation:

```text
CollectionItem
    ↓
MarketplaceListing
```

Personal collection history remains authoritative even if marketplace functionality is removed later.

---

## 92. Reliability Requirements

The system should guarantee, by design and tests, that:

```text
application restart does not lose persisted work

worker restart does not lose queued jobs

email failure does not invalidate registration

photo-processing failure does not corrupt item data

failed sale does not partially update item state

backup can restore the application

one user cannot access another user's resources

future AI cannot silently change authoritative item data
```

---

## 93. Security Requirements Before Public Launch

Verify:

```text
HTTPS
secure cookies
Argon2id password hashing
email verification
reset-token security
rate limiting
cross-user authorisation tests
upload validation
dependency vulnerability review
database not publicly exposed
backup restore test
secret management
admin access controls
logging without secrets
```

---

## 94. Testing Strategy

### Backend

```text
unit tests
domain/service tests
API integration tests
database integration tests
security tests
```

### Frontend

```text
component tests
service tests
responsive layout tests for critical screens
critical workflow tests
```

### End-to-end

```text
registration
verification
login

create collection
add item
upload photos
edit item
add valuation
sell item
wishlist -> acquired item
import spreadsheet
export collection
```

---

## 95. Required Security Test

Example:

```text
User A creates Collection A
User A creates Item A

User B authenticates

User B requests:
GET /api/v1/items/{item_a_id}

Expected:
403 or 404

Never:
Item A data
```

Equivalent tests must exist for:

```text
update
delete
photos
events
valuations
exports
imports
```

---

## 96. Required Transaction Test

Failure simulation:

```text
Disposition insertion succeeds
event insertion fails
```

Expected:

```text
entire transaction rolls back
```

Item remains:

```text
owned
```

No partial sale exists.

---

## 97. Import Test Coverage

Import must be tested against:

```text
invalid dates
approximate dates
unknown columns
duplicate rows
different currencies
missing values
very long notes
special characters
Russian text
English text
```

A failed import must not damage existing collection data.

---

## 98. VPS Strategy

The production architecture may initially share an existing Linux VPS **only if measured resources are sufficient**.

The previously collected command output came from a Mac and therefore does not represent the actual VDSina VPS.

Required commands on the real VPS after SSH login:

```bash
nproc
free -h
df -h /
lsblk
docker ps
docker stats --no-stream
docker system df
```

Also inspect current production services.

VDSina capacity assessment:

```text
TBD
```

The architecture must allow the application to move to a separate VPS without redesign.

---

## 99. Initial Infrastructure Target

If the VPS has sufficient capacity:

```text
1 Linux VPS

reverse proxy
frontend
backend
worker
PostgreSQL
```

External:

```text
S3-compatible object storage
transactional email
DNS
off-server backups
```

This is appropriate for an early micro-SaaS.

---

## 100. Scaling Strategy

### Stage 1

```text
single VPS
single PostgreSQL
single backend instance/process group
single worker
external object storage
```

### Stage 2

When metrics justify it:

```text
larger VPS
multiple API workers
additional worker processes
database tuning
CDN/media optimisation
```

### Stage 3

Only when justified by real scale:

```text
separate database host
Redis
dedicated worker infrastructure
multiple application nodes
load balancer
```

Microservices are not a predefined goal.

---

## 101. Geography / Market Assumptions

The application may be developed and operated from Finland while serving mainly Russia/CIS users.

Architecture must not assume:

```text
server country == user country
language == Russian only
currency == RUB only
domain == .ru
```

Legal, privacy and payment requirements require separate review before commercial launch.

---

## 102. Current Architecture Decisions

Agreed:

```text
Repository:
scale-model-collection

Repository type:
Private monorepo

Frontend:
Angular

Frontend model:
Responsive SPA

Backend:
FastAPI

Database:
PostgreSQL

Migrations:
Alembic

Architecture:
Modular monolith

Deployment:
Docker / Docker Compose

Languages:
RU + EN from first implementation

Primary domain:
Scale models of transport

Primary entity:
Physical CollectionItem

Media:
Private S3-compatible object storage

Photo limit:
Up to 10 per item in MVP

Background processing:
Separate worker

Initial queue:
PostgreSQL-backed durable queue

Authentication:
Application-owned auth

Preferred sessions:
Server-managed sessions + Secure HttpOnly cookies

Transactional email:
External provider, Brevo preferred

Domain:
.com preferred

Mobile:
Responsive web required in MVP

PWA/offline:
Post-MVP

Global catalogue:
Post-MVP, architecture prepared

AI:
Future optional module

Billing:
Not MVP

Marketplace:
Not MVP

Community:
Not MVP

Local-only photos:
Not MVP
```

---

## 103. Open Decisions

The single owner-decision register is
[`OPEN_QUESTIONS.md`](OPEN_QUESTIONS.md). It distinguishes decisions needed before
feature implementation, decisions needed only before public launch, and future
catalogue decisions that do not belong in MVP. AI, billing, marketplace and
community design are intentionally outside the MVP decision register.

---

## 104. Documents Required Before Codex Implementation

Before implementation begins, create and approve:

```text
docs/PRODUCT.md
docs/DOMAIN_MODEL.md
docs/MVP_SCOPE.md
docs/SECURITY.md
docs/DEPLOYMENT.md
```

Recommended order:

```text
1. PRODUCT.md
2. DOMAIN_MODEL.md
3. MVP_SCOPE.md
4. ARCHITECTURE.md final review
5. SECURITY.md
6. DEPLOYMENT.md
7. OPEN_QUESTIONS.md owner review
8. IMPLEMENTATION_PLAN.md approval
9. repository scaffolding
10. Codex prompt sequence
11. implementation
```

---

## 105. Codex Implementation Rule

Codex must not independently redefine product behaviour already specified in project documentation.

For each implementation package:

```text
read PRODUCT.md
read DOMAIN_MODEL.md
read MVP_SCOPE.md
read ARCHITECTURE.md
read SECURITY.md if relevant

implement only requested scope
run tests
report deviations
```

The goal is not maximum code-generation speed.

The goal is:

> **A stable, secure and maintainable application whose behaviour is designed before implementation.**

---

## 106. Definition of Architectural Success

The architecture succeeds if:

1. A casual collector can add an item without understanding a complex catalogue.
2. A specialised collector can record detailed variations without schema redesign.
3. Personal collection items remain independent of a future global catalogue.
4. Multiple users can safely keep private collections.
5. Historical transactions and valuations are preserved.
6. Spreadsheet collections can be imported.
7. Users can export their own data.
8. Photos do not overload PostgreSQL or tie the platform to one VPS.
9. Cloud photos are private by default.
10. Registration and password recovery survive process restarts.
11. RU and EN work without rewriting components.
12. The mobile browser experience is usable from MVP.
13. AI can be added later without owning authoritative collection data.
14. Billing can be added later without contaminating the core domain.
15. The MVP can run on simple infrastructure.
16. The system can scale incrementally.
17. Every important UI action maps to explicit domain behaviour.
18. Backups can actually restore the application after failure.

---

## 107. Final Summary

```text
                         Internet
                            │
                            ▼
                        .com domain
                            │
                            ▼
                     Reverse Proxy
                            │
             ┌──────────────┴──────────────┐
             │                             │
             ▼                             ▼
        Angular SPA                   FastAPI API
       Responsive RU/EN               Modular Monolith
                                           │
                       ┌───────────────────┼─────────────────┐
                       │                   │                 │
                       ▼                   ▼                 ▼
                   PostgreSQL       Object Storage       Job Queue
                                           │                 │
                                           │                 ▼
                                           │              Worker
                                           │             ┌───┼──────┐
                                           │             │   │      │
                                           │           Email Media Import
                                           │
                                           └──────── Future AI

Core:

User
 └── Collection
      └── CollectionItem
           ├── Characteristics
           ├── Photos
           ├── Packaging
           ├── Acquisition
           ├── Valuations
           ├── Events
           └── Notes

Future catalogue:

VehiclePrototype
      │
      └── CatalogRelease
             ├── WishlistItem
             └── CollectionItem (optional relation)

Deployment:

GitHub
   ↓
CI / Tests
   ↓
Versioned Docker Images
   ↓
Linux VPS
   ↓
Docker Compose

External:

Private S3-compatible storage
Transactional email provider
Off-server backups

Future:

PWA/offline
Global catalogue
AI
Billing
Public collections
Marketplace
Community
```
