"""
Provider factory. Returns the configured fundamentals provider.

Today only "mock" exists. To add a real source later, implement
FundamentalsProvider in a new module (e.g. providers/indianapi.py) and add one
line here — no other code changes.
"""
from __future__ import annotations

from app.config import settings
from app.providers.base import FundamentalsProvider
from app.providers.mock import MockProvider

_provider: FundamentalsProvider | None = None


def get_provider() -> FundamentalsProvider:
    global _provider
    if _provider is None:
        name = (settings.fundamentals_provider or "mock").lower()
        if name == "mock":
            _provider = MockProvider()
        # elif name == "indianapi":
        #     from app.providers.indianapi import IndianApiProvider
        #     _provider = IndianApiProvider(settings.fundamentals_api_key, settings.fundamentals_api_base_url)
        else:
            # Unknown provider configured -> fall back to mock rather than crash.
            _provider = MockProvider()
    return _provider


async def close_provider() -> None:
    global _provider
    if _provider is not None:
        await _provider.aclose()
        _provider = None
