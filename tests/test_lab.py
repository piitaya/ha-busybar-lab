"""Smoke test for busybar_lab.

Runs inside a Home Assistant core checkout: copy custom_components/busybar_lab to
tests/testing_config/custom_components/ and this file to tests/components/<any>/.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

DOMAIN = "busybar_lab"


@pytest.fixture
def client() -> MagicMock:
    mock = MagicMock()
    mock.__aenter__ = AsyncMock(return_value=mock)
    mock.__aexit__ = AsyncMock(return_value=None)
    mock.aclose = AsyncMock()
    mock.access = AsyncMock(return_value=SimpleNamespace(mode="enabled"))
    mock.status_device = AsyncMock(
        return_value=SimpleNamespace(usb_mac="AA:BB:CC:DD:EE:FF")
    )
    mock.name = AsyncMock(return_value=SimpleNamespace(name="Bureau", value=None))
    mock.access_token_mint = AsyncMock(
        return_value=SimpleNamespace(token="abcdef123456")
    )
    mock.access_tokens_revoke = AsyncMock()
    mock.status = AsyncMock(
        return_value=SimpleNamespace(
            device=SimpleNamespace(serial_number="SN1"),
            firmware=SimpleNamespace(version="25.0.0"),
        )
    )
    mock.assets_upload = AsyncMock()
    mock.display_clear = AsyncMock()
    return mock


async def test_flow_and_actions(
    hass: HomeAssistant, enable_custom_integrations: None, client: MagicMock
) -> None:
    with (
        patch("custom_components.busybar_lab.create_client", return_value=client),
        patch(
            "custom_components.busybar_lab.config_flow.create_client",
            return_value=client,
        ),
        patch(
            "custom_components.busybar_lab.notify.notification.notify", new=AsyncMock()
        ) as notify,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}
        )
        assert result["type"] is FlowResultType.FORM
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"host": "10.0.0.5"}
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY, result
        assert result["title"] == "Bureau"
        assert result["data"] == {"host": "10.0.0.5", "token": "abcdef123456"}
        await hass.async_block_till_done()

        states = hass.states.async_entity_ids("notify")
        assert states == ["notify.bureau_lab"], states
        entity_id = states[0]

        await hass.services.async_call(
            "notify",
            "send_message",
            {"entity_id": entity_id, "title": "Lessive", "message": "Terminée"},
            blocking=True,
        )
        assert notify.await_args.args[1] == "Lessive"
        assert notify.await_args.kwargs["line_2"] == "Terminee"  # accents stripped
        assert notify.await_args.kwargs["icon"] is None
        assert notify.await_args.kwargs["line_1_font"] == "small"
        assert notify.await_args.kwargs["line_2_font"] == "condensed"
        assert notify.await_args.kwargs["line_1_color"] == (158, 158, 158)

        await hass.services.async_call(
            DOMAIN,
            "send_message",
            {
                "entity_id": entity_id,
                "message": "Porte ouverte",
                "icon": "mdi:door-open",
                "icon_color": [255, 152, 0],
                "icon_mode": "blend",
                "priority": 91,
            },
            blocking=True,
        )
        kwargs = notify.await_args.kwargs
        assert kwargs["icon"] == "home_assistant_lab/door-open_ff9800_blend"
        assert kwargs["priority"] == 91
        assert kwargs["line_1_font"] == "condensed"
        assert kwargs["line_2_font"] is None
        app, filename, png = client.assets_upload.await_args.args
        assert (app, filename) == ("home_assistant_lab", "door-open_ff9800_blend.png")
        assert png.startswith(b"\x89PNG")

        # Same icon again: no second upload.
        await hass.services.async_call(
            DOMAIN,
            "send_message",
            {
                "entity_id": entity_id,
                "message": "Encore",
                "icon": "mdi:door-open",
                "icon_color": [255, 152, 0],
                "icon_mode": "blend",
            },
            blocking=True,
        )
        assert client.assets_upload.await_count == 1

        await hass.services.async_call(
            DOMAIN, "clear", {"entity_id": entity_id}, blocking=True
        )
        client.display_clear.assert_awaited_once_with(
            application_name="home_assistant_lab"
        )

        from homeassistant.exceptions import ServiceValidationError

        with pytest.raises(ServiceValidationError) as exc:
            await hass.services.async_call(
                DOMAIN,
                "send_message",
                {"entity_id": entity_id, "message": "x", "icon": "mdi:does-not-exist"},
                blocking=True,
            )
        assert exc.value.translation_key == "unknown_icon"
        assert str(exc.value) == "Unknown icon mdi:does-not-exist"

        entry = hass.config_entries.async_entries(DOMAIN)[0]
        await hass.config_entries.async_remove(entry.entry_id)
        client.access_tokens_revoke.assert_awaited_once_with("abcdef12")
