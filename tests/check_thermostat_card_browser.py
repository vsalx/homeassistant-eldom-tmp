"""Browser checks for the real card JS with a stubbed HA thermostat/helper.

Run with `python tests/check_thermostat_card_browser.py` when Playwright and
Chromium are installed. This tests browser behavior, not a live HA frontend.
"""

from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

CARD = Path(__file__).parents[1] / "custom_components/eldom/www/eldom-thermostat-card.js"


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True, executable_path=shutil.which("chromium"))
    page = browser.new_page()
    page.set_content("<div id='root'></div>")
    page.evaluate("""() => {
      window.calls = [];
      window.configs = [];
      window.loadCardHelpers = async () => ({createCardElement: config => {
        window.configs.push(config);
        const element = document.createElement('div');
        element.getCardSize = () => 6;
        return element;
      }});
      window.hass = {
        states: {'climate.test': {state: 'off'}, 'switch.freeze': {state: 'on'}},
        callService: async (...args) => { window.calls.push(args); }
      };
    }""")
    page.add_script_tag(path=str(CARD))
    page.evaluate("""async () => {
      const card = document.createElement('eldom-thermostat-card');
      document.querySelector('#root').append(card);
      card.setConfig({entity: 'climate.test', antifreeze_entity: 'switch.freeze', name: 'Test'});
      card.hass = window.hass;
      window.card = card;
      await card._ready;
    }""")
    toggle = page.locator("eldom-thermostat-card button")
    for mode in ("off", "heat"):
        for enabled in ("on", "off"):
            page.evaluate("""([mode, enabled]) => {
              hass.states['climate.test'].state = mode;
              hass.states['switch.freeze'].state = enabled;
              card.hass = hass;
            }""", [mode, enabled])
            assert toggle.get_attribute("aria-checked") == str(enabled == "on").lower()
            assert toggle.is_enabled()
            toggle.click()
            page.wait_for_function("!card._pending")
            args = page.evaluate("calls.at(-1)")
            assert args == ["switch", "turn_off" if enabled == "on" else "turn_on",
                            {"entity_id": "switch.freeze"}]
            assert page.evaluate("hass.states['climate.test'].state") == mode
            # Service acknowledgement alone does not fabricate switch readback.
            assert toggle.get_attribute("aria-checked") == str(enabled == "on").lower()
    page.evaluate("""() => {hass.states['switch.freeze'].state='unavailable';card.hass=hass;}""")
    assert toggle.is_disabled()
    page.evaluate("""() => {
      hass.states['switch.freeze'].state='off';
      hass.callService=async () => {throw new Error('Rejected by device');};
      card.hass=hass;
    }""")
    toggle.click()
    page.wait_for_function("!card._pending")
    assert "Rejected by device" in page.locator("eldom-thermostat-card [role=alert]").inner_text()
    assert toggle.get_attribute("aria-checked") == "false"
    page.evaluate("""() => {
      hass.callService = () => new Promise(resolve => {window.finish = resolve;});
      card.hass=hass;
    }""")
    toggle.click()
    assert toggle.is_disabled()
    page.evaluate("finish()")
    page.wait_for_function("!card._pending")
    assert toggle.is_enabled()
    assert page.evaluate("configs[0].type") == "thermostat"
    assert page.evaluate("configs[0].features[0].type") == "climate-hvac-modes"
    assert page.evaluate("card.getCardSize()") == 7
    print("Browser checks passed: all four mode/protection combinations, independent services, readback, unavailable state, errors and pending actions.")
    browser.close()
