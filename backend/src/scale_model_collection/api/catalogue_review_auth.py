"""Narrow server-enforced Catalogue reviewer dependencies."""

from typing import Annotated

from fastapi import Depends, status

from scale_model_collection.auth import (
    AuthenticatedContext,
    CurrentAuth,
    UnsafeAuth,
    auth_error,
)


async def require_catalogue_reviewer(auth: CurrentAuth) -> AuthenticatedContext:
    if not (auth.user.is_catalogue_reviewer or auth.user.is_owner_admin):
        raise auth_error("CATALOGUE_REVIEW_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    return auth


async def require_catalogue_reviewer_unsafe(auth: UnsafeAuth) -> AuthenticatedContext:
    if not (auth.user.is_catalogue_reviewer or auth.user.is_owner_admin):
        raise auth_error("CATALOGUE_REVIEW_FORBIDDEN", status.HTTP_403_FORBIDDEN)
    return auth


ReviewerAuth = Annotated[AuthenticatedContext, Depends(require_catalogue_reviewer)]
ReviewerUnsafeAuth = Annotated[AuthenticatedContext, Depends(require_catalogue_reviewer_unsafe)]
