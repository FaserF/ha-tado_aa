"""Wave 4 coordinator & setup tests for Tado Auto-Assist (>= 70% coverage)."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.tado_aa import const, coordinator


@pytest.fixture(autouse=True)
def _setup_frame_helper() -> Iterator[None]:
    """Initialize HA frame helper when homeassistant is installed."""
    try:
        from homeassistant.helpers import frame

        hass = MagicMock()
        hass.loop_thread_id = threading.get_ident()
        frame.async_setup(hass)
    except Exception:
        yield
        return
    try:
        yield
    finally:
        frame._hass.hass = None


def _make_entry(data=None, options=None) -> MagicMock:
    entry = MagicMock()
    entry.entry_id = "tado-coord-1"
    entry.data = (
        data if data is not None else {const.CONF_USERNAME: "u@e.de", const.CONF_PASSWORD: "pw"}
    )
    entry.options = options if options is not None else {}
    return entry


def test_coordinator_account_properties_and_fallback() -> None:
    hass = MagicMock()
    coord = coordinator.TadoAACoordinator(hass, _make_entry())
    assert len(coord.accounts) == 1
    assert coord.auto_assist_enabled is True
    assert coord.enable_temp_limit is True
    assert coord.min_temp == const.DEFAULT_MIN_TEMP
    assert coord.max_temp == const.DEFAULT_MAX_TEMP

    multi = _make_entry(
        options={"accounts": [{const.CONF_USERNAME: "a"}, {const.CONF_USERNAME: "b"}]}
    )
    assert len(coordinator.TadoAACoordinator(hass, multi).accounts) == 2

    empty = _make_entry(data={}, options={})
    assert coordinator.TadoAACoordinator(hass, empty).accounts == []


def test_coordinator_run_account_sync_actions_and_mfa(monkeypatch) -> None:
    hass = MagicMock()
    hass.config.path = lambda p: f"/tmp/{p}"
    entry = _make_entry(
        options={
            const.CONF_AUTO_ASSIST_ENABLED: True,
            const.CONF_ENABLE_TEMP_LIMIT: True,
            const.CONF_MIN_TEMP: 16,
            const.CONF_MAX_TEMP: 22,
        }
    )
    coord = coordinator.TadoAACoordinator(hass, entry)

    fake_client = MagicMock()
    fake_client.device_activation_status.return_value = "COMPLETED"
    fake_client.get_home_state.return_value = {"presence": "HOME"}
    fake_client.get_zones.return_value = [{"id": 1}, {"id": 2}]
    fake_client.get_state.side_effect = [
        {
            "openWindowDetected": True,
            "openWindow": False,
            "setting": {"temperature": {"celsius": 10}},
        },
        {"openWindowDetected": False, "setting": {"temperature": {"celsius": 26}}},
    ]
    fake_client.get_devices.return_value = [
        {"settings": {"geoTrackingEnabled": True}, "location": {"atHome": False}}
    ]

    with patch.object(coordinator, "create_tado_client", return_value=fake_client):
        res = coord._run_all_sync()
    assert res["presence"] == "AWAY"
    assert res["zones_count"] == 2
    assert res["open_windows"] == 1
    assert res["actions_taken"] == 4
    fake_client.set_open_window.assert_called_once_with(1)
    fake_client.set_zone_overlay.assert_any_call(1, 0, set_temp=16)
    fake_client.set_zone_overlay.assert_any_call(2, 0, set_temp=22)
    fake_client.set_away.assert_called_once()

    # MFA pending path
    mfa_client = MagicMock()
    mfa_client.device_activation_status.return_value = "PENDING"
    mfa_client.device_verification_url.return_value = ("https://verify", "CODE")
    coord._clients = {"u@e.de": mfa_client}
    mfa_res = coord._run_account_sync({const.CONF_USERNAME: "u@e.de"}, 0)
    assert mfa_res["presence"] == "PENDING_MFA"
    assert "user_code=CODE" in mfa_res["verification_url"]


@pytest.mark.asyncio
async def test_coordinator_async_update_data_and_legacy_issue() -> None:
    hass = MagicMock()
    hass.async_add_executor_job = AsyncMock(return_value={"presence": "HOME"})
    coord = coordinator.TadoAACoordinator(hass, _make_entry())
    addon_running = MagicMock(found=True, running=True, slug="tado_aa")
    addon_gone = MagicMock(found=False, running=False, slug="")

    with (
        patch.object(
            coordinator, "detect_legacy_tado_addon", AsyncMock(return_value=addon_running)
        ),
        patch.object(coordinator, "create_legacy_addon_issue") as m_create,
        patch.object(coordinator, "clear_legacy_addon_issue") as m_clear,
    ):
        assert await coord._async_update_data() == {"presence": "HOME"}
        m_create.assert_called_once()
        m_clear.assert_not_called()

    with (
        patch.object(coordinator, "detect_legacy_tado_addon", AsyncMock(return_value=addon_gone)),
        patch.object(coordinator, "clear_legacy_addon_issue") as m_clear,
    ):
        await coord._async_update_data()
        m_clear.assert_called_once()

    hass.async_add_executor_job = AsyncMock(side_effect=RuntimeError("boom"))
    with (
        patch.object(coordinator, "detect_legacy_tado_addon", AsyncMock(return_value=addon_gone)),
        patch.object(coordinator, "clear_legacy_addon_issue"),
        pytest.raises(Exception, match="boom"),
    ):
        await coord._async_update_data()


@pytest.mark.asyncio
async def test_init_setup_and_unload_entry() -> None:
    import custom_components.tado_aa as init_mod

    hass = MagicMock()
    hass.data = {}
    hass.is_running = True
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
    hass.config_entries.async_reload = AsyncMock()

    entry = _make_entry()
    entry.async_create_background_task = MagicMock(side_effect=lambda _h, coro, _n: coro.close())
    entry.async_on_unload = MagicMock()
    entry.add_update_listener = MagicMock()

    with patch.object(init_mod, "async_setup_frontend", AsyncMock(return_value=lambda: None)):
        assert await init_mod.async_setup_entry(hass, entry) is True
    assert entry.entry_id in hass.data[const.DOMAIN]

    await init_mod._async_update_listener(hass, entry)
    hass.config_entries.async_reload.assert_awaited_once_with(entry.entry_id)

    assert await init_mod.async_unload_entry(hass, entry) is True
    assert entry.entry_id not in hass.data[const.DOMAIN]


@pytest.mark.asyncio
async def test_repairs_flow_init_and_confirm(monkeypatch) -> None:
    from custom_components.tado_aa import repairs

    flow = repairs.LegacyAddonMigrationFlow()
    flow.hass = MagicMock()
    flow.data = {"entry_id": "e1", "slug": "legacy_tado"}
    flow.async_show_form = MagicMock(return_value={"type": "form", "step_id": "init"})
    flow.async_create_entry = MagicMock(return_value={"type": "create_entry"})
    flow.hass.config_entries.async_get_entry = MagicMock(return_value=_make_entry())
    flow.hass.config_entries.async_update_entry = MagicMock()
    flow.hass.config_entries.async_schedule_reload = MagicMock()

    form = await flow.async_step_init(None)
    assert form["type"] == "form"

    fake_acct = MagicMock(username="a", password="b", min_temp=15, max_temp=22)
    fake_addon = MagicMock(accounts=[fake_acct])
    with (
        patch.object(repairs, "detect_legacy_tado_addon", AsyncMock(return_value=fake_addon)),
        patch.object(repairs, "stop_legacy_tado_addon", AsyncMock()),
        patch.object(repairs, "clear_legacy_addon_issue") as m_clear,
    ):
        res = await flow.async_step_init({"import_data": True, "stop_addon": True})
    assert res["type"] == "create_entry"
    m_clear.assert_called_once_with(flow.hass, "e1")
    flow.hass.config_entries.async_update_entry.assert_called_once()
    flow.hass.config_entries.async_schedule_reload.assert_called_once_with("e1")


@pytest.mark.asyncio
async def test_cleanup_legacy_addon_and_set_home() -> None:
    import custom_components.tado_aa as init_mod

    hass = MagicMock()
    with (
        patch.object(init_mod, "async_get_clientsession", create=True, return_value=MagicMock()),
        patch("custom_components.tado_aa.migration.stop_legacy_tado_addon", AsyncMock()) as m_stop,
    ):
        await init_mod._async_cleanup_legacy_tado_addon(hass)
    assert m_stop.await_count >= 1

    coord = coordinator.TadoAACoordinator(hass, _make_entry())
    home_client = MagicMock()
    home_client.device_activation_status.return_value = "COMPLETED"
    home_client.get_home_state.return_value = {"presence": "AWAY"}
    home_client.get_zones.return_value = [{"id": 1}]
    home_client.get_state.return_value = {"openWindowDetected": False}
    home_client.get_devices.return_value = [
        {"settings": {"geoTrackingEnabled": True}, "location": {"atHome": True}}
    ]
    coord._clients = {"u@e.de": home_client}
    res = coord._run_account_sync({const.CONF_USERNAME: "u@e.de"}, 0)
    assert res["presence"] == "HOME"
    home_client.set_home.assert_called_once()
