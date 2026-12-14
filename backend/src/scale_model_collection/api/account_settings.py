"""Private account settings, verified email changes and recoverable deletion requests."""

from datetime import datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from scale_model_collection.auth import (
    CurrentAuth,
    DBSession,
    UnsafeAuth,
    _action_link,
    audit,
    auth_error,
    clear_auth_cookies,
    enforce_rate_limit,
    enqueue_email_job,
    optional_authenticate_request,
    require_authenticated_unsafe,
    require_public_csrf,
)
from scale_model_collection.config import Settings
from scale_model_collection.models import (
    AccountDeletionRequest,
    AccountEmailChange,
    EmailVerificationToken,
    PasswordResetToken,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.security import (
    PasswordPolicyError,
    generate_token,
    hash_password,
    normalize_email,
    normalize_password,
    token_digest,
    utcnow,
    verify_password,
)


def private_account_response(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(
    prefix="/api/v1/account", tags=["account"], dependencies=[Depends(private_account_response)]
)


async def require_action_csrf(request: Request, session: DBSession) -> None:
    auth = await optional_authenticate_request(request, session)
    if auth is None:
        require_public_csrf(request)
    else:
        await require_authenticated_unsafe(request, auth)


PublicCsrf = Annotated[None, Depends(require_action_csrf)]


async def _public_rate(session: AsyncSession, request: Request, scope: str) -> None:
    async with session.begin():
        await enforce_rate_limit(
            session,
            scope=scope,
            key=request.client.host if request.client else "unknown",
            settings=request.app.state.settings,
        )


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProfileUpdate(StrictRequest):
    account_name: str | None = Field(max_length=100)


class ProfileResponse(BaseModel):
    account_name: str | None
    email: str
    pending_email: str | None


class CurrentPassword(StrictRequest):
    current_password: SecretStr = Field(min_length=1, max_length=128)


class PasswordChange(CurrentPassword):
    new_password: SecretStr


class EmailChange(CurrentPassword):
    email: str = Field(min_length=3, max_length=320)


class DeletionRequest(CurrentPassword):
    confirm: Literal[True]


class ActionToken(StrictRequest):
    token: str = Field(min_length=20, max_length=512)


class StatusResponse(BaseModel):
    code: str


class DeletionStatus(BaseModel):
    request_id: UUID
    requested_at: datetime
    purge_after: datetime
    status: Literal["pending"] = "pending"


class DeletionResponse(DeletionStatus):
    code: str = "ACCOUNT_DELETION_REQUESTED"


async def _locked_user(session: AsyncSession, user_id: UUID, digest: str | None = None) -> User:
    user = await session.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if user is None or user.status != UserStatus.ACTIVE or user.deleted_at is not None:
        raise auth_error("AUTH_ACCOUNT_DISABLED", 401)
    if digest is not None and token_digest(user.password_hash).hex() != digest:
        raise auth_error("AUTH_CURRENT_PASSWORD_INVALID", 400)
    return user


async def _reauth(
    session: AsyncSession, user_id: UUID, password: SecretStr, settings: Settings
) -> str:
    # Commit failed guesses too; a rejected credential must not roll back its rate-limit attempt.
    async with session.begin():
        user = await _locked_user(session, user_id)
        await enforce_rate_limit(
            session, scope="account_sensitive", key=str(user_id), settings=settings
        )
        valid, _ = verify_password(password.get_secret_value(), user.password_hash, settings)
        digest = token_digest(user.password_hash).hex()
    if not valid:
        raise auth_error("AUTH_CURRENT_PASSWORD_INVALID", 400)
    return digest


async def _invalidate_tokens(session: AsyncSession, user_id: UUID, now: datetime) -> None:
    for model in (PasswordResetToken, EmailVerificationToken, AccountEmailChange):
        await session.execute(
            update(model)
            .where(
                model.user_id == user_id, model.used_at.is_(None), model.invalidated_at.is_(None)
            )
            .values(invalidated_at=now)
        )


def _audit(session: AsyncSession, request: Request, user_id: UUID, action: str) -> None:
    audit(
        session,
        action=action,
        actor_user_id=user_id,
        target_user_id=user_id,
        resource_type="user",
        resource_id=user_id,
        request_id=getattr(request.state, "request_id", None),
    )


async def _profile(session: AsyncSession, user: User) -> ProfileResponse:
    pending = await session.scalar(
        select(AccountEmailChange.email)
        .where(
            AccountEmailChange.user_id == user.id,
            AccountEmailChange.used_at.is_(None),
            AccountEmailChange.invalidated_at.is_(None),
            AccountEmailChange.expires_at > utcnow(),
            AccountEmailChange.original_email == user.email,
            AccountEmailChange.credential_digest == token_digest(user.password_hash).hex(),
        )
        .order_by(AccountEmailChange.created_at.desc())
        .limit(1)
    )
    return ProfileResponse(account_name=user.account_name, email=user.email, pending_email=pending)


@router.get("/profile", response_model=ProfileResponse)
async def get_profile(auth: CurrentAuth, session: DBSession) -> ProfileResponse:
    return await _profile(session, auth.user)


@router.patch("/profile", response_model=ProfileResponse)
async def update_profile(
    payload: ProfileUpdate, request: Request, auth: UnsafeAuth, session: DBSession
) -> ProfileResponse:
    name = payload.account_name.strip() if payload.account_name is not None else None
    if name == "" or (name and any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in name)):
        raise auth_error("ACCOUNT_NAME_INVALID", 422)
    async with session.begin():
        user = await _locked_user(session, auth.user.id)
        user.account_name = name
        _audit(session, request, user.id, "account.name_updated")
    return await _profile(session, user)


@router.post("/email-change", status_code=202, response_model=StatusResponse)
async def request_email_change(
    payload: EmailChange, request: Request, auth: UnsafeAuth, session: DBSession
) -> StatusResponse:
    settings = request.app.state.settings
    try:
        email = normalize_email(payload.email)
    except ValueError as exc:
        raise auth_error("ACCOUNT_EMAIL_INVALID", 422) from exc
    digest = await _reauth(session, auth.user.id, payload.current_password, settings)
    now = utcnow()
    async with session.begin():
        user = await _locked_user(session, auth.user.id, digest)
        await session.execute(
            update(AccountEmailChange)
            .where(
                AccountEmailChange.user_id == user.id,
                AccountEmailChange.used_at.is_(None),
                AccountEmailChange.invalidated_at.is_(None),
            )
            .values(invalidated_at=now)
        )
        if email != user.email:
            raw = generate_token()
            token = AccountEmailChange(
                user_id=user.id,
                email=email,
                original_email=user.email,
                credential_digest=digest,
                token_hash=token_digest(raw).hex(),
                created_at=now,
                expires_at=now + timedelta(hours=settings.verification_ttl_hours),
            )
            session.add(token)
            await session.flush()
            enqueue_email_job(
                session,
                kind="send_email_change_email",
                owner_user_id=user.id,
                recipient=email,
                locale=user.preferred_locale,
                link=_action_link(settings, user.preferred_locale, "/account/confirm-email", raw),
                expires_at=token.expires_at,
                idempotency_key=f"email-change:{token.id}",
                settings=settings,
            )
        _audit(session, request, user.id, "account.email_change_requested")
    return StatusResponse(code="ACCOUNT_EMAIL_CHANGE_REQUESTED")


@router.post("/email-change/confirm", response_model=StatusResponse)
async def confirm_email_change(
    payload: ActionToken, request: Request, response: Response, session: DBSession, _: PublicCsrf
) -> StatusResponse:
    settings = request.app.state.settings
    await _public_rate(session, request, "account_email_confirm")
    # The token is a capability; no caller-supplied user ID is accepted.
    try:
        async with session.begin():
            token = await session.scalar(
                select(AccountEmailChange).where(
                    AccountEmailChange.token_hash == token_digest(payload.token).hex()
                )
            )
            if token is None:
                raise auth_error("ACCOUNT_TOKEN_INVALID", 400)
            user = await _locked_user(session, token.user_id)
            token = await session.scalar(
                select(AccountEmailChange)
                .where(AccountEmailChange.id == token.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            # Use the time after both locks: the link may expire while waiting.
            now = utcnow()
            if (
                token is None
                or token.used_at
                or token.invalidated_at
                or token.original_email != user.email
                or token.credential_digest != token_digest(user.password_hash).hex()
            ):
                raise auth_error("ACCOUNT_TOKEN_INVALID", 400)
            if token.expires_at <= now:
                raise auth_error("ACCOUNT_TOKEN_EXPIRED", 400)
            user.email = token.email
            user.email_verified_at = now
            token.used_at = now
            await _invalidate_tokens(session, user.id, now)
            await session.execute(
                update(Session)
                .where(Session.user_id == user.id, Session.revoked_at.is_(None))
                .values(revoked_at=now)
            )
            _audit(session, request, user.id, "account.email_changed")
    except IntegrityError as exc:
        raise auth_error("ACCOUNT_TOKEN_INVALID", 400) from exc
    clear_auth_cookies(response, settings)
    return StatusResponse(code="ACCOUNT_EMAIL_CHANGED")


@router.post("/password", response_model=StatusResponse)
async def change_password(
    payload: PasswordChange, request: Request, auth: UnsafeAuth, session: DBSession
) -> StatusResponse:
    settings = request.app.state.settings
    digest = await _reauth(session, auth.user.id, payload.current_password, settings)
    now = utcnow()
    async with session.begin():
        user = await _locked_user(session, auth.user.id, digest)
        try:
            password = normalize_password(payload.new_password.get_secret_value(), email=user.email)
        except PasswordPolicyError as exc:
            raise auth_error(str(exc), 422) from exc
        user.password_hash = hash_password(password, settings)
        await _invalidate_tokens(session, user.id, now)
        await session.execute(
            update(Session)
            .where(
                Session.user_id == user.id,
                Session.id != auth.session.id,
                Session.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        _audit(session, request, user.id, "account.password_changed")
    return StatusResponse(code="ACCOUNT_PASSWORD_CHANGED")


@router.post("/deletion", status_code=202, response_model=DeletionResponse)
async def request_deletion(
    payload: DeletionRequest,
    request: Request,
    response: Response,
    auth: UnsafeAuth,
    session: DBSession,
) -> DeletionResponse:
    settings = request.app.state.settings
    digest = await _reauth(session, auth.user.id, payload.current_password, settings)
    now = utcnow()
    async with session.begin():
        user = await _locked_user(session, auth.user.id, digest)
        raw = generate_token()
        deletion = AccountDeletionRequest(
            user_id=user.id,
            token_hash=token_digest(raw).hex(),
            requested_at=now,
            purge_after=now + timedelta(days=30),
        )
        session.add(deletion)
        await session.flush()
        user.status = UserStatus.DISABLED
        user.deleted_at = now
        await _invalidate_tokens(session, user.id, now)
        await session.execute(
            update(Session)
            .where(Session.user_id == user.id, Session.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        enqueue_email_job(
            session,
            kind="send_account_deletion_email",
            owner_user_id=user.id,
            recipient=user.email,
            locale=user.preferred_locale,
            link=_action_link(settings, user.preferred_locale, "/account/recover", raw),
            expires_at=deletion.purge_after,
            idempotency_key=f"deletion-recovery:{deletion.id}",
            settings=settings,
        )
        _audit(session, request, user.id, "account.deletion_requested")
    clear_auth_cookies(response, settings)
    return DeletionResponse(
        request_id=deletion.id, requested_at=deletion.requested_at, purge_after=deletion.purge_after
    )


async def _recovery(
    session: AsyncSession, raw: str, *, lock: bool
) -> tuple[AccountDeletionRequest, User]:
    record = await session.scalar(
        select(AccountDeletionRequest).where(
            AccountDeletionRequest.token_hash == token_digest(raw).hex()
        )
    )
    if record is None:
        raise auth_error("ACCOUNT_TOKEN_INVALID", 400)
    user_query = (
        select(User).where(User.id == record.user_id).execution_options(populate_existing=True)
    )
    user = await session.scalar(user_query.with_for_update() if lock else user_query)
    query = (
        select(AccountDeletionRequest)
        .where(AccountDeletionRequest.id == record.id)
        .execution_options(populate_existing=True)
    )
    record = await session.scalar(query.with_for_update() if lock else query)
    if (
        record is None
        or user is None
        or record.cancelled_at
        or record.recovery_invalidated_at
        or user.status != UserStatus.DISABLED
        or user.deleted_at != record.requested_at
    ):
        raise auth_error("ACCOUNT_TOKEN_INVALID", 400)
    if record.purge_after <= utcnow():
        raise auth_error("ACCOUNT_DELETION_EXPIRED", 400)
    return record, user


@router.post("/deletion/status", response_model=DeletionStatus)
async def deletion_status(
    payload: ActionToken, request: Request, session: DBSession, _: PublicCsrf
) -> DeletionStatus:
    await _public_rate(session, request, "account_recovery_status")
    record, _user = await _recovery(session, payload.token, lock=False)
    return DeletionStatus(
        request_id=record.id, requested_at=record.requested_at, purge_after=record.purge_after
    )


@router.post("/deletion/cancel", response_model=StatusResponse)
async def cancel_deletion(
    payload: ActionToken, request: Request, session: DBSession, _: PublicCsrf
) -> StatusResponse:
    await _public_rate(session, request, "account_recovery_cancel")
    async with session.begin():
        record, user = await _recovery(session, payload.token, lock=True)
        record.cancelled_at = utcnow()
        user.status = UserStatus.ACTIVE
        user.deleted_at = None
        _audit(session, request, user.id, "account.deletion_cancelled")
    return StatusResponse(code="ACCOUNT_DELETION_CANCELLED")
