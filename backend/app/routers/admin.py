"""
Admin panel API.

  POST /api/admin/login           - username+password -> session token
  GET  /api/admin/status          - is the panel enabled? (public, no secrets)
  GET  /api/admin/keys            - masked key status            [auth]
  PUT  /api/admin/keys/{field}    - set a key override           [auth]
  DELETE /api/admin/keys/{field}  - remove an override (-> .env)  [auth]
  GET  /api/admin/metadata        - current site metadata        [auth]
  PUT  /api/admin/metadata        - update site metadata         [auth]
  POST /api/admin/password        - change admin password        [auth]

All write endpoints require a valid Bearer session token from /login.
Keys are returned MASKED only — the full secret never leaves the server.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from app.services import admin_auth, settings_store

router = APIRouter(prefix="/api/admin", tags=["admin"])


# ---- auth dependency -------------------------------------------------------

async def require_admin(authorization: str = Header(default="")) -> dict:
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing admin session token.")
    token = authorization.split(" ", 1)[1].strip()
    try:
        return admin_auth.verify_token(token)
    except admin_auth.AdminAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


# ---- request models --------------------------------------------------------

class LoginRequest(BaseModel):
    username: str
    password: str


class KeyValue(BaseModel):
    value: str


class MetadataUpdate(BaseModel):
    site_name: str | None = None
    title: str | None = None
    description: str | None = None
    og_title: str | None = None
    og_description: str | None = None
    og_image: str | None = None
    twitter_card: str | None = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


# ---- endpoints -------------------------------------------------------------

@router.get("/status")
async def admin_status() -> dict:
    """Public: tells the frontend whether the admin panel is usable at all
    (so it can show a 'not configured' message instead of a broken login)."""
    return {"enabled": await admin_auth.is_enabled()}


@router.post("/login")
async def login(req: LoginRequest) -> dict:
    try:
        token = await admin_auth.verify_login(req.username, req.password)
    except admin_auth.AdminAuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    return {"token": token}


@router.get("/keys")
async def get_keys(_: dict = Depends(require_admin)) -> dict:
    return await settings_store.get_keys_status()


@router.put("/keys/{field}")
async def set_key(field: str, body: KeyValue, _: dict = Depends(require_admin)) -> dict:
    try:
        await settings_store.set_override(field, body.value.strip())
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return await settings_store.get_keys_status()


@router.delete("/keys/{field}")
async def remove_key(field: str, _: dict = Depends(require_admin)) -> dict:
    try:
        await settings_store.clear_override(field)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return await settings_store.get_keys_status()


@router.get("/metadata")
async def get_metadata(_: dict = Depends(require_admin)) -> dict:
    return await settings_store.get_metadata()


@router.put("/metadata")
async def update_metadata(body: MetadataUpdate, _: dict = Depends(require_admin)) -> dict:
    provided = {k: v for k, v in body.model_dump().items() if v is not None}
    return await settings_store.set_metadata(provided)


@router.post("/password")
async def change_password(body: PasswordChange, _: dict = Depends(require_admin)) -> dict:
    try:
        await admin_auth.change_password(body.current_password, body.new_password)
    except admin_auth.AdminAuthError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True}


# ---- public metadata (for injecting into the served page) ------------------

public_router = APIRouter(tags=["admin"])


@public_router.get("/api/site-metadata")
async def public_site_metadata() -> dict:
    """Public, non-secret: the current site metadata, so the frontend can set
    the page title/description/social tags at runtime."""
    return await settings_store.get_metadata()
