"""Phase 1 identity application services and HTTP security dependencies."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated, cast
from urllib.parse import urlencode, urlparse
from uuid import UUID, uuid4

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy import case, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.config import Settings
from scale_model_collection.database import database_session
from scale_model_collection.models import (
    AuditEvent,
    AuthRateLimit,
    BackgroundJob,
    Collection,
    EmailVerificationToken,
    PasswordResetToken,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.security import (
    constant_time_digest_matches,
    encrypt_job_payload,
    generate_token,
    token_digest,
    utcnow,
    validate_anonymous_csrf,
)

DBSession = Annotated[AsyncSession, Depends(database_session)]


def auth_error(code: str, http_status: int, **details: object) -> HTTPException:
    return HTTPException(status_code=http_status, detail={"code": code, **details})


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def _canonical_origin(value: str, *, allow_path: bool) -> str | None:
    try:
        parsed = urlparse(value)
    except ValueError:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    if parsed.username or parsed.password:
        return None
    if not allow_path and (parsed.path or parsed.params or parsed.query or parsed.fragment):
        return None
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


def validate_origin_and_content_type(request: Request, settings: Settings) -> None:
    expected = _canonical_origin(str(settings.public_app_url), allow_path=True)
    origin = request.headers.get("origin")
    if origin is not None:
        supplied = _canonical_origin(origin, allow_path=False)
    else:
        referer = request.headers.get("referer")
        supplied = _canonical_origin(referer, allow_path=True) if referer else None
    if supplied is None or supplied != expected:
        raise auth_error("AUTH_ORIGIN_INVALID", status.HTTP_403_FORBIDDEN)
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type != "application/json":
        raise auth_error("AUTH_CONTENT_TYPE_INVALID", status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)


def require_public_csrf(request: Request) -> None:
    settings = _settings(request)
    validate_origin_and_content_type(request, settings)
    cookie = request.cookies.get(settings.csrf_cookie_name, "")
    header = request.headers.get(settings.csrf_header_name, "")
    if (
        not cookie
        or not header
        or cookie != header
        or not validate_anonymous_csrf(header, settings)
    ):
        raise auth_error("AUTH_CSRF_INVALID", status.HTTP_403_FORBIDDEN)


def set_csrf_cookie(response: Response, value: str, settings: Settings) -> None:
    response.set_cookie(
        settings.csrf_cookie_name,
        value,
        secure=settings.secure_cookies,
        httponly=False,
        samesite="lax",
        path="/",
        max_age=3600,
    )
    response.headers["Cache-Control"] = "no-store"


def set_session_cookies(
    response: Response,
    *,
    session_token: str,
    csrf_token: str,
    absolute_expires_at: datetime,
    settings: Settings,
) -> None:
    max_age = max(0, int((absolute_expires_at - utcnow()).total_seconds()))
    response.set_cookie(
        settings.session_cookie_name,
        session_token,
        secure=settings.secure_cookies,
        httponly=True,
        samesite="lax",
        path="/",
        max_age=max_age,
    )
    response.set_cookie(
        settings.csrf_cookie_name,
        csrf_token,
        secure=settings.secure_cookies,
        httponly=False,
        samesite="lax",
        path="/",
        max_age=max_age,
    )
    response.headers["Cache-Control"] = "no-store"


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(settings.session_cookie_name, path="/", secure=settings.secure_cookies)
    response.delete_cookie(settings.csrf_cookie_name, path="/", secure=settings.secure_cookies)
    response.headers["Cache-Control"] = "no-store"


@dataclass(frozen=True)
class AuthenticatedContext:
    user: User
    session: Session
    raw_session_token: str


async def authenticate_request(request: Request, session: DBSession) -> AuthenticatedContext:
    settings = _settings(request)
    raw = request.cookies.get(settings.session_cookie_name)
    if not raw:
        raise auth_error("AUTH_SESSION_EXPIRED", status.HTTP_401_UNAUTHORIZED)
    statement = (
        select(Session, User)
        .join(User, User.id == Session.user_id)
        .where(Session.token_hash == token_digest(raw))
    )
    row = (await session.execute(statement)).one_or_none()
    now = utcnow()
    if row is None:
        raise auth_error("AUTH_SESSION_EXPIRED", status.HTTP_401_UNAUTHORIZED)
    stored_session, user = row
    expired = stored_session.idle_expires_at <= now or stored_session.absolute_expires_at <= now
    if expired and stored_session.revoked_at is None:
        stored_session.revoked_at = now
        await session.commit()
    if (
        stored_session.revoked_at is not None
        or expired
        or user.status != UserStatus.ACTIVE
        or user.deleted_at is not None
    ):
        raise auth_error("AUTH_SESSION_EXPIRED", status.HTTP_401_UNAUTHORIZED)
    throttle = timedelta(seconds=settings.session_last_seen_throttle_seconds)
    if stored_session.last_seen_at + throttle <= now:
        stored_session.last_seen_at = now
        stored_session.idle_expires_at = min(
            now + timedelta(days=settings.session_idle_days), stored_session.absolute_expires_at
        )
    # End authentication's implicit read/update transaction before an unsafe endpoint
    # opens its explicit domain transaction. `expire_on_commit=False` keeps the verified
    # context usable without a second query.
    await session.commit()
    return AuthenticatedContext(user=user, session=stored_session, raw_session_token=raw)


CurrentAuth = Annotated[AuthenticatedContext, Depends(authenticate_request)]


async def optional_authenticate_request(
    request: Request, session: DBSession
) -> AuthenticatedContext | None:
    """Resolve a valid viewer when present while keeping public reads anonymous-safe."""

    settings = _settings(request)
    if not request.cookies.get(settings.session_cookie_name):
        return None
    try:
        return await authenticate_request(request, session)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            # Unknown/revoked cookies can leave authentication's SELECT transaction open.
            # Public capability actions must start their own rate-limit/domain transaction.
            await session.rollback()
            return None
        raise


OptionalAuth = Annotated[AuthenticatedContext | None, Depends(optional_authenticate_request)]


async def require_authenticated_unsafe(request: Request, auth: CurrentAuth) -> AuthenticatedContext:
    settings = _settings(request)
    validate_origin_and_content_type(request, settings)
    header = request.headers.get(settings.csrf_header_name, "")
    cookie = request.cookies.get(settings.csrf_cookie_name, "")
    if (
        not header
        or header != cookie
        or not constant_time_digest_matches(header, auth.session.csrf_hash)
    ):
        raise auth_error("AUTH_CSRF_INVALID", status.HTTP_403_FORBIDDEN)
    return auth


UnsafeAuth = Annotated[AuthenticatedContext, Depends(require_authenticated_unsafe)]


async def enforce_rate_limit(
    session: AsyncSession, *, scope: str, key: str, settings: Settings
) -> None:
    now = utcnow()
    cutoff = now - timedelta(seconds=settings.auth_rate_limit_window_seconds)
    key_hash = token_digest(key.casefold())
    statement = (
        pg_insert(AuthRateLimit)
        .values(
            id=uuid4(),
            scope=scope,
            key_hash=key_hash,
            window_started_at=now,
            attempts=1,
        )
        .on_conflict_do_update(
            constraint="uq_auth_rate_limit_key",
            set_={
                "window_started_at": case(
                    (AuthRateLimit.window_started_at < cutoff, now),
                    else_=AuthRateLimit.window_started_at,
                ),
                "attempts": case(
                    (AuthRateLimit.window_started_at < cutoff, 1),
                    else_=AuthRateLimit.attempts + 1,
                ),
            },
        )
        .returning(AuthRateLimit.attempts)
    )
    attempts = (await session.execute(statement)).scalar_one()
    if attempts > settings.auth_rate_limit_count:
        raise auth_error("AUTH_RATE_LIMITED", status.HTTP_429_TOO_MANY_REQUESTS)


def _action_link(settings: Settings, locale: str, path: str, token: str) -> str:
    root = str(settings.public_app_url).rstrip("/")
    locale_path = settings.public_app_locale_path(locale)
    route_path = f"/{path.lstrip('/')}"
    return f"{root}{locale_path}{route_path}?{urlencode({'token': token})}"


def enqueue_email_job(
    session: AsyncSession,
    *,
    kind: str,
    recipient: str,
    locale: str,
    link: str,
    expires_at: datetime,
    idempotency_key: str,
    settings: Settings,
    owner_user_id: UUID | None = None,
) -> BackgroundJob:
    now = utcnow()
    job_id = uuid4()
    payload = encrypt_job_payload(
        {
            **({"owner_user_id": str(owner_user_id)} if owner_user_id else {}),
            "recipient": recipient,
            "locale": locale,
            "link": link,
            "expires_at": expires_at.isoformat(),
        },
        job_id=str(job_id),
        settings=settings,
    )
    job = BackgroundJob(
        id=job_id,
        kind=kind,
        payload_encrypted=payload,
        idempotency_key=idempotency_key,
        max_attempts=settings.worker_max_attempts,
        run_after=now,
    )
    session.add(job)
    return job


def audit(
    session: AsyncSession,
    *,
    action: str,
    target_user_id: UUID | None,
    resource_type: str,
    resource_id: UUID | None,
    request_id: str | None,
    actor_user_id: UUID | None = None,
    metadata: dict[str, object] | None = None,
) -> None:
    session.add(
        AuditEvent(
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            request_id=request_id,
            metadata_json=metadata or {},
        )
    )


async def issue_verification(
    session: AsyncSession, *, user: User, settings: Settings
) -> BackgroundJob:
    now = utcnow()
    await session.execute(select(User.id).where(User.id == user.id).with_for_update())
    await session.execute(
        update(EmailVerificationToken)
        .where(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.used_at.is_(None),
            EmailVerificationToken.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )
    raw = generate_token()
    token = EmailVerificationToken(
        user_id=user.id,
        token_hash=token_digest(raw),
        expires_at=now + timedelta(hours=settings.verification_ttl_hours),
        created_at=now,
    )
    session.add(token)
    await session.flush()
    return enqueue_email_job(
        session,
        kind="send_verification_email",
        recipient=user.email,
        locale=user.preferred_locale,
        link=_action_link(settings, user.preferred_locale, "/verify-email", raw),
        expires_at=token.expires_at,
        idempotency_key=f"verify:{token.id}",
        settings=settings,
    )


async def issue_password_reset(
    session: AsyncSession, *, user: User, settings: Settings
) -> BackgroundJob:
    now = utcnow()
    user = (
        await session.execute(
            select(User)
            .where(User.id == user.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one()
    if user.status != UserStatus.ACTIVE or user.deleted_at is not None:
        raise auth_error("AUTH_ACCOUNT_DISABLED", status.HTTP_403_FORBIDDEN)
    await session.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )
    raw = generate_token()
    token = PasswordResetToken(
        user_id=user.id,
        token_hash=token_digest(raw),
        expires_at=now + timedelta(minutes=settings.reset_ttl_minutes),
        created_at=now,
    )
    session.add(token)
    await session.flush()
    return enqueue_email_job(
        session,
        kind="send_password_reset_email",
        recipient=user.email,
        locale=user.preferred_locale,
        link=_action_link(settings, user.preferred_locale, "/reset-password", raw),
        expires_at=token.expires_at,
        idempotency_key=f"reset:{token.id}",
        settings=settings,
    )


async def create_session(
    user: User, session: AsyncSession, settings: Settings
) -> tuple[str, str, Session]:
    now = utcnow()
    raw_session = generate_token()
    raw_csrf = generate_token()
    absolute = now + timedelta(days=settings.session_absolute_days)
    record = Session(
        user_id=user.id,
        token_hash=token_digest(raw_session),
        csrf_hash=token_digest(raw_csrf),
        created_at=now,
        last_seen_at=now,
        idle_expires_at=min(now + timedelta(days=settings.session_idle_days), absolute),
        absolute_expires_at=absolute,
    )
    session.add(record)
    await session.flush()
    return raw_session, raw_csrf, record


async def get_owned_collection(
    session: AsyncSession, *, owner_user_id: UUID, collection_id: UUID
) -> Collection | None:
    return (
        await session.execute(
            select(Collection).where(
                Collection.id == collection_id,
                Collection.owner_user_id == owner_user_id,
            )
        )
    ).scalar_one_or_none()
