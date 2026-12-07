"""Notify entity for BUSY Bar Lab."""

import logging
from typing import Any

from busylib import AsyncBusyBar
from busylib.exceptions import BusyBarError
from busylib.features import notification

from homeassistant.components.notify import NotifyEntity, NotifyEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LabConfigEntry, LabData
from .const import (
    APPLICATION_NAME,
    DOMAIN,
    ICON_SIZE,
    MESSAGE_FONT,
    TITLE_COLOR,
    TITLE_FONT,
)
from .mdi_render import render_png
from .text import strip_accents

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 1

type RGB = tuple[int, int, int]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LabConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the notify entity."""
    async_add_entities([BusyBarLabNotify(entry)])


class BusyBarLabNotify(NotifyEntity):
    """Show messages on the bar's front display."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = NotifyEntityFeature.TITLE

    def __init__(self, entry: LabConfigEntry) -> None:
        """Initialize."""
        self._data: LabData = entry.runtime_data
        self._attr_unique_id = f"{entry.unique_id}_notify"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, str(entry.unique_id))},
            name=f"{entry.title} (lab)",
            manufacturer="Flipper FZCO",
            model="BUSY Bar",
            serial_number=self._data.serial_number,
            sw_version=self._data.firmware,
        )

    async def async_send_message(self, message: str, title: str | None = None) -> None:
        """Plain notify: title on line 1 and message on line 2, or message alone."""
        await self.async_show(message=message, title=title)

    async def async_show(
        self,
        message: str,
        title: str | None = None,
        icon: str | None = None,
        icon_color: RGB = (255, 255, 255),
        text_color: RGB | None = None,
        title_color: RGB = TITLE_COLOR,
        font: str = MESSAGE_FONT,
        background_color: RGB | None = None,
        led_color: RGB | None = None,
        sound: str | None = None,
        duration: int | None = None,
        priority: int = notification.PRIORITY_DEFAULT,
        icon_mode: str = "alpha",
    ) -> None:
        """Draw a notification, uploading the icon first if needed."""
        message = strip_accents(message)
        title = strip_accents(title) if title else None
        if title:
            line_1, line_2 = title, message
            line_1_font, line_2_font = TITLE_FONT, font
            line_1_color, line_2_color = title_color, text_color
        else:
            line_1, line_2 = message, None
            line_1_font, line_2_font = font, None
            line_1_color, line_2_color = text_color, None
        icon_ref = (
            await self._async_ensure_icon(icon, icon_color, icon_mode) if icon else None
        )
        try:
            await _async_draw(
                self._data.client,
                line_1,
                line_2=line_2,
                icon=icon_ref,
                line_1_font=line_1_font,
                line_2_font=line_2_font,
                line_1_color=line_1_color,
                line_2_color=line_2_color,
                background_color=background_color,
                led_color=led_color,
                sound=sound,
                duration=duration,
                priority=priority,
            )
        except ValueError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_notification",
                translation_placeholders={"error": str(err)},
            ) from err
        except BusyBarError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="notify_failed",
                translation_placeholders={"error": str(err)},
            ) from err

    async def async_clear(self) -> None:
        """Remove what this integration drew."""
        try:
            await self._data.client.display_clear(application_name=APPLICATION_NAME)
        except BusyBarError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="clear_failed",
                translation_placeholders={"error": str(err)},
            ) from err

    async def _async_ensure_icon(self, icon: str, color: RGB, mode: str) -> str:
        """Render and upload the icon once, return the name the bar resolves."""
        name = icon.removeprefix("mdi:")
        stem = f"{name}_{color[0]:02x}{color[1]:02x}{color[2]:02x}_{mode}"
        async with self._data.lock:
            if stem not in self._data.uploaded:
                try:
                    png = await self.hass.async_add_executor_job(
                        _render, icon, color, mode
                    )
                except KeyError as err:
                    raise ServiceValidationError(
                        translation_domain=DOMAIN,
                        translation_key="unknown_icon",
                        translation_placeholders={"icon": icon},
                    ) from err
                try:
                    await self._data.client.assets_upload(
                        APPLICATION_NAME, f"{stem}.png", png
                    )
                except BusyBarError as err:
                    raise HomeAssistantError(
                        translation_domain=DOMAIN,
                        translation_key="icon_upload_failed",
                        translation_placeholders={"error": str(err)},
                    ) from err
                _LOGGER.debug("Uploaded %s.png (%s bytes)", stem, len(png))
                self._data.uploaded.add(stem)
        # application/name is the form busylib resolves without ambiguity.
        return f"{APPLICATION_NAME}/{stem}"


def _render(icon: str, color: RGB, mode: str) -> bytes:
    return render_png(icon, color, size=ICON_SIZE, mode=mode)


async def _async_draw(
    client: AsyncBusyBar,
    line_1: str,
    *,
    icon: str | None,
    led_color: RGB | None,
    sound: str | None,
    **layout: Any,
) -> None:
    """Same steps as busylib's notify(), plus the LED color it does not pass on."""
    resolved_icon = (
        await notification.resolve_icon(client, icon, application_name=APPLICATION_NAME)
        if icon
        else None
    )
    playable = (
        await notification.resolve_sound(
            client, sound, application_name=APPLICATION_NAME
        )
        if sound
        else None
    )
    elements = notification.build_notification(
        line_1,
        icon=resolved_icon,
        application_name=APPLICATION_NAME,
        device_api_version=client.device_api_version,
        **layout,
    )
    if led_color is not None:
        r, g, b = led_color
        elements.led_notification_color = f"#{r:02X}{g:02X}{b:02X}FF"
    await client.display_draw(elements, application_name=APPLICATION_NAME)
    if playable is not None:
        await client.audio_play(
            stock_path=None if playable.is_upload else playable.reference,
            path=playable.reference if playable.is_upload else None,
            application_name=APPLICATION_NAME,
        )
