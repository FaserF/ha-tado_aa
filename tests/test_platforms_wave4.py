"""Wave 4 behavioral tests for Tado Auto-Assist button, sensor, and switch platforms."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.tado_aa import button, const, sensor, switch


def _make_coord() -> tuple[MagicMock, MagicMock]:
    entry = MagicMock()
    entry.entry_id = "tado-1"
    entry.data = {const.CONF_AUTO_ASSIST_ENABLED: True}
    entry.options = {const.CONF_ENABLE_TEMP_LIMIT: False}
    coord = MagicMock()
    coord.entry = entry
    coord.data = {"presence": "HOME", "open_windows": 2, "zones_count": 4}
    coord.async_request_refresh = AsyncMock()
    return coord, entry


@pytest.mark.asyncio
async def test_tado_aa_button_sensor_and_switch() -> None:
    coord, entry = _make_coord()
    hass = MagicMock()
    hass.data = {const.DOMAIN: {entry.entry_id: coord}}
    hass.config_entries.async_update_entry = MagicMock()

    btns: list = []
    await button.async_setup_entry(hass, entry, btns.extend)
    assert len(btns) == 1
    await btns[0].async_press()
    coord.async_request_refresh.assert_awaited_once()

    sensors: list = []
    await sensor.async_setup_entry(hass, entry, sensors.extend)
    assert [s.native_value for s in sensors] == ["HOME", 2, 4]

    switches: list = []
    await switch.async_setup_entry(hass, entry, switches.extend)
    assert len(switches) == 2
    switches[0].hass = hass
    switches[1].hass = hass
    assert switches[0].is_on is True
    assert switches[1].is_on is False
    await switches[0].async_turn_off()
    await switches[1].async_turn_on()
    assert hass.config_entries.async_update_entry.call_count == 2


@pytest.mark.asyncio
async def test_tado_aa_repairs_flow(monkeypatch) -> None:
    from custom_components.tado_aa import repairs

    created: list = []
    deleted: list = []
    monkeypatch.setattr(
        repairs.ir, "async_create_issue", lambda *a, **kw: created.append((a, kw))
    )
    monkeypatch.setattr(
        repairs.ir, "async_delete_issue", lambda *a, **kw: deleted.append(a)
    )

    hass = MagicMock()
    repairs.create_legacy_addon_issue(hass, "e1", "tado_aa_slug")
    assert len(created) == 1
    repairs.clear_legacy_addon_issue(hass, "e1")
    assert len(deleted) == 1

    flow = await repairs.async_create_fix_flow(hass, "issue-1", None)
    assert flow is not None
