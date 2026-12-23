/* Built-in HA thermostat with independent native convector controls. */
class EldomThermostatCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; }
        ha-card { overflow: hidden; }
        .thermostat {
          --ha-card-border-width: 0px;
          --ha-card-box-shadow: none;
          --ha-card-border-radius: 0px;
          --ha-card-background: transparent;
        }
        .row { display: flex; align-items: center; gap: 12px; padding: 16px;
          border-top: 1px solid var(--divider-color, #e0e0e0); }
        ha-icon { color: var(--state-icon-color, #666); flex-shrink: 0; }
        .label { flex: 1; color: var(--primary-text-color, #222); }
        .state { color: var(--secondary-text-color, #666); font-size: 14px; }
        button { border: 0; width: 48px; height: 28px; padding: 3px;
          border-radius: 18px; background: var(--disabled-color, #999);
          cursor: pointer; flex-shrink: 0; }
        button[aria-checked="true"] { background: var(--primary-color, #03a9f4); }
        button:focus-visible { outline: 3px solid var(--primary-color, #03a9f4);
          outline-offset: 3px; }
        button:disabled { cursor: default; opacity: .5; }
        .thumb { display: block; width: 22px; height: 22px; border-radius: 50%;
          background: white; transition: transform .15s ease; }
        button[aria-checked="true"] .thumb { transform: translateX(20px); }
        select { font: inherit; color: var(--primary-text-color); background: var(--card-background-color); padding: 8px; border: 1px solid var(--divider-color); border-radius: 6px; }
        .error { color: var(--error-color, #db4437); padding: 0 16px 16px; }
        [hidden] { display: none !important; }
        @media (prefers-reduced-motion: reduce) { .thumb { transition: none; } }
      </style>
      <ha-card>
        <div class="thermostat"></div>
        <div class="row">
          <ha-icon icon="mdi:snowflake"></ha-icon>
          <span class="label"></span><span class="state"></span>
          <button type="button" role="switch" aria-checked="false" disabled>
            <span class="thumb"></span>
          </button>
        </div>
        <div class="row window-row" hidden>
          <ha-icon icon="mdi:window-open"></ha-icon>
          <span class="label window-label">Open window mode</span>
          <select aria-label="Open window mode" disabled>
            <option value="off">Off</option><option value="on">On</option><option value="smart">Smart</option>
          </select>
        </div>
        <div class="error" role="alert" hidden></div>
      </ha-card>`;
    this._button = this.shadowRoot.querySelector("button");
    this._button.addEventListener("click", () => this._toggleAntifreeze());
    this._windowSelect = this.shadowRoot.querySelector("select");
    this._windowSelect.addEventListener("change", event => this._setWindowMode(event.target.value));
    this._windowPending = false;
    this._generation = 0;
    this._pending = false;
  }

  setConfig(config) {
    if (!config.entity?.startsWith("climate.")) {
      throw new Error("entity must be your climate entity ID");
    }
    if (!config.antifreeze_entity?.startsWith("switch.")) {
      throw new Error("antifreeze_entity must be your antifreeze switch entity ID");
    }
    if (config.window_entity && !config.window_entity.startsWith("select.")) {
      throw new Error("window_entity must be your open window select entity ID");
    }
    this._config = { ...config };
    this._error = "";
    this._ready = this._buildThermostat(++this._generation);
    this._renderState();
  }

  async _buildThermostat(generation) {
    try {
      const helpers = await window.loadCardHelpers();
      if (generation !== this._generation) return;
      const config = {
        features: [{ type: "climate-hvac-modes" }],
        ...this._config.thermostat,
        type: "thermostat",
        entity: this._config.entity,
      };
      if (this._config.name !== undefined) config.name = this._config.name;
      this._thermostat = helpers.createCardElement(config);
      if (this._hass) this._thermostat.hass = this._hass;
      this.shadowRoot.querySelector(".thermostat").replaceChildren(this._thermostat);
    } catch (error) {
      if (generation === this._generation) {
        this._error = `Unable to load thermostat: ${error.message || error}`;
        this._renderState();
      }
    }
  }

  set hass(hass) {
    this._hass = hass;
    if (this._thermostat) this._thermostat.hass = hass;
    this._renderState();
  }

  _renderState() {
    if (!this._config) return;
    const state = this._hass?.states[this._config.antifreeze_entity]?.state;
    const known = state === "on" || state === "off";
    const label = this._config.antifreeze_name || "Antifreeze protection";
    this.shadowRoot.querySelector(".label").textContent = label;
    this._button.setAttribute("aria-label", label);
    this._button.setAttribute("aria-checked", String(state === "on"));
    this._button.setAttribute("aria-busy", String(this._pending));
    this._button.disabled = !known || this._pending;
    this.shadowRoot.querySelector(".state").textContent = this._pending
      ? "Updating…" : known ? (state === "on" ? "On" : "Off") : "Unavailable";
    this.shadowRoot.querySelector(".window-row").hidden = !this._config.window_entity;
    const windowState = this._hass?.states[this._config.window_entity]?.state;
    const windowKnown = ["off", "on", "smart"].includes(windowState);
    this._windowSelect.value = windowKnown ? windowState : "";
    this._windowSelect.disabled = !windowKnown || this._windowPending;
    this._windowSelect.setAttribute("aria-busy", String(this._windowPending));
    const windowLabel = this._config.window_name || "Open window mode";
    this.shadowRoot.querySelector(".window-label").textContent = windowLabel;
    this._windowSelect.setAttribute("aria-label", windowLabel);
    const error = this.shadowRoot.querySelector(".error");
    error.textContent = this._error || "";
    error.hidden = !this._error;
  }

  async _toggleAntifreeze() {
    const state = this._hass?.states[this._config.antifreeze_entity]?.state;
    if (this._pending || (state !== "on" && state !== "off")) return;
    this._pending = true;
    this._error = "";
    this._renderState();
    try {
      // Only the independent switch service is called. HVAC mode is untouched.
      await this._hass.callService("switch", state === "on" ? "turn_off" : "turn_on", {
        entity_id: this._config.antifreeze_entity,
      });
    } catch (error) {
      this._error = `Unable to change antifreeze: ${error.message || error}`;
    } finally {
      this._pending = false;
      this._renderState();
    }
  }

  async _setWindowMode(option) {
    const state = this._hass?.states[this._config.window_entity]?.state;
    if (this._windowPending || !["off", "on", "smart"].includes(state) ||
        !["off", "on", "smart"].includes(option)) return;
    this._windowPending = true;
    this._error = "";
    this._renderState();
    try {
      await this._hass.callService("select", "select_option", {
        entity_id: this._config.window_entity, option,
      });
    } catch (error) {
      this._error = `Unable to change window mode: ${error.message || error}`;
    } finally {
      this._windowPending = false;
      this._renderState();
    }
  }

  getCardSize() {
    const size = this._thermostat?.getCardSize?.();
    return typeof size === "number" ? size + 1 + (this._config?.window_entity ? 1 : 0) : 8;
  }
}

if (!customElements.get("eldom-thermostat-card")) {
  customElements.define("eldom-thermostat-card", EldomThermostatCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "eldom-thermostat-card",
    name: "Eldom thermostat with antifreeze",
    description: "Thermostat with a separate antifreeze protection switch.",
  });
}
