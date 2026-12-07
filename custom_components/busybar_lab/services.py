"""Actions for BUSY Bar Lab, targeting its notify entities (like ntfy.publish)."""

import probatio

from homeassistant.components.notify import DOMAIN as NOTIFY_DOMAIN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, service

from .const import (
    ATTR_BACKGROUND_COLOR,
    ATTR_DURATION,
    ATTR_FONT,
    ATTR_ICON,
    ATTR_ICON_COLOR,
    ATTR_ICON_MODE,
    ATTR_LED_COLOR,
    ATTR_MESSAGE,
    ATTR_PRIORITY,
    ATTR_SOUND,
    ATTR_TEXT_COLOR,
    ATTR_TITLE,
    ATTR_TITLE_COLOR,
    DOMAIN,
    FONTS,
    ICON_MODES,
    SERVICE_CLEAR,
    SERVICE_SEND_MESSAGE,
)

RGB_COLOR = probatio.All(
    probatio.ExactSequence((cv.byte, cv.byte, cv.byte)), probatio.Coerce(tuple)
)

SEND_MESSAGE_SCHEMA = cv.make_entity_service_schema(
    {
        probatio.Required(ATTR_MESSAGE): cv.string,
        probatio.Optional(ATTR_TITLE): cv.string,
        probatio.Optional(ATTR_ICON): cv.icon,
        probatio.Optional(ATTR_ICON_COLOR): RGB_COLOR,
        probatio.Optional(ATTR_TEXT_COLOR): RGB_COLOR,
        probatio.Optional(ATTR_TITLE_COLOR): RGB_COLOR,
        probatio.Optional(ATTR_FONT): probatio.In(FONTS),
        probatio.Optional(ATTR_BACKGROUND_COLOR): RGB_COLOR,
        probatio.Optional(ATTR_LED_COLOR): RGB_COLOR,
        probatio.Optional(ATTR_SOUND): cv.string,
        probatio.Optional(ATTR_DURATION): probatio.All(
            probatio.Coerce(int), probatio.Range(min=1, max=3600)
        ),
        probatio.Optional(ATTR_PRIORITY): probatio.All(
            probatio.Coerce(int), probatio.Range(min=1, max=100)
        ),
        probatio.Optional(ATTR_ICON_MODE): probatio.In(ICON_MODES),
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register busybar_lab.send_message and busybar_lab.clear."""
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_SEND_MESSAGE,
        entity_domain=NOTIFY_DOMAIN,
        schema=SEND_MESSAGE_SCHEMA,
        func="async_show",
    )
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_CLEAR,
        entity_domain=NOTIFY_DOMAIN,
        schema=None,
        func="async_clear",
    )
