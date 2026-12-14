"""Automatic migration from the legacy tado_aa Home Assistant add-on."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from typing import Any

import aiohttp

from .const import DEFAULT_MAX_TEMP, DEFAULT_MIN_TEMP, LEGACY_ADDON_SLUGS

_LOGGER = logging.getLogger(__name__)

SUPERVISOR_URL = "http://supervisor"


@dataclass(slots=True)
class TadoAddonMigrationData:
    """Extracted configuration from legacy tado_aa add-on."""

    found: bool = False
    slug: str = ""
    running: bool = False
    username: str = ""
    password: str = ""
    min_temp: int = DEFAULT_MIN_TEMP
    max_temp: int = DEFAULT_MAX_TEMP
    details: list[str] = field(default_factory=list)


def _supervisor_headers() -> dict[str, str]:
    token = os.environ.get("SUPERVISOR_TOKEN", "")
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"} if token else {}


async def detect_legacy_tado_addon(session: aiohttp.ClientSession) -> TadoAddonMigrationData:
    """Detect installed legacy tado_aa add-on via Supervisor API."""
    result = TadoAddonMigrationData()
    headers = _supervisor_headers()
    if not headers:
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
                username = str(opts.get("username", "")).strip()
                password = str(opts.get("password", "")).strip()
                min_temp = int(opts.get("minTemp", DEFAULT_MIN_TEMP))
                max_temp = int(opts.get("maxTemp", DEFAULT_MAX_TEMP))
                accounts = opts.get("accounts") or []
                if not username and isinstance(accounts, list) and accounts:
                    first = accounts[0] or {}
                    username = str(first.get("username", "")).strip()
                    password = str(first.get("password", "")).strip()
                    min_temp = int(first.get("minTemp", min_temp))
                    max_temp = int(first.get("maxTemp", max_temp))
                result.found = True
                result.slug = slug
                result.running = info.get("state") == "started"
                result.username = username
                result.password = password
                result.min_temp = min_temp
                result.max_temp = max_temp
                result.details.append(f"Detected {slug} (state={info.get('state')})")
                break
        except (aiohttp.ClientError, ValueError, TypeError) as err:
            _LOGGER.debug("Supervisor check for %s failed: %s", slug, err)
    return result


async def stop_legacy_tado_addon(session: aiohttp.ClientSession, slug: str) -> bool:
    """Stop legacy tado_aa add-on via Supervisor API."""
    headers = _supervisor_headers()
    if not headers or not slug:
        return False
    try:
        async with session.post(
            f"{SUPERVISOR_URL}/addons/{slug}/stop",
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            return resp.status == 200
    except aiohttp.ClientError as err:
        _LOGGER.warning("Failed to stop %s: %s", slug, err)
    return False
