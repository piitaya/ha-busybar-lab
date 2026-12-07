"""Smoke test for busybar_lab.

Runs inside a Home Assistant core checkout: copy custom_components/busybar_lab to
tests/testing_config/custom_components/ and this file to tests/components/<any>/.
"""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from busylib.features.notification import StockIcon

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service import _load_services_file
from homeassistant.loader import async_get_integration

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
    mock.display_draw = AsyncMock()
    mock.audio_play = AsyncMock()
    mock.device_api_version = None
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
            "custom_components.busybar_lab.notify.notification.resolve_icon",
            new=AsyncMock(side_effect=lambda _c, ref, **_: StockIcon(ref, 16, None)),
        ) as resolve_icon,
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

        integration = await async_get_integration(hass, DOMAIN)
        services = await hass.async_add_executor_job(_load_services_file, integration)
        fields = services["send_message"]["fields"]
        assert list(fields) == [
            "message",
            "title",
            "icon",
            "icon_color",
            "title_color",
            "led_color",
            "sound",
            "duration",
            "priority",
            "icon_mode",
        ]

        await hass.services.async_call(
            "notify",
            "send_message",
            {"entity_id": entity_id, "title": "Lessive", "message": "Terminée"},
            blocking=True,
        )
        drawn = client.display_draw.await_args.args[0]
        title, text = drawn.elements
        assert (title.text, title.font, title.color) == (
            "Lessive",
            "small",
            "#9E9E9EFF",
        )
        assert (text.text, text.font) == ("Terminee", "condensed")  # accents stripped
        assert drawn.led_notification_color is None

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
                "led_color": [255, 0, 0],
            },
            blocking=True,
        )
        assert (
            resolve_icon.await_args.args[1]
            == "home_assistant_lab/door-open_ff9800_blend"
        )
        drawn = client.display_draw.await_args.args[0]
        image, text = drawn.elements
        assert image.type == "image"
        assert (text.text, text.font) == ("Porte ouverte", "condensed")
        assert drawn.priority == 91
        assert drawn.led_notification_color == "#FF0000FF"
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
