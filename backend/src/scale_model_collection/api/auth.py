"""Versioned Phase 1 identity and onboarding endpoints."""

from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from scale_model_collection.auth import (
    CurrentAuth,
    DBSession,
    UnsafeAuth,
    audit,
    auth_error,
    clear_auth_cookies,
    create_session,
    enforce_rate_limit,
    get_owned_collection,
    issue_password_reset,
    issue_verification,
    require_public_csrf,
    set_csrf_cookie,
    set_session_cookies,
)
from scale_model_collection.closed_alpha import invitation_email_digest
from scale_model_collection.collection_domain import collection_slug_base
from scale_model_collection.legal import (
    PRIVACY_POLICY_VERSION,
    TERMS_VERSION,
    CurrentPrivacyPolicyVersion,
    CurrentTermsVersion,
)
from scale_model_collection.models import (
    ClosedAlphaInvitation,
    Collection,
    EmailVerificationToken,
    LegalAcceptance,
    PasswordResetToken,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.security import (
    PasswordPolicyError,
    create_anonymous_csrf,
    generate_token,
    hash_password,
    normalize_email,
    normalize_password,
    token_digest,
    utcnow,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["identity"])
PublicCsrf = Annotated[None, Depends(require_public_csrf)]


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: SecretStr
    preferred_locale: Literal["en", "ru"] = "en"
    preferred_currency: str = Field(default="EUR", min_length=3, max_length=3)
    terms_version: CurrentTermsVersion
    accept_terms: Literal[True]
    privacy_policy_version: CurrentPrivacyPolicyVersion
    acknowledge_privacy_policy: Literal[True]


class EmailRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)


class TokenRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class LoginRequest(EmailRequest):
    password: SecretStr = Field(min_length=1, max_length=128)


class ResetPasswordRequest(TokenRequest):
    password: SecretStr


class StatusResponse(BaseModel):
    code: str


class EmailVerificationResponse(StatusResponse):
    already_verified: Literal[True] | None = None


class LocaleRequest(BaseModel):
    preferred_locale: Literal["en", "ru"]


class UserResponse(BaseModel):
    id: UUID
    email: str
    preferred_locale: str
    preferred_currency: str
    status: str
    default_collection_id: UUID
    default_collection_name: str
    is_owner_admin: bool
    is_site_admin: bool
    closed_alpha_participant: bool
    analytics_excluded: bool


class CollectionResponse(BaseModel):
    id: UUID
    name: str
    is_default: bool


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


@router.get("/csrf", response_model=StatusResponse)
async def csrf_bootstrap(
    response: Response, request: Request, session: DBSession
) -> StatusResponse:
    settings = request.app.state.settings
    csrf = create_anonymous_csrf(settings)
    raw_session = request.cookies.get(settings.session_cookie_name)
    response.headers["Cache-Control"] = "private, no-store"
    # This hint only skips a redundant identity request on a fresh visit.
    # An existing cookie must always go through normal session validation.
    if not raw_session:
        response.headers["X-OMA-Guest"] = "1"
    else:
        now = utcnow()
        row = (
            await session.execute(
                select(Session, User)
                .join(User, User.id == Session.user_id)
                .where(Session.token_hash == token_digest(raw_session))
            )
        ).one_or_none()
        if row is not None:
            stored_session, user = row
            valid_session = (
                stored_session.revoked_at is None
                and stored_session.idle_expires_at > now
                and stored_session.absolute_expires_at > now
                and user.status == UserStatus.ACTIVE
                and user.deleted_at is None
            )
            if valid_session:
                existing_csrf = request.cookies.get(settings.csrf_cookie_name, "")
                if existing_csrf and token_digest(existing_csrf) == stored_session.csrf_hash:
                    csrf = existing_csrf
                else:
                    csrf = generate_token()
                    stored_session.csrf_hash = token_digest(csrf)
                    await session.commit()
    set_csrf_cookie(response, csrf, settings)
    return StatusResponse(code="AUTH_CSRF_READY")


@router.post(
    "/register",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=StatusResponse,
    dependencies=[Depends(require_public_csrf)],
)
async def register(
    payload: RegisterRequest, request: Request, session: DBSession
) -> StatusResponse:
    settings = request.app.state.settings
    try:
        email = normalize_email(payload.email)
        password = normalize_password(payload.password.get_secret_value(), email=email)
    except ValueError as exc:
        raise auth_error(str(exc), status.HTTP_422_UNPROCESSABLE_CONTENT) from exc
    try:
        async with session.begin():
            await enforce_rate_limit(session, scope="registration", key=email, settings=settings)
            existing = (
                await session.execute(select(User.id).where(User.email == email))
            ).scalar_one_or_none()
            if existing is None:
                invitation = None
                if settings.closed_alpha_enforced or settings.registration_invite_only:
                    invitation = (
                        await session.execute(
                            select(ClosedAlphaInvitation)
                            .where(
                                ClosedAlphaInvitation.email_digest
                                == invitation_email_digest(email, settings),
                                ClosedAlphaInvitation.accepted_at.is_(None),
                                ClosedAlphaInvitation.revoked_at.is_(None),
                            )
                            .with_for_update()
                        )
                    ).scalar_one_or_none()
                if settings.registration_invite_only and invitation is None:
                    return StatusResponse(code="AUTH_REGISTRATION_ACCEPTED")
                user_id = uuid4()
                collection_id = uuid4()
                user = User(
                    id=user_id,
                    default_collection_id=collection_id,
                    email=email,
                    password_hash=hash_password(password, settings),
                    preferred_locale=payload.preferred_locale,
                    preferred_currency=payload.preferred_currency.upper(),
                    status=UserStatus.PENDING_VERIFICATION,
                    closed_alpha_participant=settings.closed_alpha_enforced,
                )
                session.add(user)
                await session.flush()
                collection = Collection(
                    id=collection_id,
                    owner_user_id=user.id,
                    name="Моя коллекция" if payload.preferred_locale == "ru" else "My Collection",
                    slug=collection_slug_base(
                        "Моя коллекция" if payload.preferred_locale == "ru" else "My Collection"
                    ),
                    is_default=True,
                )
                session.add(collection)
                session.add_all(
                    [
                        LegalAcceptance(
                            user_id=user.id,
                            document_type="terms",
                            document_version=TERMS_VERSION,
                        ),
                        LegalAcceptance(
                            user_id=user.id,
                            document_type="privacy_notice",
                            document_version=PRIVACY_POLICY_VERSION,
                        ),
                    ]
                )
                if invitation is not None:
                    invitation.accepted_user_id = user.id
                    invitation.accepted_at = utcnow()
                await issue_verification(session, user=user, settings=settings)
                audit(
                    session,
                    action="account.registered",
                    target_user_id=user.id,
                    resource_type="user",
                    resource_id=user.id,
                    request_id=_request_id(request),
                )
    except IntegrityError:
        await session.rollback()
    return StatusResponse(code="AUTH_REGISTRATION_ACCEPTED")


@router.post(
    "/verify-email", response_model=EmailVerificationResponse, response_model_exclude_none=True
)
async def verify_email(
    payload: TokenRequest, request: Request, session: DBSession, _: PublicCsrf
) -> EmailVerificationResponse:
    digest = token_digest(payload.token)
    async with session.begin():
        # Resolve the owner without locking a purpose token before its User row.
        # Account credential changes take the same User -> purpose-token lock order.
        token_user_id = await session.scalar(
            select(EmailVerificationToken.user_id).where(
                EmailVerificationToken.token_hash == digest
            )
        )
        if token_user_id is None:
            raise auth_error("AUTH_TOKEN_INVALID", status.HTTP_400_BAD_REQUEST)
        user = (
            await session.execute(
                select(User)
                .where(User.id == token_user_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if user is None:
            raise auth_error("AUTH_TOKEN_INVALID", status.HTTP_400_BAD_REQUEST)
        token = (
            await session.execute(
                select(EmailVerificationToken)
                .where(EmailVerificationToken.token_hash == digest)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if token is None or token.invalidated_at is not None:
            raise auth_error("AUTH_TOKEN_INVALID", status.HTTP_400_BAD_REQUEST)
        if token.used_at is not None:
            return EmailVerificationResponse(code="AUTH_EMAIL_VERIFIED", already_verified=True)
        # A capability can expire while waiting for either authoritative row lock.
        now = utcnow()
        if token.expires_at <= now:
            raise auth_error("AUTH_TOKEN_EXPIRED", status.HTTP_400_BAD_REQUEST)
        token.used_at = now
        user.email_verified_at = user.email_verified_at or now
        if user.status == UserStatus.PENDING_VERIFICATION:
            user.status = UserStatus.ACTIVE
        audit(
            session,
            action="account.email_verified",
            target_user_id=user.id,
            resource_type="user",
            resource_id=user.id,
            request_id=_request_id(request),
            actor_user_id=user.id,
        )
    return EmailVerificationResponse(code="AUTH_EMAIL_VERIFIED")


@router.post(
    "/resend-verification", status_code=status.HTTP_202_ACCEPTED, response_model=StatusResponse
)
async def resend_verification(
    payload: EmailRequest, request: Request, session: DBSession, _: PublicCsrf
) -> StatusResponse:
    settings = request.app.state.settings
    try:
        email = normalize_email(payload.email)
    except ValueError:
        email = payload.email.strip().casefold()
    async with session.begin():
        await enforce_rate_limit(session, scope="verification_resend", key=email, settings=settings)
        user = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if user is not None and user.status == UserStatus.PENDING_VERIFICATION:
            await issue_verification(session, user=user, settings=settings)
    return StatusResponse(code="AUTH_VERIFICATION_REQUEST_ACCEPTED")


@router.post("/login", response_model=UserResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    request: Request,
    session: DBSession,
    _: PublicCsrf,
) -> UserResponse:
    settings = request.app.state.settings
    try:
        email = normalize_email(payload.email)
    except ValueError:
        email = payload.email.strip().casefold()
    password = payload.password.get_secret_value()
    # Failed authentication rolls back its own transaction, so rate-limit accounting must
    # commit independently to remain effective for wrong, unknown, pending, and disabled users.
    async with session.begin():
        await enforce_rate_limit(session, scope="login", key=email, settings=settings)
    async with session.begin():
        # Serialize credential/status validation and session creation with account changes.
        # Re-read after a lock wait so an old password/email cannot mint a post-revocation session.
        user = (
            await session.execute(
                select(User)
                .where(User.email == email)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if user is None:
            hash_password("not-a-real-user-password", settings)
            raise auth_error("AUTH_INVALID_CREDENTIALS", status.HTTP_401_UNAUTHORIZED)
        valid, replacement = verify_password(password, user.password_hash, settings)
        if not valid:
            raise auth_error("AUTH_INVALID_CREDENTIALS", status.HTTP_401_UNAUTHORIZED)
        if user.status == UserStatus.PENDING_VERIFICATION:
            raise auth_error("AUTH_EMAIL_NOT_VERIFIED", status.HTTP_403_FORBIDDEN)
        if user.status != UserStatus.ACTIVE or user.deleted_at is not None:
            raise auth_error("AUTH_ACCOUNT_DISABLED", status.HTTP_403_FORBIDDEN)
        if replacement:
            user.password_hash = replacement
        collection = (
            await session.execute(
                select(Collection).where(
                    Collection.id == user.default_collection_id,
                    Collection.owner_user_id == user.id,
                )
            )
        ).scalar_one()
        raw_session, raw_csrf, record = await create_session(user, session, settings)
        audit(
            session,
            action="session.created",
            target_user_id=user.id,
            resource_type="session",
            resource_id=record.id,
            request_id=_request_id(request),
            actor_user_id=user.id,
        )
    set_session_cookies(
        response,
        session_token=raw_session,
        csrf_token=raw_csrf,
        absolute_expires_at=record.absolute_expires_at,
        settings=settings,
    )
    return UserResponse(
        id=user.id,
        email=user.email,
        preferred_locale=user.preferred_locale,
        preferred_currency=user.preferred_currency,
        status=user.status,
        default_collection_id=collection.id,
        default_collection_name=collection.name,
        is_owner_admin=user.is_owner_admin,
        is_site_admin=user.is_site_admin,
        closed_alpha_participant=user.closed_alpha_participant,
        analytics_excluded=user.id in settings.analytics_excluded_user_ids,
    )


@router.post("/logout", response_model=StatusResponse)
async def logout(
    response: Response, request: Request, session: DBSession, auth: UnsafeAuth
) -> StatusResponse:
    auth.session.revoked_at = utcnow()
    audit(
        session,
        action="session.revoked",
        target_user_id=auth.user.id,
        resource_type="session",
        resource_id=auth.session.id,
        request_id=_request_id(request),
        actor_user_id=auth.user.id,
    )
    await session.commit()
    settings = request.app.state.settings
    clear_auth_cookies(response, settings)
    set_csrf_cookie(response, create_anonymous_csrf(settings), settings)
    return StatusResponse(code="AUTH_LOGGED_OUT")


@router.post("/logout-all", response_model=StatusResponse)
async def logout_all(
    response: Response, request: Request, session: DBSession, auth: UnsafeAuth
) -> StatusResponse:
    now = utcnow()
    await session.execute(
        update(Session)
        .where(Session.user_id == auth.user.id, Session.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    audit(
        session,
        action="session.all_revoked",
        target_user_id=auth.user.id,
        resource_type="user",
        resource_id=auth.user.id,
        request_id=_request_id(request),
        actor_user_id=auth.user.id,
    )
    await session.commit()
    settings = request.app.state.settings
    clear_auth_cookies(response, settings)
    set_csrf_cookie(response, create_anonymous_csrf(settings), settings)
    return StatusResponse(code="AUTH_LOGGED_OUT")


@router.get("/me", response_model=UserResponse)
async def current_user(request: Request, auth: CurrentAuth, session: DBSession) -> UserResponse:
    collection = (
        await session.execute(
            select(Collection).where(
                Collection.id == auth.user.default_collection_id,
                Collection.owner_user_id == auth.user.id,
            )
        )
    ).scalar_one()
    return UserResponse(
        id=auth.user.id,
        email=auth.user.email,
        preferred_locale=auth.user.preferred_locale,
        preferred_currency=auth.user.preferred_currency,
        status=auth.user.status,
        default_collection_id=collection.id,
        default_collection_name=collection.name,
        is_owner_admin=auth.user.is_owner_admin,
        is_site_admin=auth.user.is_site_admin,
        closed_alpha_participant=auth.user.closed_alpha_participant,
        analytics_excluded=auth.user.id in request.app.state.settings.analytics_excluded_user_ids,
    )


@router.patch("/me/locale", response_model=StatusResponse)
async def update_locale(
    payload: LocaleRequest, request: Request, session: DBSession, auth: UnsafeAuth
) -> StatusResponse:
    auth.user.preferred_locale = payload.preferred_locale
    audit(
        session,
        action="account.locale_changed",
        target_user_id=auth.user.id,
        resource_type="user",
        resource_id=auth.user.id,
        request_id=_request_id(request),
        actor_user_id=auth.user.id,
    )
    await session.commit()
    return StatusResponse(code="AUTH_LOCALE_UPDATED")


@router.post(
    "/request-password-reset", status_code=status.HTTP_202_ACCEPTED, response_model=StatusResponse
)
async def request_password_reset(
    payload: EmailRequest, request: Request, session: DBSession, _: PublicCsrf
) -> StatusResponse:
    settings = request.app.state.settings
    try:
        email = normalize_email(payload.email)
    except ValueError:
        email = payload.email.strip().casefold()
    async with session.begin():
        await enforce_rate_limit(session, scope="password_reset", key=email, settings=settings)
        user = (
            await session.execute(
                select(User)
                .where(User.email == email)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if user is not None and user.status == UserStatus.ACTIVE and user.deleted_at is None:
            await issue_password_reset(session, user=user, settings=settings)
    return StatusResponse(code="AUTH_RESET_REQUEST_ACCEPTED")


@router.post("/reset-password", response_model=StatusResponse)
async def reset_password(
    payload: ResetPasswordRequest, request: Request, session: DBSession, _: PublicCsrf
) -> StatusResponse:
    settings = request.app.state.settings
    async with session.begin():
        digest = token_digest(payload.token)
        token_user_id = await session.scalar(
            select(PasswordResetToken.user_id).where(PasswordResetToken.token_hash == digest)
        )
        if token_user_id is None:
            raise auth_error("AUTH_TOKEN_INVALID", status.HTTP_400_BAD_REQUEST)
        user = (
            await session.execute(
                select(User)
                .where(User.id == token_user_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if user is None:
            raise auth_error("AUTH_TOKEN_INVALID", status.HTTP_400_BAD_REQUEST)
        token = (
            await session.execute(
                select(PasswordResetToken)
                .where(PasswordResetToken.token_hash == digest)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if (
            token is None
            or token.invalidated_at is not None
            or token.used_at is not None
            or user.status != UserStatus.ACTIVE
            or user.deleted_at is not None
        ):
            raise auth_error("AUTH_TOKEN_INVALID", status.HTTP_400_BAD_REQUEST)
        # Check expiry after lock waits, immediately before consuming the token.
        now = utcnow()
        if token.expires_at <= now:
            raise auth_error("AUTH_TOKEN_EXPIRED", status.HTTP_400_BAD_REQUEST)
        try:
            password = normalize_password(payload.password.get_secret_value(), email=user.email)
        except PasswordPolicyError as exc:
            raise auth_error(str(exc), status.HTTP_422_UNPROCESSABLE_CONTENT) from exc
        user.password_hash = hash_password(password, settings)
        token.used_at = now
        await session.execute(
            update(Session)
            .where(Session.user_id == user.id, Session.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        audit(
            session,
            action="account.password_reset",
            target_user_id=user.id,
            resource_type="user",
            resource_id=user.id,
            request_id=_request_id(request),
            actor_user_id=user.id,
        )
    return StatusResponse(code="AUTH_PASSWORD_RESET")


@router.get("/collections/{collection_id}", response_model=CollectionResponse)
async def onboarding_collection(
    collection_id: UUID, auth: CurrentAuth, session: DBSession
) -> CollectionResponse:
    collection = await get_owned_collection(
        session, owner_user_id=auth.user.id, collection_id=collection_id
    )
    if collection is None:
        raise auth_error("RESOURCE_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return CollectionResponse(
        id=collection.id, name=collection.name, is_default=collection.is_default
    )
