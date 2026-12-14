"""Tests for Tado Auto-Assist migration."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.tado_aa.migration import detect_legacy_tado_addon, stop_legacy_tado_addon


@pytest.mark.asyncio
async def test_tado_addon_migration_and_stop() -> None:
    """Test detecting legacy tado_aa add-on and stopping it."""
    session = MagicMock()
    resp_get = MagicMock()
    resp_get.status = 200
    resp_get.json = AsyncMock(
        return_value={
            "data": {
                "version": "2.5.0",
                "state": "started",
                "options": {
                    "username": "tado@example.com",
                    "password": "secret",
                    "minTemp": 7,
                    "maxTemp": 23,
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

    with patch.dict("os.environ", {"SUPERVISOR_TOKEN": "tok"}):
        data = await detect_legacy_tado_addon(session)
        assert data.found is True
        assert data.username == "tado@example.com"
        assert data.min_temp == 7
        assert data.max_temp == 23
        assert await stop_legacy_tado_addon(session, data.slug) is True
