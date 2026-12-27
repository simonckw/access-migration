"""Shared FastAPI runtime (auth, CSRF, templates, and core route binder) for migrated apps."""

from .auth import DEFAULT_ROLE_RANK, CurrentUser, get_current_user, make_role_dependency
from .csrf import CSRF_COOKIE_NAME, attach_csrf_cookie, ensure_csrf_token, verify_csrf
from .router_factory import AppRuntimeBundle, create_app_router, load_runtime_meta
from .templates import build_app_templates

__all__ = [
    "CSRF_COOKIE_NAME",
    "DEFAULT_ROLE_RANK",
    "AppRuntimeBundle",
    "CurrentUser",
    "attach_csrf_cookie",
    "build_app_templates",
    "create_app_router",
    "ensure_csrf_token",
    "get_current_user",
    "load_runtime_meta",
    "make_role_dependency",
    "verify_csrf",
]
