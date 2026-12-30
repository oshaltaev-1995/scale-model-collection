"""Translate deterministic submission policy decisions to stable API errors."""

from fastapi import status

from scale_model_collection.auth import auth_error
from scale_model_collection.community_text import rejection


def require_community_text(*values: str | None) -> None:
    for value in values:
        if value and (code := rejection(value)):
            raise auth_error(code, status.HTTP_422_UNPROCESSABLE_CONTENT)
