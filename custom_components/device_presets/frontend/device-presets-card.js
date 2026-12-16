/* Local, dependency-free Home Assistant Lovelace card for Device Presets. */
const DP_I18N = {
  en: {
    title: "Device presets", group: "Preset group", preset: "Saved preset",
    none: "No saved presets", name: "Program name", current: "Current settings",
    saved: "Saved values", parameter: "Setting", load: "Load preset",
    save: "Save current settings", overwrite: "Overwrite selected",
    rename: "Rename", remove: "Delete", refresh: "Refresh",
    empty: "Create a group in Settings → Devices & services → Add integration → Device Presets.",
    blocked: "Device is active or unavailable. Saving and loading are disabled.",
    loading: "Loading…", busy: "Working…", done: "Saved changes.",
    loaded: "Preset commands sent. The device was not started.",
    missing: "The configured group is not available.", admin: "Administrator access is required.",
    choose: "Select a saved preset.", enter: "Enter a program name (1–64 characters).",
    confirmOverwrite: "Replace the selected preset with current values?",
    confirmRemove: "Delete the selected preset?",
    unavailable: "Unavailable", error: "Action failed", overwriteName: "Overwrite uses the selected name.",
  },
  pl: {
    title: "Zapisane programy", group: "Grupa programów", preset: "Zapisany program",
    none: "Brak zapisanych programów", name: "Nazwa programu", current: "Aktualne ustawienia",
    saved: "Zapisane wartości", parameter: "Ustawienie", load: "Wczytaj program",
    save: "Zapisz aktualne ustawienia", overwrite: "Nadpisz wybrany",
    rename: "Zmień nazwę", remove: "Usuń", refresh: "Odśwież",
    empty: "Utwórz grupę: Ustawienia → Urządzenia i usługi → Dodaj integrację → Device Presets.",
    blocked: "Urządzenie pracuje lub jest niedostępne. Nie można zapisywać ani wczytywać programów.",
    loading: "Ładowanie…", busy: "Przetwarzanie…", done: "Zapisano zmiany.",
    loaded: "Wysłano ustawienia. Urządzenie nie zostało uruchomione.",
    missing: "Skonfigurowana grupa jest niedostępna.", admin: "Wymagany jest dostęp administratora.",
    choose: "Wybierz zapisany program.", enter: "Wprowadź nazwę programu (1–64 znaki).",
    confirmOverwrite: "Nadpisać wybrany program aktualnymi ustawieniami?",
    confirmRemove: "Usunąć wybrany program?",
    unavailable: "Niedostępne", error: "Operacja nie powiodła się", overwriteName: "Nadpisanie zachowuje nazwę wybranego programu.",
  },
};

class DevicePresetsCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._groups = [];
    this._pending = false;
    this._loaded = false;
    this._config = {};
    this._currentGroup = "";
    this._currentPreset = "";
    this._requestId = 0;
  }

  static getStubConfig() { return { type: "custom:device-presets-card" }; }
  getCardSize() { return 7; }
  getGridOptions() { return { columns: 12, rows: "auto", min_columns: 6 }; }

  setConfig(config) {
    if (!config || (config.group !== undefined && typeof config.group !== "string")) {
      throw new Error("group must be a group name or configuration entry ID");
    }
    if (config.lang && !["en", "pl"].includes(config.lang)) {
      throw new Error("lang must be en or pl");
    }
    this._config = { ...config };
    this._currentGroup = "";
    this._currentPreset = "";
    this._build();
    this._renderGroups();
    this._ensureLoaded();
  }

  set hass(hass) {
    const changed = this._hass?.connection !== hass.connection;
    this._hass = hass;
    if (changed) {
      this._requestId += 1;
      this._loaded = false;
      this._pending = false;
      this._groups = [];
      this._currentGroup = "";
      this._currentPreset = "";
    }
    if (this._language !== this._lang()) {
      this._build();
      this._renderGroups();
    } else if (changed) {
      this._renderGroups();
    }
    this._updateLive();
    this._ensureLoaded();
  }

  connectedCallback() {
    if (!this.shadowRoot.firstChild) this._build();
    this._ensureLoaded();
  }

  _lang() {
    return this._config.lang ||
      ((this._hass?.locale?.language || this._hass?.language || "en").startsWith("pl") ? "pl" : "en");
  }
  _t(key) { return DP_I18N[this._lang()][key]; }
  _get(id) { return this.shadowRoot.getElementById(id); }

  _build() {
    const previousName = this._get("name")?.value;
    this._language = this._lang();
    // Only static strings and hard-coded translations enter HTML. Entity values,
    // group names and arbitrary user names are rendered through textContent.
    const t = (k) => this._t(k);
    this.shadowRoot.innerHTML = `
      <style>
        :host { display:block; color:var(--primary-text-color); }
        ha-card { padding:16px; }
        .heading { display:flex; align-items:center; gap:10px; margin-bottom:16px; }
        .heading ha-icon { color:var(--primary-color); }
        h2 { font-size:17px; font-weight:600; margin:0; flex:1; }
        .icon { padding:8px; width:40px; min-height:40px; }
        label { display:grid; gap:6px; font-size:12px; color:var(--secondary-text-color); }
        select,input { box-sizing:border-box; width:100%; min-height:42px;
          border:1px solid var(--divider-color); border-radius:9px; padding:8px 10px;
          background:var(--card-background-color); color:var(--primary-text-color);
          font:inherit; font-size:14px; }
        .fields { display:grid; gap:10px; }
        .values { margin:14px 0; border-top:1px solid var(--divider-color); }
        .value-row { display:grid; grid-template-columns:minmax(0,1.35fr) minmax(0,1fr) minmax(0,1fr);
          gap:8px; align-items:center; padding:9px 0; border-bottom:1px solid var(--divider-color);
          font-size:13px; overflow-wrap:anywhere; }
        .value-row:first-child { font-size:11px; color:var(--secondary-text-color); }
        .value-row span:nth-child(n+2) { text-align:right; font-variant-numeric:tabular-nums; }
        .value-row span:last-child { font-weight:600; }
        .actions { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px; margin-top:12px; }
        button { display:flex; align-items:center; justify-content:center; gap:7px; min-height:42px;
          border:0; border-radius:10px; padding:8px; font:inherit; font-size:13px; cursor:pointer;
          background:var(--secondary-background-color); color:var(--primary-text-color); }
        button ha-icon { --mdc-icon-size:20px; flex:none; }
        button:focus-visible,select:focus-visible,input:focus-visible { outline:2px solid var(--primary-color); }
        button:disabled { opacity:.45; cursor:not-allowed; }
        button.primary { color:var(--text-primary-color,#fff); background:var(--primary-color); }
        button.danger { color:var(--error-color,#b3261e); }
        .status { margin-top:12px; color:var(--secondary-text-color); font-size:12px; overflow-wrap:anywhere; }
        .status.error { color:var(--error-color,#b3261e); }
        .notice { margin-top:10px; font-size:12px; color:var(--warning-color,#a66a00); }
        [hidden] { display:none !important; }
        @media(max-width:350px) { .actions { grid-template-columns:1fr; } }
      </style>
      <ha-card>
        <div class="heading"><ha-icon icon="mdi:bookmark-multiple-outline"></ha-icon><h2 id="title"></h2>
          <button class="icon" id="refresh" title="${t("refresh")}" aria-label="${t("refresh")}"><ha-icon icon="mdi:refresh"></ha-icon></button></div>
        <div id="body">
          <div class="fields">
            <label id="group-label">${t("group")}<select id="group"></select></label>
            <label>${t("preset")}<select id="preset"></select></label>
          </div>
          <div class="values" id="values"></div>
          <label>${t("name")}<input type="text" id="name" maxlength="64" autocomplete="off"></label>
          <div class="actions">
            <button id="load" class="primary"><ha-icon icon="mdi:download"></ha-icon>${t("load")}</button>
            <button id="save"><ha-icon icon="mdi:content-save-outline"></ha-icon>${t("save")}</button>
            <button id="overwrite" title="${t("overwriteName")}"><ha-icon icon="mdi:content-save-edit-outline"></ha-icon>${t("overwrite")}</button>
            <button id="rename"><ha-icon icon="mdi:pencil-outline"></ha-icon>${t("rename")}</button>
            <button id="delete" class="danger"><ha-icon icon="mdi:delete-outline"></ha-icon>${t("remove")}</button>
          </div>
          <div class="notice" id="guard" hidden></div>
        </div>
        <div class="status" id="status" role="status" aria-live="polite"></div>
      </ha-card>`;
    this._get("title").textContent = this._config.title || t("title");
    if (previousName !== undefined) this._get("name").value = previousName;
    this._get("refresh").addEventListener("click", () => this._refresh());
    this._get("group").addEventListener("change", (e) => {
      this._currentGroup = e.target.value;
      this._currentPreset = "";
      this._get("name").value = "";
      this._renderPresets();
    });
    this._get("preset").addEventListener("change", (e) => {
      this._currentPreset = e.target.value;
      this._get("name").value = this._currentPreset;
      this._updateLive();
    });
    this._get("name").addEventListener("input", () => this._updateLive());
    for (const [id, op] of [["load","apply"],["save","save"],["overwrite","overwrite"],["rename","rename"],["delete","delete"]]) {
      this._get(id).addEventListener("click", () => this._operate(op));
    }
  }

  _ensureLoaded() {
    if (this.isConnected && this._hass && !this._loaded && !this._pending) {
      this._refresh();
    }
  }

  _status(message, error = false) {
    const status = this._get("status");
    if (!status) return;
    status.textContent = message;
    status.classList.toggle("error", error);
  }

  _group() { return this._groups.find(g => g.id === this._currentGroup); }
  _selected() { return this._group()?.presets.find(p => p.name === this._currentPreset); }

  _fillOptions(element, options, selected, emptyLabel) {
    element.replaceChildren();
    if (options.length === 0) {
      const o = document.createElement("option");
      o.value = "";
      o.textContent = emptyLabel;
      element.append(o);
      return;
    }
    for (const [value, label] of options) {
      const o = document.createElement("option");
      o.value = value;
      o.textContent = label;
      element.append(o);
    }
    element.value = selected;
  }

  _renderGroups() {
    if (!this._get("group")) return;
    const configured = this._config.group;
    const groups = configured
      ? this._groups.filter(g => g.id === configured || g.name === configured)
      : this._groups;
    if (!groups.some(g => g.id === this._currentGroup)) {
      this._currentGroup = groups[0]?.id || "";
      this._currentPreset = "";
    }
    this._fillOptions(this._get("group"), groups.map(g => [g.id,g.name]), this._currentGroup, "—");
    this._get("group-label").hidden = !!configured || groups.length < 2;
    this._get("body").hidden = !this._group();
    this._renderPresets();
  }

  _renderPresets() {
    const presets = this._group()?.presets || [];
    if (!presets.some(p => p.name === this._currentPreset)) {
      this._currentPreset = presets[0]?.name || "";
    }
    this._fillOptions(this._get("preset"), presets.map(p => [p.name,p.name]), this._currentPreset, this._t("none"));
    this._get("name").value = this._currentPreset;
    this._updateLive();
  }

  _format(value, unit) {
    if (value === undefined || value === null || ["unknown","unavailable"].includes(String(value))) return this._t("unavailable");
    const number = Number(value);
    if (!Number.isFinite(number)) return String(value);
    return new Intl.NumberFormat(this._lang(), { maximumFractionDigits: 8 }).format(number) + (unit ? " " + unit : "");
  }

  _blocked(group) {
    return !!group?.guard && this._hass?.states?.[group.guard]?.state !== "off";
  }

  _updateLive() {
    if (!this._get("values") || !this._hass) return;
    const group = this._group();
    const selected = this._selected();
    const blocked = this._blocked(group);
    const missingState = group?.entities.some(e => !this._hass.states[e] || ["unknown","unavailable"].includes(this._hass.states[e].state));
    const text = this._get("name")?.value.trim();
    const values = this._get("values");
    const rows = [[this._t("parameter"),this._t("current"),this._t("saved")]];
    for (const entity of group?.entities || []) {
      const state = this._hass.states[entity];
      const unit = state?.attributes.unit_of_measurement;
      rows.push([state?.attributes.friendly_name || entity,
        this._format(state?.state,unit),
        selected ? this._format(selected.values[entity],unit) : "—"]);
    }
    const key = JSON.stringify(rows);
    if (this._valuesNode !== values || this._valuesKey !== key) {
      values.replaceChildren();
      for (const row of rows) {
        const div = document.createElement("div"); div.className = "value-row";
        for (const cell of row) { const span = document.createElement("span"); span.textContent = cell; div.append(span); }
        values.append(div);
      }
      this._valuesNode = values;
      this._valuesKey = key;
    }
    this._get("guard").hidden = !blocked;
    this._get("guard").textContent = blocked ? this._t("blocked") : "";
    const admin = this._hass.user?.is_admin === true;
    const locked = !group || this._pending || !admin;
    this._get("load").disabled = locked || blocked || missingState || !selected;
    this._get("save").disabled = locked || blocked || missingState || !text;
    this._get("overwrite").disabled = locked || blocked || missingState || !selected;
    this._get("rename").disabled = locked || !selected || !text || text === selected.name;
    this._get("delete").disabled = locked || !selected;
    this._get("group").disabled = this._pending;
    this._get("preset").disabled = this._pending || !selected;
    this._get("name").disabled = locked;
    this._get("refresh").disabled = this._pending || !admin;
  }

  async _refresh() {
    if (!this._hass || this._pending) return;
    this._loaded = true; // Avoid reissuing failed requests on every state change.
    if (this._hass.user?.is_admin !== true) {
      this._groups = [];
      this._renderGroups();
      this._status(this._t("admin"), true);
      return;
    }
    this._pending = true;
    const id = ++this._requestId;
    this._status(this._t("loading"));
    this._updateLive();
    try {
      const groups = await this._hass.callWS({ type: "device_presets/list" });
      if (id !== this._requestId) return;
      this._groups = groups;
      this._renderGroups();
      this._status(this._group() ? "" : this._t(this._config.group ? "missing" : "empty"));
    } catch (error) {
      if (id !== this._requestId) return;
      this._groups = [];
      this._renderGroups();
      this._status(this._t("error") + ": " + (error.message || String(error)), true);
    } finally {
      if (id === this._requestId) { this._pending = false; this._updateLive(); }
    }
  }

  async _operate(operation) {
    if (this._pending || this._hass?.user?.is_admin !== true) return;
    const group = this._group();
    const selected = this._selected();
    const name = this._get("name").value.trim();
    if (!group) return;
    if (operation !== "save" && !selected) { this._status(this._t("choose"),true); return; }
    if (["save","rename"].includes(operation) && (!name || name.length > 64)) {
      this._status(this._t("enter"),true); return;
    }
    if (["save","overwrite","apply"].includes(operation) && this._blocked(group)) {
      this._status(this._t("blocked"),true); return;
    }
    if (operation === "overwrite" && !window.confirm(this._t("confirmOverwrite"))) return;
    if (operation === "delete" && !window.confirm(this._t("confirmRemove"))) return;
    const payload = { group: group.id, name: operation === "save" ? name : selected.name };
    if (operation === "rename") payload.new_name = name;
    if (operation === "overwrite") payload.overwrite = true;
    const service = operation === "overwrite" ? "save" : operation;
    this._pending = true;
    const requestId = ++this._requestId;
    this._status(this._t("busy"));
    this._updateLive();
    try {
      // Use HA's authenticated native service connection. No direct device APIs.
      await this._hass.callService("device_presets", service, payload);
      if (requestId !== this._requestId) return;
      if (operation !== "apply") {
        this._currentPreset = ["save","rename"].includes(operation) ? name : this._currentPreset;
        const groups = await this._hass.callWS({ type: "device_presets/list" });
        if (requestId !== this._requestId) return;
        this._groups = groups;
        this._renderGroups();
      }
      this._status(this._t(operation === "apply" ? "loaded" : "done"));
    } catch (error) {
      if (requestId !== this._requestId) return;
      this._status(this._t("error") + ": " + (error.message || String(error)),true);
    } finally {
      if (requestId === this._requestId) { this._pending = false; this._updateLive(); }
    }
  }
}

if (!customElements.get("device-presets-card")) {
  customElements.define("device-presets-card", DevicePresetsCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "device-presets-card",
    name: "Device Presets",
    description: "Save, load, rename and delete persistent groups of numeric settings.",
    preview: false,
  });
}
