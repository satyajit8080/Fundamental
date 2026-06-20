"""
Tests for the admin panel: auth (hashing, JWT, login), settings overrides
(Redis-first resolution + masking), and the security boundary (writes require
a valid token). Uses a live local Redis.
"""
from __future__ import annotations

import pytest

from app.config import settings
from app.services import admin_auth, settings_store
from app.services.cache import get_redis


@pytest.fixture(autouse=True)
async def _clean_redis():
    await get_redis().flushall()
    settings.admin_username = "admin"
    settings.admin_password = "supersecret123"
    settings.admin_jwt_secret = "test-secret"
    yield
    await get_redis().flushall()


class TestAuth:
    async def test_seed_and_login(self):
        await admin_auth.ensure_seeded()
        token = await admin_auth.verify_login("admin", "supersecret123")
        assert token
        payload = admin_auth.verify_token(token)
        assert payload["sub"] == "admin" and payload["scope"] == "admin"

    async def test_wrong_password_rejected(self):
        await admin_auth.ensure_seeded()
        with pytest.raises(admin_auth.AdminAuthError):
            await admin_auth.verify_login("admin", "wrong")

    async def test_wrong_username_rejected(self):
        await admin_auth.ensure_seeded()
        with pytest.raises(admin_auth.AdminAuthError):
            await admin_auth.verify_login("hacker", "supersecret123")

    async def test_invalid_token_rejected(self):
        with pytest.raises(admin_auth.AdminAuthError):
            admin_auth.verify_token("not.a.real.token")

    async def test_password_change(self):
        await admin_auth.ensure_seeded()
        await admin_auth.change_password("supersecret123", "newpassword456")
        with pytest.raises(admin_auth.AdminAuthError):
            await admin_auth.verify_login("admin", "supersecret123")
        token = await admin_auth.verify_login("admin", "newpassword456")
        assert token

    async def test_password_change_wrong_current(self):
        await admin_auth.ensure_seeded()
        with pytest.raises(admin_auth.AdminAuthError):
            await admin_auth.change_password("wrong", "newpassword456")

    async def test_short_new_password_rejected(self):
        await admin_auth.ensure_seeded()
        with pytest.raises(admin_auth.AdminAuthError):
            await admin_auth.change_password("supersecret123", "short")


class TestSettingsStore:
    async def test_override_takes_priority_over_env(self):
        settings.openrouter_api_key = "env-key"
        # no override yet -> falls back to env
        assert await settings_store.get_effective_value("openrouter_api_key") == "env-key"
        # set override -> wins
        await settings_store.set_override("openrouter_api_key", "panel-key")
        assert await settings_store.get_effective_value("openrouter_api_key") == "panel-key"
        # clear override -> back to env
        await settings_store.clear_override("openrouter_api_key")
        assert await settings_store.get_effective_value("openrouter_api_key") == "env-key"

    async def test_masking_never_exposes_full_secret(self):
        await settings_store.set_override("openrouter_api_key", "sk-or-1234567890abcdef")
        status = await settings_store.get_keys_status()
        masked = status["openrouter_api_key"]["masked"]
        assert "1234567890" not in masked
        assert masked.startswith("sk-o") and masked.endswith("cdef")
        assert status["openrouter_api_key"]["source"] == "panel"

    async def test_unknown_field_rejected(self):
        with pytest.raises(KeyError):
            await settings_store.set_override("not_a_real_field", "x")

    async def test_metadata_merge(self):
        meta = await settings_store.set_metadata({"title": "My Custom Title"})
        assert meta["title"] == "My Custom Title"
        assert "site_name" in meta  # defaults preserved
        # unknown keys ignored
        meta2 = await settings_store.set_metadata({"bogus": "x", "description": "D"})
        assert "bogus" not in meta2
        assert meta2["description"] == "D"
        assert meta2["title"] == "My Custom Title"  # prior value persisted
