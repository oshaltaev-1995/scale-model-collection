"""Narrow application Owner/Admin authorization dependencies."""

from typing import Annotated

from fastapi import Depends, status

from scale_model_collection.auth import (
    AuthenticatedContext,
    CurrentAuth,
    UnsafeAuth,
    auth_error,
)


def enforce_owner_admin(auth: AuthenticatedContext) -> AuthenticatedContext:
    if not auth.user.is_owner_admin:
        raise auth_error("ADMIN_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    return auth


async def require_owner_admin(auth: CurrentAuth) -> AuthenticatedContext:
    return enforce_owner_admin(auth)


async def require_owner_admin_unsafe(auth: UnsafeAuth) -> AuthenticatedContext:
    return enforce_owner_admin(auth)


OwnerAdminAuth = Annotated[AuthenticatedContext, Depends(require_owner_admin)]
OwnerAdminUnsafeAuth = Annotated[AuthenticatedContext, Depends(require_owner_admin_unsafe)]


def enforce_site_admin(auth: AuthenticatedContext) -> AuthenticatedContext:
    if not auth.user.can_administer_site:
        raise auth_error("ADMIN_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    return auth


async def require_site_admin(auth: CurrentAuth) -> AuthenticatedContext:
    return enforce_site_admin(auth)


async def require_site_admin_unsafe(auth: UnsafeAuth) -> AuthenticatedContext:
    return enforce_site_admin(auth)


SiteAdminAuth = Annotated[AuthenticatedContext, Depends(require_site_admin)]
SiteAdminUnsafeAuth = Annotated[AuthenticatedContext, Depends(require_site_admin_unsafe)]
