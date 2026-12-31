"""FastAPI application factory."""

from collections.abc import AsyncIterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from scale_model_collection.api.account import router as account_router
from scale_model_collection.api.account_settings import router as account_settings_router
from scale_model_collection.api.analytics import router as analytics_router
from scale_model_collection.api.auth import router as auth_router
from scale_model_collection.api.catalogue import router as catalogue_router
from scale_model_collection.api.catalogue_authoring import router as catalogue_authoring_router
from scale_model_collection.api.catalogue_batch_publication import (
    router as catalogue_batch_publication_router,
)
from scale_model_collection.api.catalogue_contributions import (
    contributor_router as catalogue_contributor_router,
)
from scale_model_collection.api.catalogue_contributions import (
    reviewer_router as catalogue_reviewer_router,
)
from scale_model_collection.api.catalogue_executions import router as catalogue_executions_router
from scale_model_collection.api.catalogue_exports import router as catalogue_exports_router
from scale_model_collection.api.catalogue_group_authoring import (
    router as catalogue_group_authoring_router,
)
from scale_model_collection.api.catalogue_illustration_review import (
    router as catalogue_illustration_review_router,
)
from scale_model_collection.api.catalogue_logos import router as catalogue_logos_router
from scale_model_collection.api.catalogue_matching import router as catalogue_matching_router
from scale_model_collection.api.catalogue_media import (
    collector_router as catalogue_media_collector_router,
)
from scale_model_collection.api.catalogue_media import (
    reviewer_router as catalogue_media_reviewer_router,
)
from scale_model_collection.api.catalogue_media_audit import router as catalogue_media_audit_router
from scale_model_collection.api.catalogue_merges import router as catalogue_merges_router
from scale_model_collection.api.catalogue_quick_publish import (
    router as catalogue_quick_publish_router,
)
from scale_model_collection.api.catalogue_timeline import router as catalogue_timeline_router
from scale_model_collection.api.closed_alpha_auth import (
    require_alpha_participant,
    require_community_profile,
)
from scale_model_collection.api.collections import router as collections_router
from scale_model_collection.api.collector_directory import router as collector_directory_router
from scale_model_collection.api.comments import comment_router
from scale_model_collection.api.comments import item_router as comments_item_router
from scale_model_collection.api.community_abuse import router as community_abuse_router
from scale_model_collection.api.community_feeds import router as community_feeds_router
from scale_model_collection.api.community_interactions import (
    router as community_interactions_router,
)
from scale_model_collection.api.community_moderation import router as community_moderation_router
from scale_model_collection.api.community_posts import author_router as community_author_router
from scale_model_collection.api.community_posts import router as community_posts_router
from scale_model_collection.api.direct_messaging import (
    conversation_router as direct_conversation_router,
)
from scale_model_collection.api.direct_messaging import message_router as direct_message_router
from scale_model_collection.api.direct_messaging import moderation_router as dm_moderation_router
from scale_model_collection.api.direct_messaging import (
    report_state_router as dm_report_state_router,
)
from scale_model_collection.api.discussion_reports import comment_router as reports_comment_router
from scale_model_collection.api.discussion_reports import state_router as reports_state_router
from scale_model_collection.api.exchange_offers import router as exchange_offers_router
from scale_model_collection.api.feed import router as feed_router
from scale_model_collection.api.follows import router as follows_router
from scale_model_collection.api.health import router as health_router
from scale_model_collection.api.history import router as history_router
from scale_model_collection.api.legal import router as legal_router
from scale_model_collection.api.media import router as media_router
from scale_model_collection.api.moderation import router as moderation_router
from scale_model_collection.api.moderation_appeals import router as appeal_router
from scale_model_collection.api.native_sync import router as native_sync_router
from scale_model_collection.api.notification_preferences import (
    router as notification_preferences_router,
)
from scale_model_collection.api.notifications import router as notifications_router
from scale_model_collection.api.owner_admin import router as owner_admin_router
from scale_model_collection.api.privacy import router as privacy_router
from scale_model_collection.api.public_collection_views import (
    router as public_collection_views_router,
)
from scale_model_collection.api.public_exchange import (
    catalogue_router as public_exchange_catalogue_router,
)
from scale_model_collection.api.public_exchange import (
    public_router as public_exchange_public_router,
)
from scale_model_collection.api.public_profiles import owner_router as public_profile_owner_router
from scale_model_collection.api.public_profiles import public_router as public_profile_public_router
from scale_model_collection.api.r7_recovery import router as r7_recovery_router
from scale_model_collection.api.r7_review import router as r7_review_router
from scale_model_collection.api.reactions import router as reactions_router
from scale_model_collection.api.runtime_capabilities import router as runtime_capabilities_router
from scale_model_collection.api.saved_content import router as saved_content_router
from scale_model_collection.api.seo import SitemapCache
from scale_model_collection.api.seo import router as seo_router
from scale_model_collection.api.share_links import owner_router as share_links_owner_router
from scale_model_collection.api.share_links import public_router as share_links_public_router
from scale_model_collection.api.tags import router as tags_router
from scale_model_collection.api.transfers import router as transfers_router
from scale_model_collection.api.wishlist import router as wishlist_router
from scale_model_collection.catalogue_renditions import load_renditions
from scale_model_collection.config import RuntimeEnvironment, Settings, get_settings
from scale_model_collection.database import Database, DatabaseHealth
from scale_model_collection.feature_gate import (
    require_community_network_enabled,
    require_messaging_exchange_enabled,
)
from scale_model_collection.logging import configure_logging
from scale_model_collection.privacy_quarantine import PrivacyQuarantineMiddleware
from scale_model_collection.request_id import RequestIdMiddleware
from scale_model_collection.schema import supported_schema_revision
from scale_model_collection.storage import ObjectStorage, S3ObjectStorage, build_object_storage


def create_app(
    settings: Settings | None = None,
    database: DatabaseHealth | None = None,
    storage: ObjectStorage | None = None,
) -> FastAPI:
    """Build an application from explicit or environment-loaded dependencies."""

    resolved_settings = settings or get_settings()
    resolved_database = database or Database(
        resolved_settings.database_url.get_secret_value(),
        pool_size=resolved_settings.db_pool_size or 5,
        max_overflow=resolved_settings.db_max_overflow
        if resolved_settings.db_max_overflow is not None
        else 5,
        pool_timeout=resolved_settings.db_pool_timeout_seconds,
    )
    resolved_storage = storage or build_object_storage(resolved_settings)
    logger = configure_logging(
        level=resolved_settings.log_level,
        use_json=bool(resolved_settings.log_json),
    )

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        logger.info("application started")
        try:
            if resolved_settings.storage_configured and resolved_settings.s3_manage_bucket:
                await resolved_storage.ensure_bucket(
                    allowed_origin=str(resolved_settings.public_app_url).rstrip("/")
                )
            if isinstance(resolved_storage, S3ObjectStorage):
                pin = resolved_settings.catalogue_renditions_sha256
                resolved_storage.catalogue_renditions = await load_renditions(resolved_storage, pin)
                if pin and not resolved_storage.catalogue_renditions:
                    logger.warning("catalogue rendition index unavailable, using reviewed previews")
            yield
        finally:
            if not resolved_settings.private_web_release:
                application.state.sync_photos.shutdown(wait=False, cancel_futures=True)
            await resolved_database.dispose()
            logger.info("application stopped")

    expose_api_schema = resolved_settings.environment in {
        RuntimeEnvironment.LOCAL,
        RuntimeEnvironment.TEST,
    }
    app = FastAPI(
        title="OMA VERSTAS API",
        version="0.1.0",
        debug=resolved_settings.debug,
        lifespan=lifespan,
        docs_url="/docs" if expose_api_schema else None,
        redoc_url="/redoc" if expose_api_schema else None,
        openapi_url="/openapi.json" if expose_api_schema else None,
    )
    app.state.settings = resolved_settings
    app.state.database = resolved_database
    app.state.storage = resolved_storage
    app.state.sitemap = SitemapCache()
    # Decoding several 48 MP originals in parallel can exhaust an API worker.
    # This lazy, single-thread queue also bounds work if a caller disconnects.
    if not resolved_settings.private_web_release:
        app.state.sync_photos = ThreadPoolExecutor(max_workers=1, thread_name_prefix="sync-photo")
    app.state.logger = logger
    app.state.supported_schema_revision = supported_schema_revision()
    app.add_middleware(
        PrivacyQuarantineMiddleware,
        marker=resolved_settings.privacy_quarantine_marker,
    )
    app.add_middleware(RequestIdMiddleware)

    @app.exception_handler(RequestValidationError)
    async def safe_validation_error(
        _request: Request, _error: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": {"code": "REQUEST_INVALID"}},
        )

    app.include_router(health_router)
    app.include_router(runtime_capabilities_router)
    app.include_router(auth_router)
    app.include_router(legal_router)
    app.include_router(owner_admin_router)
    app.include_router(account_router)
    app.include_router(account_settings_router)
    app.include_router(catalogue_router)
    app.include_router(seo_router)
    app.include_router(catalogue_authoring_router)
    app.include_router(catalogue_group_authoring_router)
    app.include_router(catalogue_exports_router)
    app.include_router(catalogue_executions_router)
    app.include_router(catalogue_contributor_router)
    app.include_router(catalogue_reviewer_router)
    app.include_router(catalogue_matching_router)
    app.include_router(catalogue_logos_router)
    # Keep the fixed batch-publication path ahead of the item-detail UUID route.
    app.include_router(catalogue_batch_publication_router)
    app.include_router(catalogue_illustration_review_router)
    app.include_router(catalogue_media_collector_router)
    # Keep the fixed audit paths ahead of the legacy /review/media/{media_id} route.
    app.include_router(catalogue_media_audit_router)
    app.include_router(r7_recovery_router)
    app.include_router(r7_review_router)
    app.include_router(catalogue_media_reviewer_router)
    app.include_router(catalogue_quick_publish_router)
    app.include_router(catalogue_timeline_router)
    app.include_router(catalogue_merges_router)
    app.include_router(analytics_router)
    app.include_router(collections_router)
    app.include_router(history_router)
    app.include_router(media_router)
    app.include_router(tags_router)
    app.include_router(wishlist_router)
    app.include_router(transfers_router)
    # This release has no native sync, sharing or social endpoints, even for
    # previously published resources, existing sessions or site administrators.
    if resolved_settings.private_web_release:
        return app

    app.include_router(native_sync_router)
    # Members must always be able to create, reactivate or withdraw their
    # own profile, switch off sharing, manage preferences and appeal decisions.
    alpha_extension = [Depends(require_alpha_participant)]
    app.include_router(public_profile_owner_router, dependencies=alpha_extension)
    app.include_router(privacy_router)
    app.include_router(share_links_owner_router)
    app.include_router(notification_preferences_router, dependencies=alpha_extension)
    app.include_router(appeal_router, dependencies=alpha_extension)
    # Staff reviewing evidence do not need to publish a personal identity.
    app.include_router(moderation_router, dependencies=alpha_extension)
    app.include_router(dm_moderation_router, dependencies=alpha_extension)
    community_access = [Depends(require_community_network_enabled), *alpha_extension]
    app.include_router(community_moderation_router, dependencies=community_access)
    app.include_router(community_abuse_router, dependencies=community_access)

    member = [Depends(require_community_profile)]
    for router in (
        public_profile_public_router,
        public_collection_views_router,
        share_links_public_router,
        comments_item_router,
        comment_router,
        reports_comment_router,
        reports_state_router,
        follows_router,
        collector_directory_router,
        feed_router,
        notifications_router,
        reactions_router,
        saved_content_router,
    ):
        app.include_router(router, dependencies=member)
    for router in (
        community_posts_router,
        community_author_router,
        community_feeds_router,
        community_interactions_router,
    ):
        app.include_router(
            router, dependencies=[Depends(require_community_network_enabled), *member]
        )
    for router in (
        direct_conversation_router,
        direct_message_router,
        dm_report_state_router,
        exchange_offers_router,
        public_exchange_catalogue_router,
        public_exchange_public_router,
    ):
        app.include_router(
            router, dependencies=[Depends(require_messaging_exchange_enabled), *member]
        )
    return app
