// Test harness for plant/web/tier2.js (run by plant/tests/test_tier2_web.py).
// Loads the page script into a sandbox with a minimal fake DOM and a fetch whose
// responses the harness releases by hand, so pending, failed and out-of-order
// requests can be observed. Reads {"views": {"HH:MM": <point_in_time view>}} on
// stdin; prints {"<step>": <DOM snapshot>} on stdout. No network, no browser.
"use strict";

const fs = require("fs");
const vm = require("vm");

class El {
  constructor(id) {
    this.id = id; this._text = ""; this.children = []; this.className = ""; this.attrs = {};
    this.value = ""; this.hidden = false; this.listeners = {}; this.min = "0"; this.max = "240";
  }
  get textContent() { return this._text + this.children.map((c) => c.textContent).join(" "); }
  set textContent(v) { this._text = String(v); this.children = []; }
  append(...n) { this.children.push(...n); }
  replaceChildren(...n) { this.children = n; this._text = ""; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }
  fire(t) { for (const f of this.listeners[t] || []) f({ target: this }); }
}

const byId = {};
const document = {
  getElementById(id) { return byId[id] || (byId[id] = new El(id)); },
  createElement(tag) { return new El(`<${tag}>`); },
};
document.getElementById("option").value = "full_transfer";
document.getElementById("as-of").value = "14";

const pending = [];
function fetch(url) {
  return new Promise((resolve, reject) => pending.push({ url, resolve, reject }));
}
const asOfOf = (req) => new URL(req.url, "http://x").searchParams.get("as_of");

const input = JSON.parse(fs.readFileSync(0, "utf8"));
const flush = () => new Promise((r) => setImmediate(r));

function ok(req) {
  const body = input.views[asOfOf(req)];
  if (!body) throw new Error(`no view for ${asOfOf(req)}`);
  req.resolve({ ok: true, status: 200, json: async () => body });
}

const IDS = ["load", "msg", "main", "as-of-out", "as-of-big", "impact-state", "impact-kv", "c-local-state", "c-local",
             "c-donor-state", "c-donor", "plan-kv", "s-received-state", "s-received", "s-available-state",
             "s-available", "timeline"];
function snap() {
  const out = {};
  for (const id of IDS) {
    const e = byId[id];
    out[id] = e ? { text: e.textContent, className: e.className, attrs: { ...e.attrs }, hidden: e.hidden }
                : null;
  }
  return out;
}

function setAsOf(min) {
  const r = document.getElementById("as-of");
  r.value = String(min);
  r.fire("input");
}

(async () => {
  const src = fs.readFileSync(process.argv[2], "utf8");
  vm.runInNewContext(src, { document, fetch, URLSearchParams, URL, console, Error, String, Number, Math, JSON });
  const steps = {};

  ok(pending.shift()); await flush(); await flush();
  steps.initial = snap();

  setAsOf(180); ok(pending.shift()); await flush(); await flush();
  steps.at_noon = snap();

  setAsOf(14); await flush();                     // rewind; response still outstanding
  steps.pending_rewind = snap();

  pending.shift().reject(new Error("network down")); await flush(); await flush();
  steps.failed_rewind = snap();

  setAsOf(180); ok(pending.shift()); await flush(); await flush();  // back to a full view
  setAsOf(15);
  pending.shift().resolve({ ok: false, status: 400, json: async () => ({ error: "bad as_of" }) });
  await flush(); await flush();
  steps.http_error = snap();

  setAsOf(180); const older = pending.shift();    // race: older 12:00 request ...
  setAsOf(14); const newer = pending.shift();     // ... superseded by a 09:14 rewind
  ok(newer); await flush(); await flush();
  ok(older); await flush(); await flush();       // stale 12:00 reply arrives last
  steps.race = snap();

  setAsOf(180); const stale = pending.shift();    // stale failure must not clobber a newer view
  setAsOf(14); ok(pending.shift()); await flush(); await flush();
  stale.reject(new Error("late failure")); await flush(); await flush();
  steps.race_stale_failure = snap();

  setAsOf(0); ok(pending.shift()); await flush(); await flush();
  steps.pre_notice = snap();
  setAsOf(5); ok(pending.shift()); await flush(); await flush();
  steps.post_notice = snap();

  steps.unresolved = pending.length;
  process.stdout.write(JSON.stringify(steps));
})().catch((e) => { process.stderr.write(String(e && e.stack || e)); process.exit(1); });
