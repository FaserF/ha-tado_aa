"""Tests for Tado Auto-Assist multi-account migration & official Tado detection."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.tado_aa.migration import detect_legacy_tado_addon, stop_legacy_tado_addon


@pytest.mark.asyncio
async def test_tado_multi_account_migration_and_official_tado() -> None:
    """Test detecting multi-account legacy tado_aa add-on and official tado entry."""
    session = MagicMock()
    resp_get = MagicMock()
    resp_get.status = 200
    resp_get.json = AsyncMock(
        return_value={
            "data": {
                "version": "2.5.0",
                "state": "started",
                "options": {
                    "username": "kai.sissmeir@gmail.com",
                    "password": "p1",
                    "minTemp": 5,
                    "maxTemp": 25,
                    "accounts": [
                        {"username": "blueskywolf00@gmail.com", "password": "p2", "minTemp": 6, "maxTemp": 24}
                    ],
                },
            }
        }
    )
    cm_get = MagicMock()
    cm_get.__aenter__ = AsyncMock(return_value=resp_get)
    cm_get.__aexit__ = AsyncMock(return_value=False)

    resp_post = MagicMock()
    resp_post.status = 200
    cm_post = MagicMock()
    cm_post.__aenter__ = AsyncMock(return_value=resp_post)
    cm_post.__aexit__ = AsyncMock(return_value=False)

    session.get = MagicMock(return_value=cm_get)
    session.post = MagicMock(return_value=cm_post)

    hass = MagicMock()
    official_entry = MagicMock()
    official_entry.data = {"username": "official@example.com", "refresh_token": "rt_1"}
    official_entry.options = {}
    hass.config_entries.async_entries = MagicMock(return_value=[official_entry])

    with patch.dict("os.environ", {"SUPERVISOR_TOKEN": "tok"}):
        data = await detect_legacy_tado_addon(session, hass)
        assert data.found is True
        assert data.official_tado_found is True
        assert len(data.accounts) == 3
        assert {a.username for a in data.accounts} == {
            "official@example.com",
            "kai.sissmeir@gmail.com",
            "blueskywolf00@gmail.com",
        }
        assert await stop_legacy_tado_addon(session, data.slug) is True
