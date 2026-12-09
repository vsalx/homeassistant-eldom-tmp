// Test the real card's control logic with a small DOM/HA facade, without npm.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

const source = readFileSync(new URL("../custom_components/eldom/www/eldom-thermostat-card.js", import.meta.url), "utf8");

async function setup() {
  class Element {
    constructor() { this.attrs = {}; this.children = []; this.textContent = ""; }
    setAttribute(key, value) { this.attrs[key] = value; }
    addEventListener(type, callback) { this[type] = callback; }
    replaceChildren(...children) { this.children = children; }
  }
  class HTMLElement {
    attachShadow() {
      const elements = new Map();
      this.shadowRoot = {querySelector: selector => {
        if (!elements.has(selector)) elements.set(selector, new Element());
        return elements.get(selector);
      }};
    }
  }
  const registry = new Map();
  const configs = [];
  const child = {getCardSize: () => 6};
  const context = vm.createContext({HTMLElement,
    customElements: {get: name => registry.get(name), define: (name, cls) => registry.set(name, cls)},
    window: {loadCardHelpers: async () => ({createCardElement: config => {configs.push(config);return child;}})},
  });
  vm.runInContext(source, context);
  const card = new (registry.get("eldom-thermostat-card"))();
  card.setConfig({entity: "climate.test", antifreeze_entity: "switch.freeze", name: "Test"});
  const calls = [];
  const hass = {states: {"climate.test": {state: "off"}, "switch.freeze": {state: "off"}},
    callService: async (...args) => {calls.push(args);}};
  card.hass = hass;
  await card._ready;
  return {card, hass, calls, configs, child, button: card._button};
}

test("All four HVAC/protection combinations call only switch services", async () => {
  const {card, hass, calls, button} = await setup();
  for (const mode of ["off", "heat"]) for (const protection of ["off", "on"]) {
    hass.states["climate.test"].state = mode;
    hass.states["switch.freeze"].state = protection;
    card.hass = hass;
    assert.equal(button.attrs["aria-checked"], String(protection === "on"));
    assert.equal(button.disabled, false);
    await card._toggleAntifreeze();
    assert.equal(calls.at(-1)[0], "switch");
    assert.equal(calls.at(-1)[1], protection === "on" ? "turn_off" : "turn_on");
    assert.equal(calls.at(-1)[2].entity_id, "switch.freeze");
    assert.equal(hass.states["climate.test"].state, mode);
    // No fabricated switch state before a new HA state is supplied.
    assert.equal(button.attrs["aria-checked"], String(protection === "on"));
  }
});

test("The original thermostat receives its own entity, config and HA updates", async () => {
  const {card, hass, configs, child} = await setup();
  assert.equal(configs[0].entity, "climate.test");
  assert.equal(configs[0].type, "thermostat");
  assert.equal(configs[0].features[0].type, "climate-hvac-modes");
  assert.equal(child.hass, hass);
  assert.equal(card.getCardSize(), 7);
});

test("Unavailable and missing switch states disable the toggle", async () => {
  const {card, hass, calls, button} = await setup();
  for (const state of ["unavailable", "unknown"]) {
    hass.states["switch.freeze"].state = state;
    card.hass = hass;
    assert.equal(button.disabled, true);
    await card._toggleAntifreeze();
  }
  delete hass.states["switch.freeze"];
  card.hass = hass;
  assert.equal(button.disabled, true);
  assert.equal(calls.length, 0);
});

test("Rejected actions show an error and retain the reported state", async () => {
  const {card, hass, button} = await setup();
  hass.callService = async () => {throw new Error("Device rejected request");};
  await card._toggleAntifreeze();
  assert.match(card.shadowRoot.querySelector(".error").textContent, /Device rejected/);
  assert.equal(button.attrs["aria-checked"], "false");
  assert.equal(button.disabled, false);
});

test("Pending actions cannot be sent twice", async () => {
  const {card, hass, button} = await setup();
  let release;
  let calls = 0;
  hass.callService = () => {calls++;return new Promise(resolve => {release = resolve;});};
  const pending = card._toggleAntifreeze();
  assert.equal(button.disabled, true);
  await card._toggleAntifreeze();
  assert.equal(calls, 1);
  release();
  await pending;
  assert.equal(button.disabled, false);
});

test("Config rejects the wrong entity domains", async () => {
  const {card} = await setup();
  assert.throws(() => card.setConfig({entity:"switch.test",antifreeze_entity:"switch.freeze"}));
  assert.throws(() => card.setConfig({entity:"climate.test",antifreeze_entity:"climate.test"}));
});
