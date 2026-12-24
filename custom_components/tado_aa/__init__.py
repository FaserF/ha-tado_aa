"""The Tado Auto-Assist integration."""

from __future__ import annotations

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED, Platform
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import TadoAACoordinator
from .frontend import async_setup_frontend

_LOGGER = logging.getLogger(__name__)
_MARKETPLACE_CHECKED_KEY = f"{DOMAIN}_marketplace_checked"

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.SWITCH, Platform.BUTTON, Platform.UPDATE]


def _iter_marketplace_repos(repos: object) -> list[object]:
    """Return repository objects from dict or MarketplaceRepositories manager."""
    if isinstance(repos, dict):
        return list(repos.values())
    list_all = getattr(repos, "list_all", None)
    if callable(list_all):
        return list(list_all() or [])
    if isinstance(list_all, (list, tuple, set)):
        return list(list_all)
    return []


def _get_marketplace_managers(hass: HomeAssistant) -> list[tuple[str, object]]:
    """Return active Marketplace/HACS manager objects from hass.data or runtime_data."""
    managers: list[tuple[str, object]] = []
    for domain in ("marketplace", "hacs"):
        if (mgr := hass.data.get(domain)) is not None:
            managers.append((domain, mgr))
        for ce in hass.config_entries.async_entries(domain):
            if (rd := getattr(ce, "runtime_data", None)) is not None:
                managers.append((domain, rd))
    return managers


async def _async_wait_for_marketplace(hass: HomeAssistant) -> None:
    """Wait for HA startup and Marketplace/HACS manager initialization."""
    if not hass.is_running:
        started = asyncio.Event()
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, lambda _ev: started.set())
        try:
            await asyncio.wait_for(started.wait(), timeout=180)
        except TimeoutError:
            return
    for _ in range(12):
        if _get_marketplace_managers(hass):
            return
        await asyncio.sleep(5)


async def async_ensure_marketplace_repo(
    hass: HomeAssistant, repo_full_name: str = "FaserF/ha-tado_aa"
) -> bool:
    """Ensure the repository is registered in Home Assistant Marketplace (fka HACS)."""
    await _async_wait_for_marketplace(hass)
    registered = False
    for domain, manager in _get_marketplace_managers(hass):
        domain_registered = False
        for repo_obj in _iter_marketplace_repos(getattr(manager, "repositories", None)):
            full_name = getattr(getattr(repo_obj, "data", None), "full_name", "") or ""
            if full_name.lower() == repo_full_name.lower():
                domain_registered = True
                registered = True
                break
        if domain_registered:
            continue
        register_fn = getattr(manager, "async_register_repository", None)
        if callable(register_fn):
            try:
                await register_fn(repo_full_name, "integration")
                registered = True
                write_fn = getattr(getattr(manager, "data", None), "async_write", None)
                if callable(write_fn):
                    await write_fn()
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug(
                    "Could not register %s in %s: %s",
                    repo_full_name,
                    domain,
                    err,
                )
    return registered


def _async_migrate_mojibake_entities(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Rename legacy mojibake check_now button entity IDs (e.g. jetzt_pra1_4fen) to clean slug."""
    try:
        from homeassistant.helpers import entity_registry as er

        ent_reg = er.async_get(hass)
    except Exception:  # noqa: BLE001
        return
    target_uid = f"{entry.entry_id}_check_now"
    target_entity_id = "button.tado_auto_assist_check_now"
    for ent in list(getattr(ent_reg, "entities", {}).values()):
        if (
            getattr(ent, "config_entry_id", None) == entry.entry_id
            and getattr(ent, "domain", None) == "button"
            and getattr(ent, "unique_id", None) == target_uid
            and "pra1_4fen" in str(getattr(ent, "entity_id", ""))
            and ent_reg.async_get(target_entity_id) is None
        ):
            ent_reg.async_update_entity(ent.entity_id, new_entity_id=target_entity_id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Tado Auto-Assist from a config entry."""
    hass.data.setdefault(DOMAIN, {})
    _async_migrate_mojibake_entities(hass, entry)
    coordinator = TadoAACoordinator(hass, entry)
    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def _async_deferred_refresh() -> None:
        import asyncio

        from homeassistant.const import EVENT_HOMEASSISTANT_STARTED

        if not hass.is_running:
            started = asyncio.Event()
            unsub = hass.bus.async_listen_once(
                EVENT_HOMEASSISTANT_STARTED, lambda _ev: started.set()
            )
            try:
                await asyncio.wait_for(started.wait(), timeout=120)
            except TimeoutError:
                unsub()
            jitter = 1.0 + (hash(entry.entry_id) % 140) / 10.0
            await asyncio.sleep(jitter)
        await coordinator.async_refresh()

    entry.async_create_background_task(
        hass,
        _async_deferred_refresh(),
        f"{DOMAIN}_deferred_refresh_{entry.entry_id}",
    )
    if not hass.data.get(_MARKETPLACE_CHECKED_KEY):
        hass.data[_MARKETPLACE_CHECKED_KEY] = True
        entry.async_create_background_task(
            hass, async_ensure_marketplace_repo(hass), f"{DOMAIN}_marketplace_check"
        )
        entry.async_create_background_task(
            hass, _async_cleanup_legacy_tado_addon(hass), f"{DOMAIN}_legacy_addon_cleanup"
        )
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    show_sidebar = bool(entry.options.get("show_in_sidebar", False))
    entry.async_on_unload(await async_setup_frontend(hass, show_in_sidebar=show_sidebar))
    return True


async def _async_cleanup_legacy_tado_addon(hass: HomeAssistant) -> None:
    """Uninstall any leftover deprecated tado_aa add-on once integrated."""
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    from .migration import LEGACY_ADDON_SLUGS, stop_legacy_tado_addon

    session = async_get_clientsession(hass)
    for slug in LEGACY_ADDON_SLUGS:
        await stop_legacy_tado_addon(session, slug, uninstall=True)


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok
