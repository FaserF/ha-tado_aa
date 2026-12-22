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
                        {
                            "username": "blueskywolf00@gmail.com",
                            "password": "p2",
                            "minTemp": 6,
                            "maxTemp": 24,
                        }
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
        data = await detect_legacy_tado_addon(session, hass, allow_supervisor_api=True)
        assert data.found is True
        assert data.official_tado_found is True
        assert len(data.accounts) == 3
        assert {a.username for a in data.accounts} == {
            "official@example.com",
            "kai.sissmeir@gmail.com",
            "blueskywolf00@gmail.com",
        }
        assert await stop_legacy_tado_addon(session, data.slug, allow_supervisor_api=True) is True


@pytest.mark.asyncio
async def test_ensure_marketplace_repo() -> None:
    """Test automatic Marketplace repository registration."""
    from custom_components.tado_aa import async_ensure_marketplace_repo

    manager = MagicMock()
    manager.repositories = {}
    manager.async_register_repository = AsyncMock()
    hass = MagicMock()
    hass.data = {"marketplace": manager}

    assert await async_ensure_marketplace_repo(hass) is True
    manager.async_register_repository.assert_awaited_once_with("FaserF/ha-tado_aa", "integration")

    existing = MagicMock()
    existing.data.full_name = "FaserF/ha-tado_aa"
    manager.repositories = {"123": existing}
    manager.async_register_repository.reset_mock()
    assert await async_ensure_marketplace_repo(hass) is True
    manager.async_register_repository.assert_not_awaited()
