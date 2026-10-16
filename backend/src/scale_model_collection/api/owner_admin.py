"""Minimal audited role delegation API for an existing Owner/Admin."""

from uuid import UUID

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import select

from scale_model_collection.api.owner_admin_auth import OwnerAdminAuth, OwnerAdminUnsafeAuth
from scale_model_collection.auth import DBSession, audit, auth_error
from scale_model_collection.models import User, UserStatus

router = APIRouter(prefix="/api/v1/admin/users", tags=["application-admin"])


class DelegatedRolesResponse(BaseModel):
    user_id: UUID
    closed_alpha_participant: bool
    is_catalogue_reviewer: bool
    is_community_moderator: bool


class DelegatedRolesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    closed_alpha_participant: bool | None = None
    is_catalogue_reviewer: bool | None = None
    is_community_moderator: bool | None = None

    @model_validator(mode="after")
    def require_change(self) -> DelegatedRolesUpdate:
        if all(value is None for value in self.model_dump().values()):
            raise ValueError("at least one delegated role is required")
        return self


def _response(user: User) -> DelegatedRolesResponse:
    return DelegatedRolesResponse(
        user_id=user.id,
        closed_alpha_participant=user.closed_alpha_participant,
        is_catalogue_reviewer=user.is_catalogue_reviewer,
        is_community_moderator=user.is_community_moderator,
    )


async def _target(session: DBSession, user_id: UUID, *, lock: bool) -> User:
    statement = select(User).where(
        User.id == user_id,
        User.status == UserStatus.ACTIVE,
        User.deleted_at.is_(None),
    )
    if lock:
        statement = statement.with_for_update()
    user = await session.scalar(statement)
    if user is None:
        raise auth_error("ADMIN_TARGET_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    return user


@router.get("/{user_id}/roles", response_model=DelegatedRolesResponse)
async def get_delegated_roles(
    user_id: UUID, _auth: OwnerAdminAuth, session: DBSession
) -> DelegatedRolesResponse:
    return _response(await _target(session, user_id, lock=False))


@router.patch("/{user_id}/roles", response_model=DelegatedRolesResponse)
async def update_delegated_roles(
    user_id: UUID,
    payload: DelegatedRolesUpdate,
    request: Request,
    auth: OwnerAdminUnsafeAuth,
    session: DBSession,
) -> DelegatedRolesResponse:
    if user_id == auth.user.id:
        raise auth_error("ADMIN_SELF_ROLE_CHANGE_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    async with session.begin():
        owner = await session.scalar(select(User).where(User.id == auth.user.id).with_for_update())
        if (
            owner is None
            or owner.status != UserStatus.ACTIVE
            or owner.deleted_at is not None
            or not owner.is_owner_admin
        ):
            raise auth_error("ADMIN_FORBIDDEN", status.HTTP_403_FORBIDDEN)
        user = await _target(session, user_id, lock=True)
        if user.is_owner_admin:
            raise auth_error("ADMIN_OWNER_ROLE_CHANGE_FORBIDDEN", status.HTTP_403_FORBIDDEN)
        before = _response(user).model_dump(mode="json")
        for field, value in payload.model_dump(exclude_none=True).items():
            setattr(user, field, value)
        after = _response(user).model_dump(mode="json")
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
    return _response(user)
