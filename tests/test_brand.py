"""Brand image is served from the custom integration."""

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


async def test_brand(
    hass: HomeAssistant, enable_custom_integrations: None, hass_client
) -> None:
    assert await async_setup_component(hass, "brands", {})
    client = await hass_client()
    for image in (
        "icon.png",
        "icon@2x.png",
        "dark_icon.png",
        "logo.png",
        "dark_logo@2x.png",
    ):
        resp = await client.get(f"/api/brands/integration/busybar_lab/{image}")
        assert resp.status == 200, image
        assert (await resp.read()).startswith(b"\x89PNG")
