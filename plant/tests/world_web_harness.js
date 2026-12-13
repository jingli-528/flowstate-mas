// Test harness for plant/web/world.js (run by plant/tests/test_world_live.py).
// Loads the page script with a minimal fake DOM, a fake fetch (returns meta) and a fake
// EventSource the harness drives. Reads {"meta": ..., "steps": [[frame, data], ...]} on
// stdin; prints one DOM text snapshot per step. No network, no browser.
"use strict";

const fs = require("fs");
const vm = require("vm");

class El {
  constructor(tag) {
    this.tag = tag; this._t = ""; this.children = []; this.className = ""; this.value = "";
    this.hidden = false; this.disabled = false; this.listeners = {};
  }
  get textContent() { return this._t + this.children.map((c) => c.textContent).join(" "); }
  set textContent(v) { this._t = String(v); this.children = []; }
  append(...n) { this.children.push(...n); }
  replaceChildren(...n) { this.children = n; this._t = ""; }
  insertBefore(n, ref) { const i = this.children.indexOf(ref); this.children.splice(i < 0 ? this.children.length : i, 0, n); }
  removeChild(n) { this.children = this.children.filter((c) => c !== n); }
  get firstChild() { return this.children[0] || null; }
  get lastChild() { return this.children[this.children.length - 1] || null; }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }
  setAttribute() {}
}

const byId = {};
const document = { getElementById: (id) => byId[id] || (byId[id] = new El(id)), createElement: (t) => new El(t) };
const input = JSON.parse(fs.readFileSync(0, "utf8"));
let source = null;
class FakeEventSource {
  constructor(url) { this.url = url; this.listeners = {}; source = this; }
  addEventListener(t, f) { this.listeners[t] = f; }
  close() {}
}
const fetch = async () => ({ ok: true, status: 200, json: async () => input.meta });

vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8"), {
  document, fetch, EventSource: FakeEventSource, setTimeout: () => 0, console,
});

const IDS = ["as-of", "run-status", "run-kv", "line-map", "wo-kv", "ready-state", "out-kv", "impact-state",
             "impact-kv", "options-body", "options-basis", "approval", "suppliers", "loads-body", "feed-body", "banner",
             "resp", "inj", "lineb-state", "lineb-kv"];
setImmediate(() => {
  const out = [];
  for (const [frame, data] of input.steps) {
    source.listeners[frame]({ data: JSON.stringify(data) });
    const snap = { url: source.url, feed_rows: byId["feed-body"].children.length };
    for (const id of IDS) snap[id] = id === "resp" || id === "inj" ? byId[id].value : byId[id].textContent;
    snap.banner_hidden = byId.banner.hidden;
    snap.disabled = byId.resp.children.filter((o) => o.disabled).map((o) => o.value);
    out.push(snap);
  }
  process.stdout.write(JSON.stringify(out));
});
