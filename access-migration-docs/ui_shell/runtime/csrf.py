"""Double-submit cookie CSRF guard for migrated apps (SPEC-04 Sec. 2)."""

from __future__ import annotations

import os
import secrets

from fastapi import HTTPException, Request, Response, status

CSRF_COOKIE_NAME = "mig_csrf"


def ensure_csrf_token(request: Request) -> str:
    return request.cookies.get(CSRF_COOKIE_NAME) or secrets.token_urlsafe(24)


def attach_csrf_cookie(response: Response, token: str) -> Response:
    response.set_cookie(CSRF_COOKIE_NAME, token, httponly=False, samesite="lax", path="/")
    return response


async def verify_csrf(request: Request) -> None:
    """Always enforced in prod and whenever the CSRF cookie is set."""
    cookie_tok = request.cookies.get(CSRF_COOKIE_NAME)
    app_env = os.environ.get("APP_ENV", "dev").lower()
    if not cookie_tok and app_env != "prod":
        return
    submitted = request.headers.get("X-CSRF-Token")
    ctype = request.headers.get("content-type", "")
    if not submitted and ("application/x-www-form-urlencoded" in ctype or "multipart/form-data" in ctype):
        form = await request.form()
        raw = form.get("csrf_token")
        submitted = str(raw) if raw is not None else None
    if not cookie_tok or not submitted or not secrets.compare_digest(cookie_tok, submitted):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF token validation failed.")
