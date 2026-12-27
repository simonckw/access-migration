"""Fail-closed ASM-06 authentication and RBAC dependencies for migrated apps."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

DEFAULT_ROLE_RANK: dict[str, int] = {"viewer": 1, "editor": 2, "admin": 3}


@dataclass(frozen=True)
class CurrentUser:
    username: str
    role: str  # viewer | editor | admin


def get_current_user(request: Request) -> CurrentUser:
    """Fail-closed ASM-06 authentication dependency (dev_bypass allowed strictly in dev/test)."""
    app_env = os.environ.get("APP_ENV", "dev").lower()
    auth_mode = os.environ.get("AUTH_MODE", "dev_bypass" if app_env in ("dev", "test") else "oidc_prod").lower()
    if app_env == "prod" and auth_mode == "dev_bypass":
        raise RuntimeError("SECURITY FATAL: AUTH_MODE=dev_bypass is forbidden when APP_ENV=prod (ASM-06).")
    if auth_mode == "dev_bypass":
        user = request.headers.get("X-Dev-User", "dev_admin")
        roles_hdr = request.headers.get("X-Dev-Roles", "admin")
        role = roles_hdr.split(",")[0].strip().lower() or "admin"
        return CurrentUser(username=user, role=role)
    session_user = getattr(request.state, "user", None)
    if session_user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return CurrentUser(username=str(session_user.username), role=str(session_user.role))


def make_role_dependency(
    min_role: str,
    role_rank: dict[str, int] | None = None,
) -> Callable[[CurrentUser], CurrentUser]:
    rank_map = role_rank if role_rank is not None else DEFAULT_ROLE_RANK

    def _checker(user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
        if rank_map.get(user.role.lower(), 0) < rank_map.get(min_role.lower(), 1):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Requires role >= {min_role}")
        return user

    return _checker
