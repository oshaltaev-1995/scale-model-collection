"""Identity, collection, personal-item, audit, and job mappings."""

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from scale_model_collection.database import Base
from scale_model_collection.media_frame import FRAME_CONSTRAINT, PhotoFrameMixin


class UserStatus(StrEnum):
    PENDING_VERIFICATION = "pending_verification"
    ACTIVE = "active"
    DISABLED = "disabled"


class PublicProfileStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class IncomingMessagePolicy(StrEnum):
    PEOPLE_I_FOLLOW = "people_i_follow"
    ANY_ACTIVE_PROFILE = "any_active_profile"
    NOBODY = "nobody"


class ResourceVisibility(StrEnum):
    PRIVATE = "private"
    PUBLIC = "public"


class PostAudience(StrEnum):
    PUBLIC = "public"
    FOLLOWERS = "followers"


class PostLinkedObjectKind(StrEnum):
    CATALOGUE_ITEM = "catalogue_item"
    COLLECTION_ITEM = "collection_item"
    COLLECTION = "collection"


class PostLinkedObjectRole(StrEnum):
    SUBJECT = "subject"
    REFERENCE = "reference"


class PostReactionKind(StrEnum):
    APPRECIATION = "appreciation"


class PostViewerPreferenceKind(StrEnum):
    HIDE = "hide"
    NOT_INTERESTED = "not_interested"


class AuthorRecommendationPreferenceKind(StrEnum):
    SUPPRESS = "suppress"


class CommunityReportTargetKind(StrEnum):
    PROFILE = "profile"
    OFFER = "offer"
    POST_PHOTO = "post_photo"
    SHOWCASE_PHOTO = "showcase_photo"
    OFFER_PHOTO = "offer_photo"
    POST = "post"
    COMMENT = "comment"


class CommunityReportSource(StrEnum):
    USER_REPORT = "user_report"
    AUTOMATED = "automated"


class CommunityReportOutcome(StrEnum):
    NO_ACTION = "no_action"
    CONTENT_REMOVED = "content_removed"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    RETRY_WAIT = "retry_wait"
    SUCCEEDED = "succeeded"
    DEAD = "dead"


class WorkerState(StrEnum):
    RUNNING = "running"
    DRAINING = "draining"
    STOPPED = "stopped"


class LifecycleStatus(StrEnum):
    OWNED = "owned"
    SOLD = "sold"
    EXCHANGED = "exchanged"
    GIFTED = "gifted"
    LOST = "lost"
    DISPOSED = "disposed"


class HoldingRole(StrEnum):
    COLLECTION = "collection"
    DUPLICATE = "duplicate"


class WishlistPriority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class DispositionKind(StrEnum):
    SALE = "sale"
    EXCHANGE = "exchange"
    GIFT = "gift"
    LOST = "lost"
    DISPOSED = "disposed"
    OTHER = "other"


class CustomEventType(StrEnum):
    RESTORATION = "restoration"
    REPAIR = "repair"
    DEFECT = "defect"
    REPLACED_PART = "replaced_part"
    PROVENANCE = "provenance"
    NOTE = "note"
    OTHER = "other"


class DatePrecision(StrEnum):
    EXACT_DAY = "exact_day"
    MONTH = "month"
    YEAR = "year"
    RANGE = "range"
    APPROXIMATE = "approximate"
    UNKNOWN = "unknown"


class MediaStatus(StrEnum):
    AWAITING_UPLOAD = "awaiting_upload"
    QUARANTINED = "quarantined"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class MediaType(StrEnum):
    GENERAL = "general"
    FRONT = "front"
    REAR = "rear"
    SIDE = "side"
    BOTTOM = "bottom"
    INTERIOR = "interior"
    PACKAGING = "packaging"
    MARKING = "marking"
    DEFECT = "defect"
    OTHER = "other"


class ImportStatus(StrEnum):
    AWAITING_UPLOAD = "awaiting_upload"
    UPLOADED = "uploaded"
    PARSING = "parsing"
    MAPPING_REQUIRED = "mapping_required"
    PREVIEWING = "previewing"
    READY_TO_APPLY = "ready_to_apply"
    APPLYING = "applying"
    COMPLETED = "completed"
    FAILED = "failed"
    EXPIRED = "expired"


class ExportStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    READY = "ready"
    FAILED = "failed"
    EXPIRED = "expired"


class RestoreStatus(StrEnum):
    AWAITING_UPLOAD = "awaiting_upload"
    UPLOADED = "uploaded"
    INSPECTING = "inspecting"
    READY_TO_APPLY = "ready_to_apply"
    APPLYING = "applying"
    COMPLETED = "completed"
    FAILED = "failed"
    EXPIRED = "expired"


class CatalogueBatchStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    REVIEW_READY = "review_ready"
    CLOSED = "closed"
    FAILED = "failed"


class CatalogueRecordStatus(StrEnum):
    INVALID = "invalid"
    UNCHANGED = "unchanged"
    NEEDS_REVIEW = "needs_review"
    APPROVED = "approved"
    APPLIED = "applied"
    REJECTED = "rejected"
    IGNORED = "ignored"
    SUPERSEDED = "superseded"


class CatalogueProposedAction(StrEnum):
    NONE = "none"
    CREATE = "create"
    LINK = "link"
    UPDATE = "update"
    CONFLICT = "conflict"


class CatalogueContributionType(StrEnum):
    MISSING_ITEM = "missing_item"
    MISSING_SERIES = "missing_series"
    CORRECTION = "correction"


class CatalogueContributionStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class SocialActivityType(StrEnum):
    COLLECTION_PUBLISHED = "collection_published"
    ITEM_PUBLISHED = "item_published"
    CATALOGUE_CONTRIBUTION_PUBLISHED = "catalogue_contribution_published"


class NotificationType(StrEnum):
    ITEM_COMMENT_CREATED = "item_comment_created"
    COMMENT_REPLY_CREATED = "comment_reply_created"
    MENTION_CREATED = "mention_created"
    COMMUNITY_POST_COMMENT_CREATED = "community_post_comment_created"
    COMMUNITY_COMMENT_REPLY_CREATED = "community_comment_reply_created"


class DiscussionReportReason(StrEnum):
    SPAM = "spam"
    HARASSMENT_OR_ABUSE = "harassment_or_abuse"
    HATE_OR_DISCRIMINATION = "hate_or_discrimination"
    PRIVACY_OR_PERSONAL_INFORMATION = "privacy_or_personal_information"
    OTHER = "other"


class DiscussionReportResolutionOutcome(StrEnum):
    NO_ACTION = "no_action"
    CONTENT_REMOVED = "content_removed"


class DirectMessageReportResolutionOutcome(StrEnum):
    NO_ACTION = "no_action"
    MESSAGE_REMOVED = "message_removed"


class CommunityAbuseEventType(StrEnum):
    DISCUSSION_POST_CREATED = "discussion_post_created"
    DISCUSSION_COMMENT_EDITED = "discussion_comment_edited"
    DISCUSSION_REPORT_CREATED = "discussion_report_created"
    DIRECT_MESSAGE_SENT = "direct_message_sent"
    NEW_DIRECT_CONVERSATION = "new_direct_conversation"
    DIRECT_MESSAGE_REPORT_CREATED = "direct_message_report_created"
    COMMUNITY_POST_CREATED = "community_post_created"
    COMMUNITY_POST_EDITED = "community_post_edited"
    COMMUNITY_POST_DELETED = "community_post_deleted"
    COMMUNITY_REACTION_CHANGED = "community_reaction_changed"
    COMMUNITY_COMMENT_CREATED = "community_comment_created"
    COMMUNITY_COMMENT_EDITED = "community_comment_edited"
    COMMUNITY_COMMENT_DELETED = "community_comment_deleted"
    COMMUNITY_SAVE_CHANGED = "community_save_changed"
    COMMUNITY_CONTENT_REPORT_CREATED = "community_content_report_created"


class CatalogueProvenanceOrigin(StrEnum):
    EXTERNAL_DATASET = "external_dataset"
    MANUFACTURER_DOCUMENTATION = "manufacturer_documentation"
    PACKAGING = "packaging"
    COLLECTOR_REFERENCE = "collector_reference"
    REVIEWED_USER_CONTRIBUTION = "reviewed_user_contribution"
    CURATED_HISTORICAL_EVIDENCE = "curated_historical_evidence"
    OPERATOR_CURATION = "operator_curation"
    DERIVED_FROM_EXISTING_SOURCE = "derived_from_existing_source"
    OTHER = "other"


class CatalogueEvidenceStatus(StrEnum):
    VERIFIED = "verified"
    STRONG = "strong"
    SUPPORTED = "supported"
    UNCERTAIN = "uncertain"
    CONFLICTING = "conflicting"


class CatalogueMediaStatus(StrEnum):
    AWAITING_UPLOAD = "awaiting_upload"
    QUARANTINED = "quarantined"
    PROCESSING = "processing"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    HIDDEN = "hidden"
    DUPLICATE = "duplicate"
    FAILED = "failed"


class CatalogueMediaRightsBasis(StrEnum):
    OWN_WORK = "own_work"
    LICENSED = "licensed"
    RIGHTS_HOLDER_PERMISSION = "rights_holder_permission"
    PUBLIC_DOMAIN = "public_domain"
    GENERATED = "generated"


class CatalogueMediaContentKind(StrEnum):
    PHOTOGRAPH = "photograph"
    PROTOTYPE_ILLUSTRATION = "prototype_illustration"


class CataloguePrototypeGranularity(StrEnum):
    EXACT_MODIFICATION = "exact_modification"
    BASE_VEHICLE = "base_vehicle"
    VEHICLE_FAMILY = "vehicle_family"


class CatalogueIllustrationStatus(StrEnum):
    PLANNED = "planned"
    IDENTITY_REVIEW_REQUIRED = "identity_review_required"
    REFERENCE_SEARCHING = "reference_searching"
    NO_LAWFUL_REFERENCE = "no_lawful_reference"
    REFERENCE_REVIEW_REQUIRED = "reference_review_required"
    GENERATION_READY = "generation_ready"
    QUEUED = "queued"
    GENERATING = "generating"
    GENERATED = "generated"
    QA_FAILED = "qa_failed"
    RETRY_QUEUED = "retry_queued"
    NEEDS_HUMAN_REVIEW = "needs_human_review"
    PUBLISHED = "published"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class CatalogueIllustrationPlanningStatus(StrEnum):
    TARGETED = "targeted"
    IDENTITY_REVIEW_REQUIRED = "identity_review_required"
    COVERED = "covered"
    SUPERSEDED = "superseded"


def _historical_date_shape(prefix: str, *, optional: bool) -> str:
    """Return the PostgreSQL shape invariant used by every historical date."""

    start = f"{prefix}_start"
    end = f"{prefix}_end"
    precision = f"{prefix}_precision"
    display = f"{prefix}_display_text"
    shapes = (
        f"({precision} = 'unknown' AND {start} IS NULL AND {end} IS NULL) OR "
        f"({precision} = 'exact_day' AND {start} IS NOT NULL "
        f"AND ({end} IS NULL OR {end} = {start})) OR "
        f"({precision} = 'month' AND {start} IS NOT NULL "
        f"AND EXTRACT(DAY FROM {start}) = 1 AND {end} IS NOT NULL AND {end} >= {start} "
        f"AND {end} = (date_trunc('month', {end}) + INTERVAL '1 month' "
        f"- INTERVAL '1 day')::date) OR "
        f"({precision} = 'year' AND {start} IS NOT NULL "
        f"AND EXTRACT(MONTH FROM {start}) = 1 AND EXTRACT(DAY FROM {start}) = 1 "
        f"AND {end} = ({start} + INTERVAL '1 year' - INTERVAL '1 day')::date) OR "
        f"({precision} = 'range' AND {start} IS NOT NULL "
        f"AND {end} IS NOT NULL AND {end} >= {start}) OR "
        f"({precision} = 'approximate' AND {start} IS NOT NULL "
        f"AND ({end} IS NULL OR {end} >= {start}) "
        f"AND {display} IS NOT NULL AND btrim({display}) <> '')"
    )
    if not optional:
        return shapes
    return (
        f"({start} IS NULL AND {end} IS NULL AND {precision} IS NULL "
        f"AND {display} IS NULL) OR ({precision} IS NOT NULL AND ({shapes}))"
    )


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("CURRENT_TIMESTAMP"),
        onupdate=lambda: datetime.now().astimezone(),
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        ForeignKeyConstraint(
            ["default_collection_id", "id"],
            ["collections.id", "collections.owner_user_id"],
            name="fk_users_default_collection_owner",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
        ),
        CheckConstraint("preferred_locale IN ('en', 'ru')", name="ck_users_locale"),
        CheckConstraint(
            "status IN ('pending_verification', 'active', 'disabled')",
            name="ck_users_status",
        ),
        CheckConstraint(
            "wishlist_visibility IN ('private', 'public')",
            name="ck_users_wishlist_visibility",
        ),
        CheckConstraint(
            "(onboarding_version IS NULL AND onboarding_outcome IS NULL "
            "AND onboarding_completed_at IS NULL) OR "
            "(onboarding_version = 1 AND onboarding_outcome IN ('completed', 'skipped') "
            "AND onboarding_completed_at IS NOT NULL)",
            name="ck_users_onboarding_shape",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    default_collection_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    account_name: Mapped[str | None] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    preferred_locale: Mapped[str] = mapped_column(String(2), default="en", nullable=False)
    preferred_currency: Mapped[str] = mapped_column(String(3), default="EUR", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=UserStatus.PENDING_VERIFICATION)
    wishlist_visibility: Mapped[str] = mapped_column(
        String(16), default=ResourceVisibility.PRIVATE, nullable=False
    )
    is_catalogue_reviewer: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    is_owner_admin: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    is_site_admin: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )

    closed_alpha_participant: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    onboarding_version: Mapped[int | None] = mapped_column(SmallInteger)
    onboarding_outcome: Mapped[str | None] = mapped_column(String(16))
    onboarding_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def can_administer_site(self) -> bool:
        return bool(
            (self.is_owner_admin or self.is_site_admin)
            and self.status == UserStatus.ACTIVE
            and self.deleted_at is None
        )


class AccountEmailChange(Base):
    """One single-use, credential-bound verification of a new private login email."""

    __tablename__ = "account_email_changes"
    __table_args__ = (
        CheckConstraint("expires_at > created_at", name="ck_account_email_change_expiry"),
        Index("ix_account_email_changes_user", "user_id"),
    )
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    original_email: Mapped[str] = mapped_column(String(320), nullable=False)
    credential_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AccountDeletionRequest(Base):
    """Recoverable self-service request; final journaled erasure is an operator workflow."""

    __tablename__ = "account_deletion_requests"
    __table_args__ = (
        CheckConstraint(
            "purge_after = requested_at + interval '30 days'", name="ck_account_deletion_grace"
        ),
        Index("ix_account_deletion_due", "purge_after"),
        Index(
            "uq_account_deletion_pending_user",
            "user_id",
            unique=True,
            postgresql_where=text("cancelled_at IS NULL"),
        ),
    )
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    purge_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recovery_invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ClosedAlphaInvitation(TimestampMixin, Base):
    """Pseudonymized, single-use registration allowlist entry."""

    __tablename__ = "closed_alpha_invitations"
    __table_args__ = (
        CheckConstraint(
            "length(email_digest) = 64",
            name="ck_closed_alpha_invitations_email_digest_length",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    email_digest: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    accepted_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_closed_alpha_invitations_user", ondelete="SET NULL"),
    )
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LegalAcceptance(Base):
    """Append-only evidence of one versioned account contract/notice acknowledgement."""

    __tablename__ = "legal_acceptances"
    __table_args__ = (
        CheckConstraint(
            "document_type IN ('terms', 'privacy_notice')",
            name="ck_legal_acceptances_document_type",
        ),
        UniqueConstraint(
            "user_id", "document_type", "document_version", name="uq_legal_acceptance_version"
        ),
        Index("ix_legal_acceptances_user_created", "user_id", "accepted_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_legal_acceptances_user", ondelete="CASCADE"),
        nullable=False,
    )
    document_type: Mapped[str] = mapped_column(String(32), nullable=False)
    document_version: Mapped[str] = mapped_column(String(32), nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class PublicProfilePublicationConsent(Base):
    """Append-only grant/revocation evidence for unlimited-audience profile fields."""

    __tablename__ = "public_profile_publication_consents"
    __table_args__ = (
        CheckConstraint(
            "action IN ('grant', 'revoke')",
            name="ck_public_profile_publication_consents_action",
        ),
        Index(
            "ix_public_profile_publication_consents_user_created",
            "user_id",
            "created_at",
            "id",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id", name="fk_public_profile_publication_consents_user", ondelete="CASCADE"
        ),
        nullable=False,
    )
    document_version: Mapped[str] = mapped_column(String(32), nullable=False)
    fields_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class PublicProfile(TimestampMixin, Base):
    __tablename__ = "public_profiles"
    __table_args__ = (
        UniqueConstraint("owner_user_id", name="uq_public_profiles_owner"),
        UniqueConstraint("normalized_handle", name="uq_public_profiles_normalized_handle"),
        CheckConstraint(
            "handle = normalized_handle "
            "AND normalized_handle ~ '^[a-z0-9][a-z0-9-]{1,30}[a-z0-9]$' "
            "AND normalized_handle NOT LIKE '%--%'",
            name="ck_public_profiles_handle",
        ),
        CheckConstraint(
            "status IN ('active', 'inactive')",
            name="ck_public_profiles_status",
        ),
        CheckConstraint(
            "char_length(btrim(display_name)) BETWEEN 1 AND 80",
            name="ck_public_profiles_display_name",
        ),
        CheckConstraint(
            "incoming_message_policy IN ('people_i_follow', 'any_active_profile', 'nobody')",
            name="ck_public_profiles_incoming_message_policy",
        ),
        Index("ix_public_profiles_status_handle", "status", "normalized_handle"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_public_profiles_owner", ondelete="CASCADE"),
        nullable=False,
    )
    handle: Mapped[str] = mapped_column(String(32), nullable=False)
    normalized_handle: Mapped[str] = mapped_column(String(32), nullable=False)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    bio: Mapped[str | None] = mapped_column(String(500))
    location: Mapped[str | None] = mapped_column(String(100))
    interests_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    links_json: Mapped[list[dict[str, str]]] = mapped_column(JSONB, nullable=False, default=list)
    directory_discoverable: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    incoming_message_policy: Mapped[str] = mapped_column(
        String(32),
        default=IncomingMessagePolicy.PEOPLE_I_FOLLOW,
        server_default=text("'people_i_follow'"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(16), default=PublicProfileStatus.ACTIVE, nullable=False
    )


class PublicProfileFollow(Base):
    __tablename__ = "public_profile_follows"
    __table_args__ = (
        UniqueConstraint(
            "follower_user_id",
            "followed_public_profile_id",
            name="uq_public_profile_follows_follower_target",
        ),
        Index(
            "ix_public_profile_follows_follower_created",
            "follower_user_id",
            "created_at",
        ),
        Index(
            "ix_public_profile_follows_target_created",
            "followed_public_profile_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    follower_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_public_profile_follows_follower", ondelete="CASCADE"),
        nullable=False,
    )
    followed_public_profile_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "public_profiles.id",
            name="fk_public_profile_follows_target",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class Post(TimestampMixin, Base):
    """Domain-neutral authored Community content."""

    __tablename__ = "posts"
    __table_args__ = (
        CheckConstraint("audience IN ('public', 'followers')", name="ck_posts_audience"),
        CheckConstraint(
            "((deleted_at IS NULL AND moderation_removed_at IS NULL) "
            "AND body IS NOT NULL AND char_length(btrim(body)) BETWEEN 1 AND 5000) OR "
            "((deleted_at IS NOT NULL OR moderation_removed_at IS NOT NULL) AND body IS NULL)",
            name="ck_posts_content_lifecycle",
        ),
        CheckConstraint(
            "(author_user_id IS NOT NULL AND author_public_profile_id IS NOT NULL "
            "AND author_erased_at IS NULL) OR "
            "(author_user_id IS NULL AND author_public_profile_id IS NULL "
            "AND author_erased_at IS NOT NULL)",
            name="ck_posts_author_lifecycle",
        ),
        CheckConstraint(
            "edited_at IS NULL OR (deleted_at IS NULL AND moderation_removed_at IS NULL)",
            name="ck_posts_edited_live",
        ),
        Index(
            "ix_posts_author_created",
            "author_public_profile_id",
            "created_at",
            "id",
            postgresql_where=text("deleted_at IS NULL AND moderation_removed_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    author_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_posts_author_user", ondelete="SET NULL"),
    )
    author_public_profile_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "public_profiles.id",
            name="fk_posts_author_public_profile",
            ondelete="SET NULL",
        ),
    )
    body: Mapped[str | None] = mapped_column(Text)
    audience: Mapped[str] = mapped_column(String(16), default=PostAudience.PUBLIC, nullable=False)
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    moderation_removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    author_erased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PostLinkedObject(Base):
    """One strongly typed domain reference attached to a Post."""

    __tablename__ = "post_linked_objects"
    __table_args__ = (
        CheckConstraint(
            "link_kind IN ('catalogue_item', 'collection_item', 'collection')",
            name="ck_post_linked_objects_kind",
        ),
        CheckConstraint(
            "role IN ('subject', 'reference')",
            name="ck_post_linked_objects_role",
        ),
        CheckConstraint("position >= 0 AND position < 10", name="ck_post_linked_objects_position"),
        CheckConstraint(
            "(link_kind = 'catalogue_item' AND catalogue_item_id IS NOT NULL "
            "AND collection_item_id IS NULL AND collection_id IS NULL) OR "
            "(link_kind = 'collection_item' AND catalogue_item_id IS NULL "
            "AND collection_item_id IS NOT NULL AND collection_id IS NULL) OR "
            "(link_kind = 'collection' AND catalogue_item_id IS NULL "
            "AND collection_item_id IS NULL AND collection_id IS NOT NULL)",
            name="ck_post_linked_objects_exact_target",
        ),
        UniqueConstraint("post_id", "position", name="uq_post_linked_objects_post_position"),
        Index("ix_post_linked_objects_post", "post_id", "position"),
        Index("ix_post_linked_objects_catalogue_item", "catalogue_item_id"),
        Index("ix_post_linked_objects_collection_item", "collection_item_id"),
        Index("ix_post_linked_objects_collection", "collection_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    post_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("posts.id", name="fk_post_linked_objects_post", ondelete="CASCADE"),
        nullable=False,
    )
    link_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    position: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    catalogue_item_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_post_linked_objects_catalogue_item",
            ondelete="RESTRICT",
        ),
    )
    collection_item_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "collection_items.id",
            name="fk_post_linked_objects_collection_item",
            ondelete="CASCADE",
        ),
    )
    collection_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "collections.id",
            name="fk_post_linked_objects_collection",
            ondelete="CASCADE",
        ),
    )


class PostMedia(TimestampMixin, Base):
    __tablename__ = "post_media"
    __table_args__ = (
        UniqueConstraint("quarantine_storage_key", name="uq_post_media_quarantine_key"),
        UniqueConstraint("original_storage_key", name="uq_post_media_original_key"),
        CheckConstraint(
            "processing_status IN ('awaiting_upload', 'quarantined', 'processing', 'ready', 'failed')",
            name="ck_post_media_processing_status",
        ),
        CheckConstraint("sort_order >= 0 AND sort_order < 4", name="ck_post_media_sort_order"),
        CheckConstraint("byte_size IS NULL OR byte_size >= 0", name="ck_post_media_byte_size"),
        CheckConstraint("width IS NULL OR width > 0", name="ck_post_media_width"),
        CheckConstraint("height IS NULL OR height > 0", name="ck_post_media_height"),
        CheckConstraint(
            "processing_status <> 'ready' OR "
            "(original_storage_key IS NOT NULL AND detected_media_type IS NOT NULL "
            "AND byte_size IS NOT NULL AND width IS NOT NULL AND height IS NOT NULL)",
            name="ck_post_media_ready_metadata",
        ),
        Index("ix_post_media_post_order", "post_id", "deleted_at", "sort_order"),
        Index("ix_post_media_stale_upload", "processing_status", "upload_expires_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    post_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("posts.id", name="fk_post_media_post", ondelete="CASCADE"),
        nullable=False,
    )
    owner_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_post_media_owner", ondelete="SET NULL"),
    )
    quarantine_storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    original_storage_key: Mapped[str | None] = mapped_column(String(500))
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    declared_media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    detected_media_type: Mapped[str | None] = mapped_column(String(100))
    byte_size: Mapped[int | None] = mapped_column(Integer)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    processing_status: Mapped[str] = mapped_column(
        String(24), default=MediaStatus.AWAITING_UPLOAD, nullable=False
    )
    error_code: Mapped[str | None] = mapped_column(String(80))
    sort_order: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    upload_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    objects_deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PostMediaDerivative(TimestampMixin, Base):
    __tablename__ = "post_media_derivatives"
    __table_args__ = (
        UniqueConstraint("post_media_id", "kind", name="uq_post_media_derivatives_kind"),
        UniqueConstraint("storage_key", name="uq_post_media_derivatives_storage_key"),
        CheckConstraint(
            "kind IN ('thumbnail', 'gallery', 'detail')",
            name="ck_post_media_derivatives_kind",
        ),
        CheckConstraint("byte_size >= 0", name="ck_post_media_derivatives_byte_size"),
        CheckConstraint("width > 0", name="ck_post_media_derivatives_width"),
        CheckConstraint("height > 0", name="ck_post_media_derivatives_height"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    post_media_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "post_media.id",
            name="fk_post_media_derivatives_media",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)


class PostReaction(Base):
    __tablename__ = "post_reactions"
    __table_args__ = (
        CheckConstraint("kind = 'appreciation'", name="ck_post_reactions_kind"),
        UniqueConstraint("post_id", "user_id", name="uq_post_reactions_post_user"),
        Index("ix_post_reactions_post", "post_id", "created_at", "id"),
        Index("ix_post_reactions_user", "user_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    post_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("posts.id", name="fk_post_reactions_post", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_post_reactions_user", ondelete="CASCADE"),
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(
        String(24), default=PostReactionKind.APPRECIATION, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class PostComment(TimestampMixin, Base):
    __tablename__ = "post_comments"
    __table_args__ = (
        CheckConstraint(
            "((deleted_at IS NULL AND moderation_removed_at IS NULL) "
            "AND body IS NOT NULL AND char_length(btrim(body)) BETWEEN 1 AND 2000) OR "
            "((deleted_at IS NOT NULL OR moderation_removed_at IS NOT NULL) AND body IS NULL)",
            name="ck_post_comments_content_lifecycle",
        ),
        CheckConstraint(
            "(author_user_id IS NOT NULL AND author_public_profile_id IS NOT NULL "
            "AND author_erased_at IS NULL) OR "
            "(author_user_id IS NULL AND author_public_profile_id IS NULL "
            "AND author_erased_at IS NOT NULL)",
            name="ck_post_comments_author_lifecycle",
        ),
        CheckConstraint(
            "edited_at IS NULL OR (deleted_at IS NULL AND moderation_removed_at IS NULL)",
            name="ck_post_comments_edited_live",
        ),
        UniqueConstraint("id", "post_id", name="uq_post_comments_id_post"),
        ForeignKeyConstraint(
            ["parent_comment_id", "post_id"],
            ["post_comments.id", "post_comments.post_id"],
            name="fk_post_comments_parent_same_post",
            ondelete="NO ACTION",
            deferrable=True,
            initially="DEFERRED",
        ),
        Index("ix_post_comments_post_created", "post_id", "created_at", "id"),
        Index("ix_post_comments_parent_created", "parent_comment_id", "created_at", "id"),
        Index("ix_post_comments_author", "author_user_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    post_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("posts.id", name="fk_post_comments_post", ondelete="CASCADE"),
        nullable=False,
    )
    parent_comment_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    author_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_post_comments_author_user", ondelete="SET NULL"),
    )
    author_public_profile_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "public_profiles.id",
            name="fk_post_comments_author_profile",
            ondelete="SET NULL",
        ),
    )
    body: Mapped[str | None] = mapped_column(Text)
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    moderation_removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    author_erased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SavedPost(Base):
    __tablename__ = "saved_posts"
    __table_args__ = (
        UniqueConstraint("user_id", "post_id", name="uq_saved_posts_user_post"),
        Index("ix_saved_posts_user_created", "user_id", "created_at", "id"),
        Index("ix_saved_posts_post", "post_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_saved_posts_user", ondelete="CASCADE"),
        nullable=False,
    )
    post_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("posts.id", name="fk_saved_posts_post", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class InterestTerm(TimestampMixin, Base):
    """Domain-neutral normalized affinity identity."""

    __tablename__ = "interest_terms"
    __table_args__ = (
        UniqueConstraint("namespace", "kind", "stable_key", name="uq_interest_terms_identity"),
        CheckConstraint(
            "namespace ~ '^[a-z][a-z0-9-]{0,47}$'",
            name="ck_interest_terms_namespace",
        ),
        CheckConstraint(
            "kind ~ '^[a-z][a-z0-9-]{0,47}$'",
            name="ck_interest_terms_kind",
        ),
        CheckConstraint(
            "char_length(btrim(stable_key)) BETWEEN 1 AND 200",
            name="ck_interest_terms_stable_key",
        ),
        Index("ix_interest_terms_namespace_kind", "namespace", "kind", "id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    namespace: Mapped[str] = mapped_column(String(48), nullable=False)
    kind: Mapped[str] = mapped_column(String(48), nullable=False)
    stable_key: Mapped[str] = mapped_column(String(200), nullable=False)


class PostInterestTerm(Base):
    """Derived normalized terms assigned to one Post by a versioned domain adapter."""

    __tablename__ = "post_interest_terms"
    __table_args__ = (
        UniqueConstraint("post_id", "term_id", name="uq_post_interest_terms_post_term"),
        CheckConstraint("extractor_version > 0", name="ck_post_interest_terms_version"),
        Index("ix_post_interest_terms_term_post", "term_id", "post_id"),
        Index("ix_post_interest_terms_post", "post_id", "term_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    post_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("posts.id", name="fk_post_interest_terms_post", ondelete="CASCADE"),
        nullable=False,
    )
    term_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("interest_terms.id", name="fk_post_interest_terms_term", ondelete="CASCADE"),
        nullable=False,
    )
    extractor_version: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class UserInterestSignal(TimestampMixin, Base):
    """Rebuildable source-attributed affinity evidence; never a public profile field."""

    __tablename__ = "user_interest_signals"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "term_id", "source_kind", name="uq_user_interest_signals_source"
        ),
        CheckConstraint(
            "source_kind IN ('collection', 'saved_post', 'reaction', 'comment', 'authored_post')",
            name="ck_user_interest_signals_source_kind",
        ),
        CheckConstraint("evidence_count > 0", name="ck_user_interest_signals_evidence_count"),
        CheckConstraint("strength > 0", name="ck_user_interest_signals_strength"),
        CheckConstraint("profile_version > 0", name="ck_user_interest_signals_version"),
        Index("ix_user_interest_signals_user_term", "user_id", "term_id"),
        Index("ix_user_interest_signals_term_user", "term_id", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_user_interest_signals_user", ondelete="CASCADE"),
        nullable=False,
    )
    term_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("interest_terms.id", name="fk_user_interest_signals_term", ondelete="CASCADE"),
        nullable=False,
    )
    source_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence_count: Mapped[int] = mapped_column(Integer, nullable=False)
    strength: Mapped[Decimal] = mapped_column(Numeric(8, 3), nullable=False)
    profile_version: Mapped[int] = mapped_column(SmallInteger, nullable=False)


class PostImpression(Base):
    """Private acknowledgement that one delivered recommendation was meaningfully rendered."""

    __tablename__ = "post_impressions"
    __table_args__ = (
        UniqueConstraint(
            "viewer_user_id", "delivery_id", name="uq_post_impressions_viewer_delivery"
        ),
        CheckConstraint("feed_source = 'for_you'", name="ck_post_impressions_feed_source"),
        CheckConstraint(
            "char_length(ranking_version) BETWEEN 1 AND 32",
            name="ck_post_impressions_ranking_version",
        ),
        CheckConstraint(
            "delivered_position BETWEEN 1 AND 256",
            name="ck_post_impressions_position",
        ),
        Index(
            "ix_post_impressions_viewer_observed",
            "viewer_user_id",
            "observed_at",
            "post_id",
        ),
        Index("ix_post_impressions_post_observed", "post_id", "observed_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    viewer_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_post_impressions_viewer", ondelete="CASCADE"),
        nullable=False,
    )
    post_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("posts.id", name="fk_post_impressions_post", ondelete="CASCADE"),
        nullable=False,
    )
    delivery_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    feed_source: Mapped[str] = mapped_column(String(24), nullable=False)
    ranking_version: Mapped[str] = mapped_column(String(32), nullable=False)
    delivered_position: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class PostViewerPreference(TimestampMixin, Base):
    """Private, reversible recommendation feedback for one Post."""

    __tablename__ = "post_viewer_preferences"
    __table_args__ = (
        UniqueConstraint(
            "viewer_user_id", "post_id", name="uq_post_viewer_preferences_viewer_post"
        ),
        CheckConstraint(
            "kind IN ('hide', 'not_interested')",
            name="ck_post_viewer_preferences_kind",
        ),
        Index(
            "ix_post_viewer_preferences_viewer_kind_updated",
            "viewer_user_id",
            "kind",
            "updated_at",
            "post_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    viewer_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_post_viewer_preferences_viewer", ondelete="CASCADE"),
        nullable=False,
    )
    post_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("posts.id", name="fk_post_viewer_preferences_post", ondelete="CASCADE"),
        nullable=False,
    )
    kind: Mapped[PostViewerPreferenceKind] = mapped_column(String(24), nullable=False)


class AuthorRecommendationPreference(TimestampMixin, Base):
    """Recommendation-only author suppression; independent of follow, block, and messaging."""

    __tablename__ = "author_recommendation_preferences"
    __table_args__ = (
        UniqueConstraint(
            "viewer_user_id",
            "author_public_profile_id",
            name="uq_author_recommendation_preferences_viewer_author",
        ),
        CheckConstraint("kind = 'suppress'", name="ck_author_recommendation_preferences_kind"),
        Index(
            "ix_author_recommendation_preferences_viewer",
            "viewer_user_id",
            "author_public_profile_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    viewer_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id", name="fk_author_recommendation_preferences_viewer", ondelete="CASCADE"
        ),
        nullable=False,
    )
    author_public_profile_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "public_profiles.id",
            name="fk_author_recommendation_preferences_author",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    kind: Mapped[AuthorRecommendationPreferenceKind] = mapped_column(String(24), nullable=False)


class CommunityContentReport(TimestampMixin, Base):
    __tablename__ = "community_content_reports"
    __table_args__ = (
        CheckConstraint(
            "target_kind IN ('post','comment','profile','offer','post_photo','showcase_photo','offer_photo')",
            name="ck_community_reports_kind",
        ),
        CheckConstraint(
            "(target_kind IN ('post','comment') AND subject_id IS NULL AND subject_version IS NULL AND photo_position = -1) OR (target_kind NOT IN ('post','comment') AND post_id IS NULL AND comment_id IS NULL AND subject_id IS NOT NULL AND subject_version IS NOT NULL AND ((target_kind = 'offer_photo' AND photo_position >= 0) OR (target_kind <> 'offer_photo' AND photo_position = -1)))",
            name="ck_report_subject",
        ),
        Index(
            "uq_report_public_subject",
            "reporter_user_id",
            "target_kind",
            "subject_id",
            "photo_position",
            "subject_version",
            unique=True,
            postgresql_where=text("subject_id IS NOT NULL"),
        ),
        CheckConstraint(
            "(target_kind = 'post' AND post_id IS NOT NULL AND comment_id IS NULL) OR "
            "(target_kind = 'comment' AND post_id IS NULL AND comment_id IS NOT NULL) OR "
            "(post_id IS NULL AND comment_id IS NULL)",
            name="ck_community_reports_target_shape",
        ),
        CheckConstraint(
            "reason IN ('spam', 'harassment_or_abuse', 'hate_or_discrimination', "
            "'privacy_or_personal_information', 'other')",
            name="ck_community_reports_reason",
        ),
        CheckConstraint(
            "details IS NULL OR char_length(details) BETWEEN 1 AND 1000",
            name="ck_community_reports_details",
        ),
        CheckConstraint(
            "reason <> 'other' OR details IS NOT NULL", name="ck_community_reports_other"
        ),
        CheckConstraint(
            "evidence_body IS NULL OR char_length(evidence_body) BETWEEN 1 AND 5000",
            name="ck_community_reports_evidence_body",
        ),
        CheckConstraint(
            "outcome IS NULL OR outcome IN ('no_action', 'content_removed')",
            name="ck_community_reports_outcome",
        ),
        CheckConstraint(
            "(resolved_at IS NULL AND outcome IS NULL AND moderator_user_id IS NULL) OR "
            "(resolved_at IS NOT NULL AND outcome IS NOT NULL)",
            name="ck_community_reports_resolution_shape",
        ),
        CheckConstraint(
            "source IN ('user_report', 'automated')",
            name="ck_community_reports_source",
        ),
        CheckConstraint(
            "(source = 'user_report' AND automated_rule IS NULL) OR "
            "(source = 'automated' AND reporter_user_id IS NULL "
            "AND automated_rule IS NOT NULL)",
            name="ck_community_reports_automated_shape",
        ),
        Index(
            "uq_community_reports_reporter_post",
            "reporter_user_id",
            "post_id",
            unique=True,
            postgresql_where=text("reporter_user_id IS NOT NULL AND post_id IS NOT NULL"),
        ),
        Index(
            "uq_community_reports_reporter_comment",
            "reporter_user_id",
            "comment_id",
            unique=True,
            postgresql_where=text("reporter_user_id IS NOT NULL AND comment_id IS NOT NULL"),
        ),
        Index("ix_community_reports_queue", "resolved_at", "created_at", "id"),
        Index("ix_community_reports_post", "post_id"),
        Index("ix_community_reports_comment", "comment_id"),
        Index("ix_community_reports_purge", "evidence_purged_at", "evidence_purge_after"),
        Index(
            "uq_community_reports_open_automated_post",
            "post_id",
            unique=True,
            postgresql_where=text(
                "source = 'automated' AND post_id IS NOT NULL AND resolved_at IS NULL"
            ),
        ),
        Index(
            "uq_community_reports_open_automated_comment",
            "comment_id",
            unique=True,
            postgresql_where=text(
                "source = 'automated' AND comment_id IS NOT NULL AND resolved_at IS NULL"
            ),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    reporter_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_community_reports_reporter", ondelete="SET NULL"),
    )
    source: Mapped[str] = mapped_column(
        String(20), default=CommunityReportSource.USER_REPORT, nullable=False
    )
    automated_rule: Mapped[str | None] = mapped_column(String(64))
    subject_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    subject_version: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    photo_position: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="-1", default=-1
    )
    target_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    post_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("posts.id", name="fk_community_reports_post", ondelete="SET NULL"),
    )
    comment_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("post_comments.id", name="fk_community_reports_comment", ondelete="SET NULL"),
    )
    reported_author_public_profile_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "public_profiles.id",
            name="fk_community_reports_author_profile",
            ondelete="SET NULL",
        ),
    )
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    details: Mapped[str | None] = mapped_column(Text)
    evidence_body: Mapped[str | None] = mapped_column(Text)
    evidence_created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    evidence_purge_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    evidence_purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retention_hold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retention_hold_reason: Mapped[str | None] = mapped_column(Text)
    retention_hold_released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    outcome: Mapped[str | None] = mapped_column(String(24))
    moderator_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_community_reports_moderator", ondelete="SET NULL"),
    )
    moderator_note: Mapped[str | None] = mapped_column(Text)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ModerationAppeal(Base):
    __tablename__ = "moderation_appeals"
    __table_args__ = (
        UniqueConstraint("channel", "report_id", name="uq_appeal_original"),
        CheckConstraint(
            "explanation IS NULL OR (decision IS NOT NULL AND explanation IN "
            "('context_confirmed','context_changed','wrong_subject','missing_evidence'))",
            name="ck_appeal_explanation",
        ),
        Index("ix_appeals_pending", "decided_at", "created_at", "id"),
        CheckConstraint(
            "channel IN ('community','discussion','direct_message','restriction')",
            name="ck_appeal_channel",
        ),
        CheckConstraint(
            "basis IN ('wrong_context','wrong_target','missed_violation')", name="ck_appeal_basis"
        ),
        CheckConstraint(
            "(decision IS NULL AND decided_at IS NULL AND reviewer_id IS NULL) OR (decision IS NOT NULL AND decision IN ('upheld','overturned','insufficient_evidence') AND decided_at IS NOT NULL AND (reviewer_id IS NULL OR reviewer_id <> appellant_id))",
            name="ck_appeal_decision",
        ),
    )
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    channel: Mapped[str] = mapped_column(String(20))
    report_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    appellant_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    basis: Mapped[str] = mapped_column(String(26))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reviewer_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    decision: Mapped[str | None] = mapped_column(String(24))
    explanation: Mapped[str | None] = mapped_column(String(32))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CommunityReportMediaEvidence(Base):
    __tablename__ = "community_report_media_evidence"
    __table_args__ = (
        UniqueConstraint("storage_key", name="uq_community_report_media_evidence_key"),
        Index("ix_community_report_media_evidence_report", "report_id", "position"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    report_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "community_content_reports.id",
            name="fk_community_report_media_evidence_report",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    position: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class UserBlock(Base):
    __tablename__ = "user_blocks"
    __table_args__ = (
        CheckConstraint(
            "blocker_user_id <> blocked_user_id",
            name="ck_user_blocks_distinct_users",
        ),
        UniqueConstraint(
            "blocker_user_id",
            "blocked_user_id",
            name="uq_user_blocks_blocker_blocked",
        ),
        Index("ix_user_blocks_blocked", "blocked_user_id", "blocker_user_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    blocker_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_user_blocks_blocker", ondelete="CASCADE"),
        nullable=False,
    )
    blocked_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_user_blocks_blocked", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class DirectConversation(TimestampMixin, Base):
    __tablename__ = "direct_conversations"
    __table_args__ = (
        CheckConstraint(
            "((participant_1_user_id IS NOT NULL AND participant_1_erased_at IS NULL) OR "
            "(participant_1_user_id IS NULL AND participant_1_erased_at IS NOT NULL))",
            name="ck_direct_conversations_participant_1_shape",
        ),
        CheckConstraint(
            "((participant_2_user_id IS NOT NULL AND participant_2_erased_at IS NULL) OR "
            "(participant_2_user_id IS NULL AND participant_2_erased_at IS NOT NULL))",
            name="ck_direct_conversations_participant_2_shape",
        ),
        CheckConstraint(
            "participant_1_user_id IS NULL OR participant_2_user_id IS NULL OR "
            "participant_1_user_id < participant_2_user_id",
            name="ck_direct_conversations_canonical_pair",
        ),
        CheckConstraint("last_sequence > 0", name="ck_direct_conversations_last_sequence"),
        CheckConstraint(
            "NOT contact_request OR last_sequence = 1",
            name="ck_direct_conversations_contact_request",
        ),
        CheckConstraint(
            "participant_1_delivered_sequence BETWEEN 0 AND last_sequence",
            name="ck_dm_delivered_1",
        ),
        CheckConstraint(
            "participant_1_last_read_sequence >= 0 AND "
            "participant_1_last_read_sequence <= last_sequence",
            name="ck_direct_conversations_participant_1_read_sequence",
        ),
        CheckConstraint(
            "participant_2_delivered_sequence BETWEEN 0 AND last_sequence",
            name="ck_dm_delivered_2",
        ),
        CheckConstraint(
            "participant_2_last_read_sequence >= 0 AND "
            "participant_2_last_read_sequence <= last_sequence",
            name="ck_direct_conversations_participant_2_read_sequence",
        ),
        CheckConstraint(
            "participant_1_last_incoming_sequence >= 0 AND "
            "participant_1_last_incoming_sequence <= last_sequence",
            name="ck_direct_conversations_participant_1_incoming_sequence",
        ),
        CheckConstraint(
            "participant_2_last_incoming_sequence >= 0 AND "
            "participant_2_last_incoming_sequence <= last_sequence",
            name="ck_direct_conversations_participant_2_incoming_sequence",
        ),
        Index(
            "uq_direct_conversations_live_pair",
            "participant_1_user_id",
            "participant_2_user_id",
            unique=True,
            postgresql_where=text(
                "participant_1_user_id IS NOT NULL AND participant_2_user_id IS NOT NULL"
            ),
        ),
        Index(
            "ix_direct_conversations_participant_1_inbox",
            "participant_1_user_id",
            text("last_message_at DESC"),
            text("id DESC"),
            postgresql_where=text("participant_1_user_id IS NOT NULL"),
        ),
        Index(
            "ix_direct_conversations_participant_2_inbox",
            "participant_2_user_id",
            text("last_message_at DESC"),
            text("id DESC"),
            postgresql_where=text("participant_2_user_id IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    participant_1_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_direct_conversations_participant_1_user",
            ondelete="RESTRICT",
        ),
    )
    participant_2_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_direct_conversations_participant_2_user",
            ondelete="RESTRICT",
        ),
    )
    participant_1_erased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    participant_2_erased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    contact_request: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    last_sequence: Mapped[int] = mapped_column(BigInteger, nullable=False)
    last_message_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    participant_1_delivered_sequence: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default=text("0")
    )
    participant_1_last_read_sequence: Mapped[int] = mapped_column(
        BigInteger, default=0, server_default=text("0"), nullable=False
    )
    participant_2_delivered_sequence: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default=text("0")
    )
    participant_2_last_read_sequence: Mapped[int] = mapped_column(
        BigInteger, default=0, server_default=text("0"), nullable=False
    )
    participant_1_last_incoming_sequence: Mapped[int] = mapped_column(
        BigInteger, default=0, server_default=text("0"), nullable=False
    )
    participant_2_last_incoming_sequence: Mapped[int] = mapped_column(
        BigInteger, default=0, server_default=text("0"), nullable=False
    )


class DirectMessage(Base):
    __tablename__ = "direct_messages"
    __table_args__ = (
        CheckConstraint("sequence_no > 0", name="ck_direct_messages_sequence"),
        CheckConstraint("sender_slot IN (1, 2)", name="ck_direct_messages_sender_slot"),
        CheckConstraint(
            "((moderation_removed_at IS NULL AND body IS NOT NULL "
            "AND char_length(body) BETWEEN 1 AND 4000 AND body ~ '[^[:space:]]') OR "
            "(moderation_removed_at IS NOT NULL AND body IS NULL))",
            name="ck_direct_messages_body_shape",
        ),
        CheckConstraint(
            "((context_kind IS NULL AND exchange_offer_id IS NULL) OR "
            "context_kind = 'exchange_offer')",
            name="ck_direct_messages_context_shape",
        ),
        CheckConstraint(
            "moderation_removed_at IS NULL OR (context_kind IS NULL AND exchange_offer_id IS NULL)",
            name="ck_direct_messages_removed_context",
        ),
        UniqueConstraint(
            "conversation_id",
            "sequence_no",
            name="uq_direct_messages_conversation_sequence",
        ),
        UniqueConstraint(
            "conversation_id",
            "sender_slot",
            "client_message_id",
            name="uq_direct_messages_sender_client_id",
        ),
        CheckConstraint(
            "(attachment_name IS NULL AND attachment_data IS NULL AND attachment_preview IS NULL) OR (attachment_name IS NOT NULL AND attachment_data IS NOT NULL AND octet_length(attachment_data) BETWEEN 1 AND 8388608 AND moderation_removed_at IS NULL)",
            name="ck_dm_attachment",
        ),
        Index("ix_direct_messages_exchange_offer", "exchange_offer_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "direct_conversations.id",
            name="fk_direct_messages_conversation",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    sequence_no: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sender_slot: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    client_message_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )
    moderation_removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    context_kind: Mapped[str | None] = mapped_column(String(32))
    exchange_offer_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "collection_item_exchange_offers.id",
            name="fk_direct_messages_exchange_offer",
            ondelete="SET NULL",
        ),
    )

    attachment_name: Mapped[str | None] = mapped_column(String(160))
    attachment_data: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    attachment_preview: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    attachment_size: Mapped[int | None] = mapped_column(Integer)
    attachment_photo: Mapped[bool | None] = mapped_column(Boolean)

    def remove_attachment(self) -> None:
        self.attachment_name = self.attachment_data = self.attachment_preview = None
        self.attachment_size = self.attachment_photo = None


class DirectMessageReport(Base):
    __tablename__ = "direct_message_reports"
    __table_args__ = (
        CheckConstraint(
            "reason IN ('spam', 'harassment_or_abuse', 'hate_or_discrimination', "
            "'privacy_or_personal_information', 'other')",
            name="ck_direct_message_reports_reason",
        ),
        CheckConstraint(
            "reporter_slot IN (1, 2) AND sender_slot IN (1, 2) AND reporter_slot <> sender_slot",
            name="ck_direct_message_reports_slots",
        ),
        CheckConstraint(
            "reporter_details IS NULL OR char_length(reporter_details) BETWEEN 1 AND 1000",
            name="ck_direct_message_reports_details",
        ),
        CheckConstraint(
            "reason <> 'other' OR reporter_details IS NOT NULL OR evidence_purged_at IS NOT NULL",
            name="ck_direct_message_reports_other_details",
        ),
        CheckConstraint(
            "((evidence_sender_handle IS NULL AND evidence_sender_display_name IS NULL) OR "
            "(evidence_sender_handle IS NOT NULL AND evidence_sender_display_name IS NOT NULL "
            "AND char_length(evidence_sender_handle) BETWEEN 3 AND 32 "
            "AND char_length(btrim(evidence_sender_display_name)) BETWEEN 1 AND 80))",
            name="ck_direct_message_reports_sender_identity",
        ),
        CheckConstraint(
            "((evidence_purged_at IS NULL AND evidence_message_body IS NOT NULL "
            "AND char_length(evidence_message_body) BETWEEN 1 AND 4000 "
            "AND evidence_message_body ~ '[^[:space:]]') OR "
            "(evidence_purged_at IS NOT NULL AND evidence_message_body IS NULL "
            "AND evidence_sender_handle IS NULL "
            "AND evidence_sender_display_name IS NULL AND reporter_details IS NULL))",
            name="ck_direct_message_reports_evidence_shape",
        ),
        CheckConstraint(
            "((evidence_context_kind IS NULL AND evidence_context_state IS NULL) OR "
            "(evidence_context_kind = 'exchange_offer' AND "
            "evidence_context_state IN ('available', 'unavailable')))",
            name="ck_direct_message_reports_context_shape",
        ),
        CheckConstraint(
            "evidence_purged_at IS NULL OR "
            "(evidence_context_kind IS NULL AND evidence_context_state IS NULL)",
            name="ck_direct_message_reports_purged_context",
        ),
        CheckConstraint(
            "evidence_purged_at IS NULL OR evidence_purge_after IS NOT NULL",
            name="ck_direct_message_reports_purge_state",
        ),
        CheckConstraint(
            "evidence_conversation_created_at <= evidence_message_created_at "
            "AND evidence_message_created_at <= created_at",
            name="ck_direct_message_reports_evidence_chronology",
        ),
        CheckConstraint(
            "(evidence_purge_after IS NULL OR evidence_purge_after >= created_at) "
            "AND (evidence_purged_at IS NULL OR evidence_purged_at >= evidence_purge_after)",
            name="ck_direct_message_reports_purge_chronology",
        ),
        CheckConstraint(
            "((retention_hold_at IS NULL AND retention_hold_reason IS NULL "
            "AND retention_hold_released_at IS NULL) OR "
            "(retention_hold_at IS NOT NULL AND retention_hold_reason IS NOT NULL "
            "AND char_length(retention_hold_reason) BETWEEN 1 AND 1000 "
            "AND retention_hold_at >= created_at "
            "AND (retention_hold_released_at IS NULL "
            "OR retention_hold_released_at >= retention_hold_at)))",
            name="ck_direct_message_reports_hold_shape",
        ),
        Index(
            "uq_direct_message_reports_reporter_message",
            "reporter_user_id",
            "direct_message_id",
            unique=True,
            postgresql_where=text("reporter_user_id IS NOT NULL AND direct_message_id IS NOT NULL"),
        ),
        Index("ix_direct_message_reports_reporter", "reporter_user_id"),
        Index("ix_direct_message_reports_message", "direct_message_id"),
        Index("ix_direct_message_reports_created", "created_at", "id"),
        Index(
            "ix_direct_message_reports_purge_due",
            "evidence_purge_after",
            "id",
            postgresql_where=text(
                "evidence_purge_after IS NOT NULL AND evidence_purged_at IS NULL"
            ),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    reporter_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_direct_message_reports_reporter",
            ondelete="SET NULL",
        ),
    )
    direct_message_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "direct_messages.id",
            name="fk_direct_message_reports_message",
            ondelete="SET NULL",
        ),
    )
    reporter_slot: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    sender_slot: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    reporter_details: Mapped[str | None] = mapped_column(Text)
    evidence_message_body: Mapped[str | None] = mapped_column(Text)
    evidence_message_created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    evidence_conversation_created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    evidence_sender_handle: Mapped[str | None] = mapped_column(String(32))
    evidence_sender_display_name: Mapped[str | None] = mapped_column(String(80))
    evidence_context_kind: Mapped[str | None] = mapped_column(String(32))
    evidence_context_state: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )
    evidence_purge_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    evidence_purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retention_hold_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retention_hold_reason: Mapped[str | None] = mapped_column(Text)
    retention_hold_released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DirectMessageReportResolution(Base):
    __tablename__ = "direct_message_report_resolutions"
    __table_args__ = (
        UniqueConstraint(
            "direct_message_report_id",
            name="uq_direct_message_report_resolutions_report",
        ),
        CheckConstraint(
            "outcome IN ('no_action', 'message_removed')",
            name="ck_direct_message_report_resolutions_outcome",
        ),
        CheckConstraint(
            "note IS NULL OR char_length(note) BETWEEN 1 AND 1000",
            name="ck_direct_message_report_resolutions_note",
        ),
        Index("ix_direct_message_report_resolutions_created", "created_at", "id"),
        Index("ix_direct_message_report_resolutions_moderator", "moderator_user_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    direct_message_report_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "direct_message_reports.id",
            name="fk_direct_message_report_resolutions_report",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    moderator_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_direct_message_report_resolutions_moderator",
            ondelete="SET NULL",
        ),
    )
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class CreateRequestReceipt(Base):
    """Deduplicate a command for one actor, including retries after resource deletion."""

    __tablename__ = "create_request_receipts"
    __table_args__ = (
        CheckConstraint(
            "operation IN ('collection_item', 'presentation_group', 'collection_media')",
            name="ck_create_request_receipts_operation",
        ),
        CheckConstraint(
            "octet_length(request_fingerprint) = 32",
            name="ck_create_request_receipts_fingerprint",
        ),
    )

    actor_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    operation: Mapped[str] = mapped_column(String(32), primary_key=True)
    client_request_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    request_fingerprint: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    resource_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)


class Collection(TimestampMixin, Base):
    __tablename__ = "collections"
    __table_args__ = (
        UniqueConstraint("id", "owner_user_id", name="uq_collections_id_owner"),
        UniqueConstraint("owner_user_id", "slug", name="uq_collections_owner_slug"),
        Index(
            "uq_collections_one_default_per_owner",
            "owner_user_id",
            unique=True,
            postgresql_where=text("is_default"),
        ),
        Index(
            "ix_collections_owner_archived_created",
            "owner_user_id",
            "archived_at",
            "created_at",
        ),
        CheckConstraint(
            "visibility IN ('private', 'public')",
            name="ck_collections_visibility",
        ),
        CheckConstraint(
            "showcase_image_mode IN ('catalogue_only', 'selected_photos')",
            name="ck_collections_showcase_image_mode",
        ),
        Index(
            "ix_collections_owner_visibility_archived",
            "owner_user_id",
            "visibility",
            "archived_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_default: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    visibility: Mapped[str] = mapped_column(
        String(16), default=ResourceVisibility.PRIVATE, nullable=False
    )
    showcase_image_mode: Mapped[str] = mapped_column(
        String(24), server_default="catalogue_only", nullable=False
    )


class CollectionCategory(TimestampMixin, Base):
    __tablename__ = "collection_categories"
    __table_args__ = (
        UniqueConstraint("id", "collection_id", name="uq_collection_categories_id_collection"),
        UniqueConstraint("collection_id", "name", name="uq_collection_categories_name"),
        ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("sort_order >= 0", name="ck_collection_categories_sort_order"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    collection_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CharacteristicDefinition(TimestampMixin, Base):
    __tablename__ = "characteristic_definitions"
    __table_args__ = (
        UniqueConstraint("id", "collection_id", name="uq_characteristic_definitions_id_collection"),
        UniqueConstraint("collection_id", "name", name="uq_characteristic_definitions_name"),
        ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "value_type IN ('text', 'number', 'boolean', 'date', 'select', 'multi_select')",
            name="ck_characteristic_definitions_type",
        ),
        CheckConstraint("sort_order >= 0", name="ck_characteristic_definitions_sort_order"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    collection_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    value_type: Mapped[str] = mapped_column(String(20), nullable=False)
    options_json: Mapped[list[str] | None] = mapped_column(JSONB)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CatalogueManufacturer(TimestampMixin, Base):
    __tablename__ = "catalogue_manufacturers"
    __table_args__ = (
        UniqueConstraint("normalized_name", name="uq_catalogue_manufacturers_normalized_name"),
        CheckConstraint("char_length(btrim(name)) > 0", name="ck_catalogue_manufacturers_name"),
        CheckConstraint(
            "char_length(btrim(normalized_name)) > 0",
            name="ck_catalogue_manufacturers_normalized_name",
        ),
        CheckConstraint(
            "editorial_state IN ('draft', 'published', 'archived')",
            name="ck_catalogue_manufacturers_editorial_state",
        ),
        CheckConstraint("lock_version >= 1", name="ck_catalogue_manufacturers_lock_version"),
        CheckConstraint("display_order >= 0", name="ck_catalogue_manufacturers_display_order"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(500), nullable=False)
    display_name_en: Mapped[str | None] = mapped_column(String(200))
    display_name_ru: Mapped[str | None] = mapped_column(String(200))
    navigation_label_en: Mapped[str | None] = mapped_column(String(200))
    navigation_label_ru: Mapped[str | None] = mapped_column(String(200))
    description_en: Mapped[str | None] = mapped_column(Text)
    description_ru: Mapped[str | None] = mapped_column(Text)
    official_website_url: Mapped[str | None] = mapped_column(String(2048))
    editorial_state: Mapped[str] = mapped_column(
        String(16), default="published", server_default=text("'published'"), nullable=False
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lock_version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    display_order: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    is_catalogue_placeholder: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )


class CatalogueBrand(TimestampMixin, Base):
    __tablename__ = "catalogue_brands"
    __table_args__ = (
        UniqueConstraint("normalized_name", name="uq_catalogue_brands_normalized_name"),
        CheckConstraint("char_length(btrim(name)) > 0", name="ck_catalogue_brands_name"),
        CheckConstraint(
            "char_length(btrim(normalized_name)) > 0", name="ck_catalogue_brands_normalized_name"
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(500), nullable=False)


class CatalogueSeries(TimestampMixin, Base):
    __tablename__ = "catalogue_series"
    __table_args__ = (
        UniqueConstraint("id", "manufacturer_id", name="uq_catalogue_series_id_manufacturer"),
        UniqueConstraint(
            "manufacturer_id", "normalized_name", name="uq_catalogue_series_manufacturer_name"
        ),
        CheckConstraint("char_length(btrim(name)) > 0", name="ck_catalogue_series_name"),
        CheckConstraint(
            "char_length(btrim(normalized_name)) > 0", name="ck_catalogue_series_normalized_name"
        ),
        CheckConstraint(
            "editorial_state IN ('draft', 'published', 'archived')",
            name="ck_catalogue_series_editorial_state",
        ),
        CheckConstraint(
            "release_state IN ('ongoing', 'completed', 'unknown')",
            name="ck_catalogue_series_release_state",
        ),
        CheckConstraint(
            "catalogue_completeness IN ('complete', 'incomplete', 'unknown')",
            name="ck_catalogue_series_completeness",
        ),
        CheckConstraint(
            "release_date_precision IN ('exact_day', 'year', 'unknown')",
            name="ck_catalogue_series_release_date_precision",
        ),
        CheckConstraint("lock_version >= 1", name="ck_catalogue_series_lock_version"),
        CheckConstraint("display_order >= 0", name="ck_catalogue_series_display_order"),
        CheckConstraint(
            "expected_item_count IS NULL OR expected_item_count >= 0",
            name="ck_catalogue_series_expected_item_count",
        ),
        CheckConstraint(
            "release_end IS NULL OR release_start IS NULL OR release_end >= release_start",
            name="ck_catalogue_series_release_dates",
        ),
        Index("ix_catalogue_series_manufacturer", "manufacturer_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    manufacturer_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_manufacturers.id",
            name="fk_catalogue_series_manufacturer",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(500), nullable=False)
    display_name_en: Mapped[str | None] = mapped_column(String(200))
    display_name_ru: Mapped[str | None] = mapped_column(String(200))
    is_navigation_container: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    description_en: Mapped[str | None] = mapped_column(Text)
    description_ru: Mapped[str | None] = mapped_column(Text)
    editorial_state: Mapped[str] = mapped_column(
        String(16), default="published", server_default=text("'published'"), nullable=False
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lock_version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    display_order: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    release_state: Mapped[str] = mapped_column(
        String(16), default="unknown", server_default=text("'unknown'"), nullable=False
    )
    catalogue_completeness: Mapped[str] = mapped_column(
        String(16), default="unknown", server_default=text("'unknown'"), nullable=False
    )
    expected_item_count: Mapped[int | None] = mapped_column(Integer)
    composition_source_url: Mapped[str | None] = mapped_column(String(2048))
    composition_source_note: Mapped[str | None] = mapped_column(Text)
    release_start: Mapped[date | None] = mapped_column(Date)
    release_end: Mapped[date | None] = mapped_column(Date)
    release_date_precision: Mapped[str] = mapped_column(
        String(16), default="unknown", server_default=text("'unknown'"), nullable=False
    )


class CatalogueScale(TimestampMixin, Base):
    __tablename__ = "catalogue_scales"
    __table_args__ = (
        UniqueConstraint("denominator", name="uq_catalogue_scales_denominator"),
        UniqueConstraint("display_name", name="uq_catalogue_scales_display_name"),
        CheckConstraint("denominator > 0", name="ck_catalogue_scales_denominator"),
        CheckConstraint(
            "display_name = '1:' || denominator::text", name="ck_catalogue_scales_display_name"
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    denominator: Mapped[int] = mapped_column(Integer, nullable=False)
    display_name: Mapped[str] = mapped_column(String(32), nullable=False)


class CatalogueItem(TimestampMixin, Base):
    __tablename__ = "catalogue_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["series_id", "manufacturer_id"],
            ["catalogue_series.id", "catalogue_series.manufacturer_id"],
            name="fk_catalogue_items_series_manufacturer",
            ondelete="RESTRICT",
        ),
        CheckConstraint("char_length(btrim(name)) > 0", name="ck_catalogue_items_name"),
        CheckConstraint(
            "char_length(btrim(normalized_name)) > 0", name="ck_catalogue_items_normalized_name"
        ),
        CheckConstraint(
            "(display_name_ru IS NULL AND normalized_display_name_ru IS NULL) OR "
            "(display_name_ru IS NOT NULL AND char_length(btrim(display_name_ru)) > 0 AND "
            "normalized_display_name_ru IS NOT NULL AND "
            "char_length(btrim(normalized_display_name_ru)) > 0)",
            name="ck_catalogue_items_ru_display_name_shape",
        ),
        CheckConstraint(
            "article_number IS NULL OR char_length(btrim(article_number)) > 0",
            name="ck_catalogue_items_article_number",
        ),
        CheckConstraint(
            "issue_number IS NULL OR char_length(btrim(issue_number)) > 0",
            name="ck_catalogue_items_issue_number",
        ),
        CheckConstraint(
            "prototype_production_years_source IS NULL OR prototype_production_years IS NOT NULL",
            name="ck_catalogue_items_prototype_years_source",
        ),
        CheckConstraint(
            "merged_into_id IS NULL OR merged_into_id <> id",
            name="ck_catalogue_items_not_merged_into_self",
        ),
        CheckConstraint(
            "(merged_into_id IS NULL AND merged_at IS NULL) OR "
            "(merged_into_id IS NOT NULL AND merged_at IS NOT NULL)",
            name="ck_catalogue_items_merge_shape",
        ),
        CheckConstraint(
            "editorial_state IN ('draft', 'published', 'archived', 'deleted')",
            name="ck_catalogue_items_editorial_state",
        ),
        CheckConstraint(
            "(editorial_state = 'deleted') = (deleted_at IS NOT NULL)",
            name="ck_catalogue_items_deletion_shape",
        ),
        CheckConstraint("lock_version >= 1", name="ck_catalogue_items_lock_version"),
        CheckConstraint("display_order >= 0", name="ck_catalogue_items_display_order"),
        Index("ix_catalogue_items_manufacturer", "manufacturer_id"),
        Index("ix_catalogue_items_brand", "brand_id"),
        Index("ix_catalogue_items_series", "series_id"),
        Index("ix_catalogue_items_scale", "scale_id"),
        Index("ix_catalogue_items_merged_into", "merged_into_id"),
        Index("ix_catalogue_items_ru_display_name", "normalized_display_name_ru"),
        Index(
            "uq_catalogue_items_series_issue",
            "series_id",
            "issue_number",
            unique=True,
            postgresql_where=text("series_id IS NOT NULL AND issue_number IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    manufacturer_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_manufacturers.id",
            name="fk_catalogue_items_manufacturer",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    brand_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_brands.id", name="fk_catalogue_items_brand", ondelete="SET NULL"),
    )
    series_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    scale_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_scales.id", name="fk_catalogue_items_scale", ondelete="SET NULL"),
    )
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(500), nullable=False)
    display_name_ru: Mapped[str | None] = mapped_column(String(240))
    normalized_display_name_ru: Mapped[str | None] = mapped_column(String(500))
    display_name_en: Mapped[str | None] = mapped_column(String(240))
    description_en: Mapped[str | None] = mapped_column(Text)
    description_ru: Mapped[str | None] = mapped_column(Text)
    editorial_state: Mapped[str] = mapped_column(
        String(16), default="published", server_default=text("'published'"), nullable=False
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lock_version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    display_order: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    article_number: Mapped[str | None] = mapped_column(String(100))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    issue_number: Mapped[str | None] = mapped_column(String(64))
    prototype_model: Mapped[str | None] = mapped_column(String(200))
    prototype_production_years: Mapped[str | None] = mapped_column(String(80))
    prototype_production_years_source: Mapped[str | None] = mapped_column(String(500))
    colour_name: Mapped[str | None] = mapped_column(String(100))
    release_date: Mapped[date | None] = mapped_column(Date)
    merged_into_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_items_merged_into",
            ondelete="RESTRICT",
        ),
    )
    merged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CatalogueAlias(Base):
    __tablename__ = "catalogue_aliases"
    __table_args__ = (
        UniqueConstraint(
            "catalogue_item_id", "normalized_value", name="uq_catalogue_aliases_item_value"
        ),
        CheckConstraint("char_length(btrim(value)) > 0", name="ck_catalogue_aliases_value"),
        CheckConstraint(
            "char_length(btrim(normalized_value)) > 0", name="ck_catalogue_aliases_normalized_value"
        ),
        Index("ix_catalogue_aliases_normalized_value", "normalized_value"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_items.id", name="fk_catalogue_aliases_item", ondelete="CASCADE"),
        nullable=False,
    )
    value: Mapped[str] = mapped_column(String(240), nullable=False)
    normalized_value: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class CatalogueVariant(TimestampMixin, Base):
    __tablename__ = "catalogue_variants"
    __table_args__ = (
        UniqueConstraint("id", "catalogue_item_id", name="uq_catalogue_variants_id_item"),
        UniqueConstraint(
            "source_record_id",
            "source_fact_key",
            name="uq_catalogue_variants_source_fact",
        ),
        CheckConstraint(
            "execution_type IN ('decoration', 'packaging', 'material', 'bundle', "
            "'transitional', 'other')",
            name="ck_catalogue_variants_execution_type",
        ),
        CheckConstraint(
            "(designation IS NULL AND normalized_designation IS NULL) OR "
            "(designation IS NOT NULL AND char_length(btrim(designation)) > 0 AND "
            "normalized_designation IS NOT NULL AND "
            "char_length(btrim(normalized_designation)) > 0)",
            name="ck_catalogue_variants_designation_shape",
        ),
        CheckConstraint(
            "char_length(btrim(source_fact_key)) > 0",
            name="ck_catalogue_variants_source_fact_key",
        ),
        CheckConstraint(
            "confirmation_state IN ('draft', 'confirmed', 'hold', 'excluded')",
            name="ck_catalogue_variants_confirmation_state",
        ),
        CheckConstraint("display_order >= 0", name="ck_catalogue_variants_display_order"),
        Index("ix_catalogue_variants_item", "catalogue_item_id"),
        Index("ix_catalogue_variants_source_record", "source_record_id"),
        Index(
            "uq_catalogue_variants_item_designation_type",
            "catalogue_item_id",
            "normalized_designation",
            "execution_type",
            unique=True,
            postgresql_where=text("normalized_designation IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_items.id", name="fk_catalogue_variants_item", ondelete="CASCADE"),
        nullable=False,
    )
    designation: Mapped[str | None] = mapped_column(String(240))
    normalized_designation: Mapped[str | None] = mapped_column(String(500))
    execution_type: Mapped[str] = mapped_column(String(24), nullable=False)
    source_record_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_source_records.id",
            name="fk_catalogue_variants_source_record",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    source_fact_key: Mapped[str] = mapped_column(String(500), nullable=False)
    # Opt-in presentation: old historical evidence never becomes a selectable
    # execution merely because this additive schema is installed.
    confirmation_state: Mapped[str] = mapped_column(
        String(16), default="draft", server_default="draft", nullable=False
    )
    display_order: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    display_name_ru: Mapped[str | None] = mapped_column(String(240))
    display_name_en: Mapped[str | None] = mapped_column(String(240))
    livery_ru: Mapped[str | None] = mapped_column(String(500))
    livery_en: Mapped[str | None] = mapped_column(String(500))
    modification_ru: Mapped[str | None] = mapped_column(String(500))
    modification_en: Mapped[str | None] = mapped_column(String(500))
    equipment_ru: Mapped[str | None] = mapped_column(String(1000))
    equipment_en: Mapped[str | None] = mapped_column(String(1000))


class CatalogueColourVariant(TimestampMixin, Base):
    """One evidenced colour arrangement of one exact Item-local execution."""

    __tablename__ = "catalogue_colour_variants"
    __table_args__ = (
        UniqueConstraint("id", "catalogue_item_id", name="uq_catalogue_colour_variants_id_item"),
        UniqueConstraint("execution_id", "colour_key", name="uq_catalogue_colour_variants_key"),
        UniqueConstraint(
            "source_record_id", "source_fact_key", name="uq_catalogue_colour_variants_source_fact"
        ),
        ForeignKeyConstraint(
            ["execution_id", "catalogue_item_id"],
            ["catalogue_variants.id", "catalogue_variants.catalogue_item_id"],
            name="fk_catalogue_colour_variants_execution_item",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "confirmation_state IN ('draft', 'confirmed', 'hold', 'excluded')",
            name="ck_catalogue_colour_variants_confirmation_state",
        ),
        CheckConstraint("display_order >= 0", name="ck_catalogue_colour_variants_display_order"),
        CheckConstraint(
            "char_length(btrim(colour_key)) > 0", name="ck_catalogue_colour_variants_key"
        ),
        CheckConstraint(
            "char_length(btrim(name_ru)) > 0", name="ck_catalogue_colour_variants_name"
        ),
        CheckConstraint(
            "char_length(btrim(source_fact_key)) > 0",
            name="ck_catalogue_colour_variants_source_fact",
        ),
        CheckConstraint(
            "colour_hex IS NULL OR colour_hex ~ '^#[0-9A-Fa-f]{6}$'",
            name="ck_catalogue_colour_variants_hex",
        ),
        Index("ix_catalogue_colour_variants_execution", "execution_id", "display_order", "id"),
        Index("ix_catalogue_colour_variants_item", "catalogue_item_id"),
    )
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    execution_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    colour_key: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ru: Mapped[str] = mapped_column(String(240), nullable=False)
    name_en: Mapped[str | None] = mapped_column(String(240))
    colour_hex: Mapped[str | None] = mapped_column(String(7))
    confirmation_state: Mapped[str] = mapped_column(
        String(16), default="draft", server_default="draft", nullable=False
    )
    display_order: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    source_record_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_source_records.id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_fact_key: Mapped[str] = mapped_column(String(500), nullable=False)


class CatalogueColourMediaReview(TimestampMixin, Base):
    """Append-only exact execution/colour media decision, separate from base covers."""

    __tablename__ = "catalogue_colour_media_reviews"
    __table_args__ = (
        ForeignKeyConstraint(
            ["colour_variant_id", "catalogue_item_id"],
            ["catalogue_colour_variants.id", "catalogue_colour_variants.catalogue_item_id"],
            name="fk_catalogue_colour_media_reviews_colour_item",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["catalogue_media_id", "catalogue_item_id"],
            ["catalogue_media.id", "catalogue_media.catalogue_item_id"],
            name="fk_catalogue_colour_media_reviews_media_item",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "decision IN ('approved', 'withdrawn')",
            name="ck_catalogue_colour_media_reviews_decision",
        ),
        CheckConstraint(
            "octet_length(review_fingerprint) = 32",
            name="ck_catalogue_colour_media_reviews_fingerprint",
        ),
        Index("ix_catalogue_colour_media_reviews_latest", "colour_variant_id", "created_at", "id"),
    )
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    colour_variant_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    catalogue_media_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    reviewer_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    review_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    snapshot_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)


class CatalogueArticleCode(TimestampMixin, Base):
    __tablename__ = "catalogue_article_codes"
    __table_args__ = (
        UniqueConstraint(
            "namespace_key", "normalized_code", name="uq_catalogue_article_codes_namespace_code"
        ),
        CheckConstraint(
            "namespace_key ~ '^[a-z0-9][a-z0-9._-]{0,119}$'",
            name="ck_catalogue_article_codes_namespace_key",
        ),
        CheckConstraint(
            "char_length(btrim(display_code)) > 0",
            name="ck_catalogue_article_codes_display_code",
        ),
        CheckConstraint(
            "char_length(btrim(normalized_code)) > 0",
            name="ck_catalogue_article_codes_normalized_code",
        ),
        Index("ix_catalogue_article_codes_normalized", "normalized_code"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    namespace_key: Mapped[str] = mapped_column(String(120), nullable=False)
    display_code: Mapped[str] = mapped_column(String(100), nullable=False)
    normalized_code: Mapped[str] = mapped_column(String(500), nullable=False)


class CatalogueArticleAssignment(TimestampMixin, Base):
    __tablename__ = "catalogue_article_assignments"
    __table_args__ = (
        UniqueConstraint(
            "id", "catalogue_item_id", name="uq_catalogue_article_assignments_id_item"
        ),
        UniqueConstraint(
            "source_record_id",
            "source_fact_key",
            name="uq_catalogue_article_assignments_source_fact",
        ),
        ForeignKeyConstraint(
            ["catalogue_variant_id", "catalogue_item_id"],
            ["catalogue_variants.id", "catalogue_variants.catalogue_item_id"],
            name="fk_catalogue_article_assignments_variant_item",
            ondelete="CASCADE",
            deferrable=True,
            initially="IMMEDIATE",
        ),
        CheckConstraint(
            "sequence_ordinal IS NULL OR sequence_ordinal > 0",
            name="ck_catalogue_article_assignments_sequence",
        ),
        CheckConstraint(
            "period_end IS NULL OR period_start IS NULL OR period_end >= period_start",
            name="ck_catalogue_article_assignments_period_bounds",
        ),
        CheckConstraint(
            _historical_date_shape("period", optional=True),
            name="ck_catalogue_article_assignments_period_shape",
        ),
        CheckConstraint(
            "char_length(btrim(source_fact_key)) > 0",
            name="ck_catalogue_article_assignments_source_fact_key",
        ),
        Index("ix_catalogue_article_assignments_item", "catalogue_item_id"),
        Index("ix_catalogue_article_assignments_variant", "catalogue_variant_id"),
        Index("ix_catalogue_article_assignments_code", "article_code_id"),
        Index("ix_catalogue_article_assignments_source_record", "source_record_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    article_code_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_article_codes.id",
            name="fk_catalogue_article_assignments_code",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_article_assignments_item",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    catalogue_variant_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    sequence_ordinal: Mapped[int | None] = mapped_column(Integer)
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    period_precision: Mapped[str | None] = mapped_column(String(20))
    period_display_text: Mapped[str | None] = mapped_column(String(160))
    source_record_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_source_records.id",
            name="fk_catalogue_article_assignments_source_record",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    source_fact_key: Mapped[str] = mapped_column(String(500), nullable=False)


class CataloguePriceEvidence(TimestampMixin, Base):
    __tablename__ = "catalogue_price_evidence"
    __table_args__ = (
        UniqueConstraint(
            "source_record_id",
            "source_fact_key",
            name="uq_catalogue_price_evidence_source_fact",
        ),
        ForeignKeyConstraint(
            ["catalogue_variant_id", "catalogue_item_id"],
            ["catalogue_variants.id", "catalogue_variants.catalogue_item_id"],
            name="fk_catalogue_price_evidence_variant_item",
            ondelete="CASCADE",
            deferrable=True,
            initially="IMMEDIATE",
        ),
        ForeignKeyConstraint(
            ["article_assignment_id", "catalogue_item_id"],
            ["catalogue_article_assignments.id", "catalogue_article_assignments.catalogue_item_id"],
            name="fk_catalogue_price_evidence_assignment_item",
            ondelete="CASCADE",
            deferrable=True,
            initially="IMMEDIATE",
        ),
        CheckConstraint("amount > 0", name="ck_catalogue_price_evidence_amount"),
        CheckConstraint(
            "currency_code ~ '^[A-Z]{3}$'", name="ck_catalogue_price_evidence_currency"
        ),
        CheckConstraint(
            "char_length(btrim(raw_price_text)) > 0",
            name="ck_catalogue_price_evidence_raw_text",
        ),
        CheckConstraint(
            "period_end IS NULL OR period_start IS NULL OR period_end >= period_start",
            name="ck_catalogue_price_evidence_period_bounds",
        ),
        CheckConstraint(
            _historical_date_shape("period", optional=True),
            name="ck_catalogue_price_evidence_period_shape",
        ),
        CheckConstraint(
            "char_length(btrim(source_fact_key)) > 0",
            name="ck_catalogue_price_evidence_source_fact_key",
        ),
        Index("ix_catalogue_price_evidence_item", "catalogue_item_id"),
        Index("ix_catalogue_price_evidence_variant", "catalogue_variant_id"),
        Index("ix_catalogue_price_evidence_assignment", "article_assignment_id"),
        Index("ix_catalogue_price_evidence_source_record", "source_record_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_price_evidence_item",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    catalogue_variant_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    article_assignment_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False)
    raw_price_text: Mapped[str] = mapped_column(String(100), nullable=False)
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    period_precision: Mapped[str | None] = mapped_column(String(20))
    period_display_text: Mapped[str | None] = mapped_column(String(160))
    source_record_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_source_records.id",
            name="fk_catalogue_price_evidence_source_record",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    source_fact_key: Mapped[str] = mapped_column(String(500), nullable=False)


class CatalogueProductionAssignment(TimestampMixin, Base):
    __tablename__ = "catalogue_production_assignments"
    __table_args__ = (
        UniqueConstraint(
            "source_record_id",
            "source_fact_key",
            name="uq_catalogue_production_assignments_source_fact",
        ),
        ForeignKeyConstraint(
            ["catalogue_variant_id", "catalogue_item_id"],
            ["catalogue_variants.id", "catalogue_variants.catalogue_item_id"],
            name="fk_catalogue_production_assignments_variant_item",
            ondelete="CASCADE",
            deferrable=True,
            initially="IMMEDIATE",
        ),
        CheckConstraint(
            "role IN ('designed_by', 'tooling_owner', 'produced_by', 'assembled_by', 'other')",
            name="ck_catalogue_production_assignments_role",
        ),
        CheckConstraint(
            "sequence_ordinal IS NULL OR sequence_ordinal > 0",
            name="ck_catalogue_production_assignments_sequence",
        ),
        CheckConstraint(
            "period_end IS NULL OR period_start IS NULL OR period_end >= period_start",
            name="ck_catalogue_production_assignments_period_bounds",
        ),
        CheckConstraint(
            _historical_date_shape("period", optional=True),
            name="ck_catalogue_production_assignments_period_shape",
        ),
        CheckConstraint(
            "char_length(btrim(source_fact_key)) > 0",
            name="ck_catalogue_production_assignments_source_fact_key",
        ),
        Index("ix_catalogue_production_assignments_item", "catalogue_item_id"),
        Index("ix_catalogue_production_assignments_variant", "catalogue_variant_id"),
        Index("ix_catalogue_production_assignments_manufacturer", "manufacturer_id"),
        Index("ix_catalogue_production_assignments_source_record", "source_record_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_production_assignments_item",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    catalogue_variant_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    manufacturer_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_manufacturers.id",
            name="fk_catalogue_production_assignments_manufacturer",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    sequence_ordinal: Mapped[int | None] = mapped_column(Integer)
    period_start: Mapped[date | None] = mapped_column(Date)
    period_end: Mapped[date | None] = mapped_column(Date)
    period_precision: Mapped[str | None] = mapped_column(String(20))
    period_display_text: Mapped[str | None] = mapped_column(String(160))
    source_record_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_source_records.id",
            name="fk_catalogue_production_assignments_source_record",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    source_fact_key: Mapped[str] = mapped_column(String(500), nullable=False)


class CatalogueSource(TimestampMixin, Base):
    __tablename__ = "catalogue_sources"
    __table_args__ = (
        UniqueConstraint("source_key", name="uq_catalogue_sources_source_key"),
        CheckConstraint(
            "source_key ~ '^[a-z0-9][a-z0-9._-]{0,119}$'",
            name="ck_catalogue_sources_source_key",
        ),
        CheckConstraint("char_length(btrim(name)) > 0", name="ck_catalogue_sources_name"),
        CheckConstraint(
            "source_type IN ('publication_list', 'manufacturer_catalogue', 'structured_file')",
            name="ck_catalogue_sources_type",
        ),
        CheckConstraint(
            "char_length(btrim(adapter_key)) > 0", name="ck_catalogue_sources_adapter_key"
        ),
        Index("ix_catalogue_sources_manufacturer", "catalogue_manufacturer_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    source_key: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    adapter_key: Mapped[str] = mapped_column(String(120), nullable=False)
    base_url: Mapped[str | None] = mapped_column(String(1000))
    catalogue_manufacturer_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_manufacturers.id",
            name="fk_catalogue_sources_manufacturer",
            ondelete="RESTRICT",
        ),
    )
    locale: Mapped[str | None] = mapped_column(String(35))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CatalogueIngestionBatch(TimestampMixin, Base):
    __tablename__ = "catalogue_ingestion_batches"
    __table_args__ = (
        UniqueConstraint("id", "source_id", name="uq_catalogue_batches_id_source"),
        UniqueConstraint("request_key", name="uq_catalogue_batches_request_key"),
        CheckConstraint(
            "status IN ('queued', 'processing', 'review_ready', 'closed', 'failed')",
            name="ck_catalogue_batches_status",
        ),
        CheckConstraint(
            "snapshot_byte_size IS NULL OR snapshot_byte_size >= 0",
            name="ck_catalogue_batches_snapshot_size",
        ),
        CheckConstraint(
            "snapshot_sha256 IS NULL OR octet_length(snapshot_sha256) = 32",
            name="ck_catalogue_batches_snapshot_hash",
        ),
        CheckConstraint(
            "record_set_sha256 IS NULL OR octet_length(record_set_sha256) = 32",
            name="ck_catalogue_batches_record_set_hash",
        ),
        CheckConstraint(
            "discovered_count >= 0 AND invalid_count >= 0 AND unchanged_count >= 0 "
            "AND review_count >= 0 AND approved_count >= 0 AND applied_count >= 0 "
            "AND rejected_count >= 0 AND ignored_count >= 0 AND failed_count >= 0",
            name="ck_catalogue_batches_counts",
        ),
        Index(
            "uq_catalogue_batches_one_active_source",
            "source_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'processing')"),
        ),
        Index("ix_catalogue_batches_source_created", "source_id", "created_at", "id"),
        Index(
            "ix_catalogue_batches_snapshot_parser",
            "source_id",
            "snapshot_sha256",
            "parser_version",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_sources.id", name="fk_catalogue_batches_source", ondelete="RESTRICT"),
        nullable=False,
    )
    request_key: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=CatalogueBatchStatus.QUEUED, nullable=False
    )
    parser_version: Mapped[str] = mapped_column(String(100), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    snapshot_sha256: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    record_set_sha256: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    snapshot_storage_key: Mapped[str | None] = mapped_column(String(500))
    snapshot_media_type: Mapped[str | None] = mapped_column(String(100))
    snapshot_byte_size: Mapped[int | None] = mapped_column(BigInteger)
    snapshot_complete: Mapped[bool | None] = mapped_column(Boolean)
    duplicate_of_batch_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_ingestion_batches.id",
            name="fk_catalogue_batches_duplicate",
            ondelete="RESTRICT",
        ),
    )
    discovered_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    invalid_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unchanged_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    approved_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    applied_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ignored_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    warning_summary_json: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    error_code: Mapped[str | None] = mapped_column(String(100))


class CatalogueSourceRecord(TimestampMixin, Base):
    __tablename__ = "catalogue_source_records"
    __table_args__ = (
        ForeignKeyConstraint(
            ["batch_id", "source_id"],
            ["catalogue_ingestion_batches.id", "catalogue_ingestion_batches.source_id"],
            name="fk_catalogue_source_records_batch_source",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "batch_id", "source_record_key", name="uq_catalogue_source_records_batch_key"
        ),
        UniqueConstraint(
            "id",
            "source_id",
            "source_record_key",
            name="uq_catalogue_source_records_id_source_key",
        ),
        CheckConstraint(
            "identity_kind IN ('series_issue', 'article', 'source_url', 'opaque')",
            name="ck_catalogue_source_records_identity_kind",
        ),
        CheckConstraint(
            "identity_stability IN ('stable', 'snapshot_only')",
            name="ck_catalogue_source_records_identity_stability",
        ),
        CheckConstraint(
            "status IN ('invalid', 'unchanged', 'needs_review', 'approved', 'applied', "
            "'rejected', 'ignored', 'superseded')",
            name="ck_catalogue_source_records_status",
        ),
        CheckConstraint(
            "proposed_action IN ('none', 'create', 'link', 'update', 'conflict')",
            name="ck_catalogue_source_records_action",
        ),
        CheckConstraint(
            "octet_length(raw_record_sha256) = 32",
            name="ck_catalogue_source_records_raw_hash",
        ),
        CheckConstraint(
            "octet_length(candidate_sha256) = 32",
            name="ck_catalogue_source_records_candidate_hash",
        ),
        CheckConstraint(
            "reviewed_candidate_sha256 IS NULL OR octet_length(reviewed_candidate_sha256) = 32",
            name="ck_catalogue_source_records_reviewed_hash",
        ),
        Index(
            "ix_catalogue_source_records_source_key_created",
            "source_id",
            "source_record_key",
            "created_at",
            "id",
        ),
        Index("ix_catalogue_source_records_batch_status", "batch_id", "status"),
        Index("ix_catalogue_source_records_target", "target_catalogue_item_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    batch_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    source_record_key: Mapped[str] = mapped_column(String(500), nullable=False)
    identity_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    identity_stability: Mapped[str] = mapped_column(String(20), nullable=False)
    external_key: Mapped[str | None] = mapped_column(String(500))
    source_url: Mapped[str | None] = mapped_column(String(1000))
    raw_payload_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    raw_record_sha256: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    candidate_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    candidate_sha256: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    proposed_action: Mapped[str] = mapped_column(String(20), nullable=False)
    target_catalogue_item_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_source_records_target_item",
            ondelete="RESTRICT",
        ),
    )
    issues_json: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    reviewed_candidate_sha256: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_metadata_json: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    applied_change_json: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    error_code: Mapped[str | None] = mapped_column(String(100))


class CatalogueItemSourceLink(TimestampMixin, Base):
    __tablename__ = "catalogue_item_source_links"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "source_record_key", name="uq_catalogue_item_source_links_source_key"
        ),
        ForeignKeyConstraint(
            ["first_seen_record_id", "source_id", "source_record_key"],
            [
                "catalogue_source_records.id",
                "catalogue_source_records.source_id",
                "catalogue_source_records.source_record_key",
            ],
            name="fk_catalogue_item_source_links_first_record",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["latest_seen_record_id", "source_id", "source_record_key"],
            [
                "catalogue_source_records.id",
                "catalogue_source_records.source_id",
                "catalogue_source_records.source_record_key",
            ],
            name="fk_catalogue_item_source_links_latest_record",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["last_applied_record_id", "source_id", "source_record_key"],
            [
                "catalogue_source_records.id",
                "catalogue_source_records.source_id",
                "catalogue_source_records.source_record_key",
            ],
            name="fk_catalogue_item_source_links_applied_record",
            ondelete="RESTRICT",
        ),
        Index("ix_catalogue_item_source_links_item", "catalogue_item_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_sources.id",
            name="fk_catalogue_item_source_links_source",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    source_record_key: Mapped[str] = mapped_column(String(500), nullable=False)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_item_source_links_item",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    first_seen_record_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    latest_seen_record_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    last_applied_record_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))


class CatalogueFactAssertion(TimestampMixin, Base):
    """Value-bound evidence for an ordinary canonical CatalogueItem fact."""

    __tablename__ = "catalogue_fact_assertions"
    __table_args__ = (
        CheckConstraint(
            "fact_key IN ('manufacturer', 'brand', 'series', 'scale', 'name', "
            "'article_number', 'issue_number', 'prototype_model', 'colour_name', "
            "'release_date', 'alias')",
            name="ck_catalogue_fact_assertions_fact_key",
        ),
        CheckConstraint(
            "evidence_origin IN ('external_dataset', 'manufacturer_documentation', "
            "'packaging', 'collector_reference', 'reviewed_user_contribution', "
            "'curated_historical_evidence', 'operator_curation', "
            "'derived_from_existing_source', 'other')",
            name="ck_catalogue_fact_assertions_origin",
        ),
        CheckConstraint(
            "evidence_status IN ('verified', 'strong', 'supported', 'uncertain', 'conflicting')",
            name="ck_catalogue_fact_assertions_status",
        ),
        CheckConstraint(
            "(source_record_id IS NOT NULL AND contribution_id IS NULL) OR "
            "(source_record_id IS NULL AND contribution_id IS NOT NULL)",
            name="ck_catalogue_fact_assertions_evidence_ref",
        ),
        CheckConstraint(
            "octet_length(value_sha256) = 32",
            name="ck_catalogue_fact_assertions_value_sha256",
        ),
        Index("ix_catalogue_fact_assertions_item_fact", "catalogue_item_id", "fact_key"),
        Index(
            "ix_catalogue_fact_assertions_original_item",
            "original_catalogue_item_id",
        ),
        Index("ix_catalogue_fact_assertions_source_record", "source_record_id"),
        Index("ix_catalogue_fact_assertions_contribution", "contribution_id"),
        Index(
            "uq_catalogue_fact_assertions_source_value",
            "source_record_id",
            "original_catalogue_item_id",
            "fact_key",
            "value_sha256",
            unique=True,
            postgresql_where=text("source_record_id IS NOT NULL"),
        ),
        Index(
            "uq_catalogue_fact_assertions_contribution_value",
            "contribution_id",
            "original_catalogue_item_id",
            "fact_key",
            "value_sha256",
            unique=True,
            postgresql_where=text("contribution_id IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_fact_assertions_item",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    original_catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_fact_assertions_original_item",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    fact_key: Mapped[str] = mapped_column(String(40), nullable=False)
    value_json: Mapped[object] = mapped_column(JSONB, nullable=False)
    value_sha256: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    evidence_origin: Mapped[str] = mapped_column(String(48), nullable=False)
    evidence_status: Mapped[str] = mapped_column(String(24), nullable=False)
    source_record_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_source_records.id",
            name="fk_catalogue_fact_assertions_source_record",
            ondelete="RESTRICT",
        ),
    )
    contribution_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_contributions.id",
            name="fk_catalogue_fact_assertions_contribution",
            ondelete="RESTRICT",
        ),
    )


class CollectionItem(TimestampMixin, Base):
    __tablename__ = "collection_items"
    __table_args__ = (
        UniqueConstraint("id", "collection_id", name="uq_collection_items_id_collection"),
        UniqueConstraint("id", "owner_user_id", name="uq_collection_items_id_owner"),
        ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["category_id", "collection_id"],
            ["collection_categories.id", "collection_categories.collection_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "lifecycle_status IN ('owned', 'sold', 'exchanged', 'gifted', 'lost', 'disposed')",
            name="ck_collection_items_lifecycle",
        ),
        CheckConstraint(
            "holding_role IN ('collection', 'duplicate')",
            name="ck_collection_items_holding_role",
        ),
        CheckConstraint(
            "visibility IN ('private', 'public')",
            name="ck_collection_items_visibility",
        ),
        CheckConstraint(
            "condition IS NULL OR condition IN "
            "('mint', 'excellent', 'good', 'fair', 'poor', 'damaged', 'unknown', 'other')",
            name="ck_collection_items_condition",
        ),
        CheckConstraint(
            "colour_hex IS NULL OR colour_hex ~ '^#[0-9A-F]{6}$'",
            name="ck_collection_items_colour_hex",
        ),
        CheckConstraint(
            "production_precision IS NULL OR production_precision IN "
            "('exact_day', 'month', 'year', 'range', 'approximate', 'unknown')",
            name="ck_collection_items_production_precision",
        ),
        CheckConstraint(
            "production_end IS NULL OR production_start IS NULL "
            "OR production_end >= production_start",
            name="ck_collection_items_production_bounds",
        ),
        CheckConstraint(
            _historical_date_shape("production", optional=True),
            name="ck_collection_items_production_shape",
        ),
        CheckConstraint(
            "archived_at IS NULL OR lifecycle_status <> 'owned'",
            name="ck_collection_items_archive_terminal",
        ),
        CheckConstraint(
            "(deleted_at IS NULL AND purge_after IS NULL) OR "
            "(deleted_at IS NOT NULL AND purge_after IS NOT NULL AND "
            "((lifecycle_status = 'owned' AND archived_at IS NULL) OR "
            "(lifecycle_status <> 'owned' AND archived_at IS NOT NULL)))",
            name="ck_collection_items_deletion_state",
        ),
        Index("ix_collection_items_owner_collection", "owner_user_id", "collection_id"),
        Index("ix_collection_items_catalogue_item", "catalogue_item_id"),
        Index("ix_collection_items_collection_role", "collection_id", "holding_role"),
        Index(
            "ix_collection_items_collection_state",
            "collection_id",
            "lifecycle_status",
            "archived_at",
            "deleted_at",
        ),
        Index(
            "ix_collection_items_owner_analytics",
            "owner_user_id",
            "deleted_at",
            "lifecycle_status",
            "holding_role",
            "archived_at",
        ),
        Index(
            "ix_collection_items_owner_visibility_state",
            "owner_user_id",
            "visibility",
            "archived_at",
            "deleted_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    collection_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    catalogue_item_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_collection_items_catalogue_item",
            ondelete="SET NULL",
        ),
    )
    catalogue_selection: Mapped[dict[str, object] | None] = mapped_column(JSONB(none_as_null=True))
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    lifecycle_status: Mapped[str] = mapped_column(
        String(20), default=LifecycleStatus.OWNED, nullable=False
    )
    holding_role: Mapped[str] = mapped_column(
        String(20), default=HoldingRole.COLLECTION, nullable=False
    )
    visibility: Mapped[str] = mapped_column(
        String(16), default=ResourceVisibility.PRIVATE, nullable=False
    )
    vehicle_type: Mapped[str | None] = mapped_column(String(100))
    prototype_brand: Mapped[str | None] = mapped_column(String(160))
    prototype_model: Mapped[str | None] = mapped_column(String(200))
    model_manufacturer: Mapped[str | None] = mapped_column(String(160))
    model_number: Mapped[str | None] = mapped_column(String(100))
    issue_number: Mapped[str | None] = mapped_column(String(64))
    article_number: Mapped[str | None] = mapped_column(String(100))
    series: Mapped[str | None] = mapped_column(String(160))
    scale: Mapped[str | None] = mapped_column(String(32))
    colour: Mapped[str | None] = mapped_column(String(100))
    colour_hex: Mapped[str | None] = mapped_column(String(7))
    production_start: Mapped[date | None] = mapped_column(Date)
    production_end: Mapped[date | None] = mapped_column(Date)
    production_precision: Mapped[str | None] = mapped_column(String(20))
    production_display_text: Mapped[str | None] = mapped_column(String(160))
    condition: Mapped[str | None] = mapped_column(String(20))
    category_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    description: Mapped[str | None] = mapped_column(Text)
    private_notes: Mapped[str | None] = mapped_column(Text)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    purge_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deletion_generation_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))


class CollectionItemExchangeOffer(TimestampMixin, Base):
    __tablename__ = "collection_item_exchange_offers"
    __table_args__ = (
        UniqueConstraint(
            "collection_item_id",
            name="uq_collection_item_exchange_offers_item",
        ),
        ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            name="fk_collection_item_exchange_offers_item_owner",
            ondelete="CASCADE",
        ),
        Index(
            "ix_collection_item_exchange_offers_owner_created",
            "owner_user_id",
            "created_at",
            "id",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    collection_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    presentation: Mapped[dict[str, object] | None] = mapped_column(JSONB(none_as_null=True))


class PublicItemComment(Base):
    __tablename__ = "public_item_comments"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(body)) BETWEEN 1 AND 2000",
            name="ck_public_item_comments_body",
        ),
        Index(
            "ix_public_item_comments_item_created",
            "collection_item_id",
            "created_at",
            "id",
        ),
        Index("ix_public_item_comments_author", "author_public_profile_id"),
        Index(
            "ix_public_item_comments_parent_created",
            "parent_comment_id",
            "created_at",
            "id",
        ),
        UniqueConstraint(
            "id",
            "collection_item_id",
            name="uq_public_item_comments_id_item",
        ),
        ForeignKeyConstraint(
            ["parent_comment_id", "collection_item_id"],
            ["public_item_comments.id", "public_item_comments.collection_item_id"],
            name="fk_public_item_comments_parent_same_item",
            ondelete="NO ACTION",
            deferrable=True,
            initially="DEFERRED",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    collection_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "collection_items.id",
            name="fk_public_item_comments_item",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    author_public_profile_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "public_profiles.id",
            name="fk_public_item_comments_author_profile",
            ondelete="SET NULL",
        ),
    )
    parent_comment_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    moderation_removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    moderation_resolution_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "discussion_report_resolutions.id",
            name="fk_public_item_comments_moderation_resolution",
            ondelete="SET NULL",
            use_alter=True,
        ),
        unique=True,
    )


class CommentMention(Base):
    __tablename__ = "comment_mentions"
    __table_args__ = (
        UniqueConstraint(
            "comment_id",
            "mentioned_public_profile_id",
            name="uq_comment_mentions_comment_profile",
        ),
        UniqueConstraint("id", "comment_id", name="uq_comment_mentions_id_comment"),
        Index("ix_comment_mentions_comment", "comment_id"),
        Index("ix_comment_mentions_profile", "mentioned_public_profile_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    comment_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "public_item_comments.id",
            name="fk_comment_mentions_comment",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    mentioned_public_profile_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "public_profiles.id",
            name="fk_comment_mentions_profile",
            ondelete="SET NULL",
        ),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DiscussionReport(Base):
    __tablename__ = "discussion_reports"
    __table_args__ = (
        CheckConstraint(
            "reason IN ('spam', 'harassment_or_abuse', 'hate_or_discrimination', "
            "'privacy_or_personal_information', 'other')",
            name="ck_discussion_reports_reason",
        ),
        CheckConstraint(
            "details IS NULL OR char_length(details) BETWEEN 1 AND 1000",
            name="ck_discussion_reports_details",
        ),
        CheckConstraint(
            "char_length(reported_body_snapshot) BETWEEN 1 AND 2000",
            name="ck_discussion_reports_body_snapshot",
        ),
        CheckConstraint(
            "reason <> 'other' OR details IS NOT NULL",
            name="ck_discussion_reports_other_details",
        ),
        Index(
            "uq_discussion_reports_reporter_comment",
            "reporter_user_id",
            "reported_comment_id",
            unique=True,
            postgresql_where=text(
                "reporter_user_id IS NOT NULL AND reported_comment_id IS NOT NULL"
            ),
        ),
        Index("ix_discussion_reports_reporter", "reporter_user_id"),
        Index("ix_discussion_reports_comment", "reported_comment_id"),
        Index("ix_discussion_reports_author", "reported_author_public_profile_id"),
        Index("ix_discussion_reports_item", "collection_item_id"),
        Index("ix_discussion_reports_created", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    reporter_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_discussion_reports_reporter", ondelete="SET NULL"),
    )
    reported_comment_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "public_item_comments.id",
            name="fk_discussion_reports_comment",
            ondelete="SET NULL",
        ),
    )
    reported_author_public_profile_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "public_profiles.id",
            name="fk_discussion_reports_author_profile",
            ondelete="SET NULL",
        ),
    )
    collection_item_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "collection_items.id",
            name="fk_discussion_reports_item",
            ondelete="SET NULL",
        ),
    )
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    details: Mapped[str | None] = mapped_column(Text)
    reported_body_snapshot: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class DiscussionReportResolution(Base):
    __tablename__ = "discussion_report_resolutions"
    __table_args__ = (
        UniqueConstraint(
            "discussion_report_id",
            name="uq_discussion_report_resolutions_report",
        ),
        CheckConstraint(
            "outcome IN ('no_action', 'content_removed')",
            name="ck_discussion_report_resolutions_outcome",
        ),
        CheckConstraint(
            "note IS NULL OR char_length(note) BETWEEN 1 AND 1000",
            name="ck_discussion_report_resolutions_note",
        ),
        Index("ix_discussion_report_resolutions_created", "created_at", "id"),
        Index("ix_discussion_report_resolutions_moderator", "moderator_user_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    discussion_report_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "discussion_reports.id",
            name="fk_discussion_report_resolutions_report",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    moderator_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_discussion_report_resolutions_moderator",
            ondelete="SET NULL",
        ),
    )
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class CommunityPostingRestriction(Base):
    __tablename__ = "community_posting_restrictions"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(reason)) BETWEEN 1 AND 1000",
            name="ck_community_posting_restrictions_reason",
        ),
        CheckConstraint(
            "expires_at > starts_at",
            name="ck_community_posting_restrictions_expiry",
        ),
        CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= starts_at",
            name="ck_community_posting_restrictions_revocation",
        ),
        Index(
            "ix_community_posting_restrictions_user_expiry",
            "user_id",
            "expires_at",
            "id",
        ),
        Index(
            "ix_community_posting_restrictions_source_report",
            "source_discussion_report_id",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_community_posting_restrictions_user",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    imposed_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_community_posting_restrictions_imposed_by",
            ondelete="SET NULL",
        ),
    )
    source_discussion_report_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "discussion_reports.id",
            name="fk_community_posting_restrictions_source_report",
            ondelete="SET NULL",
        ),
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_community_posting_restrictions_revoked_by",
            ondelete="SET NULL",
        ),
    )


class CommunityAbuseEvent(Base):
    __tablename__ = "community_abuse_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('discussion_post_created', 'discussion_comment_edited', "
            "'discussion_report_created', 'direct_message_sent', "
            "'new_direct_conversation', 'direct_message_report_created', "
            "'community_post_created', 'community_post_edited', 'community_post_deleted', "
            "'community_reaction_changed', 'community_comment_created', "
            "'community_comment_edited', 'community_comment_deleted', "
            "'community_save_changed', "
            "'community_content_report_created')",
            name="ck_community_abuse_events_type",
        ),
        Index(
            "ix_community_abuse_events_user_type_created",
            "user_id",
            "event_type",
            "created_at",
            "id",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_community_abuse_events_user", ondelete="CASCADE"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(
            "notification_type IN "
            "('item_comment_created', 'comment_reply_created', 'mention_created', "
            "'community_post_comment_created', 'community_comment_reply_created')",
            name="ck_notifications_type",
        ),
        CheckConstraint(
            "(notification_type = 'mention_created' AND comment_mention_id IS NOT NULL) OR "
            "(notification_type <> 'mention_created' AND comment_mention_id IS NULL)",
            name="ck_notifications_mention_shape",
        ),
        CheckConstraint(
            "(notification_type IN ('item_comment_created', 'comment_reply_created', "
            "'mention_created') AND collection_item_id IS NOT NULL AND source_comment_id IS NOT "
            "NULL AND community_post_id IS NULL AND community_comment_id IS NULL) OR "
            "(notification_type IN ('community_post_comment_created', "
            "'community_comment_reply_created') AND collection_item_id IS NULL AND "
            "source_comment_id IS NULL AND comment_mention_id IS NULL AND community_post_id IS "
            "NOT NULL AND community_comment_id IS NOT NULL)",
            name="ck_notifications_target_shape",
        ),
        UniqueConstraint("idempotency_key", name="uq_notifications_idempotency_key"),
        Index(
            "ix_notifications_recipient_created",
            "recipient_user_id",
            "created_at",
            "id",
        ),
        Index(
            "ix_notifications_recipient_read",
            "recipient_user_id",
            "read_at",
        ),
        Index("ix_notifications_actor", "actor_public_profile_id"),
        Index("ix_notifications_item", "collection_item_id"),
        Index("ix_notifications_source_comment", "source_comment_id"),
        Index("ix_notifications_comment_mention", "comment_mention_id"),
        Index("ix_notifications_community_post", "community_post_id"),
        Index("ix_notifications_community_comment", "community_comment_id"),
        ForeignKeyConstraint(
            ["source_comment_id", "collection_item_id"],
            ["public_item_comments.id", "public_item_comments.collection_item_id"],
            name="fk_notifications_source_comment_item",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["comment_mention_id", "source_comment_id"],
            ["comment_mentions.id", "comment_mentions.comment_id"],
            name="fk_notifications_comment_mention_source",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    recipient_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_notifications_recipient", ondelete="CASCADE"),
        nullable=False,
    )
    notification_type: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_public_profile_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "public_profiles.id",
            name="fk_notifications_actor_profile",
            ondelete="SET NULL",
        ),
    )
    collection_item_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "collection_items.id",
            name="fk_notifications_item",
            ondelete="CASCADE",
        ),
    )
    source_comment_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    comment_mention_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    community_post_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("posts.id", name="fk_notifications_community_post", ondelete="CASCADE"),
    )
    community_comment_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "post_comments.id",
            name="fk_notifications_community_comment",
            ondelete="CASCADE",
        ),
    )
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class NotificationPreference(TimestampMixin, Base):
    __tablename__ = "notification_preferences"
    __table_args__ = (
        CheckConstraint(
            "notification_type IN "
            "('item_comment_created', 'comment_reply_created', 'mention_created')",
            name="ck_notification_preferences_type",
        ),
        UniqueConstraint(
            "user_id",
            "notification_type",
            name="uq_notification_preferences_user_type",
        ),
        Index("ix_notification_preferences_user", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_notification_preferences_user",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    notification_type: Mapped[str] = mapped_column(String(40), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)


class NotificationEmailPreference(TimestampMixin, Base):
    __tablename__ = "notification_email_preferences"

    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_notification_email_preferences_user",
            ondelete="CASCADE",
        ),
        primary_key=True,
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)


class NotificationEmailDelivery(Base):
    __tablename__ = "notification_email_deliveries"
    __table_args__ = (
        CheckConstraint(
            "NOT (sent_at IS NOT NULL AND suppressed_at IS NOT NULL)",
            name="ck_notification_email_deliveries_one_terminal_state",
        ),
        CheckConstraint(
            "suppression_reason IS NULL OR suppression_reason IN "
            "('email_disabled', 'recipient_unavailable', 'email_unverified', "
            "'notification_unavailable')",
            name="ck_notification_email_deliveries_suppression_reason",
        ),
        CheckConstraint(
            "(suppressed_at IS NULL AND suppression_reason IS NULL) OR "
            "(suppressed_at IS NOT NULL AND suppression_reason IS NOT NULL)",
            name="ck_notification_email_deliveries_suppression_shape",
        ),
        UniqueConstraint(
            "notification_id",
            name="uq_notification_email_deliveries_notification",
        ),
        Index("ix_notification_email_deliveries_notification", "notification_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    notification_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "notifications.id",
            name="fk_notification_email_deliveries_notification",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suppressed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suppression_reason: Mapped[str | None] = mapped_column(String(40))


class ShareLink(TimestampMixin, Base):
    __tablename__ = "share_links"
    __table_args__ = (
        ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            name="fk_share_links_collection_owner",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            name="fk_share_links_item_owner",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "(collection_id IS NOT NULL AND collection_item_id IS NULL) OR "
            "(collection_id IS NULL AND collection_item_id IS NOT NULL)",
            name="ck_share_links_one_target",
        ),
        CheckConstraint(
            "octet_length(token_hash) = 32",
            name="ck_share_links_token_hash",
        ),
        CheckConstraint(
            "char_length(token_hint) = 8",
            name="ck_share_links_token_hint",
        ),
        UniqueConstraint("token_hash", name="uq_share_links_token_hash"),
        Index(
            "uq_share_links_active_collection",
            "collection_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL AND collection_id IS NOT NULL"),
        ),
        Index(
            "uq_share_links_active_item",
            "collection_item_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL AND collection_item_id IS NOT NULL"),
        ),
        Index("ix_share_links_owner_created", "owner_user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_share_links_owner", ondelete="CASCADE"),
        nullable=False,
    )
    collection_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    collection_item_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    token_hint: Mapped[str] = mapped_column(String(8), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SocialActivity(Base):
    __tablename__ = "social_activities"
    __table_args__ = (
        CheckConstraint(
            "activity_type IN ('collection_published', 'item_published', "
            "'catalogue_contribution_published')",
            name="ck_social_activities_type",
        ),
        CheckConstraint(
            "(activity_type = 'collection_published' AND collection_id IS NOT NULL "
            "AND collection_item_id IS NULL AND catalogue_contribution_id IS NULL "
            "AND catalogue_item_id IS NULL AND subject_context IS NULL) OR "
            "(activity_type = 'item_published' AND collection_id IS NULL "
            "AND collection_item_id IS NOT NULL AND catalogue_contribution_id IS NULL "
            "AND catalogue_item_id IS NULL AND subject_context IS NULL) OR "
            "(activity_type = 'catalogue_contribution_published' "
            "AND collection_id IS NULL AND collection_item_id IS NULL "
            "AND catalogue_contribution_id IS NOT NULL AND catalogue_item_id IS NOT NULL "
            "AND subject_context IN ('missing_item', 'correction'))",
            name="ck_social_activities_subject_shape",
        ),
        CheckConstraint(
            "char_length(btrim(subject_title)) BETWEEN 1 AND 240",
            name="ck_social_activities_subject_title",
        ),
        CheckConstraint(
            "char_length(btrim(idempotency_key)) > 0",
            name="ck_social_activities_idempotency_key",
        ),
        UniqueConstraint("idempotency_key", name="uq_social_activities_idempotency_key"),
        Index(
            "ix_social_activities_actor_created",
            "actor_public_profile_id",
            "created_at",
            "id",
        ),
        Index("ix_social_activities_collection", "collection_id"),
        Index("ix_social_activities_item", "collection_item_id"),
        Index("ix_social_activities_contribution", "catalogue_contribution_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    actor_public_profile_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "public_profiles.id",
            name="fk_social_activities_actor_profile",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    activity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    collection_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "collections.id",
            name="fk_social_activities_collection",
            ondelete="CASCADE",
        ),
    )
    collection_item_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "collection_items.id",
            name="fk_social_activities_item",
            ondelete="CASCADE",
        ),
    )
    catalogue_contribution_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_contributions.id",
            name="fk_social_activities_contribution",
            ondelete="CASCADE",
        ),
    )
    catalogue_item_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_social_activities_catalogue_item",
            ondelete="CASCADE",
        ),
    )
    subject_title: Mapped[str] = mapped_column(String(240), nullable=False)
    subject_context: Mapped[str | None] = mapped_column(String(24))
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class SocialActivityLike(Base):
    __tablename__ = "social_activity_likes"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "social_activity_id",
            name="uq_social_activity_likes_user_activity",
        ),
        Index("ix_social_activity_likes_activity", "social_activity_id"),
        Index("ix_social_activity_likes_user", "user_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_social_activity_likes_user", ondelete="CASCADE"),
        nullable=False,
    )
    social_activity_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "social_activities.id",
            name="fk_social_activity_likes_activity",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class SavedPublicContent(Base):
    __tablename__ = "saved_public_content"
    __table_args__ = (
        CheckConstraint(
            "(collection_id IS NOT NULL AND collection_item_id IS NULL) OR "
            "(collection_id IS NULL AND collection_item_id IS NOT NULL)",
            name="ck_saved_public_content_one_target",
        ),
        UniqueConstraint(
            "user_id",
            "collection_id",
            name="uq_saved_public_content_user_collection",
        ),
        UniqueConstraint(
            "user_id",
            "collection_item_id",
            name="uq_saved_public_content_user_item",
        ),
        Index(
            "ix_saved_public_content_user_created",
            "user_id",
            "created_at",
            "id",
        ),
        Index("ix_saved_public_content_collection", "collection_id"),
        Index("ix_saved_public_content_item", "collection_item_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_saved_public_content_user", ondelete="CASCADE"),
        nullable=False,
    )
    collection_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "collections.id",
            name="fk_saved_public_content_collection",
            ondelete="CASCADE",
        ),
    )
    collection_item_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "collection_items.id",
            name="fk_saved_public_content_item",
            ondelete="CASCADE",
        ),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class CatalogueMatchDismissal(TimestampMixin, Base):
    __tablename__ = "catalogue_match_dismissals"
    __table_args__ = (
        ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            name="fk_catalogue_match_dismissals_item_owner",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "collection_item_id",
            "catalogue_item_id",
            name="uq_catalogue_match_dismissals_item_candidate",
        ),
        CheckConstraint(
            "octet_length(candidate_sha256) = 32",
            name="ck_catalogue_match_dismissals_candidate_sha256",
        ),
        Index(
            "ix_catalogue_match_dismissals_owner_item",
            "owner_user_id",
            "collection_item_id",
        ),
        Index("ix_catalogue_match_dismissals_candidate", "catalogue_item_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    collection_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_match_dismissals_candidate",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    candidate_sha256: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)


class CatalogueContribution(TimestampMixin, Base):
    __tablename__ = "catalogue_contributions"
    __table_args__ = (
        CheckConstraint(
            "contribution_type IN ('missing_item', 'missing_series', 'correction')",
            name="ck_catalogue_contributions_type",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'withdrawn')",
            name="ck_catalogue_contributions_status",
        ),
        CheckConstraint(
            "(contribution_type = 'missing_item' AND target_catalogue_item_id IS NULL "
            "AND target_snapshot_json IS NULL) OR "
            "(contribution_type = 'missing_series' AND target_catalogue_item_id IS NULL "
            "AND target_snapshot_json IS NULL) OR "
            "(contribution_type = 'correction' AND target_catalogue_item_id IS NOT NULL "
            "AND target_snapshot_json IS NOT NULL)",
            name="ck_catalogue_contributions_target_shape",
        ),
        CheckConstraint(
            "char_length(btrim(explanation)) > 0",
            name="ck_catalogue_contributions_explanation",
        ),
        CheckConstraint(
            "evidence_url IS NULL OR char_length(btrim(evidence_url)) > 0",
            name="ck_catalogue_contributions_evidence_url",
        ),
        CheckConstraint(
            "evidence_reference IS NULL OR char_length(btrim(evidence_reference)) > 0",
            name="ck_catalogue_contributions_evidence_reference",
        ),
        CheckConstraint(
            "reviewer_user_id IS NULL OR reviewer_user_id <> contributor_user_id",
            name="ck_catalogue_contributions_distinct_reviewer",
        ),
        CheckConstraint(
            "(status = 'pending' AND reviewer_user_id IS NULL AND reviewed_at IS NULL "
            "AND review_note IS NULL AND resulting_catalogue_item_id IS NULL "
            "AND resulting_catalogue_series_id IS NULL) OR "
            "(status = 'withdrawn' AND reviewer_user_id IS NULL AND reviewed_at IS NULL "
            "AND review_note IS NULL AND resulting_catalogue_item_id IS NULL "
            "AND resulting_catalogue_series_id IS NULL) OR "
            "(status = 'approved' AND reviewed_at IS NOT NULL AND "
            "((contribution_type IN ('missing_item', 'correction') AND "
            "resulting_catalogue_item_id IS NOT NULL AND resulting_catalogue_series_id IS NULL) OR "
            "(contribution_type = 'missing_series' AND resulting_catalogue_item_id IS NULL AND "
            "resulting_catalogue_series_id IS NOT NULL))) OR "
            "(status = 'rejected' AND reviewed_at IS NOT NULL "
            "AND review_note IS NOT NULL AND char_length(btrim(review_note)) > 0 "
            "AND resulting_catalogue_item_id IS NULL AND resulting_catalogue_series_id IS NULL)",
            name="ck_catalogue_contributions_review_shape",
        ),
        Index(
            "ix_catalogue_contributions_contributor_created",
            "contributor_user_id",
            "created_at",
        ),
        Index("ix_catalogue_contributions_status_created", "status", "created_at"),
        Index("ix_catalogue_contributions_target", "target_catalogue_item_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    contributor_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_catalogue_contributions_contributor", ondelete="SET NULL"),
    )
    contribution_type: Mapped[str] = mapped_column(String(24), nullable=False)
    target_catalogue_item_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_contributions_target",
            ondelete="RESTRICT",
        ),
    )
    proposed_payload_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    target_snapshot_json: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_url: Mapped[str | None] = mapped_column(String(2048))
    evidence_reference: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20), default=CatalogueContributionStatus.PENDING, nullable=False
    )
    reviewer_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_catalogue_contributions_reviewer", ondelete="SET NULL"),
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(String(1000))
    resulting_catalogue_item_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_contributions_result",
            ondelete="RESTRICT",
        ),
    )
    resulting_catalogue_series_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_series.id",
            name="fk_catalogue_contributions_series_result",
            ondelete="RESTRICT",
        ),
    )


class CatalogueMerge(Base):
    __tablename__ = "catalogue_merges"
    __table_args__ = (
        UniqueConstraint("duplicate_item_id", name="uq_catalogue_merges_duplicate"),
        CheckConstraint(
            "survivor_item_id <> duplicate_item_id",
            name="ck_catalogue_merges_distinct_items",
        ),
        CheckConstraint("char_length(btrim(reason)) > 0", name="ck_catalogue_merges_reason"),
        CheckConstraint(
            "octet_length(preview_sha256) = 32",
            name="ck_catalogue_merges_preview_sha256",
        ),
        Index("ix_catalogue_merges_survivor", "survivor_item_id"),
        Index("ix_catalogue_merges_reviewer_created", "reviewer_user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    survivor_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_merges_survivor",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    duplicate_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_merges_duplicate",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    reviewer_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_catalogue_merges_reviewer", ondelete="SET NULL"),
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    preview_sha256: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    plan_summary_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class CatalogueMedia(TimestampMixin, Base):
    """Shared, moderated Catalogue image; deliberately separate from private Media."""

    __tablename__ = "catalogue_media"
    __table_args__ = (
        UniqueConstraint("id", "catalogue_item_id", name="uq_catalogue_media_id_item"),
        UniqueConstraint("quarantine_storage_key", name="uq_catalogue_media_quarantine_key"),
        UniqueConstraint("original_storage_key", name="uq_catalogue_media_original_key"),
        CheckConstraint(
            "processing_status IN ('awaiting_upload', 'quarantined', 'processing', "
            "'pending_review', 'approved', 'rejected', 'withdrawn', 'hidden', "
            "'duplicate', 'failed')",
            name="ck_catalogue_media_status",
        ),
        CheckConstraint(
            "media_type IS NULL OR media_type IN "
            "('general', 'front', 'rear', 'side', 'bottom', 'interior', "
            "'packaging', 'marking', 'other')",
            name="ck_catalogue_media_type",
        ),
        CheckConstraint(
            "rights_basis IS NULL OR rights_basis IN "
            "('own_work', 'licensed', 'rights_holder_permission', 'public_domain', 'generated')",
            name="ck_catalogue_media_rights_basis",
        ),
        CheckConstraint(
            "content_kind IN ('photograph', 'prototype_illustration')",
            name="ck_catalogue_media_content_kind",
        ),
        CheckConstraint(
            "prototype_granularity IS NULL OR prototype_granularity IN "
            "('exact_modification', 'base_vehicle', 'vehicle_family')",
            name="ck_catalogue_media_prototype_granularity",
        ),
        CheckConstraint(
            "(content_kind = 'photograph' AND prototype_granularity IS NULL) OR "
            "(content_kind = 'prototype_illustration' AND prototype_granularity IS NOT NULL)",
            name="ck_catalogue_media_content_shape",
        ),
        CheckConstraint(
            "(content_kind = 'prototype_illustration' AND rights_basis = 'generated') OR "
            "(content_kind = 'photograph' AND rights_basis IS DISTINCT FROM 'generated')",
            name="ck_catalogue_media_generated_shape",
        ),
        CheckConstraint("sort_order >= 0", name="ck_catalogue_media_sort_order"),
        CheckConstraint("byte_size IS NULL OR byte_size > 0", name="ck_catalogue_media_byte_size"),
        CheckConstraint("width IS NULL OR width > 0", name="ck_catalogue_media_width"),
        CheckConstraint("height IS NULL OR height > 0", name="ck_catalogue_media_height"),
        CheckConstraint(
            "content_sha256 IS NULL OR octet_length(content_sha256) = 32",
            name="ck_catalogue_media_sha256",
        ),
        CheckConstraint(
            "review_fingerprint IS NULL OR octet_length(review_fingerprint) = 32",
            name="ck_catalogue_media_review_fingerprint",
        ),
        CheckConstraint(
            "rights_declaration_version IS NULL OR "
            "char_length(btrim(rights_declaration_version)) > 0",
            name="ck_catalogue_media_declaration_version",
        ),
        CheckConstraint(
            "public_attribution IS NULL OR char_length(btrim(public_attribution)) > 0",
            name="ck_catalogue_media_public_attribution",
        ),
        CheckConstraint(
            "NOT attribution_required OR public_attribution IS NOT NULL",
            name="ck_catalogue_media_required_attribution",
        ),
        CheckConstraint(
            "duplicate_of_id IS NULL OR duplicate_of_id <> id",
            name="ck_catalogue_media_not_duplicate_of_self",
        ),
        CheckConstraint(
            "NOT is_primary OR processing_status = 'approved'",
            name="ck_catalogue_media_primary_approved",
        ),
        CheckConstraint(
            "processing_status NOT IN ('processing', 'pending_review', 'approved', 'rejected', "
            "'hidden', 'duplicate') OR "
            "(rights_basis IS NOT NULL AND rights_declared_at IS NOT NULL AND "
            "rights_declaration_version IS NOT NULL AND rights_confirmed)",
            name="ck_catalogue_media_rights_complete",
        ),
        CheckConstraint(
            "processing_status NOT IN ('pending_review', 'approved', 'rejected', 'hidden', "
            "'duplicate') OR (original_storage_key IS NOT NULL AND "
            "detected_media_type IS NOT NULL AND byte_size IS NOT NULL AND width IS NOT NULL "
            "AND height IS NOT NULL AND content_sha256 IS NOT NULL AND "
            "review_fingerprint IS NOT NULL)",
            name="ck_catalogue_media_processed_metadata",
        ),
        Index(
            "uq_catalogue_media_one_primary_item",
            "catalogue_item_id",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
        Index(
            "ix_catalogue_media_item_status_order",
            "catalogue_item_id",
            "processing_status",
            "sort_order",
            "created_at",
        ),
        Index(
            "ix_catalogue_media_submitter_status_created",
            "submitter_user_id",
            "processing_status",
            "created_at",
        ),
        Index("ix_catalogue_media_review_queue", "processing_status", "created_at", "id"),
        Index(
            "ix_catalogue_media_item_created_id",
            "catalogue_item_id",
            "created_at",
            "id",
        ),
        Index("ix_catalogue_media_checksum", "catalogue_item_id", "content_sha256"),
        Index("ix_catalogue_media_upload_expiry", "processing_status", "upload_expires_at"),
        Index("ix_catalogue_media_duplicate_of", "duplicate_of_id"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_items.id", name="fk_catalogue_media_item", ondelete="RESTRICT"),
        nullable=False,
    )
    original_target_catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_media_original_target",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    submitter_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_catalogue_media_submitter", ondelete="SET NULL"),
    )
    reviewer_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_catalogue_media_reviewer", ondelete="SET NULL"),
    )
    duplicate_of_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_media.id", name="fk_catalogue_media_duplicate", ondelete="RESTRICT"),
    )
    quarantine_storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    original_storage_key: Mapped[str | None] = mapped_column(String(500))
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    declared_media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    detected_media_type: Mapped[str | None] = mapped_column(String(100))
    byte_size: Mapped[int | None] = mapped_column(Integer)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    content_sha256: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    processing_status: Mapped[str] = mapped_column(
        String(24), default=CatalogueMediaStatus.AWAITING_UPLOAD, nullable=False
    )
    error_code: Mapped[str | None] = mapped_column(String(80))
    media_type: Mapped[str | None] = mapped_column(String(24))
    content_kind: Mapped[str] = mapped_column(
        String(32), default=CatalogueMediaContentKind.PHOTOGRAPH, nullable=False
    )
    prototype_granularity: Mapped[str | None] = mapped_column(String(24))
    caption: Mapped[str | None] = mapped_column(String(500))
    rights_basis: Mapped[str | None] = mapped_column(String(32))
    rights_declaration_version: Mapped[str | None] = mapped_column(String(80))
    rights_declared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rights_confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(2048))
    licence_name: Mapped[str | None] = mapped_column(String(200))
    licence_url: Mapped[str | None] = mapped_column(String(2048))
    permission_reference: Mapped[str | None] = mapped_column(Text)
    evidence_note: Mapped[str | None] = mapped_column(Text)
    attribution_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    public_attribution: Mapped[str | None] = mapped_column(String(1000))
    review_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    review_reason: Mapped[str | None] = mapped_column(String(1000))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    upload_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    objects_deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CatalogueItemMediaSelection(TimestampMixin, Base):
    """Append-only authoritative media selection, independent of factory plans."""

    __tablename__ = "catalogue_item_media_selections"
    __table_args__ = (
        CheckConstraint(
            "source IN ('factory', 'manual_upload', 'migration')",
            name="ck_catalogue_item_media_selections_source",
        ),
        CheckConstraint(
            "octet_length(content_sha256) = 32",
            name="ck_catalogue_item_media_selections_checksum",
        ),
        CheckConstraint(
            "octet_length(selection_fingerprint) = 32",
            name="ck_catalogue_item_media_selections_fingerprint",
        ),
        Index(
            "uq_catalogue_item_media_selections_active_item",
            "catalogue_item_id",
            unique=True,
            postgresql_where=text("superseded_at IS NULL"),
        ),
        Index("ix_catalogue_item_media_selections_media", "catalogue_media_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_items.id", ondelete="RESTRICT"), nullable=False
    )
    catalogue_media_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_media.id", ondelete="RESTRICT"), nullable=False
    )
    illustration_attempt_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_illustration_attempts.id", ondelete="RESTRICT")
    )
    content_sha256: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    selection_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    source: Mapped[str] = mapped_column(String(24), nullable=False)
    selected_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CatalogueItemMediaDecision(TimestampMixin, Base):
    """Append-only suitability decision for one Catalogue release and exact media version."""

    __tablename__ = "catalogue_item_media_decisions"
    __table_args__ = (
        CheckConstraint(
            "decision IN ('suitable', 'replacement_required')",
            name="ck_catalogue_item_media_decisions_decision",
        ),
        CheckConstraint(
            "decision_source IN ('owner', 'catalogue_reviewer', 'historical_manifest')",
            name="ck_catalogue_item_media_decisions_source",
        ),
        CheckConstraint(
            "octet_length(content_sha256) = 32",
            name="ck_catalogue_item_media_decisions_checksum",
        ),
        CheckConstraint(
            "octet_length(selection_fingerprint) = 32",
            name="ck_catalogue_item_media_decisions_fingerprint",
        ),
        CheckConstraint(
            "comment IS NULL OR char_length(btrim(comment)) > 0",
            name="ck_catalogue_item_media_decisions_comment",
        ),
        CheckConstraint(
            "decision <> 'replacement_required' OR comment IS NOT NULL",
            name="ck_catalogue_item_media_decisions_replacement_comment",
        ),
        Index(
            "uq_catalogue_item_media_decisions_active_item",
            "catalogue_item_id",
            unique=True,
            postgresql_where=text("superseded_at IS NULL"),
        ),
        Index(
            "ix_catalogue_item_media_decisions_media",
            "catalogue_media_id",
            "created_at",
        ),
        Index(
            "ix_catalogue_item_media_decisions_item_history",
            "catalogue_item_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_item_media_decisions_item",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    catalogue_media_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media.id",
            name="fk_catalogue_item_media_decisions_media",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    illustration_attempt_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_illustration_attempts.id",
            name="fk_catalogue_item_media_decisions_attempt",
            ondelete="RESTRICT",
        ),
    )
    content_sha256: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    selection_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    comment: Mapped[str | None] = mapped_column(String(2000))
    reviewer_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_catalogue_item_media_decisions_reviewer",
            ondelete="SET NULL",
        ),
    )
    decision_source: Mapped[str] = mapped_column(String(32), nullable=False)
    source_ref: Mapped[str | None] = mapped_column(String(200))
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CatalogueMediaItemPublication(TimestampMixin, Base):
    """Append-only Owner publication or revocation event for one Catalogue item."""

    __tablename__ = "catalogue_media_item_publications"
    __table_args__ = (
        CheckConstraint(
            "event_number > 0", name="ck_catalogue_media_item_publications_event_number"
        ),
        CheckConstraint(
            "event_type IN ('published', 'revoked')",
            name="ck_catalogue_media_item_publications_event_type",
        ),
        CheckConstraint(
            "char_length(btrim(policy_version)) > 0",
            name="ck_catalogue_media_item_publications_policy",
        ),
        CheckConstraint(
            "(event_type = 'published' AND catalogue_media_id IS NOT NULL AND "
            "decision_id IS NOT NULL AND selection_id IS NOT NULL AND "
            "content_sha256 IS NOT NULL AND selection_fingerprint IS NOT NULL AND "
            "media_review_fingerprint IS NOT NULL AND "
            "canonical_review_fingerprint IS NOT NULL AND "
            "derivative_manifest_fingerprint IS NOT NULL AND "
            "item_facts_fingerprint IS NOT NULL AND readiness_fingerprint IS NOT NULL AND "
            "publication_request_fingerprint IS NOT NULL AND "
            "reason IS NULL) OR "
            "(event_type = 'revoked' AND catalogue_media_id IS NULL AND decision_id IS NULL AND "
            "selection_id IS NULL AND content_sha256 IS NULL AND "
            "selection_fingerprint IS NULL AND media_review_fingerprint IS NULL AND "
            "canonical_review_fingerprint IS NULL AND "
            "derivative_manifest_fingerprint IS NULL AND item_facts_fingerprint IS NULL AND "
            "readiness_fingerprint IS NULL AND publication_request_fingerprint IS NULL AND "
            "reason IS NOT NULL AND "
            "char_length(btrim(reason)) > 0)",
            name="ck_catalogue_media_item_publications_event_shape",
        ),
        CheckConstraint(
            "content_sha256 IS NULL OR octet_length(content_sha256) = 32",
            name="ck_catalogue_media_item_publications_checksum",
        ),
        CheckConstraint(
            "selection_fingerprint IS NULL OR octet_length(selection_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_selection_fingerprint",
        ),
        CheckConstraint(
            "media_review_fingerprint IS NULL OR octet_length(media_review_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_media_review_fingerprint",
        ),
        CheckConstraint(
            "canonical_review_fingerprint IS NULL OR "
            "octet_length(canonical_review_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_canonical_review_fp",
        ),
        CheckConstraint(
            "derivative_manifest_fingerprint IS NULL OR "
            "octet_length(derivative_manifest_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_derivative_fingerprint",
        ),
        CheckConstraint(
            "item_facts_fingerprint IS NULL OR octet_length(item_facts_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_facts_fingerprint",
        ),
        CheckConstraint(
            "readiness_fingerprint IS NULL OR octet_length(readiness_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_readiness_fingerprint",
        ),
        CheckConstraint(
            "publication_request_fingerprint IS NULL OR "
            "octet_length(publication_request_fingerprint) = 32",
            name="ck_catalogue_media_item_publications_request_fingerprint",
        ),
        UniqueConstraint(
            "catalogue_item_id",
            "event_number",
            name="uq_catalogue_media_item_publications_item_event",
        ),
        Index(
            "ix_catalogue_media_item_publications_item_event",
            "catalogue_item_id",
            "event_number",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_media_item_publications_item",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    event_number: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(16), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(80), nullable=False)
    catalogue_media_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media.id",
            name="fk_catalogue_media_item_publications_media",
            ondelete="RESTRICT",
        ),
    )
    decision_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_item_media_decisions.id",
            name="fk_catalogue_media_item_publications_decision",
            ondelete="RESTRICT",
        ),
    )
    selection_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_item_media_selections.id",
            name="fk_catalogue_media_item_publications_selection",
            ondelete="RESTRICT",
        ),
    )
    content_sha256: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    selection_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    media_review_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    canonical_review_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    derivative_manifest_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    item_facts_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    readiness_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    publication_request_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    actor_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_catalogue_media_item_publications_actor",
            ondelete="SET NULL",
        ),
    )
    reason: Mapped[str | None] = mapped_column(String(1000))


class CatalogueMediaQuickPublishIntent(TimestampMixin, Base):
    """Durable, exact Owner authorization for one manual Catalogue image."""

    __tablename__ = "catalogue_media_quick_publish_intents"
    __table_args__ = (
        UniqueConstraint("catalogue_media_id", name="uq_catalogue_media_quick_publish_media"),
        UniqueConstraint("idempotency_key", name="uq_catalogue_media_quick_publish_key"),
        CheckConstraint(
            "status IN ('awaiting_upload', 'processing', 'advancing', 'stale', "
            "'blocked', 'failed', 'verification_failed', 'published')",
            name="ck_catalogue_media_quick_publish_status",
        ),
        CheckConstraint(
            "current_step IN ('upload', 'processing', 'technical_approval', 'selection', "
            "'suitability', 'record_publication', 'image_publication', "
            "'public_verification', 'completed')",
            name="ck_catalogue_media_quick_publish_step",
        ),
        CheckConstraint(
            "initial_editorial_state IN ('draft', 'published')",
            name="ck_catalogue_media_quick_publish_editorial",
        ),
        CheckConstraint(
            "expected_item_lock_version >= 1 AND effective_item_lock_version >= 1",
            name="ck_catalogue_media_quick_publish_versions",
        ),
        CheckConstraint(
            "octet_length(request_fingerprint) = 32 AND "
            "octet_length(authorization_fingerprint) = 32 AND "
            "octet_length(rights_declaration_fingerprint) = 32 AND "
            "octet_length(upload_identity_fingerprint) = 32 AND "
            "octet_length(expected_item_facts_fingerprint) = 32",
            name="ck_catalogue_media_quick_publish_required_fps",
        ),
        CheckConstraint(
            "expected_selection_fingerprint IS NULL OR "
            "octet_length(expected_selection_fingerprint) = 32",
            name="ck_catalogue_media_quick_publish_expected_selection_fp",
        ),
        CheckConstraint(
            "media_review_fingerprint IS NULL OR octet_length(media_review_fingerprint) = 32",
            name="ck_catalogue_media_quick_publish_review_fp",
        ),
        CheckConstraint(
            "selection_fingerprint IS NULL OR octet_length(selection_fingerprint) = 32",
            name="ck_catalogue_media_quick_publish_selection_fp",
        ),
        CheckConstraint(
            "content_sha256 IS NULL OR octet_length(content_sha256) = 32",
            name="ck_catalogue_media_quick_publish_checksum",
        ),
        CheckConstraint(
            "(expected_selection_media_id IS NULL AND "
            "expected_selection_fingerprint IS NULL AND expected_selection_id IS NULL) OR "
            "(expected_selection_media_id IS NOT NULL AND "
            "expected_selection_fingerprint IS NOT NULL)",
            name="ck_catalogue_media_quick_publish_expected_selection",
        ),
        CheckConstraint(
            "(expected_publication_id IS NULL AND expected_publication_event_number IS NULL) OR "
            "(expected_publication_id IS NOT NULL AND expected_publication_event_number IS NOT NULL "
            "AND expected_publication_event_number > 0)",
            name="ck_catalogue_media_quick_publish_expected_publication",
        ),
        CheckConstraint(
            "authorize_suitability AND authorize_item_publication",
            name="ck_catalogue_media_quick_publish_authority",
        ),
        CheckConstraint(
            "initial_editorial_state <> 'draft' OR authorize_record_publication",
            name="ck_catalogue_media_quick_publish_draft_authority",
        ),
        CheckConstraint(
            "status <> 'published' OR (publication_id IS NOT NULL AND "
            "public_derivative_id IS NOT NULL AND verified_at IS NOT NULL AND "
            "completed_at IS NOT NULL)",
            name="ck_catalogue_media_quick_publish_published_shape",
        ),
        Index(
            "ix_catalogue_media_quick_publish_item_created",
            "catalogue_item_id",
            "created_at",
        ),
        Index(
            "ix_catalogue_media_quick_publish_status_updated",
            "status",
            "updated_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_media_quick_publish_item",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    catalogue_media_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media.id",
            name="fk_catalogue_media_quick_publish_media",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_catalogue_media_quick_publish_owner",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    request_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    authorization_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    rights_declaration_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    upload_identity_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    expected_item_lock_version: Mapped[int] = mapped_column(Integer, nullable=False)
    effective_item_lock_version: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_item_facts_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    expected_selection_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_item_media_selections.id",
            name="fk_catalogue_media_quick_publish_expected_selection",
            ondelete="RESTRICT",
        ),
    )
    expected_selection_media_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media.id",
            name="fk_catalogue_media_quick_publish_expected_media",
            ondelete="RESTRICT",
        ),
    )
    expected_selection_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    expected_publication_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media_item_publications.id",
            name="fk_catalogue_media_quick_publish_expected_publication",
            ondelete="RESTRICT",
        ),
    )
    expected_publication_event_number: Mapped[int | None] = mapped_column(Integer)
    initial_editorial_state: Mapped[str] = mapped_column(String(16), nullable=False)
    authorize_suitability: Mapped[bool] = mapped_column(Boolean, nullable=False)
    authorize_item_publication: Mapped[bool] = mapped_column(Boolean, nullable=False)
    authorize_record_publication: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    current_step: Mapped[str] = mapped_column(String(32), nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(100))
    content_sha256: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    media_review_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    selection_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_item_media_selections.id",
            name="fk_catalogue_media_quick_publish_selection",
            ondelete="RESTRICT",
        ),
    )
    selection_fingerprint: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    decision_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_item_media_decisions.id",
            name="fk_catalogue_media_quick_publish_decision",
            ondelete="RESTRICT",
        ),
    )
    publication_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media_item_publications.id",
            name="fk_catalogue_media_quick_publish_publication",
            ondelete="RESTRICT",
        ),
    )
    public_derivative_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media_derivatives.id",
            name="fk_catalogue_media_quick_publish_derivative",
            ondelete="RESTRICT",
        ),
    )
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CatalogueMediaQuickPublishStep(Base):
    """Append-only result of one narrow Quick Publish orchestration attempt."""

    __tablename__ = "catalogue_media_quick_publish_steps"
    __table_args__ = (
        UniqueConstraint(
            "intent_id",
            "step_name",
            "attempt_number",
            name="uq_catalogue_media_quick_publish_step_attempt",
        ),
        CheckConstraint("attempt_number > 0", name="ck_quick_publish_step_attempt"),
        CheckConstraint(
            "step_name IN ('processing', 'technical_approval', 'selection', 'suitability', "
            "'record_publication', 'image_publication', 'public_verification')",
            name="ck_quick_publish_step_name",
        ),
        CheckConstraint(
            "status IN ('succeeded', 'skipped', 'retryable', 'failed')",
            name="ck_quick_publish_step_status",
        ),
        CheckConstraint(
            "char_length(btrim(outcome_code)) > 0",
            name="ck_quick_publish_step_outcome",
        ),
        Index("ix_quick_publish_steps_intent_created", "intent_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    intent_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media_quick_publish_intents.id",
            name="fk_quick_publish_steps_intent",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    step_name: Mapped[str] = mapped_column(String(32), nullable=False)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    outcome_code: Mapped[str] = mapped_column(String(100), nullable=False)
    domain_resource_type: Mapped[str | None] = mapped_column(String(80))
    domain_resource_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    evidence_json: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class CatalogueMediaBatchPublication(TimestampMixin, Base):
    """Durable exact Owner authorization for a bounded item-publication batch."""

    __tablename__ = "catalogue_media_batch_publications"
    __table_args__ = (
        UniqueConstraint(
            "owner_user_id",
            "idempotency_key",
            name="uq_catalogue_media_batch_publication_owner_key",
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed')",
            name="ck_catalogue_media_batch_publication_status",
        ),
        CheckConstraint(
            "item_count BETWEEN 1 AND 20",
            name="ck_catalogue_media_batch_publication_item_count",
        ),
        CheckConstraint(
            "octet_length(request_fingerprint) = 32",
            name="ck_catalogue_media_batch_publication_request_fp",
        ),
        CheckConstraint(
            "success_count >= 0 AND skipped_count >= 0 AND stale_count >= 0 AND "
            "blocked_count >= 0 AND failed_count >= 0 AND "
            "success_count + skipped_count + stale_count + blocked_count + failed_count "
            "<= item_count",
            name="ck_catalogue_media_batch_publication_counts",
        ),
        CheckConstraint(
            "status <> 'completed' OR "
            "(completed_at IS NOT NULL AND success_count + skipped_count + stale_count + "
            "blocked_count + failed_count = item_count)",
            name="ck_catalogue_media_batch_publication_completed",
        ),
        Index(
            "ix_catalogue_media_batch_publication_owner_created",
            "owner_user_id",
            "created_at",
        ),
        Index(
            "ix_catalogue_media_batch_publication_status_created",
            "status",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_catalogue_media_batch_publication_owner",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    request_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    item_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    success_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stale_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    blocked_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failure_code: Mapped[str | None] = mapped_column(String(100))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CatalogueMediaBatchPublicationItem(TimestampMixin, Base):
    """Durable independent execution and verification result for one batch member."""

    __tablename__ = "catalogue_media_batch_publication_items"
    __table_args__ = (
        UniqueConstraint(
            "batch_id",
            "catalogue_item_id",
            name="uq_catalogue_media_batch_publication_item",
        ),
        UniqueConstraint(
            "batch_id",
            "ordinal",
            name="uq_catalogue_media_batch_publication_ordinal",
        ),
        CheckConstraint(
            "ordinal BETWEEN 1 AND 20",
            name="ck_catalogue_media_batch_publication_item_ordinal",
        ),
        CheckConstraint(
            "execution_state IN ('queued', 'running', 'verifying', 'completed')",
            name="ck_catalogue_media_batch_publication_item_state",
        ),
        CheckConstraint(
            "result IS NULL OR result IN ('success', 'skipped', 'stale', 'blocked', 'failed')",
            name="ck_catalogue_media_batch_publication_item_result",
        ),
        CheckConstraint(
            "intended_result IS NULL OR intended_result IN ('success', 'skipped')",
            name="ck_catalogue_media_batch_publication_item_intended",
        ),
        CheckConstraint(
            "octet_length(expected_publication_fingerprint) = 32",
            name="ck_catalogue_media_batch_publication_item_expected_fp",
        ),
        CheckConstraint(
            "attempt_count >= 0",
            name="ck_catalogue_media_batch_publication_item_attempts",
        ),
        CheckConstraint(
            "(execution_state = 'completed' AND result IS NOT NULL AND completed_at IS NOT NULL) "
            "OR (execution_state <> 'completed' AND result IS NULL AND completed_at IS NULL)",
            name="ck_catalogue_media_batch_publication_item_terminal",
        ),
        CheckConstraint(
            "result <> 'success' OR (publication_id IS NOT NULL AND "
            "public_derivative_id IS NOT NULL AND verified_at IS NOT NULL)",
            name="ck_catalogue_media_batch_publication_item_success",
        ),
        CheckConstraint(
            "result <> 'skipped' OR (public_derivative_id IS NOT NULL AND verified_at IS NOT NULL)",
            name="ck_catalogue_media_batch_publication_item_skipped",
        ),
        Index(
            "ix_catalogue_media_batch_publication_items_batch_ordinal",
            "batch_id",
            "ordinal",
        ),
        Index(
            "ix_catalogue_media_batch_publication_items_state",
            "execution_state",
            "updated_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    batch_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media_batch_publications.id",
            name="fk_catalogue_media_batch_publication_items_batch",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_media_batch_publication_items_item",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_publication_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    execution_state: Mapped[str] = mapped_column(String(16), nullable=False)
    intended_result: Mapped[str | None] = mapped_column(String(16))
    result: Mapped[str | None] = mapped_column(String(16))
    outcome_code: Mapped[str | None] = mapped_column(String(100))
    blockers_json: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    catalogue_media_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media.id",
            name="fk_catalogue_media_batch_publication_items_media",
            ondelete="RESTRICT",
        ),
    )
    publication_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media_item_publications.id",
            name="fk_catalogue_media_batch_publication_items_publication",
            ondelete="RESTRICT",
        ),
    )
    public_derivative_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media_derivatives.id",
            name="fk_catalogue_media_batch_publication_items_derivative",
            ondelete="RESTRICT",
        ),
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CatalogueMediaCohortPublication(TimestampMixin, Base):
    """Owner-authorized complete-cohort publication checkpoint."""

    __tablename__ = "catalogue_media_cohort_publications"
    __table_args__ = (
        CheckConstraint(
            "scope_kind IN ('manufacturer', 'series', 'presentation_group')",
            name="ck_catalogue_media_cohort_publications_scope_kind",
        ),
        CheckConstraint(
            "char_length(btrim(scope_key)) > 0",
            name="ck_catalogue_media_cohort_publications_scope_key",
        ),
        CheckConstraint(
            "char_length(btrim(policy_version)) > 0",
            name="ck_catalogue_media_cohort_publications_policy",
        ),
        CheckConstraint(
            "item_count > 0",
            name="ck_catalogue_media_cohort_publications_item_count",
        ),
        CheckConstraint(
            "octet_length(readiness_fingerprint) = 32",
            name="ck_catalogue_media_cohort_publications_fingerprint",
        ),
        CheckConstraint(
            "(revoked_at IS NULL AND revoked_by_user_id IS NULL AND revocation_reason IS NULL) OR "
            "(revoked_at IS NOT NULL AND revoked_by_user_id IS NOT NULL AND "
            "revocation_reason IS NOT NULL AND char_length(btrim(revocation_reason)) > 0)",
            name="ck_catalogue_media_cohort_publications_revocation_shape",
        ),
        Index(
            "uq_catalogue_media_cohort_publications_active_scope",
            "scope_kind",
            "scope_key",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
        Index(
            "ix_catalogue_media_cohort_publications_scope_history",
            "scope_kind",
            "scope_key",
            "published_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    scope_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    scope_key: Mapped[str] = mapped_column(String(200), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(80), nullable=False)
    item_count: Mapped[int] = mapped_column(Integer, nullable=False)
    readiness_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    published_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_catalogue_media_cohort_publications_publisher",
            ondelete="SET NULL",
        ),
    )
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_catalogue_media_cohort_publications_revoker",
            ondelete="RESTRICT",
        ),
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revocation_reason: Mapped[str | None] = mapped_column(String(1000))


class CatalogueLogo(TimestampMixin, Base):
    """Append-only, rights-documented logo asset for Catalogue navigation."""

    __tablename__ = "catalogue_logos"
    __table_args__ = (
        CheckConstraint(
            "target_kind IN ('manufacturer', 'series', 'manufacturer_group')",
            name="ck_catalogue_logos_target_kind",
        ),
        CheckConstraint(
            "status IN ('awaiting_upload', 'active', 'disabled', 'failed')",
            name="ck_catalogue_logos_status",
        ),
        CheckConstraint(
            "locale_scope IN ('default', 'ru', 'en')",
            name="ck_catalogue_logos_locale_scope",
        ),
        UniqueConstraint("id", "locale_scope", name="uq_catalogue_logos_id_locale_scope"),
        CheckConstraint(
            "rights_basis IN ('own_work', 'generated', 'licensed', 'rights_holder_permission', "
            "'public_domain', 'statutory_exception')",
            name="ck_catalogue_logos_rights_basis",
        ),
        CheckConstraint("char_length(btrim(target_key)) > 0", name="ck_catalogue_logos_target_key"),
        CheckConstraint(
            "content_sha256 IS NULL OR octet_length(content_sha256) = 32",
            name="ck_catalogue_logos_checksum",
        ),
        Index(
            "uq_catalogue_logos_active_target",
            "target_kind",
            "target_key",
            "locale_scope",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index("ix_catalogue_logos_target_history", "target_kind", "target_key", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    target_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    target_key: Mapped[str] = mapped_column(String(200), nullable=False)
    locale_scope: Mapped[str] = mapped_column(
        String(16), nullable=False, default="default", server_default="default"
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    declared_media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    detected_media_type: Mapped[str | None] = mapped_column(String(100))
    quarantine_storage_key: Mapped[str] = mapped_column(String(500), nullable=False, unique=True)
    original_storage_key: Mapped[str | None] = mapped_column(String(500), unique=True)
    display_storage_key: Mapped[str | None] = mapped_column(String(500), unique=True)
    byte_size: Mapped[int | None] = mapped_column(Integer)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    content_sha256: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    rights_basis: Mapped[str] = mapped_column(String(32), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(2048))
    rights_holder: Mapped[str | None] = mapped_column(String(300))
    author: Mapped[str | None] = mapped_column(String(300))
    usage_context: Mapped[str] = mapped_column(Text, nullable=False)
    legal_note: Mapped[str] = mapped_column(Text, nullable=False)
    public_attribution: Mapped[str | None] = mapped_column(String(1000))
    uploaded_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_catalogue_logos_uploader", ondelete="SET NULL"),
    )
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disabled_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_catalogue_logos_disabler", ondelete="SET NULL"),
    )


class CatalogueLogoOperation(TimestampMixin, Base):
    """Durable exact Owner command for one Catalogue-logo activation, disable or exact-scope clear."""

    __tablename__ = "catalogue_logo_operations"
    __table_args__ = (
        UniqueConstraint(
            "owner_user_id",
            "idempotency_key",
            name="uq_catalogue_logo_operations_owner_key",
        ),
        CheckConstraint(
            "operation_kind IN ('activate', 'disable', 'clear')",
            name="ck_catalogue_logo_operations_kind",
        ),
        CheckConstraint(
            "locale_scope IN ('default', 'ru', 'en')",
            name="ck_catalogue_logo_operations_locale_scope",
        ),
        ForeignKeyConstraint(
            ["logo_id", "locale_scope"],
            ["catalogue_logos.id", "catalogue_logos.locale_scope"],
            name="fk_catalogue_logo_operations_locale_logo",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["expected_active_logo_id", "locale_scope"],
            ["catalogue_logos.id", "catalogue_logos.locale_scope"],
            name="fk_catalogue_logo_operations_expected_locale_logo",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('awaiting_upload', 'processing', 'activated', 'succeeded', "
            "'succeeded_preview_unavailable', 'failed', 'stale')",
            name="ck_catalogue_logo_operations_status",
        ),
        CheckConstraint(
            "octet_length(request_fingerprint) = 32",
            name="ck_catalogue_logo_operations_request_fp",
        ),
        CheckConstraint(
            "expected_content_sha256 IS NULL OR octet_length(expected_content_sha256) = 32",
            name="ck_catalogue_logo_operations_expected_checksum",
        ),
        CheckConstraint(
            "(operation_kind = 'activate' AND expected_content_sha256 IS NOT NULL "
            "AND logo_id IS NOT NULL) OR "
            "(operation_kind = 'disable' AND expected_content_sha256 IS NULL "
            "AND logo_id IS NOT NULL) OR "
            "(operation_kind = 'clear' AND expected_content_sha256 IS NULL)",
            name="ck_catalogue_logo_operations_command_shape",
        ),
        CheckConstraint(
            "status NOT IN ('succeeded', 'succeeded_preview_unavailable') OR "
            "completed_at IS NOT NULL",
            name="ck_catalogue_logo_operations_completion",
        ),
        Index(
            "ix_catalogue_logo_operations_target_created",
            "target_kind",
            "target_key",
            "created_at",
        ),
        Index(
            "ix_catalogue_logo_operations_cleared_target",
            "target_kind",
            "target_key",
            "locale_scope",
            postgresql_where=text("operation_kind = 'clear' AND status = 'succeeded'"),
        ),
        Index(
            "ix_catalogue_logo_operations_status_updated",
            "status",
            "updated_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "users.id",
            name="fk_catalogue_logo_operations_owner",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    idempotency_key: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    operation_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    request_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    target_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    target_key: Mapped[str] = mapped_column(String(200), nullable=False)
    locale_scope: Mapped[str] = mapped_column(
        String(16), nullable=False, default="default", server_default="default"
    )
    logo_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_logos.id",
            name="fk_catalogue_logo_operations_logo",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    expected_active_logo_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_logos.id",
            name="fk_catalogue_logo_operations_expected_active",
            ondelete="RESTRICT",
        ),
    )
    expected_clear_operation_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_logo_operations.id",
            name="fk_catalogue_logo_operations_expected_clear",
            ondelete="RESTRICT",
        ),
    )
    expected_content_sha256: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    result_code: Mapped[str | None] = mapped_column(String(100))
    failure_code: Mapped[str | None] = mapped_column(String(100))
    retryable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reconciliation_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    original_storage_key: Mapped[str | None] = mapped_column(String(500))
    display_storage_key: Mapped[str | None] = mapped_column(String(500))
    execution_token: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    processing_lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CataloguePresentationGroup(TimestampMixin, Base):
    """Persistent editorial grouping without rewriting source taxonomy."""

    __tablename__ = "catalogue_presentation_groups"
    __table_args__ = (
        UniqueConstraint("key", name="uq_catalogue_presentation_groups_key"),
        CheckConstraint("char_length(btrim(key)) > 0", name="ck_catalogue_presentation_groups_key"),
        CheckConstraint(
            "editorial_state IN ('draft', 'published', 'archived')",
            name="ck_catalogue_presentation_groups_editorial_state",
        ),
        CheckConstraint("lock_version >= 1", name="ck_catalogue_presentation_groups_lock"),
        CheckConstraint(
            "display_order >= 0", name="ck_catalogue_presentation_groups_display_order"
        ),
        CheckConstraint(
            "navigation_kind IN ('item_cohort','manufacturer_children')",
            name="ck_catalogue_presentation_groups_navigation_kind",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    key: Mapped[str] = mapped_column(String(200), nullable=False)
    display_name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    display_name_ru: Mapped[str] = mapped_column(String(200), nullable=False)
    description_en: Mapped[str | None] = mapped_column(Text)
    description_ru: Mapped[str | None] = mapped_column(Text)
    editorial_state: Mapped[str] = mapped_column(
        String(16), default="draft", server_default=text("'draft'"), nullable=False
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lock_version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    display_order: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    navigation_kind: Mapped[str] = mapped_column(
        String(24), default="item_cohort", server_default=text("'item_cohort'"), nullable=False
    )


class CataloguePresentationGroupManufacturer(Base):
    """Ordered navigation children; never changes a manufacturer's canonical identity."""

    __tablename__ = "catalogue_presentation_group_manufacturers"
    __table_args__ = (
        UniqueConstraint(
            "presentation_group_id",
            "ordinal",
            name="uq_catalogue_presentation_group_manufacturers_order",
        ),
        CheckConstraint("ordinal > 0", name="ck_catalogue_group_manufacturers_ordinal"),
        Index("ix_catalogue_group_manufacturers_maker", "manufacturer_id"),
    )

    presentation_group_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_presentation_groups.id", ondelete="CASCADE"),
        primary_key=True,
    )
    manufacturer_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_manufacturers.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)


class CataloguePresentationGroupItem(Base):
    __tablename__ = "catalogue_presentation_group_items"
    __table_args__ = (
        UniqueConstraint(
            "presentation_group_id", "ordinal", name="uq_catalogue_presentation_group_items_order"
        ),
        CheckConstraint("ordinal > 0", name="ck_catalogue_presentation_group_items_ordinal"),
        Index("ix_catalogue_presentation_group_items_item", "catalogue_item_id"),
    )

    presentation_group_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_presentation_groups.id", ondelete="CASCADE"),
        primary_key=True,
    )
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_items.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)


class CatalogueContentRevision(Base):
    """Immutable membership snapshot for one published Catalogue scope."""

    __tablename__ = "catalogue_content_revisions"
    __table_args__ = (
        UniqueConstraint(
            "scope_kind",
            "scope_key",
            "revision_number",
            name="uq_catalogue_content_revision_number",
        ),
        CheckConstraint(
            "scope_kind IN ('manufacturer', 'series', 'presentation_group')",
            name="ck_catalogue_content_revisions_scope_kind",
        ),
        CheckConstraint(
            "status IN ('preparing', 'published', 'superseded')",
            name="ck_catalogue_content_revisions_status",
        ),
        CheckConstraint("revision_number > 0", name="ck_catalogue_content_revisions_number"),
        CheckConstraint("item_count >= 0", name="ck_catalogue_content_revisions_item_count"),
        CheckConstraint(
            "octet_length(membership_fingerprint) = 32",
            name="ck_catalogue_content_revisions_fingerprint",
        ),
        Index(
            "uq_catalogue_content_revisions_active_scope",
            "scope_kind",
            "scope_key",
            unique=True,
            postgresql_where=text("status = 'published'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    scope_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    scope_key: Mapped[str] = mapped_column(String(200), nullable=False)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    item_count: Mapped[int] = mapped_column(Integer, nullable=False)
    membership_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    published_by_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class CatalogueContentRevisionItem(Base):
    __tablename__ = "catalogue_content_revision_items"
    __table_args__ = (
        UniqueConstraint(
            "revision_id", "ordinal", name="uq_catalogue_content_revision_items_order"
        ),
        CheckConstraint("ordinal > 0", name="ck_catalogue_content_revision_items_ordinal"),
        Index("ix_catalogue_content_revision_items_item", "catalogue_item_id"),
    )

    revision_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_content_revisions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_items.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)


class CatalogueMediaCohortPublicationItem(Base):
    """Immutable item/media membership of an owner-authorized media publication."""

    __tablename__ = "catalogue_media_cohort_publication_items"
    __table_args__ = (
        UniqueConstraint(
            "publication_id", "ordinal", name="uq_catalogue_media_publication_items_order"
        ),
        CheckConstraint("ordinal > 0", name="ck_catalogue_media_publication_items_ordinal"),
        CheckConstraint(
            "octet_length(content_sha256) = 32",
            name="ck_catalogue_media_publication_items_checksum",
        ),
        CheckConstraint(
            "octet_length(selection_fingerprint) = 32",
            name="ck_catalogue_media_publication_items_fingerprint",
        ),
        Index("ix_catalogue_media_publication_items_item", "catalogue_item_id"),
    )

    publication_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_media_cohort_publications.id", ondelete="CASCADE"),
        primary_key=True,
    )
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_items.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    catalogue_media_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("catalogue_media.id", ondelete="RESTRICT"), nullable=False
    )
    decision_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_item_media_decisions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    selection_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("catalogue_item_media_selections.id", ondelete="RESTRICT"),
        nullable=False,
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    content_sha256: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    selection_fingerprint: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)


class CatalogueMediaDerivative(TimestampMixin, Base):
    __tablename__ = "catalogue_media_derivatives"
    __table_args__ = (
        UniqueConstraint("catalogue_media_id", "kind", name="uq_catalogue_media_derivative_kind"),
        UniqueConstraint("storage_key", name="uq_catalogue_media_derivative_key"),
        CheckConstraint(
            "kind IN ('thumbnail', 'gallery', 'detail')",
            name="ck_catalogue_media_derivative_kind",
        ),
        CheckConstraint("byte_size > 0", name="ck_catalogue_media_derivative_byte_size"),
        CheckConstraint("width > 0", name="ck_catalogue_media_derivative_width"),
        CheckConstraint("height > 0", name="ck_catalogue_media_derivative_height"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_media_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media.id", name="fk_catalogue_media_derivative_media", ondelete="CASCADE"
        ),
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)


class CatalogueIllustrationJob(TimestampMixin, Base):
    """One reusable, curated real-vehicle prototype illustration target."""

    __tablename__ = "catalogue_illustration_jobs"
    __table_args__ = (
        UniqueConstraint("prototype_key", name="uq_catalogue_illustration_jobs_key"),
        CheckConstraint(
            "char_length(btrim(prototype_key)) > 0",
            name="ck_catalogue_illustration_jobs_key_nonblank",
        ),
        CheckConstraint(
            "char_length(btrim(canonical_name)) > 0",
            name="ck_catalogue_illustration_jobs_name_nonblank",
        ),
        CheckConstraint(
            "identity_confidence IN ('exact', 'high', 'review_required')",
            name="ck_catalogue_illustration_jobs_confidence",
        ),
        CheckConstraint(
            "target_granularity IN ('exact_modification', 'base_vehicle', 'vehicle_family')",
            name="ck_catalogue_illustration_jobs_granularity",
        ),
        CheckConstraint(
            "status IN ('planned', 'identity_review_required', 'reference_searching', "
            "'no_lawful_reference', 'reference_review_required', 'generation_ready', "
            "'queued', 'generating', 'generated', 'qa_failed', 'retry_queued', "
            "'needs_human_review', 'published', 'rejected', 'superseded')",
            name="ck_catalogue_illustration_jobs_status",
        ),
        CheckConstraint(
            "selected_attempt_number IS NULL OR selected_attempt_number > 0",
            name="ck_catalogue_illustration_jobs_selected_attempt",
        ),
        Index("ix_catalogue_illustration_jobs_status", "status", "prototype_key"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    prototype_key: Mapped[str] = mapped_column(String(160), nullable=False)
    canonical_name: Mapped[str] = mapped_column(String(300), nullable=False)
    normalized_identity: Mapped[str] = mapped_column(String(300), nullable=False)
    identity_confidence: Mapped[str] = mapped_column(String(24), nullable=False)
    target_granularity: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=CatalogueIllustrationStatus.PLANNED, nullable=False
    )
    manifest_version: Mapped[str] = mapped_column(String(100), nullable=False)
    planner_version: Mapped[str] = mapped_column(String(100), nullable=False)
    search_plan_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    discovery_diagnostics_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    generation_packet_json: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    batch_qa_json: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    selected_attempt_number: Mapped[int | None] = mapped_column(Integer)
    unresolved_reason: Mapped[str | None] = mapped_column(String(1000))
    reviewer_user_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("users.id", name="fk_catalogue_illustration_jobs_reviewer", ondelete="SET NULL"),
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_reason: Mapped[str | None] = mapped_column(String(1000))


class CatalogueIllustrationItemPlan(TimestampMixin, Base):
    """Stable planning result connecting a Catalogue release to a prototype target."""

    __tablename__ = "catalogue_illustration_item_plans"
    __table_args__ = (
        UniqueConstraint("catalogue_item_id", name="uq_catalogue_illustration_item_plans_item"),
        CheckConstraint(
            "planning_status IN ('targeted', 'identity_review_required', 'covered', 'superseded')",
            name="ck_catalogue_illustration_item_plans_status",
        ),
        CheckConstraint(
            "coverage_granularity IS NULL OR coverage_granularity IN "
            "('exact_modification', 'base_vehicle', 'vehicle_family')",
            name="ck_catalogue_illustration_item_plans_granularity",
        ),
        CheckConstraint(
            "(planning_status = 'identity_review_required' AND illustration_job_id IS NULL) OR "
            "(planning_status <> 'identity_review_required' AND illustration_job_id IS NOT NULL)",
            name="ck_catalogue_illustration_item_plans_target_shape",
        ),
        Index("ix_catalogue_illustration_item_plans_job", "illustration_job_id"),
        Index("ix_catalogue_illustration_item_plans_status", "planning_status"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_illustration_item_plans_item",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    original_catalogue_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_catalogue_illustration_item_plans_original_item",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    illustration_job_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_illustration_jobs.id",
            name="fk_catalogue_illustration_item_plans_job",
            ondelete="RESTRICT",
        ),
    )
    planning_status: Mapped[str] = mapped_column(String(32), nullable=False)
    coverage_granularity: Mapped[str | None] = mapped_column(String(24))
    source_key: Mapped[str | None] = mapped_column(String(160))
    source_record_key: Mapped[str | None] = mapped_column(String(300))
    planner_version: Mapped[str] = mapped_column(String(100), nullable=False)
    unresolved_reason: Mapped[str | None] = mapped_column(String(1000))


class CatalogueIllustrationReference(TimestampMixin, Base):
    """Verified reference metadata; third-party image bytes are not durable application data."""

    __tablename__ = "catalogue_illustration_references"
    __table_args__ = (
        UniqueConstraint(
            "illustration_job_id",
            "reference_checksum",
            name="uq_catalogue_illustration_references_job_checksum",
        ),
        CheckConstraint("ordinal > 0", name="ck_catalogue_illustration_references_ordinal"),
        CheckConstraint(
            "licence_identifier IN ('public-domain', 'cc0', 'cc-by')",
            name="ck_catalogue_illustration_references_licence",
        ),
        CheckConstraint(
            "reference_granularity IN ('exact_modification', 'base_vehicle', 'vehicle_family')",
            name="ck_catalogue_illustration_references_granularity",
        ),
        CheckConstraint(
            "octet_length(reference_checksum) = 32",
            name="ck_catalogue_illustration_references_checksum",
        ),
        CheckConstraint("width > 0", name="ck_catalogue_illustration_references_width"),
        CheckConstraint("height > 0", name="ck_catalogue_illustration_references_height"),
        Index(
            "ix_catalogue_illustration_references_job_selected",
            "illustration_job_id",
            "selected",
            "ordinal",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    illustration_job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_illustration_jobs.id",
            name="fk_catalogue_illustration_references_job",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    selected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_system: Mapped[str] = mapped_column(String(80), nullable=False)
    source_page_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    original_file_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    retrieval_url: Mapped[str | None] = mapped_column(String(2048))
    creator: Mapped[str] = mapped_column(String(500), nullable=False)
    licence_identifier: Mapped[str] = mapped_column(String(40), nullable=False)
    licence_name: Mapped[str] = mapped_column(String(200), nullable=False)
    licence_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    attribution_text: Mapped[str | None] = mapped_column(String(1000))
    attribution_required: Mapped[bool] = mapped_column(Boolean, nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reference_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    reference_granularity: Mapped[str] = mapped_column(String(24), nullable=False)
    primary_verified: Mapped[bool] = mapped_column(Boolean, nullable=False)
    visual_qa_json: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    selection_reason: Mapped[str | None] = mapped_column(String(1000))


class CatalogueIllustrationAttempt(TimestampMixin, Base):
    """Immutable generation-attempt evidence plus the optional P3.6 media candidate."""

    __tablename__ = "catalogue_illustration_attempts"
    __table_args__ = (
        UniqueConstraint(
            "illustration_job_id",
            "attempt_number",
            name="uq_catalogue_illustration_attempts_number",
        ),
        UniqueConstraint("catalogue_media_id", name="uq_catalogue_illustration_attempts_media"),
        UniqueConstraint("candidate_storage_key", name="uq_catalogue_illustration_attempts_key"),
        CheckConstraint(
            "attempt_number BETWEEN 1 AND 99",
            name="ck_catalogue_illustration_attempts_bounded",
        ),
        CheckConstraint(
            "octet_length(candidate_checksum) = 32",
            name="ck_catalogue_illustration_attempts_checksum",
        ),
        CheckConstraint("byte_size > 0", name="ck_catalogue_illustration_attempts_byte_size"),
        CheckConstraint("width > 0", name="ck_catalogue_illustration_attempts_width"),
        CheckConstraint("height > 0", name="ck_catalogue_illustration_attempts_height"),
        CheckConstraint(
            "qa_recommendation IN ('pass', 'review', 'fail')",
            name="ck_catalogue_illustration_attempts_qa",
        ),
        Index("ix_catalogue_illustration_attempts_job", "illustration_job_id", "attempt_number"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    illustration_job_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_illustration_jobs.id",
            name="fk_catalogue_illustration_attempts_job",
            ondelete="CASCADE",
        ),
        nullable=False,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(String(100), nullable=False)
    model: Mapped[str] = mapped_column(String(160), nullable=False)
    template_version: Mapped[str] = mapped_column(String(100), nullable=False)
    candidate_storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    candidate_checksum: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    correction_instructions_json: Mapped[list[object]] = mapped_column(JSONB, nullable=False)
    candidate_qa_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    qa_recommendation: Mapped[str] = mapped_column(String(16), nullable=False)
    catalogue_media_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_media.id",
            name="fk_catalogue_illustration_attempts_media",
            ondelete="SET NULL",
        ),
    )


class Tag(TimestampMixin, Base):
    __tablename__ = "tags"
    __table_args__ = (
        UniqueConstraint("id", "owner_user_id", name="uq_tags_id_owner"),
        UniqueConstraint("owner_user_id", "normalized_name", name="uq_tags_owner_normalized_name"),
        CheckConstraint("char_length(btrim(name)) > 0", name="ck_tags_name_nonblank"),
        CheckConstraint(
            "char_length(btrim(normalized_name)) > 0", name="ck_tags_normalized_name_nonblank"
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(400), nullable=False)


class CollectionItemTag(Base):
    __tablename__ = "collection_item_tags"
    __table_args__ = (
        ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            name="fk_collection_item_tags_item_owner",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["tag_id", "owner_user_id"],
            ["tags.id", "tags.owner_user_id"],
            name="fk_collection_item_tags_tag_owner",
            ondelete="CASCADE",
        ),
        Index(
            "ix_collection_item_tags_owner_tag_item",
            "owner_user_id",
            "tag_id",
            "collection_item_id",
        ),
    )

    collection_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    tag_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False
    )


class WishlistItem(TimestampMixin, Base):
    __tablename__ = "wishlist_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["fulfilled_collection_item_id", "user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            name="fk_wishlist_fulfilled_collection_item_owner",
            ondelete="SET NULL (fulfilled_collection_item_id)",
        ),
        CheckConstraint("priority IN ('low', 'normal', 'high')", name="ck_wishlist_priority"),
        CheckConstraint("maximum_price IS NULL OR maximum_price >= 0", name="ck_wishlist_price"),
        CheckConstraint(
            "(maximum_price IS NULL) = (currency IS NULL)", name="ck_wishlist_money_pair"
        ),
        CheckConstraint("currency IS NULL OR currency ~ '^[A-Z]{3}$'", name="ck_wishlist_currency"),
        CheckConstraint(
            "fulfilled_collection_item_id IS NULL OR fulfilled_at IS NOT NULL",
            name="ck_wishlist_fulfilled_link",
        ),
        CheckConstraint(
            "fulfilled_at IS NULL OR dismissed_at IS NULL", name="ck_wishlist_single_terminal_state"
        ),
        UniqueConstraint(
            "fulfilled_collection_item_id", name="uq_wishlist_fulfilled_collection_item"
        ),
        Index("ix_wishlist_owner_state", "user_id", "fulfilled_at", "dismissed_at", "deleted_at"),
        Index("ix_wishlist_owner_priority", "user_id", "priority", "created_at"),
        Index("ix_wishlist_items_catalogue_item", "catalogue_item_id"),
        Index(
            "uq_wishlist_items_active_catalogue_item",
            "user_id",
            "catalogue_item_id",
            unique=True,
            postgresql_where=text(
                "catalogue_item_id IS NOT NULL AND fulfilled_at IS NULL "
                "AND dismissed_at IS NULL AND deleted_at IS NULL"
            ),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    manufacturer: Mapped[str | None] = mapped_column(String(160))
    model_number: Mapped[str | None] = mapped_column(String(100))
    article_number: Mapped[str | None] = mapped_column(String(100))
    series: Mapped[str | None] = mapped_column(String(160))
    scale: Mapped[str | None] = mapped_column(String(32))
    desired_variant: Mapped[str | None] = mapped_column(String(500))
    desired_condition: Mapped[str | None] = mapped_column(String(100))
    maximum_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    currency: Mapped[str | None] = mapped_column(String(3))
    priority: Mapped[str] = mapped_column(
        String(16), default=WishlistPriority.NORMAL, nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text)
    target_collection_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("collections.id", ondelete="SET NULL")
    )
    catalogue_item_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey(
            "catalogue_items.id",
            name="fk_wishlist_items_catalogue_item",
            ondelete="RESTRICT",
        ),
    )
    fulfilled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fulfilled_collection_item_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    dismissed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Acquisition(TimestampMixin, Base):
    __tablename__ = "acquisitions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "acquisition_type IN ('purchase', 'gift', 'exchange', 'inheritance', 'other')",
            name="ck_acquisitions_type",
        ),
        CheckConstraint(
            "date_precision IS NULL OR date_precision IN "
            "('exact_day', 'month', 'year', 'range', 'approximate', 'unknown')",
            name="ck_acquisitions_date_precision",
        ),
        CheckConstraint(
            "date_end IS NULL OR date_start IS NULL OR date_end >= date_start",
            name="ck_acquisitions_date_bounds",
        ),
        CheckConstraint(
            _historical_date_shape("date", optional=True),
            name="ck_acquisitions_date_shape",
        ),
        CheckConstraint("price IS NULL OR price >= 0", name="ck_acquisitions_price"),
        CheckConstraint("(price IS NULL) = (currency IS NULL)", name="ck_acquisitions_money_pair"),
        CheckConstraint(
            "currency IS NULL OR currency ~ '^[A-Z]{3}$'", name="ck_acquisitions_currency"
        ),
        Index(
            "ix_acquisitions_owner_date",
            "owner_user_id",
            "date_precision",
            "date_start",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    collection_item_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), unique=True, nullable=False
    )
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    acquisition_type: Mapped[str] = mapped_column(String(20), nullable=False)
    date_start: Mapped[date | None] = mapped_column(Date)
    date_end: Mapped[date | None] = mapped_column(Date)
    date_precision: Mapped[str | None] = mapped_column(String(20))
    date_display_text: Mapped[str | None] = mapped_column(String(160))
    seller_name: Mapped[str | None] = mapped_column(String(200))
    source: Mapped[str | None] = mapped_column(String(300))
    price: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    currency: Mapped[str | None] = mapped_column(String(3))
    notes: Mapped[str | None] = mapped_column(Text)


class PackagingRecord(TimestampMixin, Base):
    __tablename__ = "packaging_records"
    __table_args__ = (
        ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("presence IN ('present', 'none', 'unknown')", name="ck_packaging_presence"),
        CheckConstraint("kind IN ('original', 'replacement', 'unknown')", name="ck_packaging_kind"),
        CheckConstraint(
            "condition IN ('normal', 'damaged', 'unknown')", name="ck_packaging_condition"
        ),
        CheckConstraint(
            "presence = 'present' OR (kind = 'unknown' AND condition = 'unknown')",
            name="ck_packaging_dimensions",
        ),
        CheckConstraint(
            "acquired_precision IS NULL OR acquired_precision IN "
            "('exact_day', 'month', 'year', 'range', 'approximate', 'unknown')",
            name="ck_packaging_date_precision",
        ),
        CheckConstraint(
            "acquired_end IS NULL OR acquired_start IS NULL OR acquired_end >= acquired_start",
            name="ck_packaging_date_bounds",
        ),
        CheckConstraint(
            _historical_date_shape("acquired", optional=True),
            name="ck_packaging_acquired_shape",
        ),
        CheckConstraint(
            "acquisition_price IS NULL OR acquisition_price >= 0", name="ck_packaging_price"
        ),
        CheckConstraint(
            "(acquisition_price IS NULL) = (currency IS NULL)", name="ck_packaging_money_pair"
        ),
        CheckConstraint(
            "currency IS NULL OR currency ~ '^[A-Z]{3}$'", name="ck_packaging_currency"
        ),
        CheckConstraint(
            "(voided_at IS NULL AND void_reason IS NULL) OR "
            "(voided_at IS NOT NULL AND void_reason IS NOT NULL)",
            name="ck_packaging_void_state",
        ),
        Index(
            "ix_packaging_item_current",
            "collection_item_id",
            "acquired_end",
            "acquired_start",
            "created_at",
            postgresql_where=text("voided_at IS NULL"),
        ),
        Index(
            "ix_packaging_owner_item_history",
            "owner_user_id",
            "collection_item_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    collection_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    presence: Mapped[str] = mapped_column(String(20), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    condition: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    acquired_start: Mapped[date | None] = mapped_column(Date)
    acquired_end: Mapped[date | None] = mapped_column(Date)
    acquired_precision: Mapped[str | None] = mapped_column(String(20))
    acquired_display_text: Mapped[str | None] = mapped_column(String(160))
    seller_name: Mapped[str | None] = mapped_column(String(200))
    source: Mapped[str | None] = mapped_column(String(300))
    acquisition_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    currency: Mapped[str | None] = mapped_column(String(3))
    notes: Mapped[str | None] = mapped_column(Text)
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    void_reason: Mapped[str | None] = mapped_column(String(500))


class ItemCharacteristicValue(TimestampMixin, Base):
    __tablename__ = "item_characteristic_values"
    __table_args__ = (
        UniqueConstraint(
            "collection_item_id", "definition_id", name="uq_item_characteristic_value"
        ),
        ForeignKeyConstraint(
            ["collection_item_id", "collection_id"],
            ["collection_items.id", "collection_items.collection_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["definition_id", "collection_id"],
            ["characteristic_definitions.id", "characteristic_definitions.collection_id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    collection_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    definition_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    collection_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    value_json: Mapped[object] = mapped_column(JSONB, nullable=False)


class Valuation(Base):
    __tablename__ = "valuations"
    __table_args__ = (
        UniqueConstraint("id", "collection_item_id", name="uq_valuations_id_item"),
        UniqueConstraint("supersedes_valuation_id", name="uq_valuations_one_superseder"),
        ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["supersedes_valuation_id", "collection_item_id"],
            ["valuations.id", "valuations.collection_item_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("amount >= 0", name="ck_valuations_amount"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="ck_valuations_currency"),
        CheckConstraint(
            "valued_precision IN ('exact_day', 'month', 'year', 'range', 'approximate', 'unknown')",
            name="ck_valuations_date_precision",
        ),
        CheckConstraint(
            "valued_end IS NULL OR valued_start IS NULL OR valued_end >= valued_start",
            name="ck_valuations_date_bounds",
        ),
        CheckConstraint(
            _historical_date_shape("valued", optional=False),
            name="ck_valuations_valued_shape",
        ),
        CheckConstraint(
            "(voided_at IS NULL AND void_reason IS NULL) OR "
            "(voided_at IS NOT NULL AND void_reason IS NOT NULL)",
            name="ck_valuations_void_state",
        ),
        Index(
            "ix_valuations_item_current",
            "collection_item_id",
            "currency",
            "valued_end",
            "valued_start",
            "created_at",
        ),
        Index(
            "ix_valuations_owner_history",
            "owner_user_id",
            "currency",
            "valued_precision",
            "valued_start",
            "created_at",
            postgresql_where=text("voided_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    collection_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    valued_start: Mapped[date | None] = mapped_column(Date)
    valued_end: Mapped[date | None] = mapped_column(Date)
    valued_precision: Mapped[str] = mapped_column(String(20), nullable=False)
    valued_display_text: Mapped[str | None] = mapped_column(String(160))
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    source: Mapped[str | None] = mapped_column(String(300))
    notes: Mapped[str | None] = mapped_column(Text)
    supersedes_valuation_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    void_reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )


class Disposition(TimestampMixin, Base):
    __tablename__ = "dispositions"
    __table_args__ = (
        UniqueConstraint("id", "collection_item_id", name="uq_dispositions_id_item"),
        ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["correction_of_id", "collection_item_id"],
            ["dispositions.id", "dispositions.collection_item_id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "kind IN ('sale', 'exchange', 'gift', 'lost', 'disposed', 'other')",
            name="ck_dispositions_kind",
        ),
        CheckConstraint(
            "prior_holding_role IN ('collection', 'duplicate')",
            name="ck_dispositions_prior_holding_role",
        ),
        CheckConstraint(
            "occurred_precision IN "
            "('exact_day', 'month', 'year', 'range', 'approximate', 'unknown')",
            name="ck_dispositions_date_precision",
        ),
        CheckConstraint(
            "occurred_end IS NULL OR occurred_start IS NULL OR occurred_end >= occurred_start",
            name="ck_dispositions_date_bounds",
        ),
        CheckConstraint(
            _historical_date_shape("occurred", optional=False),
            name="ck_dispositions_occurred_shape",
        ),
        CheckConstraint("amount IS NULL OR amount >= 0", name="ck_dispositions_amount"),
        CheckConstraint("(amount IS NULL) = (currency IS NULL)", name="ck_dispositions_money_pair"),
        CheckConstraint(
            "currency IS NULL OR currency ~ '^[A-Z]{3}$'", name="ck_dispositions_currency"
        ),
        CheckConstraint("kind = 'sale' OR amount IS NULL", name="ck_dispositions_sale_money_only"),
        CheckConstraint(
            "(voided_at IS NULL AND void_reason IS NULL) OR "
            "(voided_at IS NOT NULL AND void_reason IS NOT NULL)",
            name="ck_dispositions_void_state",
        ),
        Index(
            "uq_dispositions_one_active_item",
            "collection_item_id",
            unique=True,
            postgresql_where=text("voided_at IS NULL"),
        ),
        Index("ix_dispositions_item_date", "collection_item_id", "occurred_start", "created_at"),
        Index(
            "ix_dispositions_owner_history",
            "owner_user_id",
            "kind",
            "occurred_precision",
            "occurred_start",
            postgresql_where=text("voided_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    collection_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    occurred_start: Mapped[date | None] = mapped_column(Date)
    occurred_end: Mapped[date | None] = mapped_column(Date)
    occurred_precision: Mapped[str] = mapped_column(String(20), nullable=False)
    occurred_display_text: Mapped[str | None] = mapped_column(String(160))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 4))
    currency: Mapped[str | None] = mapped_column(String(3))
    counterparty: Mapped[str | None] = mapped_column(String(300))
    channel: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)
    prior_holding_role: Mapped[str] = mapped_column(String(20), nullable=False)
    correction_of_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    void_reason: Mapped[str | None] = mapped_column(String(500))


class CustomEvent(TimestampMixin, Base):
    __tablename__ = "custom_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "event_type IN "
            "('restoration', 'repair', 'defect', 'replaced_part', 'provenance', 'note', 'other')",
            name="ck_custom_events_type",
        ),
        CheckConstraint(
            "occurred_precision IN "
            "('exact_day', 'month', 'year', 'range', 'approximate', 'unknown')",
            name="ck_custom_events_date_precision",
        ),
        CheckConstraint(
            "occurred_end IS NULL OR occurred_start IS NULL OR occurred_end >= occurred_start",
            name="ck_custom_events_date_bounds",
        ),
        CheckConstraint(
            _historical_date_shape("occurred", optional=False),
            name="ck_custom_events_occurred_shape",
        ),
        Index("ix_custom_events_item_date", "collection_item_id", "occurred_start", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    collection_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    occurred_start: Mapped[date | None] = mapped_column(Date)
    occurred_end: Mapped[date | None] = mapped_column(Date)
    occurred_precision: Mapped[str] = mapped_column(String(20), nullable=False)
    occurred_display_text: Mapped[str | None] = mapped_column(String(160))
    title: Mapped[str | None] = mapped_column(String(240))
    notes: Mapped[str | None] = mapped_column(Text)
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Media(PhotoFrameMixin, TimestampMixin, Base):
    __tablename__ = "media"
    __table_args__ = (
        UniqueConstraint("id", "owner_user_id", name="uq_media_id_owner"),
        UniqueConstraint("id", "collection_item_id", "owner_user_id", name="uq_media_item_owner"),
        UniqueConstraint("quarantine_storage_key", name="uq_media_quarantine_storage_key"),
        UniqueConstraint("original_storage_key", name="uq_media_original_storage_key"),
        ForeignKeyConstraint(
            ["collection_item_id", "owner_user_id"],
            ["collection_items.id", "collection_items.owner_user_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "processing_status IN "
            "('awaiting_upload', 'quarantined', 'processing', 'ready', 'failed')",
            name="ck_media_processing_status",
        ),
        CheckConstraint(
            "photo_type IS NULL OR photo_type IN "
            "('general', 'front', 'rear', 'side', 'bottom', 'interior', "
            "'packaging', 'marking', 'defect', 'other')",
            name="ck_media_photo_type",
        ),
        CheckConstraint(FRAME_CONSTRAINT, name="ck_media_frame"),
        CheckConstraint("sort_order >= 0", name="ck_media_sort_order"),
        CheckConstraint("byte_size IS NULL OR byte_size >= 0", name="ck_media_byte_size"),
        CheckConstraint("width IS NULL OR width > 0", name="ck_media_width"),
        CheckConstraint("height IS NULL OR height > 0", name="ck_media_height"),
        CheckConstraint(
            "processing_status <> 'ready' OR "
            "(original_storage_key IS NOT NULL AND detected_media_type IS NOT NULL "
            "AND byte_size IS NOT NULL AND width IS NOT NULL AND height IS NOT NULL)",
            name="ck_media_ready_metadata",
        ),
        CheckConstraint(
            "NOT is_primary OR (processing_status = 'ready' AND deleted_at IS NULL)",
            name="ck_media_primary_ready_active",
        ),
        Index(
            "uq_media_one_active_primary_item",
            "collection_item_id",
            unique=True,
            postgresql_where=text("is_primary AND deleted_at IS NULL"),
        ),
        Index(
            "ix_media_item_active_order",
            "collection_item_id",
            "deleted_at",
            "sort_order",
            "created_at",
        ),
        Index("ix_media_stale_upload", "processing_status", "upload_expires_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    collection_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    quarantine_storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    original_storage_key: Mapped[str | None] = mapped_column(String(500))
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    declared_media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    detected_media_type: Mapped[str | None] = mapped_column(String(100))
    byte_size: Mapped[int | None] = mapped_column(Integer)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    processing_status: Mapped[str] = mapped_column(
        String(24), default=MediaStatus.AWAITING_UPLOAD, nullable=False
    )
    error_code: Mapped[str | None] = mapped_column(String(80))
    photo_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    upload_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    objects_deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MediaReplacement(PhotoFrameMixin, Base):
    """Quarantined candidate for one occupied photo slot. Never a gallery entry."""

    __tablename__ = "media_replacements"
    __table_args__ = (
        ForeignKeyConstraint(
            ["target_id", "collection_item_id", "owner_user_id"],
            ["media.id", "media.collection_item_id", "media.owner_user_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("target_id", name="uq_media_replacement_target"),
        CheckConstraint(FRAME_CONSTRAINT, name="ck_media_replacements_frame"),
    )
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    target_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    collection_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    original_filename: Mapped[str] = mapped_column(String(255))
    declared_media_type: Mapped[str] = mapped_column(String(100))
    upload_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    processing_status: Mapped[str] = mapped_column(String(24))
    error_code: Mapped[str | None] = mapped_column(String(80))
    byte_size: Mapped[int | None] = mapped_column(Integer)

    @property
    def quarantine_storage_key(self) -> str:
        return f"quarantine/{self.owner_user_id}/{self.id}/upload"


class PublicShowcasePhoto(Base):
    """Owner opt-in to show one processed photo in the item's current collection."""

    __tablename__ = "public_showcase_photos"
    __table_args__ = (
        ForeignKeyConstraint(
            ["collection_item_id", "collection_id"],
            ["collection_items.id", "collection_items.collection_id"],
            name="fk_public_showcase_photos_item_context",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            name="fk_public_showcase_photos_collection_owner",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["media_id", "collection_item_id", "owner_user_id"],
            ["media.id", "media.collection_item_id", "media.owner_user_id"],
            name="fk_public_showcase_photos_media_context",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "collection_item_id", "media_id", name="uq_public_showcase_photos_item_media"
        ),
        Index(
            "uq_public_showcase_photos_cover",
            "collection_item_id",
            unique=True,
            postgresql_where=text("is_cover"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    collection_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    collection_item_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    media_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    is_cover: Mapped[bool] = mapped_column(Boolean, nullable=False)


class MediaDerivative(TimestampMixin, Base):
    __tablename__ = "media_derivatives"
    __table_args__ = (
        UniqueConstraint("media_id", "kind", name="uq_media_derivatives_media_kind"),
        UniqueConstraint("storage_key", name="uq_media_derivatives_storage_key"),
        CheckConstraint(
            "kind IN ('thumbnail', 'gallery', 'detail')", name="ck_media_derivatives_kind"
        ),
        CheckConstraint("byte_size >= 0", name="ck_media_derivatives_byte_size"),
        CheckConstraint("width > 0", name="ck_media_derivatives_width"),
        CheckConstraint("height > 0", name="ck_media_derivatives_height"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    media_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("media.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)


class ImportJob(TimestampMixin, Base):
    __tablename__ = "import_jobs"
    __table_args__ = (
        UniqueConstraint("id", "owner_user_id", name="uq_import_jobs_id_owner"),
        UniqueConstraint("source_storage_key", name="uq_import_jobs_source_storage_key"),
        ForeignKeyConstraint(
            ["target_collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            name="fk_import_jobs_collection_owner",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "status IN ('awaiting_upload', 'uploaded', 'parsing', 'mapping_required', "
            "'previewing', 'ready_to_apply', 'applying', 'completed', 'failed', 'expired')",
            name="ck_import_jobs_status",
        ),
        CheckConstraint("source_byte_size IS NULL OR source_byte_size > 0", name="ck_import_size"),
        CheckConstraint("header_row IS NULL OR header_row > 0", name="ck_import_header_row"),
        CheckConstraint("mapping_revision >= 0", name="ck_import_mapping_revision"),
        Index("ix_import_jobs_owner_created", "owner_user_id", "created_at"),
        Index("ix_import_jobs_target_collection", "target_collection_id"),
        Index("ix_import_jobs_expiry", "source_expires_at", "status"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    target_collection_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=ImportStatus.AWAITING_UPLOAD, nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    source_storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    source_sha256: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    source_byte_size: Mapped[int | None] = mapped_column(Integer)
    sheet_metadata_json: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    selected_sheet: Mapped[str | None] = mapped_column(String(255))
    header_row: Mapped[int | None] = mapped_column(Integer)
    mapping_json: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    mapping_revision: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    approved_snapshot_hash: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    result_summary_json: Mapped[dict[str, object]] = mapped_column(
        JSONB, default=dict, nullable=False
    )
    error_code: Mapped[str | None] = mapped_column(String(100))
    source_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ImportRow(TimestampMixin, Base):
    __tablename__ = "import_rows"
    __table_args__ = (
        ForeignKeyConstraint(
            ["import_job_id", "owner_user_id"],
            ["import_jobs.id", "import_jobs.owner_user_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "import_job_id",
            "mapping_revision",
            "source_row_number",
            name="uq_import_rows_revision_row",
        ),
        CheckConstraint("mapping_revision > 0", name="ck_import_rows_mapping_revision"),
        CheckConstraint("source_row_number > 0", name="ck_import_rows_source_row"),
        CheckConstraint(
            "status IN ('ready', 'warning', 'error', 'skipped')",
            name="ck_import_rows_status",
        ),
        Index("ix_import_rows_job_revision", "import_job_id", "mapping_revision"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    import_job_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    owner_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    mapping_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    source_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    normalized_json: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    issues_json: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, default=list, nullable=False
    )


class ExportJob(TimestampMixin, Base):
    __tablename__ = "export_jobs"
    __table_args__ = (
        UniqueConstraint("id", "owner_user_id", name="uq_export_jobs_id_owner"),
        UniqueConstraint("storage_key", name="uq_export_jobs_storage_key"),
        ForeignKeyConstraint(
            ["collection_id", "owner_user_id"],
            ["collections.id", "collections.owner_user_id"],
            name="fk_export_jobs_collection_owner",
            ondelete="CASCADE",
        ),
        CheckConstraint("scope IN ('all', 'collection')", name="ck_export_jobs_scope"),
        CheckConstraint(
            "output_kind IN ('portable_backup', 'readable_xlsx', 'account_data')",
            name="ck_export_jobs_output_kind",
        ),
        CheckConstraint("locale IN ('en', 'ru')", name="ck_export_jobs_locale"),
        CheckConstraint(
            "(scope = 'all' AND collection_id IS NULL) OR "
            "(scope = 'collection' AND collection_id IS NOT NULL)",
            name="ck_export_jobs_scope_collection",
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'ready', 'failed', 'expired')",
            name="ck_export_jobs_status",
        ),
        CheckConstraint("byte_size IS NULL OR byte_size > 0", name="ck_export_jobs_size"),
        Index("ix_export_jobs_owner_created", "owner_user_id", "created_at"),
        Index("ix_export_jobs_collection", "collection_id"),
        Index("ix_export_jobs_expiry", "expires_at", "status"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    scope: Mapped[str] = mapped_column(String(16), nullable=False)
    output_kind: Mapped[str] = mapped_column(String(24), default="portable_backup", nullable=False)
    locale: Mapped[str] = mapped_column(String(2), default="en", nullable=False)
    collection_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    status: Mapped[str] = mapped_column(String(16), default=ExportStatus.QUEUED, nullable=False)
    snapshot_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    storage_key: Mapped[str | None] = mapped_column(String(500))
    byte_size: Mapped[int | None] = mapped_column(BigInteger)
    sha256: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    manifest_json: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    warnings_json: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, default=list, nullable=False
    )
    error_code: Mapped[str | None] = mapped_column(String(100))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PortableRestoreJob(TimestampMixin, Base):
    __tablename__ = "portable_restore_jobs"
    __table_args__ = (
        UniqueConstraint("id", "owner_user_id", name="uq_portable_restore_jobs_id_owner"),
        UniqueConstraint("source_storage_key", name="uq_portable_restore_jobs_source_key"),
        CheckConstraint(
            "status IN ('awaiting_upload', 'uploaded', 'inspecting', 'ready_to_apply', "
            "'applying', 'completed', 'failed', 'expired')",
            name="ck_portable_restore_jobs_status",
        ),
        CheckConstraint(
            "source_byte_size IS NULL OR source_byte_size > 0",
            name="ck_portable_restore_jobs_size",
        ),
        Index("ix_portable_restore_jobs_owner_created", "owner_user_id", "created_at"),
        Index("ix_portable_restore_jobs_expiry", "source_expires_at", "status"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(24), default=RestoreStatus.AWAITING_UPLOAD, nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    source_storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    source_sha256: Mapped[bytes | None] = mapped_column(LargeBinary(32))
    source_byte_size: Mapped[int | None] = mapped_column(BigInteger)
    preview_json: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    result_json: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    requested_collection_name: Mapped[str | None] = mapped_column(String(200))
    error_code: Mapped[str | None] = mapped_column(String(100))
    source_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Session(Base):
    __tablename__ = "sessions"
    __table_args__ = (Index("ix_sessions_active_user", "user_id", "revoked_at"),)

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True, nullable=False)
    csrf_hash: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    idle_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    absolute_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EmailVerificationToken(Base):
    __tablename__ = "email_verification_tokens"
    __table_args__ = (
        Index("ix_email_verification_tokens_user", "user_id", "created_at"),
        Index(
            "uq_email_verification_tokens_one_live_user",
            "user_id",
            unique=True,
            postgresql_where=text("used_at IS NULL AND invalidated_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    __table_args__ = (
        Index("ix_password_reset_tokens_user", "user_id", "created_at"),
        Index(
            "uq_password_reset_tokens_one_live_user",
            "user_id",
            unique=True,
            postgresql_where=text("used_at IS NULL AND invalidated_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class BackgroundJob(TimestampMixin, Base):
    __tablename__ = "background_jobs"
    __table_args__ = (
        UniqueConstraint("kind", "idempotency_key", name="uq_background_job_intent"),
        CheckConstraint(
            "status IN ('queued', 'running', 'retry_wait', 'succeeded', 'dead')",
            name="ck_background_jobs_status",
        ),
        CheckConstraint(
            "(kind IN ('r7_exact_cleanup', 'r7_exact_rollback') "
            "AND payload_encrypted IS NULL AND r7_authority_payload IS NOT NULL) OR "
            "(kind NOT IN ('r7_exact_cleanup', 'r7_exact_rollback') "
            "AND r7_authority_payload IS NULL)",
            name="ck_background_jobs_r7_authority_payload",
        ),
        Index("ix_background_jobs_due", "status", "run_after", "created_at", "id"),
        Index("ix_background_jobs_lease", "lease_expires_at"),
        Index("ix_background_jobs_status_completed", "status", "completed_at"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    kind: Mapped[str] = mapped_column(String(80), nullable=False)
    payload_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary)
    r7_authority_payload: Mapped[dict[str, object] | None] = mapped_column(JSONB)
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=JobStatus.QUEUED, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    lease_owner: Mapped[str | None] = mapped_column(String(120))
    lease_token: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_attempted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    provider_message_id: Mapped[str | None] = mapped_column(String(255))
    last_error_summary: Mapped[str | None] = mapped_column(String(500))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WorkerInstance(Base):
    """Durable process heartbeat used for internal worker operations."""

    __tablename__ = "worker_instances"
    __table_args__ = (
        CheckConstraint(
            "state IN ('running', 'draining', 'stopped')",
            name="ck_worker_instances_state",
        ),
        Index("ix_worker_instances_state_heartbeat", "state", "last_heartbeat_at"),
    )

    worker_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_heartbeat_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    state: Mapped[str] = mapped_column(String(20), nullable=False)
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_target", "target_user_id", "created_at"),
        Index(
            "ix_audit_events_resource_created",
            "resource_type",
            "resource_id",
            "created_at",
            "id",
        ),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    actor_user_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    target_user_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True))
    request_id: Mapped[str | None] = mapped_column(String(100))
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")
    )


class AuthRateLimit(Base):
    __tablename__ = "auth_rate_limits"
    __table_args__ = (UniqueConstraint("scope", "key_hash", name="uq_auth_rate_limit_key"),)

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    scope: Mapped[str] = mapped_column(String(50), nullable=False)
    key_hash: Mapped[bytes] = mapped_column(LargeBinary(32), nullable=False)
    window_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False)


# Import the complementary R7 mappings after all existing downstream tables are registered.  This
# keeps the historical model module stable while ensuring Alembic and application metadata include
# the provider-neutral controlled-media-recovery foundation.
from scale_model_collection import r7_models as _r7_models  # noqa: E402, F401
