"""Serve the bundled thermostat card and load it with the HA frontend."""

from pathlib import Path

from homeassistant.components.http import StaticPathConfig

CARD_PATH = "/eldom-static/eldom-thermostat-card.js"
CARD_URL = f"{CARD_PATH}?v=7.4.1.dev4"
REGISTERED = "eldom_frontend_registered"


async def async_register_frontend(hass):
    """Register once per HA process, including when several accounts are loaded."""
    if hass.data.get(REGISTERED):
        return
    await hass.http.async_register_static_paths([
        StaticPathConfig(
            CARD_PATH,
            str(Path(__file__).parent / "www" / "eldom-thermostat-card.js"),
            False,
        )
    ])
    if "frontend" in hass.config.components:
        from homeassistant.components.frontend import add_extra_js_url

        add_extra_js_url(hass, CARD_URL)
    hass.data[REGISTERED] = True
