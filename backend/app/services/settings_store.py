"""
Runtime settings store for the admin panel.

The admin panel lets a non-technical user change API keys and site metadata
through a UI instead of editing .env. Those values are stored in Redis and
read at *runtime*, so a change takes effect immediately without a restart.

Resolution order for any setting:
    1. Redis override (set via the admin panel)  ← highest priority
    2. .env / environment value (the original bootstrap config)
    3. built-in default

This means: existing .env keys keep working out of the box, and the moment
someone saves a new key in the panel, the app starts using it live.

SECURITY NOTE: API keys are sensitive. They're stored in Redis (same trust
boundary as the rest of the app's cache). The admin panel only ever returns
keys *masked* (e.g. "sk-or-...últ4f2") to the browser — never the full secret —
so the UI can show "a key is set" without re-exposing it.
"""
from __future__ import annotations

import json

from app.config import settings as env_settings
from app.services.cache import get_redis

_OVERRIDES_KEY = "admin:settings_overrides"
_METADATA_KEY = "admin:site_metadata"

# Which settings the admin panel is allowed to override, mapped to the
# env-settings attribute they fall back to.
_KEY_FIELDS = {
    "dhan_access_token": "dhan_access_token",
    "dhan_client_id": "dhan_client_id",
    "openrouter_api_key": "openrouter_api_key",
    "openrouter_model": "openrouter_model",
}

# Default site metadata (used until the admin customises it).
_DEFAULT_METADATA = {
    "site_name": "OptionScope",
    "title": "OptionScope — NSE/BSE Option Chain Analytics",
    "description": (
        "Live option chain analytics for Indian markets: Max Pain, PCR, OI walls, "
        "IV, Greeks and an AI market brief. Analytical observations, not advice."
    ),
    "og_title": "OptionScope — Option Chain Analytics",
    "og_description": "Live NSE/BSE option chain analytics dashboard.",
    "og_image": "",  # absolute URL to a share image, optional
    "twitter_card": "summary_large_image",
}


# ---------------------------------------------------------------------------
# Key overrides
# ---------------------------------------------------------------------------

async def _get_overrides() -> dict:
    raw = await get_redis().get(_OVERRIDES_KEY)
    return json.loads(raw) if raw else {}


async def get_effective_value(field: str) -> str:
    """Resolve a single setting: Redis override → env → default."""
    if field not in _KEY_FIELDS:
        raise KeyError(f"{field} is not an overridable setting")
    overrides = await _get_overrides()
    if field in overrides and overrides[field] != "":
        return overrides[field]
    return getattr(env_settings, _KEY_FIELDS[field], "")


async def set_override(field: str, value: str) -> None:
    if field not in _KEY_FIELDS:
        raise KeyError(f"{field} is not an overridable setting")
    overrides = await _get_overrides()
    overrides[field] = value
    await get_redis().set(_OVERRIDES_KEY, json.dumps(overrides))


async def clear_override(field: str) -> None:
    """Remove an override so the setting falls back to .env (used for the
    'remove key' action — e.g. disabling the OpenRouter brief)."""
    if field not in _KEY_FIELDS:
        raise KeyError(f"{field} is not an overridable setting")
    overrides = await _get_overrides()
    if field in overrides:
        del overrides[field]
        await get_redis().set(_OVERRIDES_KEY, json.dumps(overrides))


def mask_secret(value: str) -> str:
    """Mask a key for display: keep a hint, hide the rest. Never send full
    secrets back to the browser."""
    if not value:
        return ""
    if len(value) <= 8:
        return "••••"
    return f"{value[:4]}••••{value[-4:]}"


async def get_keys_status() -> dict:
    """For the admin UI: which keys are set + a masked preview + their source."""
    out = {}
    overrides = await _get_overrides()
    for field in _KEY_FIELDS:
        override_val = overrides.get(field, "")
        env_val = getattr(env_settings, _KEY_FIELDS[field], "")
        effective = override_val or env_val
        source = "panel" if override_val else ("env" if env_val else "unset")
        out[field] = {
            "is_set": bool(effective),
            "masked": mask_secret(effective) if field.endswith(("token", "key")) else effective,
            "source": source,
        }
    return out


# ---------------------------------------------------------------------------
# Site metadata
# ---------------------------------------------------------------------------

async def get_metadata() -> dict:
    raw = await get_redis().get(_METADATA_KEY)
    stored = json.loads(raw) if raw else {}
    # Merge stored over defaults so new default fields appear automatically.
    return {**_DEFAULT_METADATA, **stored}


async def set_metadata(meta: dict) -> dict:
    current = await get_metadata()
    # Only accept known fields.
    allowed = {k: v for k, v in meta.items() if k in _DEFAULT_METADATA}
    merged = {**current, **allowed}
    await get_redis().set(_METADATA_KEY, json.dumps(merged))
    return merged
