"""Audited site management. Only an owner can delegate site administration."""

from datetime import datetime
from typing import Annotated, Literal, cast
from uuid import UUID, uuid4

from fastapi import APIRouter, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, or_, select, update
from sqlalchemy.sql.elements import ColumnElement

from scale_model_collection.api.owner_admin_auth import SiteAdminAuth, SiteAdminUnsafeAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.closed_alpha import invitation_email_digest
from scale_model_collection.config import Settings
from scale_model_collection.email import ModerationNotice
from scale_model_collection.models import (
    AccountDeletionRequest,
    AuditEvent,
    ClosedAlphaInvitation,
    Session,
    User,
    UserStatus,
)
from scale_model_collection.moderation_email import enqueue_moderation_email
from scale_model_collection.security import normalize_email, utcnow

router = APIRouter(prefix="/api/v1/admin", tags=["application-admin"])


class AdminUserResponse(BaseModel):
    id: UUID
    email: str
    status: str
    email_verified_at: datetime | None
    is_owner_admin: bool
    is_site_admin: bool
    closed_alpha_participant: bool
    created_at: datetime
    deleted_at: datetime | None


class AdminUserPage(BaseModel):
    users: list[AdminUserResponse]
    page: int
    page_size: int
    total: int


class DelegatedRolesResponse(BaseModel):
    user_id: UUID
    is_site_admin: bool
    closed_alpha_participant: bool


class DelegatedRolesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_site_admin: bool | None = None
    closed_alpha_participant: bool | None = None

    @model_validator(mode="after")
    def require_change(self) -> DelegatedRolesUpdate:
        if all(value is None for value in self.model_dump().values()):
            raise ValueError("at least one delegated role is required")
        return self


class AccountStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["active", "disabled"]


class InvitationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)


class InvitationResponse(BaseModel):
    id: UUID
    state: Literal["active", "accepted", "revoked"]
    accepted_user_id: UUID | None
    accepted_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime
    updated_at: datetime


class InvitationPage(BaseModel):
    invitations: list[InvitationResponse]
    page: int
    page_size: int
    total: int


class AuditEventResponse(BaseModel):
    id: UUID
    actor_user_id: UUID | None
    target_user_id: UUID | None
    action: str
    resource_type: str
    resource_id: UUID | None
    metadata: dict[str, object]
    created_at: datetime


class AuditEventPage(BaseModel):
    events: list[AuditEventResponse]
    page: int
    page_size: int
    total: int


ADMIN_AUDIT_PREFIXES = ("owner_admin.", "operator.role.", "operator.closed_alpha.")


def _user_response(user: User) -> AdminUserResponse:
    return AdminUserResponse(
        id=user.id,
        email=user.email,
        status=user.status,
        email_verified_at=user.email_verified_at,
        is_owner_admin=user.is_owner_admin,
        is_site_admin=user.is_site_admin,
        closed_alpha_participant=user.closed_alpha_participant,
        created_at=user.created_at,
        deleted_at=user.deleted_at,
    )


def _roles_response(user: User) -> DelegatedRolesResponse:
    return DelegatedRolesResponse(
        user_id=user.id,
        is_site_admin=user.is_site_admin,
        closed_alpha_participant=user.closed_alpha_participant,
    )


def _invitation_response(invitation: ClosedAlphaInvitation) -> InvitationResponse:
    state: Literal["active", "accepted", "revoked"]
    if invitation.accepted_at is not None:
        state = "accepted"
    elif invitation.revoked_at is not None:
        state = "revoked"
    else:
        state = "active"
    return InvitationResponse(
        id=invitation.id,
        state=state,
        accepted_user_id=invitation.accepted_user_id,
        accepted_at=invitation.accepted_at,
        revoked_at=invitation.revoked_at,
        created_at=invitation.created_at,
        updated_at=invitation.updated_at,
    )


async def _target(
    session: DBSession, user_id: UUID, *, lock: bool, include_pending_deletion: bool = False
) -> User:
    visible: ColumnElement[bool] = User.deleted_at.is_(None)
    if include_pending_deletion:
        visible = or_(
            visible,
            select(AccountDeletionRequest.id)
            .where(
                AccountDeletionRequest.user_id == User.id,
                AccountDeletionRequest.cancelled_at.is_(None),
                AccountDeletionRequest.requested_at == User.deleted_at,
            )
            .correlate(User)
            .exists(),
        )
    statement = select(User).where(User.id == user_id, visible)
    if lock:
        statement = statement.with_for_update().execution_options(populate_existing=True)
    user = await session.scalar(statement)
    if user is None:
        raise auth_error("ADMIN_TARGET_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return user


async def _locked_admin(session: DBSession, owner_id: UUID) -> User:
    owner = await session.scalar(
        select(User)
        .where(User.id == owner_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if (
        owner is None
        or owner.status != UserStatus.ACTIVE
        or owner.deleted_at is not None
        or not owner.can_administer_site
    ):
        raise auth_error("ADMIN_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    return owner


@router.get("/users", response_model=AdminUserPage)
async def list_users(
    _auth: SiteAdminAuth,
    session: DBSession,
    q: Annotated[str | None, Query(max_length=320)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> AdminUserPage:
    predicate: ColumnElement[bool] = User.deleted_at.is_(None)
    if q and (term := q.strip()):
        identifier: UUID | None
        try:
            identifier = UUID(term)
        except ValueError:
            identifier = None
        search: ColumnElement[bool] = User.email.icontains(term, autoescape=True)
        if identifier is not None:
            search = or_(search, User.id == identifier)
        predicate = predicate & search
    total = await session.scalar(select(func.count()).select_from(User).where(predicate))
    users = (
        await session.scalars(
            select(User)
            .where(predicate)
            .order_by(User.created_at.desc(), User.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    return AdminUserPage(
        users=[_user_response(user) for user in users],
        page=page,
        page_size=page_size,
        total=total or 0,
    )


@router.get("/users/{user_id}", response_model=AdminUserResponse)
async def get_user(user_id: UUID, _auth: SiteAdminAuth, session: DBSession) -> AdminUserResponse:
    return _user_response(await _target(session, user_id, lock=False))


@router.get("/users/{user_id}/roles", response_model=DelegatedRolesResponse)
async def get_delegated_roles(
    user_id: UUID, _auth: SiteAdminAuth, session: DBSession
) -> DelegatedRolesResponse:
    return _roles_response(await _target(session, user_id, lock=False))


@router.patch("/users/{user_id}/roles", response_model=DelegatedRolesResponse)
async def update_delegated_roles(
    user_id: UUID,
    payload: DelegatedRolesUpdate,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
) -> DelegatedRolesResponse:
    if user_id == auth.user.id:
        raise auth_error("ADMIN_SELF_ROLE_CHANGE_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    async with session.begin():
        actor = await _locked_admin(session, auth.user.id)
        user = await _target(session, user_id, lock=True)
        if user.is_owner_admin:
            raise auth_error("ADMIN_OWNER_ROLE_CHANGE_FORBIDDEN", status.HTTP_403_FORBIDDEN)
        if not actor.is_owner_admin and (
            user.is_site_admin or "is_site_admin" in payload.model_fields_set
        ):
            raise auth_error("ADMIN_SITE_ROLE_PROTECTED", status.HTTP_403_FORBIDDEN)
        if payload.is_site_admin and (
            user.status != UserStatus.ACTIVE or user.email_verified_at is None
        ):
            raise auth_error("ADMIN_ACTIVE_VERIFIED_REQUIRED", status.HTTP_409_CONFLICT)
        before = _roles_response(user).model_dump(mode="json")
        for field, value in payload.model_dump(exclude_none=True).items():
            setattr(user, field, value)
        after = _roles_response(user).model_dump(mode="json")
        audit(
            session,
            action="owner_admin.delegated_roles_updated",
            actor_user_id=auth.user.id,
            target_user_id=user.id,
            resource_type="role_assignment",
            resource_id=user.id,
            request_id=getattr(request.state, "request_id", None),
            metadata={"before": before, "after": after},
        )
    return _roles_response(user)


@router.patch("/users/{user_id}/status", response_model=AdminUserResponse)
async def update_user_status(
    user_id: UUID,
    payload: AccountStatusUpdate,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
) -> AdminUserResponse:
    if user_id == auth.user.id:
        raise auth_error("ADMIN_SELF_STATUS_CHANGE_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    async with session.begin():
        actor = await _locked_admin(session, auth.user.id)
        user = await _target(session, user_id, lock=True, include_pending_deletion=True)
        if user.is_site_admin and not actor.is_owner_admin:
            raise auth_error("ADMIN_SITE_ROLE_PROTECTED", status.HTTP_403_FORBIDDEN)
        if user.is_owner_admin:
            raise auth_error("ADMIN_OWNER_STATUS_CHANGE_FORBIDDEN", status.HTTP_403_FORBIDDEN)
        if payload.status == "active" and user.deleted_at is not None:
            raise auth_error("ADMIN_ACCOUNT_RECOVERY_REQUIRED", status.HTTP_409_CONFLICT)
        if payload.status == "active" and user.email_verified_at is None:
            raise auth_error("ADMIN_UNVERIFIED_ACTIVATION_FORBIDDEN", status.HTTP_409_CONFLICT)
        # A self-service recovery capability must never override an operator's later decision.
        await session.execute(
            update(AccountDeletionRequest)
            .where(
                AccountDeletionRequest.user_id == user.id,
                AccountDeletionRequest.cancelled_at.is_(None),
            )
            .values(recovery_invalidated_at=utcnow())
        )
        before = user.status
        user.status = payload.status
        revoked_sessions = 0
        if payload.status == "disabled":
            result = await session.execute(
                update(Session)
                .where(Session.user_id == user.id, Session.revoked_at.is_(None))
                .values(revoked_at=utcnow())
            )
            revoked_sessions = int(getattr(result, "rowcount", 0) or 0)
        if before != user.status and user.email_verified_at is not None and not user.deleted_at:
            await enqueue_moderation_email(
                session,
                request.app.state.settings,
                recipient_id=user.id,
                notice=ModerationNotice.DISABLED
                if payload.status == "disabled"
                else ModerationNotice.RESTORED,
                event_id=uuid4(),
            )
        audit(
            session,
            action="owner_admin.user_status_updated",
            actor_user_id=auth.user.id,
            target_user_id=user.id,
            resource_type="user_access",
            resource_id=user.id,
            request_id=getattr(request.state, "request_id", None),
            metadata={
                "before": {"status": before},
                "after": {"status": user.status},
                "revoked_sessions": revoked_sessions,
            },
        )
    return _user_response(user)


@router.get("/invitations", response_model=InvitationPage)
async def list_invitations(
    _auth: SiteAdminAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> InvitationPage:
    total = await session.scalar(select(func.count()).select_from(ClosedAlphaInvitation))
    invitations = (
        await session.scalars(
            select(ClosedAlphaInvitation)
            .order_by(ClosedAlphaInvitation.created_at.desc(), ClosedAlphaInvitation.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    return InvitationPage(
        invitations=[_invitation_response(invitation) for invitation in invitations],
        page=page,
        page_size=page_size,
        total=total or 0,
    )


@router.post("/invitations", response_model=InvitationResponse, status_code=201)
async def create_invitation(
    payload: InvitationCreate,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
) -> InvitationResponse:
    try:
        email = normalize_email(payload.email)
    except ValueError as exc:
        raise auth_error("AUTH_EMAIL_INVALID", status.HTTP_422_UNPROCESSABLE_ENTITY) from exc
    settings = cast(Settings, request.app.state.settings)
    digest = invitation_email_digest(email, settings)
    async with session.begin():
        await _locked_admin(session, auth.user.id)
        if await session.scalar(select(User.id).where(User.email == email)) is not None:
            raise auth_error("ADMIN_INVITATION_ACCOUNT_EXISTS", status.HTTP_409_CONFLICT)
        invitation = await session.scalar(
            select(ClosedAlphaInvitation)
            .where(ClosedAlphaInvitation.email_digest == digest)
            .with_for_update()
        )
        if invitation is not None and invitation.accepted_at is not None:
            raise auth_error("ADMIN_INVITATION_ACCEPTED", status.HTTP_409_CONFLICT)
        if invitation is not None and invitation.revoked_at is None:
            raise auth_error("ADMIN_INVITATION_ACTIVE", status.HTTP_409_CONFLICT)
        before = "missing" if invitation is None else "revoked"
        if invitation is None:
            invitation = ClosedAlphaInvitation(email_digest=digest)
            session.add(invitation)
            await session.flush()
        else:
            invitation.revoked_at = None
        audit(
            session,
            action="owner_admin.invitation_granted",
            actor_user_id=auth.user.id,
            target_user_id=None,
            resource_type="closed_alpha_invitation",
            resource_id=invitation.id,
            request_id=getattr(request.state, "request_id", None),
            metadata={"before": {"state": before}, "after": {"state": "active"}},
        )
    return _invitation_response(invitation)


@router.delete("/invitations/{invitation_id}", response_model=InvitationResponse)
async def revoke_invitation(
    invitation_id: UUID,
    request: Request,
    auth: SiteAdminUnsafeAuth,
    session: DBSession,
) -> InvitationResponse:
    async with session.begin():
        await _locked_admin(session, auth.user.id)
        invitation = await session.scalar(
            select(ClosedAlphaInvitation)
            .where(ClosedAlphaInvitation.id == invitation_id)
            .with_for_update()
        )
        if invitation is None:
            raise auth_error("ADMIN_INVITATION_NOT_FOUND", status.HTTP_404_NOT_FOUND)
        if invitation.accepted_at is not None:
            raise auth_error("ADMIN_INVITATION_ACCEPTED", status.HTTP_409_CONFLICT)
        if invitation.revoked_at is not None:
            raise auth_error("ADMIN_INVITATION_REVOKED", status.HTTP_409_CONFLICT)
        invitation.revoked_at = utcnow()
        audit(
            session,
            action="owner_admin.invitation_revoked",
            actor_user_id=auth.user.id,
            target_user_id=None,
            resource_type="closed_alpha_invitation",
            resource_id=invitation.id,
            request_id=getattr(request.state, "request_id", None),
            metadata={"before": {"state": "active"}, "after": {"state": "revoked"}},
        )
    return _invitation_response(invitation)


@router.get("/audit", response_model=AuditEventPage)
async def list_admin_audit(
    _auth: SiteAdminAuth,
    session: DBSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> AuditEventPage:
    predicate = or_(*(AuditEvent.action.startswith(prefix) for prefix in ADMIN_AUDIT_PREFIXES))
    total = await session.scalar(select(func.count()).select_from(AuditEvent).where(predicate))
    events = (
        await session.scalars(
            select(AuditEvent)
            .where(predicate)
            .order_by(AuditEvent.created_at.desc(), AuditEvent.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    return AuditEventPage(
        events=[
            AuditEventResponse(
                id=event.id,
                actor_user_id=event.actor_user_id,
                target_user_id=event.target_user_id,
                action=event.action,
                resource_type=event.resource_type,
                resource_id=event.resource_id,
                metadata=event.metadata_json,
                created_at=event.created_at,
            )
            for event in events
        ],
        page=page,
        page_size=page_size,
        total=total or 0,
    )
