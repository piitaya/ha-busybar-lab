"""Config flow for BUSY Bar Lab. Pairs like the core integration, with its own token."""

from typing import Any

from busylib.exceptions import BusyBarAPIError, BusyBarError
import probatio

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY, CONF_HOST, CONF_TOKEN

from . import create_client
from .const import DOMAIN

CORE_DOMAIN = "busybar"


def _error(err: Exception) -> str:
    if isinstance(err, BusyBarAPIError) and err.status_code in (401, 403):
        return "invalid_auth"
    return "cannot_connect"


class BusyBarLabConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a BUSY Bar with a dedicated token."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize."""
        self._host = ""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the host, prefilled from the core integration if present."""
        if user_input is not None:
            self._host = user_input[CONF_HOST].strip()
            return await self._async_pair("user")
        suggested = next(
            (
                entry.data.get(CONF_HOST)
                for entry in self.hass.config_entries.async_entries(CORE_DOMAIN)
            ),
            None,
        )
        return self._form("user", suggested)

    async def async_step_key(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the API key when the bar requires one."""
        if user_input is not None:
            return await self._async_pair("key", user_input[CONF_API_KEY])
        return self._form("key")

    async def _async_pair(
        self, step_id: str, api_key: str | None = None
    ) -> ConfigFlowResult:
        async with create_client(self.hass, self._host, api_key) as client:
            try:
                mode = (await client.access()).mode
            except (BusyBarError, ValueError) as err:
                return self._form(step_id, self._host, _error(err))
            if mode == "disabled":
                return self.async_abort(reason="http_api_disabled")
            if mode == "key" and api_key is None:
                return await self.async_step_key()
            try:
                device = await client.status_device()
                name = await client.name()
            except (BusyBarError, ValueError) as err:
                return self._form(step_id, self._host, _error(err))
            # Check for a duplicate before minting, so no token is left behind.
            await self.async_set_unique_id(
                (device.usb_mac or "").replace(":", "").lower()
            )
            self._abort_if_unique_id_configured(updates={CONF_HOST: self._host})
            try:
                token = await client.access_token_mint("Home Assistant Lab")
            except (BusyBarError, ValueError) as err:
                return self._form(step_id, self._host, _error(err))
        title = name.name or name.value or "BUSY Bar"
        return self.async_create_entry(
            title=title, data={CONF_HOST: self._host, CONF_TOKEN: token.token}
        )

    def _form(
        self, step_id: str, host: str | None = None, error: str | None = None
    ) -> ConfigFlowResult:
        if step_id == "key":
            schema = probatio.Schema({probatio.Required(CONF_API_KEY): str})
        else:
            schema = self.add_suggested_values_to_schema(
                probatio.Schema({probatio.Required(CONF_HOST): str}), {CONF_HOST: host}
            )
        return self.async_show_form(
            step_id=step_id,
            data_schema=schema,
            errors={"base": error} if error else None,
        )
