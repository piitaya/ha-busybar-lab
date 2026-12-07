"""BUSY Bar Lab: notifications with MDI icons, next to the core busybar integration."""

import asyncio
from dataclasses import dataclass, field
import logging

from busylib import AsyncBusyBar
from busylib.exceptions import BusyBarError
from busylib.transports import AiohttpTransport

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_TOKEN, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.NOTIFY]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


@dataclass
class LabData:
    """Client and icon cache for one bar."""

    client: AsyncBusyBar
    name: str
    serial_number: str | None
    firmware: str | None
    uploaded: set[str] = field(default_factory=set)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


type LabConfigEntry = ConfigEntry[LabData]


def create_client(hass: HomeAssistant, host: str, token: str | None) -> AsyncBusyBar:
    """Create a client sharing Home Assistant's aiohttp session."""
    return AsyncBusyBar(
        host,
        token=token,
        transport=AiohttpTransport(async_get_clientsession(hass)),
        timeout=10,
    )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the actions."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: LabConfigEntry) -> bool:
    """Connect to the bar."""
    client = create_client(hass, entry.data[CONF_HOST], entry.data[CONF_TOKEN])
    try:
        status = await client.status()
    except BusyBarError as err:
        await client.aclose()
        raise ConfigEntryNotReady(f"Cannot reach {entry.data[CONF_HOST]}") from err
    entry.async_on_unload(client.aclose)
    entry.runtime_data = LabData(
        client=client,
        name=entry.title,
        serial_number=status.device.serial_number if status.device else None,
        firmware=status.firmware.version if status.firmware else None,
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: LabConfigEntry) -> bool:
    """Unload the entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Revoke this integration's token on the bar."""
    try:
        async with create_client(
            hass, entry.data[CONF_HOST], entry.data[CONF_TOKEN]
        ) as client:
            await client.access_tokens_revoke(entry.data[CONF_TOKEN][:8])
    except BusyBarError, OSError:
        _LOGGER.warning("Unable to revoke the BUSY Bar Lab token; remove it on the bar")
