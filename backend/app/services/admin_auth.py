"""
Admin authentication for the settings panel.

- Password is verified with bcrypt against a hash stored in Redis (seeded from
  ADMIN_PASSWORD on first boot). The plaintext password is never stored.
- A successful login returns a signed JWT session token (HS256). Every admin
  write endpoint requires a valid, unexpired token.
- The admin password itself can be changed from within the panel (re-hashes
  into Redis); ADMIN_USERNAME and the JWT secret stay in .env.

This is intentionally simple and single-admin — appropriate for one operator
managing their own deployment. It is NOT a multi-user account system.
"""
from __future__ import annotations

import secrets
import time

import jwt
from passlib.context import CryptContext

from app.config import settings
from app.services.cache import get_redis

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

_PW_HASH_KEY = "admin:password_hash"

# Per-process JWT secret fallback if none configured (sessions then reset on
# restart, which is acceptable for a single instance).
_RUNTIME_SECRET = settings.admin_jwt_secret or secrets.token_urlsafe(48)


def _jwt_secret() -> str:
    return settings.admin_jwt_secret or _RUNTIME_SECRET


class AdminAuthError(Exception):
    pass


async def ensure_seeded() -> None:
    """On startup: if no password hash exists yet in Redis and ADMIN_PASSWORD
    is configured, seed it. Idempotent."""
    if not settings.admin_password:
        return  # panel disabled until a password is set
    r = get_redis()
    existing = await r.get(_PW_HASH_KEY)
    if not existing:
        await r.set(_PW_HASH_KEY, _pwd.hash(settings.admin_password))


async def _current_hash() -> str | None:
    return await get_redis().get(_PW_HASH_KEY)


async def is_enabled() -> bool:
    """The panel is enabled only if a password has been configured/seeded."""
    if not settings.admin_password:
        # still allow if a hash was set previously (e.g. password later blanked)
        return bool(await _current_hash())
    return True


async def verify_login(username: str, password: str) -> str:
    """Validate credentials; return a signed session token on success."""
    if not await is_enabled():
        raise AdminAuthError("Admin panel is not configured (set ADMIN_PASSWORD).")

    if username != settings.admin_username:
        raise AdminAuthError("Invalid username or password.")

    hashed = await _current_hash()
    if not hashed or not _pwd.verify(password, hashed):
        raise AdminAuthError("Invalid username or password.")

    now = int(time.time())
    payload = {
        "sub": username,
        "iat": now,
        "exp": now + settings.admin_session_hours * 3600,
        "scope": "admin",
    }
    return jwt.encode(payload, _jwt_secret(), algorithm="HS256")


def verify_token(token: str) -> dict:
    """Decode + validate a session token. Raises on invalid/expired."""
    try:
        payload = jwt.decode(token, _jwt_secret(), algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise AdminAuthError("Session expired — please log in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise AdminAuthError("Invalid session.") from exc
    if payload.get("scope") != "admin":
        raise AdminAuthError("Invalid session scope.")
    return payload


async def change_password(current_password: str, new_password: str) -> None:
    """Change the admin password from within the panel."""
    hashed = await _current_hash()
    if not hashed or not _pwd.verify(current_password, hashed):
        raise AdminAuthError("Current password is incorrect.")
    if len(new_password) < 8:
        raise AdminAuthError("New password must be at least 8 characters.")
    await get_redis().set(_PW_HASH_KEY, _pwd.hash(new_password))
