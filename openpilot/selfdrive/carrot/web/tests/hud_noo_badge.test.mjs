import { test } from "node:test";
import assert from "node:assert/strict";

import { createNooBadge, NOO_LABELS } from "../src/features/drive/contents/vision/hud/widgets/noo_badge.js";
import { createNooStatus } from "../src/features/drive/contents/vision/hud/noo_status.js";
import { deriveVehicleHudPayload } from "../src/features/drive/contents/vision/hud/data_bridge.js";

function fakeDoc() {
  const make = (tag) => {
    const node = {
      tagName: tag, children: [], dataset: {}, attributes: {}, hidden: false, textContent: "",
      className: "", style: {}, classList: { add() {}, remove() {}, toggle() {} },
      setAttribute(k, v) { this.attributes[k] = String(v); },
      removeAttribute(k) { delete this.attributes[k]; },
      append(...c) { this.children.push(...c); }, appendChild(c) { this.children.push(c); return c; },
    };
    return node;
  };
  return { createElement: make, createElementNS: (_ns, tag) => make(tag), createTextNode: (t) => ({ textContent: t }) };
}

test("badge shows Korean label and state colour key", () => {
  const badge = createNooBadge(fakeDoc());
  badge.set("active");
  assert.equal(badge.el.dataset.state, "active");
  assert.equal(badge.el.attributes["aria-label"], NOO_LABELS.active);
  badge.set("no_map");
  assert.equal(badge.el.dataset.state, "no_map");
  assert.equal(badge.el.attributes["aria-label"], "NOO 지도없음");
  badge.set(null);
  assert.equal(badge.el.dataset.state, "");
});

test("status asks the server with the guidance flag and hides on unknown states", async () => {
  const seen = [];
  const urls = [];
  let reply = { state: "no_map" };
  const target = {
    document: { hidden: false },
    fetch: async (url) => { urls.push(url); return { ok: true, json: async () => reply }; },
    setTimeout: () => 1, clearTimeout: () => {},
  };
  const st = createNooStatus(target, { guided: () => true, onChange: (s) => seen.push(s) });
  st.start();
  await new Promise((r) => setImmediate(r));
  assert.equal(urls[0], "/api/navigation/noo?guided=1");
  assert.deepEqual(seen, ["no_map"]);
  st.stop();
  assert.deepEqual(seen, ["no_map", null]);
  reply = { state: "bogus" };
  st.start();
  await new Promise((r) => setImmediate(r));
  assert.equal(st.state(), null);
});

test("guidance flag follows the navigation app's remaining distance", () => {
  assert.equal(deriveVehicleHudPayload({ carrotMan: { nGoPosDist: 1200 } }).navigationGuided, true);
  assert.equal(deriveVehicleHudPayload({ carrotMan: { nGoPosDist: 0 } }).navigationGuided, false);
  assert.equal(deriveVehicleHudPayload({}).navigationGuided, false);
});
