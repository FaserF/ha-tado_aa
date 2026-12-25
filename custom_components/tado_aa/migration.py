"""Automatic migration from legacy tado_aa add-on & official HA tado integration."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import aiohttp

from .const import DEFAULT_MAX_TEMP, DEFAULT_MIN_TEMP, LEGACY_ADDON_SLUGS

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

SUPERVISOR_URL = "http://supervisor"


@dataclass(slots=True)
class TadoAccountConfig:
    """Single Tado account configuration."""

    username: str
    password: str = ""
    min_temp: int = DEFAULT_MIN_TEMP
    max_temp: int = DEFAULT_MAX_TEMP
    refresh_token: str = ""


@dataclass(slots=True)
class TadoAddonMigrationData:
    """Extracted configuration from legacy tado_aa add-on and/or official tado."""

    found: bool = False
    slug: str = ""
    running: bool = False
    accounts: list[TadoAccountConfig] = field(default_factory=list)
    official_tado_found: bool = False
    details: list[str] = field(default_factory=list)


def _supervisor_headers(*, allow_supervisor_api: bool = False) -> dict[str, str]:
    """Return Supervisor auth headers only when explicitly allowed.

    Disabled by default for HA Core callers because Core's SUPERVISOR_TOKEN
    access to ``/addons/*`` endpoints is deprecated (removed in HA 2027.6.0).
    """
    if not allow_supervisor_api:
        return {}
    token = os.environ.get("SUPERVISOR_TOKEN", "")
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"} if token else {}


def detect_official_tado_accounts(hass: HomeAssistant) -> list[TadoAccountConfig]:
    """Detect accounts configured in the official Home Assistant 'tado' integration."""
    accounts: list[TadoAccountConfig] = []
    for entry in hass.config_entries.async_entries("tado"):
        merged = {**entry.data, **entry.options}
        username = str(merged.get("username") or entry.title or "").strip()
        password = str(merged.get("password", "")).strip()
        refresh_token = str(merged.get("refresh_token", "")).strip()
        if username or refresh_token:
            accounts.append(
                TadoAccountConfig(
                    username=username,
                    password=password,
                    refresh_token=refresh_token,
                )
            )
    return accounts


async def detect_legacy_tado_addon(
    session: aiohttp.ClientSession,
    hass: HomeAssistant | None = None,
    *,
    allow_supervisor_api: bool = False,
) -> TadoAddonMigrationData:
    """Detect installed legacy tado_aa add-on (all accounts) and official tado entries."""
    result = TadoAddonMigrationData()
    seen_users: set[str] = set()

    if hass is not None:
        official = detect_official_tado_accounts(hass)
        if official:
            result.official_tado_found = True
            for acc in official:
                if acc.username.lower() not in seen_users:
                    seen_users.add(acc.username.lower())
                    result.accounts.append(acc)
            result.details.append(f"Detected {len(official)} official Tado integration account(s)")

    headers = _supervisor_headers(allow_supervisor_api=allow_supervisor_api)
    if not headers:
        # Fallback: check staged /config/.migrated_addons/tado_aa/options.json
        def _read_staged_options() -> dict[str, Any] | None:
            staged = Path("/config/.migrated_addons/tado_aa/options.json")
            if not staged.is_file():
                return None
            try:
                loaded = json.loads(staged.read_text(encoding="utf-8"))
                return loaded if isinstance(loaded, dict) else None
            except (OSError, ValueError, TypeError):
                return None

        opts = (
            await hass.async_add_executor_job(_read_staged_options)
            if hass is not None
            else await asyncio.to_thread(_read_staged_options)
        )
        if opts:
            u = str(opts.get("username", "")).strip()
            p = str(opts.get("password", "")).strip()
            if u and u.lower() not in seen_users:
                seen_users.add(u.lower())
                result.accounts.append(TadoAccountConfig(username=u, password=p))
            for acct in opts.get("accounts") or []:
                if isinstance(acct, dict) and acct.get("username"):
                    au = str(acct["username"]).strip()
                    if au.lower() not in seen_users:
                        seen_users.add(au.lower())
                        result.accounts.append(
                            TadoAccountConfig(
                                username=au, password=str(acct.get("password", ""))
                            )
                        )
            if result.accounts:
                result.found = True
                result.slug = "tado_aa"
        return result

    for slug in LEGACY_ADDON_SLUGS:
        try:
            async with session.get(
                f"{SUPERVISOR_URL}/addons/{slug}/info",
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=8),
            ) as resp:
                if resp.status != 200:
                    continue
                payload: dict[str, Any] = await resp.json()
                info = payload.get("data") or {}
                if not info.get("version"):
                    continue
                opts = info.get("options") or {}
                base_min = int(opts.get("minTemp", DEFAULT_MIN_TEMP))
                base_max = int(opts.get("maxTemp", DEFAULT_MAX_TEMP))

                primary_user = str(opts.get("username", "")).strip()
                primary_pass = str(opts.get("password", "")).strip()
                if primary_user and primary_user.lower() not in seen_users:
                    seen_users.add(primary_user.lower())
                    result.accounts.append(
                        TadoAccountConfig(
                            username=primary_user,
                            password=primary_pass,
                            min_temp=base_min,
                            max_temp=base_max,
                        )
                    )

                for acct in opts.get("accounts") or []:
                    if not isinstance(acct, dict):
                        continue
                    u = str(acct.get("username", "")).strip()
                    p = str(acct.get("password", "")).strip()
                    if u and u.lower() not in seen_users:
                        seen_users.add(u.lower())
                        result.accounts.append(
                            TadoAccountConfig(
                                username=u,
                                password=p,
                                min_temp=int(acct.get("minTemp", base_min)),
                                max_temp=int(acct.get("maxTemp", base_max)),
                            )
                        )

                result.found = True
                result.slug = slug
                result.running = info.get("state") == "started"
                result.details.append(
                    f"Detected {slug} with {len(result.accounts)} account(s) (state={info.get('state')})"
                )
                break
        except (aiohttp.ClientError, ValueError, TypeError) as err:
            _LOGGER.debug("Supervisor check for %s failed: %s", slug, err)
    return result


async def stop_legacy_tado_addon(
    session: aiohttp.ClientSession,
    slug: str,
    *,
    uninstall: bool = True,
    allow_supervisor_api: bool = False,
) -> bool:
    """Stop and optionally uninstall legacy tado_aa add-on via Supervisor API."""
    headers = _supervisor_headers(allow_supervisor_api=allow_supervisor_api)
    if not headers or not slug:
        return False
    try:
        async with session.get(
            f"{SUPERVISOR_URL}/addons/{slug}/info",
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=8),
        ) as info_resp:
            if info_resp.status != 200:
                return False
            info = (await info_resp.json()).get("data") or {}
            if not info.get("version"):
                return False
            if info.get("state") == "started":
                async with session.post(
                    f"{SUPERVISOR_URL}/addons/{slug}/stop",
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as stop_resp:
                    if stop_resp.status != 200:
                        return False
            if uninstall:
                async with session.post(
                    f"{SUPERVISOR_URL}/addons/{slug}/uninstall",
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=30),
                ) as uninst_resp:
                    return uninst_resp.status == 200
            return True
    except aiohttp.ClientError as err:
        _LOGGER.warning("Failed to stop/uninstall %s: %s", slug, err)
    return False
