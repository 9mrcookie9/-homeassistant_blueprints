/* Frontend behavior tests with a small DOM/HA mock; no browser dependency. */
const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function setup() {
  const elements = new Map();
  class Element {
    constructor() {
      this.children = [];
      this.value = "";
      this.disabled = false;
      this.classList = { toggle() {} };
      this.listeners = {};
    }
    append(...children) { this.children.push(...children); }
    replaceChildren(...children) { this.children = children; }
    addEventListener(name, callback) { this.listeners[name] = callback; }
  }
  class HTMLElement {
    attachShadow() {
      this.shadowRoot = {
        set innerHTML(html) {
          elements.clear();
          for (const match of html.matchAll(/\bid="([^"]+)"/g)) elements.set(match[1], new Element());
          this.firstChild = true;
        },
        getElementById(id) { return elements.get(id); },
      };
    }
  }
  let Card;
  const sandbox = { HTMLElement, customElements: { get: () => undefined, define: (_, value) => Card = value },
    window: { confirm: () => true }, document: { createElement: () => new Element() }, Intl, console };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../custom_components/device_presets/frontend/device-presets-card.js"),"utf8"),sandbox);
  const card = new Card();
  const groups = [{ id:"g",name:"Polerka jubilerska",entities:["number.speed"],guard:"binary_sensor.active",presets:[{name:"Standard",values:{"number.speed":180}}]}];
  const calls = [];
  const hass = {
    user:{is_admin:true},connection:{},locale:{language:"pl"},
    states: {"number.speed":{state:"190",attributes:{friendly_name:"Prędkość",unit_of_measurement:"RPM"}},"binary_sensor.active":{state:"off",attributes:{}}},
    async callWS() { return JSON.parse(JSON.stringify(groups)); },
    async callService(domain,operation,data) {
      calls.push({domain,operation,data});
      const p=groups[0].presets;
      const i=p.findIndex(v=>v.name===data.name);
      if(operation==="save"){
        if(i>=0){if(!data.overwrite)throw Error("duplicate");p.splice(i,1);}
        p.push({name:data.name,values:{"number.speed":Number(hass.states["number.speed"].state)}});
      }else if(operation==="rename") p[i].name=data.new_name;
      else if(operation==="delete")p.splice(i,1);
    }
  };
  card.setConfig({group:"Polerka jubilerska",lang:"pl"});
  card.hass=hass;
  return {card,hass,groups,calls,e:(id)=>elements.get(id)};
}

test("Polish card loads settings, saves, overwrites, renames and deletes",async()=>{
  const {card,hass,groups,calls,e}=setup();
  await card._refresh();
  assert.equal(e("preset").value,"Standard");
  assert.equal(e("load").disabled,false);
  await card._operate("apply");
  assert.equal(calls[0].operation,"apply");
  e("name").value="Nowy program";
  await card._operate("save");
  assert.equal(e("preset").value,"Nowy program");
  hass.states["number.speed"].state="200";
  await card._operate("overwrite");
  assert.equal(groups[0].presets.find(p=>p.name==="Nowy program").values["number.speed"],200);
  e("name").value="Zmieniony";
  await card._operate("rename");
  assert.equal(e("preset").value,"Zmieniony");
  await card._operate("delete");
  assert.equal(groups[0].presets.length,1);
  assert.equal(e("preset").value,"Standard");
  assert.equal(calls.every(c=>c.domain==="device_presets"),true);
});

test("Busy and unauthorized devices cannot apply through the card",async()=>{
  const {card,hass,calls,e}=setup();
  await card._refresh();
  hass.states["binary_sensor.active"].state="on";
  card.hass=hass;
  assert.equal(e("load").disabled,true);
  await card._operate("apply");
  assert.equal(calls.length,0);
  hass.states["binary_sensor.active"].state="off";
  hass.user.is_admin=false;
  card.hass=hass;
  assert.equal(e("load").disabled,true);
  await card._operate("apply");
  assert.equal(calls.length,0);
});

test("Empty groups can create presets and API errors stay visible",async()=>{
  const {card,hass,groups,e}=setup();
  groups[0].presets=[];
  await card._refresh();
  assert.equal(e("load").disabled,true);
  e("name").value="Pierwszy";
  card._updateLive();
  assert.equal(e("save").disabled,false);
  await card._operate("save");
  assert.equal(e("preset").value,"Pierwszy");
  hass.callWS=async()=>{throw Error("offline")};
  await card._refresh();
  assert.match(e("status").textContent,/offline/);
  assert.equal(e("load").disabled,true);
});
